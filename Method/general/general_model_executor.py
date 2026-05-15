# 注：本方法用于运行除DLJSFuzzer外的全部模型
# encoding = 'utf-8'
import copy
import json
import logging
import os
import subprocess
import time

import numpy

from DataStruct.globalConfig import GlobalConfig
import tensorflowjs as tfjs
import random
import numpy as np
import tensorflow as tf
import torch
from Common import util

from Database import Input_Helper_Mapping as InputHelper
from Database import Chrome_Helper_Mapping as ChromeHelper
from Database import Msedge_Helper_Mapping as MsedgeHelper

# 1. 设置系统环境变量，屏蔽底层 C++ 日志
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'

# 2. 屏蔽 Python 层面的 TensorFlow 警告
import tensorflow as tf
tf.get_logger().setLevel(logging.ERROR)

def get_input_tensor(x, dtype, environment):
    if environment=="tensorflow":
        tensor_NCHW=tf.convert_to_tensor(x, dtype=dtype)
        tensor_NHWC=tf.transpose(tensor_NCHW,[0,2,3,1])
        return tensor_NHWC
    if environment=="pytorch":
        return torch.Tensor(x).type(dtype=dtype)

def general_exe_module(data,model_structure,channels):
    #一定要运行时再import，否则上来就会初始化错误的模型
    from Method.Models.general_testnet_pytorch import GeneralTorchNet
    from Method.Models.general_testnet_tensorflow import GeneralTFNet

    final_module = model_structure
    input_corpus = data
    channels = channels

    GlobalConfig.batch = input_corpus.shape[0]
    GlobalConfig.c0 = input_corpus.shape[1]
    GlobalConfig.h = input_corpus.shape[2]
    GlobalConfig.w = input_corpus.shape[3]
    n = GlobalConfig.batch
    c = GlobalConfig.c0
    h = GlobalConfig.h
    w = GlobalConfig.w

    # Handle with torch
    torch_input = get_input_tensor(input_corpus, dtype = torch.float32, environment = "pytorch")
    torch_net = GeneralTorchNet(channels=channels,final_module=final_module,in_channel=c)
    torch_output = torch_net(torch_input)
    torch_output_numpy = torch_output.detach().numpy()

    # Handlie with tf
    tensorflow_input = get_input_tensor(input_corpus, dtype=tf.float32, environment="tensorflow")
    tensorflow_net = GeneralTFNet(channels=channels,final_module=final_module,in_channel=c)
    tensorflow_output = tensorflow_net(tensorflow_input)
    tensorflow_output_numpy = tf.transpose(tensorflow_output, [0, 3, 1, 2]).numpy()

    # JS part begin

    # Model Converter
    # current_path = os.path.dirname(__file__)
    # os.chdir(current_path)
    saved_path = os.path.join(GlobalConfig.absolutePath, "TF_Model")
    export_path = os.path.join(GlobalConfig.absolutePath, "TFJS_Model")


    tf.saved_model.save(tensorflow_net, saved_path)
    #模型大小不超过30MB(一定要指定shard的大小，否则会导致参数加载不全的bug)
    tfjs.converters.convert_tf_saved_model(saved_path, export_path , weight_shard_size_bytes=30000000)

    # #为了修复参数加载不全的bug，需要将group1-shard1of1.bin改成.shard,同时调整model.json中的path后面的路径的后缀。
    # os.rename(export_path + "\\group1-shard1of1.bin", export_path + "\\group1-shard1of1.shard")
    # f = open(export_path + "\\model.json", 'r')
    # params = json.load(f)
    # params['weightsManifest'][0]['paths'] = ['group1-shard1of1.shard']
    # f.flush()
    # f.close()
    # f = open(export_path + "\\model.json", 'w')
    # json.dump(params,f)
    # f.flush()
    # f.close()
    # time.sleep(10)

    # 在模型重命名后添加更强的验证机制
    # 替换原来的代码段：
    
    # url垃圾回收机制响应过慢，删除文件后再创建会出现url冲突，因此要重新命名以防止url冲突。
    tfjs_model_name = util.model_name_generator()
    source_path = os.path.join(export_path, "model.json")
    target_path = os.path.join(export_path, tfjs_model_name)
    
    # 确保源文件存在
    if not os.path.exists(source_path):
        raise FileNotFoundError(f"Source model.json not found at {source_path}")
    
    os.rename(source_path, target_path)
    
    # 强化验证重命名是否成功
    retry_count = 0
    max_retries = 10
    while not os.path.exists(target_path) and retry_count < max_retries:
        print(f"等待模型文件生成... ({retry_count+1}/{max_retries})")
        time.sleep(0.5)
        retry_count += 1
    
    if not os.path.exists(target_path):
        raise FileNotFoundError(f"Failed to rename model.json to {target_path} after {max_retries} retries")
    
    print(f"Model file successfully renamed to: {target_path}")
    
    tfjs_model_url = GlobalConfig.HttpServer + tfjs_model_name
    

    print(f"model{str(GlobalConfig.alreadyMutatetime)}_saved_ok!")

    # 将输入数据导入数据库
    input_content = np.array(tensorflow_input).flatten().tolist()
    # 添加文件存在性检查
    model_file_path = os.path.join(export_path, tfjs_model_name)
    if not os.path.exists(model_file_path):
        raise FileNotFoundError(f"Model file does not exist at {model_file_path} when trying to insert into database")
    
    InputHelper.insert_input_helper(util.list_to_str(tensorflow_input.shape),
                                    util.list_to_str(input_content), tfjs_model_url)

    # Handle with TFJS_Chrome
    # 使用更稳定的浏览器启动方式，打开新标签页并关闭上一轮标签页
    try:
        # 使用AppleScript关闭之前打开的TFJS_Executor.html标签页
        close_tab_script = '''osascript -e '
        tell application "Google Chrome"
            set window_list to every window
            repeat with current_window in window_list
                set tab_list to every tab of current_window
                repeat with current_tab in tab_list
                    if URL of current_tab contains "TFJS_Executor.html" then
                        close current_tab
                        exit repeat
                    end if
                end repeat
            end repeat
        end tell
        ' '''
        subprocess.run(close_tab_script, shell=True, timeout=5)
    except:
        try:
            # 如果关闭标签页失败，尝试使用原有方式关闭进程
            subprocess.run(GlobalConfig.Command_chrome_shut, shell=True, timeout=3)
        except:
            pass  # 忽略关闭失败的情况
    
    # 使用--new-tab参数打开新标签页而不是关闭后重新打开进程
    new_tab_script = '''osascript -e '
    tell application "Google Chrome"
        if (count of windows) is 0 then
            make new window
        end if
        make new tab at end of tabs of front window with properties {URL:"file:///Users/denghui/Downloads/ASE2024/TFJS/TFJS_Executor.html"}
        activate
    end tell
    ' '''
    p = subprocess.Popen(new_tab_script, shell=True)

    print(util.getFinalModule_in_str())
    print("Fetch tfjs_output from Chrome")
    while ChromeHelper.get_ready_then_fetch() is None:
        time.sleep(1)

    print("tfjs_output from Chrome has been fetched!")
    chrome_output_type = ChromeHelper.get_ready_then_fetch()[0]

    # 检查chrome上是否出现了crush
    if chrome_output_type == "error":
        error_msg = ChromeHelper.get_ready_then_fetch()[2]

        # 处理输入数据库
        if GlobalConfig.dataset == "random":
            InputHelper.clear_input_helper()
        else:
            InputHelper.reset_ready()
        # 修改模型清理部分，避免过早清理
        # 找到以下代码段：
        
        # 如果不要保存模型，则应该删除模型
        if GlobalConfig.save_TFJS_model == "TRUE":
            print(f"model_{GlobalConfig.alreadyMutatetime} has been saved")
        else:
            # 添加延迟确保模型已经被浏览器加载
            time.sleep(2)  # 等待2秒确保浏览器完成模型加载
            util.clear_dir(export_path)
        
        # 杀掉进程，把浏览器关掉
        p.kill()
        p = subprocess.Popen(GlobalConfig.Command_chrome_shut,shell=True)
        p.kill()
        # 清空数据库，减小搜索压力
        ChromeHelper.clear_chrome_finish()
        # 抛出异常
        raise Exception(error_msg)

    #TODO 没有出现错误，将输出张量保存下来
    json_tatal = ChromeHelper.get_ready_then_fetch()[1]
    tfjs_chrome_output_temp = np.array(util.json_combiner("chrome", json_tatal)).reshape(tensorflow_output.shape)
    tfjs_chrome_output = tf.convert_to_tensor(tfjs_chrome_output_temp)
    tfjs_Chrome_output_numpy = tf.transpose(tfjs_chrome_output, [0, 3, 1, 2]).numpy()
    p.kill()
    # Chrome is finish, clear for Edge
    ChromeHelper.clear_chrome_finish()

    # ======================================== 处理EDGE浏览器====================================

    # Handle with TFJS_Edge
    # 使用更稳定的浏览器启动方式，打开新标签页并关闭上一轮标签页
    try:
        # 使用AppleScript关闭之前打开的TFJS_Executor.html标签页
        close_tab_script = '''osascript -e '
        tell application "Microsoft Edge"
            set window_list to every window
            repeat with current_window in window_list
                set tab_list to every tab of current_window
                repeat with current_tab in tab_list
                    if URL of current_tab contains "TFJS_Executor.html" then
                        close current_tab
                        exit repeat
                    end if
                end repeat
            end repeat
        end tell
        ' '''
        subprocess.run(close_tab_script, shell=True, timeout=5)
    except:
        try:
            # 如果关闭标签页失败，尝试使用原有方式关闭进程
            subprocess.run(GlobalConfig.Command_edge_shut, shell=True, timeout=3)
        except:
            pass  # 忽略关闭失败的情况

    # 使用--new-tab参数打开新标签页而不是关闭后重新打开进程
    new_tab_script = '''osascript -e '
    tell application "Microsoft Edge"
        if (count of windows) is 0 then
            make new window
        end if
        make new tab at end of tabs of front window with properties {URL:"file:///Users/denghui/Downloads/ASE2024/TFJS/TFJS_Executor.html"}
        activate
    end tell
    ' '''
    p = subprocess.Popen(new_tab_script, shell=True)


    print("Fetch tfjs_output from Edge")
    while MsedgeHelper.get_ready_then_fetch() is None:
        time.sleep(1)
    print("tfjs_output from Edge has been fetched!")
    msedge_output_type = MsedgeHelper.get_ready_then_fetch()[0]

    # 检查Edge上是否出现了crush
    if msedge_output_type == "error":
        error_msg = MsedgeHelper.get_ready_then_fetch()[2]

        # 处理输入数据库
        if GlobalConfig.dataset == "random":
            InputHelper.clear_input_helper()
        else:
            InputHelper.reset_ready()
        # 如果不要保存模型，则应该删除模型
        if GlobalConfig.save_TFJS_model == "TRUE":
            print(f"model_{GlobalConfig.alreadyMutatetime} has been saved")
        else:
            util.clear_dir(export_path)
        # 杀掉进程，把浏览器关掉
        p.kill()
        # 清空数据库，减小搜索压力
        MsedgeHelper.clear_msedge_finish()
        # 抛出异常
        raise Exception(error_msg)

    #TODO 没有出现错误，将输出张量保存下来
    json_tatal = MsedgeHelper.get_ready_then_fetch()[1]
    tfjs_msedge_output_temp = np.array(util.json_combiner("msedge", json_tatal)).reshape(tensorflow_output.shape)
    tfjs_msedge_output = tf.convert_to_tensor(tfjs_msedge_output_temp)
    tfjs_Msedge_output_numpy = tf.transpose(tfjs_msedge_output, [0, 3, 1, 2]).numpy()
    # p.kill()
    #这里有个bug，用os杀进程吧
    os.system(GlobalConfig.Command_edge_shut)
    # p = subprocess.Popen(GlobalConfig.Command_edge_shut)
    # p.kill()
    # Edge is finish, clear for net round
    ChromeHelper.clear_chrome_finish()

    # For the three origin frameworks
    diff_numpy_1 = torch_output_numpy - tensorflow_output_numpy
    # For TFJS_Chrome
    diff_numpy_2 = tfjs_Chrome_output_numpy - torch_output_numpy
    diff_numpy_3 = tfjs_Chrome_output_numpy - tensorflow_output_numpy
    diff_numpy_4 = tfjs_Chrome_output_numpy - tfjs_Msedge_output_numpy

    # For TFJS_Msedge
    diff_numpy_5 = tfjs_Msedge_output_numpy - torch_output_numpy
    diff_numpy_6 = tfjs_Msedge_output_numpy - tensorflow_output_numpy


    diff_1_max = np.max(np.abs(diff_numpy_1))
    diff_1_mean = np.mean(np.abs(diff_numpy_1))
    diff_2_max = np.max(np.abs(diff_numpy_2))
    diff_2_mean = np.mean(np.abs(diff_numpy_2))
    diff_3_max = np.max(np.abs(diff_numpy_3))
    diff_3_mean = np.mean(np.abs(diff_numpy_3))

    diff_4_max = np.max(np.abs(diff_numpy_4))
    diff_4_mean = np.mean(np.abs(diff_numpy_4))
    diff_5_max = np.max(np.abs(diff_numpy_5))
    diff_5_mean = np.mean(np.abs(diff_numpy_5))
    diff_6_max = np.max(np.abs(diff_numpy_6))
    diff_6_mean = np.mean(np.abs(diff_numpy_6))
    avg_diff_max = (diff_1_max+diff_2_max+diff_3_max+diff_4_max
                    +diff_5_max+diff_6_max)/6.0
    avg_diff_mean = (diff_1_mean + diff_2_mean + diff_3_mean
                     + diff_4_mean + diff_5_mean + diff_6_mean
                     )/6.0
    tensor_mean = numpy.mean(input_corpus)

    # 防止数据库中数据过多，删除条目
    InputHelper.clear_input_helper()

    MsedgeHelper.clear_msedge_finish()

    # 使用绝对路径代替相对路径
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    chrome_output_dir = os.path.join(base_dir, "TFJS_output_storage", "Chrome_output_storage")
    edge_output_dir = os.path.join(base_dir, "TFJS_output_storage", "Edge_output_storage")

    # 添加错误处理
    try:
        util.clear_dir(chrome_output_dir)
        time.sleep(1)
        util.clear_dir(edge_output_dir)
        print("清理完成")
    except Exception as e:
        print(f"清理目录时出错: {e}")

    try:
        print("执行关闭浏览器操作")
        # 关闭 Chrome 浏览器
        chrome_process = subprocess.Popen(GlobalConfig.Command_chrome_shut, shell=True)
        chrome_process.wait(timeout=5)
        # 关闭 Edge 浏览器
        edge_process = subprocess.Popen(GlobalConfig.Command_edge_shut, shell=True)
        edge_process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        print("浏览器进程关闭超时")
    except Exception as e:
        print(f"关闭浏览器进程时出错: {e}")

    if GlobalConfig.save_TFJS_model == "TRUE":
        print(f"model_{GlobalConfig.alreadyMutatetime} has been saved")
    else:
        util.clear_dir(export_path)

    tf.keras.backend.clear_session()

    return diff_1_max,diff_1_mean,\
           diff_2_max,diff_2_mean,\
           diff_3_max,diff_3_mean,\
           diff_4_max,diff_4_mean,\
           diff_5_max,diff_5_mean,\
           diff_6_max, diff_6_mean,\
           avg_diff_max,avg_diff_mean,tensor_mean

# 改进浏览器启动前的检查机制
# 在打开浏览器之前添加：

# 确保HTTP服务器正在运行
import urllib.request
import urllib.error

def check_http_server(url, timeout=5):
    """检查HTTP服务器是否可访问"""
    try:
        response = urllib.request.urlopen(url, timeout=timeout)
        return response.status == 200
    except Exception as e:
        print(f"HTTP服务器检查失败: {e}")
        return False

# 在打开浏览器之前添加服务器检查
server_check_url = GlobalConfig.HttpServer
retry_count = 0
max_retries = 10
while not check_http_server(server_check_url) and retry_count < max_retries:
    print(f"等待HTTP服务器启动... ({retry_count+1}/{max_retries})")
    time.sleep(1)
    retry_count += 1

if retry_count >= max_retries:
    raise Exception("HTTP服务器未能在预期时间内启动")

print("HTTP服务器已就绪")