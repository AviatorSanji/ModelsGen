# coding=utf-8

from DataStruct.globalConfig import GlobalConfig
import os
import shutil
from datetime import date
import time
import json


def getChannels_in_str():
    result = ""
    for i in range(len(GlobalConfig.channels)):
        result = result+str(i)+":"
        result = result+str(GlobalConfig.channels[i])+" "
    return result


def getFinalModule_in_str():
    result = ""
    for eachEdge in GlobalConfig.final_module:
        result = result+"from:"+str(eachEdge.fromIndex)+" to:"+str(eachEdge.toIndex)+\
                 " operator:"+str(eachEdge.operator)+"  "
    return result


def getFinalModule_in_str_formal():
    result = ""
    for eachEdge in GlobalConfig.final_module:
        result = result+"from:"+str(eachEdge.fromIndex)+" to:"+str(eachEdge.toIndex)+\
                 " operator:"+GlobalConfig.basicOps[eachEdge.operator + 1]+"  "
    return result


def clear_dir(dir_path):
    dir_for_clear = dir_path
    # 检查目录是否存在，如果不存在则创建
    if not os.path.exists(dir_for_clear):
        os.makedirs(dir_for_clear)
        return
    # 使用os.path.join处理文件路径
    for file_name in os.listdir(dir_for_clear):
        file_path = os.path.join(dir_for_clear, file_name)
        if os.path.isfile(file_path):
            os.remove(file_path)
        else:
            continue


def model_name_generator():
    import datetime
    # 固定时间戳以确保一致性
    timestamp = datetime.datetime.now().strftime("%Y_%m_%d_%H_%M_%S_%f")
    result = f"model{GlobalConfig.alreadyMutatetime}_{timestamp}.json"
    print(f"Generated model name: {result}")  # 添加调试信息
    return result


def list_to_str(list):
    thisStr = [str(item) for item in list]
    return ",".join(thisStr)


def str_to_list(this_string):
    result = [float(this_ele) for this_ele in this_string.split(',')]
    return result


def json_combiner(browser, json_total):
    current_path = os.path.dirname(__file__)
    os.chdir(current_path)
    # 使用绝对路径代替相对路径
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    base_dir = os.path.join(base_dir, "ASE2024")
    chrome_output_dir = os.path.join(base_dir, "TFJS_output_storage", "Chrome_output_storage")
    edge_output_dir = os.path.join(base_dir, "TFJS_output_storage", "Edge_output_storage")
    
    res = []
    for i in range(json_total):
        if browser == "chrome":
            this_json = os.path.join(chrome_output_dir, f"output_save{str(i + 1)}.json")
        else:
            this_json = os.path.join(edge_output_dir, f"output_save{str(i + 1)}.json")

        while not os.path.exists(this_json):
            time.sleep(0.1)

        this_list = []

        try:
            with open(this_json, 'r', encoding='utf-8') as jf:
                data = json.load(jf)
                this_dict = data['content']
                # 检查this_dict是字典还是列表
                if isinstance(this_dict, dict):
                    # 原有逻辑：处理字典格式
                    for j in range(len(this_dict)):
                        this_list.append(this_dict[str(j)])
                elif isinstance(this_dict, list):
                    # 新增逻辑：处理列表格式
                    this_list = this_dict
                else:
                    # 其他情况直接添加
                    this_list.append(this_dict)
        except Exception as e:
            print(f"visiting {this_json} denied, try again. Error: {e}")
            time.sleep(0.5)
            with open(this_json, 'r', encoding='utf-8') as jf:
                data = json.load(jf)
                this_dict = data['content']
                # 检查this_dict是字典还是列表
                if isinstance(this_dict, dict):
                    # 原有逻辑：处理字典格式
                    for j in range(len(this_dict)):
                        this_list.append(this_dict[str(j)])
                elif isinstance(this_dict, list):
                    # 新增逻辑：处理列表格式
                    this_list = this_dict
                else:
                    # 其他情况直接添加
                    this_list.append(this_dict)

        res = res + this_list
    return res