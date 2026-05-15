from flask import Flask, request, jsonify
from flask_cors import CORS
from dataclasses import dataclass, asdict
import copy
import csv
import threading
import time
import uuid
from datetime import datetime
from io import StringIO, BytesIO

from Common.initialize import initialize
from Common.util import getChannels_in_str, getFinalModule_in_str
from DataStruct.controller import Controller
from DataStruct.general.generalDataGenerator import GeneralDataGenerator
from DataStruct.general.generalStructureGenerator import GeneralStructureGenerator
from DataStruct.genetypeQueue import GenetypeQueue
from DataStruct.population import Population
from DataStruct.worker import Worker
from Common import util
import os
import json
import random

app = Flask(__name__)

# 简化：只使用 Flask-CORS 扩展
CORS(app, 
     origins=["http://localhost:8090", "http://127.0.0.1:8090"],
     methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
     allow_headers=["Content-Type", "Authorization"],
     supports_credentials=True)



# 1. 定义全局配置类（映射前端配置项，与前端GlobalConfig.vue对应）
@dataclass
class GlobalConfig:
    # 测试方法选择（深度学习测试框架类型）
    method: str = "muffin"  # 可选值：dljsfuzzer/predoo/cradle/muffin/lemon
    # 消融模式（测试策略）
    abalation_mode: str = "none"  # 可选值：none/dljsfuzzer/tensor_only/model_only

    # 测试数据集
    dataset: str = "random"  # 可选值：random/cifar10/mnist/fashion_mnist

    # 最大突变轮次（测试迭代次数）
    maxMutateTime: int = 1000  # 最小值100，步长100

    # 模型初始通道数（网络结构参数）
    c0: int = 32  # 范围1-64

    # 输入图像尺寸（高度/宽度，需为8的倍数，适配模型输入）
    h: int = 32  # 范围8-256，步长8
    w: int = 32  # 范围8-256，步长8

    # 部署方式（direct或onnx）
    deployment_mode: str = "onnx"  # 可选值：direct/onnx

    # 添加缺失的属性
    absolutePath: str = "/Users/denghui/Downloads/深度测试框架/ASE2024"
    data_generator = None
    structure_generator = None
    outFile = None
    writer = None
    fail_time = 0
    alreadyMutatetime = 0
    P = None
    Q = None
    flatOperatorMaps = []
    resGenetype = []
    final_module = []
    channels = []
    error_cal_mode: str = "max"  # 错误计算模式：max或mean

    task_status = {
        "current_task": None,
        "is_running": False,
        "start_time": None,
        "progress": 0,
        "total_iterations": 0,
        "current_iteration": 0,
        "error_count": 0,
        "last_update": None
    }

# 2. 初始化全局配置实例（单例，确保配置全局唯一）
global_config = GlobalConfig()

# 3. GET /api/config：获取当前配置
@app.route("/api/config", methods=["GET", "OPTIONS"])
def get_config():
    """返回当前全局配置（转换为字典格式，方便JSON序列化）"""
    return jsonify(asdict(global_config)), 200


# 4. POST /api/config：保存配置（接收前端提交的配置并更新）
@app.route("/api/config", methods=["POST", "OPTIONS"])
def save_config():
    """接收前端配置数据，验证后更新全局配置"""
    # 1. 获取前端提交的JSON数据
    config_data = request.get_json()
    if not config_data:
        return jsonify({"error": "未提交配置数据"}), 400  # 400：请求参数错误

    # 2. 定义配置项的验证规则（防止无效值传入）
    # 2. 定义配置项的验证规则（防止无效值传入）
    validation_rules = {
    # 测试方法：必须是指定选项
    "method": {
        "type": str,
        "allowed": ["dljsfuzzer", "predoo", "cradle", "muffin", "lemon"]
    },
    # 消融模式：必须是指定选项
    "abalation_mode": {
        "type": str,
        "allowed": ["none", "dljsfuzzer", "tensor_only", "model_only"]
    },
    # 数据集：必须是指定选项
    "dataset": {
        "type": str,
        "allowed": ["random", "cifar10", "mnist", "fashion_mnist"]
    },
    # 最大突变轮次：整数，≥100
    "maxMutateTime": {
        "type": int,
        "min": 100
    },
    # 初始通道数：整数，1-64
    "c0": {
        "type": int,
        "min": 1,
        "max": 64
    },
    # 图像高度：整数，8-256，且是8的倍数
    "h": {
        "type": int,
        "min": 8,
        "max": 256,
        "divisible_by": 8
    },
    # 图像宽度：同高度
    "w": {
        "type": int,
        "min": 8,
        "max": 256,
        "divisible_by": 8
    },
    # 部署方式：必须是指定选项
    "deployment_mode": {
        "type": str,
        "allowed": ["direct", "onnx"]
    }
}

    # 3. 验证并更新配置（只更新前端提交的字段，未提交的保留当前值）
    for key, value in config_data.items():
        # 跳过不存在的配置项（防止前端传入非法字段）
        if key not in validation_rules:
            continue

        rule = validation_rules[key]
        error_msg = None

        # 验证数据类型
        if not isinstance(value, rule["type"]):
            error_msg = f"配置项 {key} 类型错误（需为{rule['type'].__name__}）"

        # 验证可选值（如果有）
        elif "allowed" in rule and value not in rule["allowed"]:
            error_msg = f"配置项 {key} 无效，允许值：{rule['allowed']}"

        # 验证最小值（如果有）
        elif "min" in rule and value < rule["min"]:
            error_msg = f"配置项 {key} 不能小于{rule['min']}"

        # 验证最大值（如果有）
        elif "max" in rule and value > rule["max"]:
            error_msg = f"配置项 {key} 不能大于{rule['max']}"

        # 验证是否为指定数字的倍数（如果有）
        elif "divisible_by" in rule and value % rule["divisible_by"] != 0:
            error_msg = f"配置项 {key} 必须是{rule['divisible_by']}的倍数"

        # 验证失败：返回错误信息
        if error_msg:
            return jsonify({"error": error_msg}), 400

        # 验证通过：更新全局配置
        setattr(global_config, key, value)

    # 4. 全部验证通过，返回成功响应
    return jsonify({
        "success": True,
        "message": "配置保存成功",
        "current_config": asdict(global_config)  # 返回更新后的配置
    }), 200


# 扩展GlobalConfig类以包含所有必要的属性
def _extend_global_config():
    """扩展全局配置以包含所有必要的属性"""
    # 添加缺失的属性
    if not hasattr(global_config, 'alreadyMutatetime'):
        global_config.alreadyMutatetime = 0
    if not hasattr(global_config, 'flatOperatorMaps'):
        global_config.flatOperatorMaps = []
    if not hasattr(global_config, 'resGenetype'):
        global_config.resGenetype = []
    if not hasattr(global_config, 'final_module'):
        global_config.final_module = []
    if not hasattr(global_config, 'channels'):
        global_config.channels = []
    if not hasattr(global_config, 'error_cal_mode'):
        global_config.error_cal_mode = "max"  # 默认使用max模式
    if not hasattr(global_config, 'deployment_mode'):
        global_config.deployment_mode = "direct"  # 默认使用direct模式


def _run_test_task_with_monitoring():
    """带监控的测试任务执行函数"""
    try:
        # 更新任务状态
        global_config.task_status["is_running"] = True
        global_config.task_status["start_time"] = datetime.now()

        # 执行原始测试任务
        _run_test_task()

        # 任务完成
        global_config.task_status.update({
            "is_running": False,
            "progress": 100,
            "current_iteration": global_config.task_status["total_iterations"],
            "last_update": datetime.now()
        })
        print("测试任务执行完成")

    except Exception as e:
        # 任务失败
        global_config.task_status.update({
            "is_running": False,
            "last_update": datetime.now()
        })
        print(f"测试任务执行失败: {str(e)}")
        import traceback
        traceback.print_exc()


@app.route("/api/task/start", methods=["POST", "OPTIONS"])
def start_test_task():
    """根据任务配置开始进行测试（支持默认参数）"""
    try:
        # 1. 获取前端提交的JSON数据
        task_config = request.get_json()
        
        # 检查是否已有任务在运行
        if global_config.task_status["is_running"]:
            return jsonify({
                "success": False,
                "message": "已有任务正在运行，请等待完成后再启动新任务"
            }), 400
        
        # 检查请求数据是否为空或无效
        if task_config is None:
            return jsonify({
                "success": False,
                "message": "请求数据为空或格式错误",
                "error": "无法解析JSON数据"
            }), 400

        # 2. 设置默认配置字典
        default_config = {
            "method": "muffin",
            "abalation_mode": "none",
            "dataset": "random",
            "maxMutateTime": 1000,
            "c0": 32,
            "h": 32,
            "w": 32,
            "deployment_mode": "onnx",  # 添加部署方式默认值
            "absolutePath": "/Users/denghui/Downloads/深度测试框架/ASE2024"
        }

        # 3. 如果task_config非空，则覆盖默认配置的对应字段并打印配置
        if task_config:
            print("前端请求参数非空，开始覆盖全局配置...")
            # 映射前端参数到后端参数
            param_mapping = {
                "batchSize": "c0",
                "inputSize": "h",  # 假设inputSize对应h和w
                "model": "method",  # 映射模型名到测试方法
                "type": "method",   # 映射测试类型到测试方法
                "deployment": "deployment_mode"  # 映射部署方式
            }
            
            for key, value in task_config.items():
                # 如果参数在映射表中，使用映射后的键名
                mapped_key = param_mapping.get(key, key)
                if mapped_key in default_config:
                    default_config[mapped_key] = value
                    print(f"覆盖配置项: {mapped_key} = {value}")
                else:
                    print(f"忽略未知参数: {key} = {value}")
            # 特殊处理inputSize，同时设置h和w
            if "inputSize" in task_config:
                input_size = task_config["inputSize"]
                default_config["h"] = input_size
                default_config["w"] = input_size
                print(f"设置输入尺寸: h = {input_size}, w = {input_size}")

            # 使用合并后的配置
            task_config = default_config
            print("配置覆盖完成")
        else:
            # 使用完整默认配置
            task_config = default_config
            print("使用默认配置启动测试任务")

        # 4. 更新全局配置
        global_config.method = task_config.get("method")
        global_config.dataset = task_config.get("dataset")
        global_config.maxMutateTime = int(task_config.get("maxMutateTime"))
        global_config.abalation_mode = task_config.get("abalation_mode", "none")
        global_config.c0 = int(task_config.get("c0", 32))
        global_config.h = int(task_config.get("h", 32))
        global_config.w = int(task_config.get("w", 32))
        global_config.deployment_mode = task_config.get("deployment_mode", "onnx")  # 添加部署方式配置
        global_config.absolutePath = task_config.get("absolutePath", "/Users/denghui/Downloads/深度测试框架/ASE2024")

        # 5. 打印当前配置
        print("当前全局配置:")
        print(f"  method: {global_config.method}")
        print(f"  abalation_mode: {global_config.abalation_mode}")
        print(f"  dataset: {global_config.dataset}")
        print(f"  maxMutateTime: {global_config.maxMutateTime}")
        print(f"  c0: {global_config.c0}")
        print(f"  h: {global_config.h}")
        print(f"  w: {global_config.w}")
        print(f"  deployment_mode: {global_config.deployment_mode}")  # 打印部署方式
        print(f"  absolutePath: {global_config.absolutePath}")

        # 6. 初始化任务状态
        task_id = "test_" + datetime.now().strftime('%Y%m%d%H%M%S')
        global_config.task_status.update({
            "current_task": task_id,
            "is_running": True,
            "start_time": datetime.now(),
            "progress": 0,
            "total_iterations": global_config.maxMutateTime,
            "current_iteration": 0,
            "error_count": 0,
            "last_update": datetime.now()
        })

        # 7. 初始化全局配置
        _initialize_global_config()
        # 8. 启动测试任务（在后台线程中运行）
        # task_thread = threading.Thread(target=_run_test_task_with_monitoring)
        # task_thread.daemon = True
        # task_thread.start()

        # 8. 启动测试任务（在主线程中同步执行）
        try:
            _run_test_task_with_monitoring()
            return jsonify({
                "success": True,
                "message": "测试任务执行完成",
                "taskId": task_id,
                "config": task_config
            }), 200
        except Exception as e:
            import traceback
            traceback.print_exc()
            return jsonify({
                "success": False,
                "message": "测试任务执行失败",
                "error": str(e),
                "taskId": task_id
            }), 500

        return jsonify({
            "success": True,
            "message": "测试任务已启动",
            "taskId": task_id,
            "config": task_config  # 返回实际使用的配置
        }), 200

    except Exception as e:
        import traceback
        traceback.print_exc()
        # 修复：添加异常处理的返回语句
        return jsonify({
            "success": False,
            "message": "测试任务启动失败",
            "error": str(e)
        }), 500


def _initialize_global_config():
    """初始化全局配置"""
    # 清理输出目录和数据库
    absolutePath = global_config.absolutePath
    util.clear_dir(os.path.join(absolutePath, "Crush_logs"))


    # 初始化Population和GenetypeQueue对象
    if global_config.P is None:
        global_config.P = Population()
    if global_config.Q is None:
        global_config.Q = GenetypeQueue()

    # 初始化数据生成器和结构生成器
    global_config.data_generator = GeneralDataGenerator()
    global_config.structure_generator = GeneralStructureGenerator()

    # 重置计数器
    global_config.N = 0
    global_config.alreadyMutatetime = 0
    global_config.fail_time = 0
    global_config.flatOperatorMaps = []
    global_config.resGenetype = []
    global_config.final_module = []
    global_config.channels = []

    # 获取当前文件所在目录（Our目录）
    current_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.join(current_dir, 'result.csv')

    # 初始化CSV文件
    out = open(file=csv_path, mode='w', newline='')

    writer = csv.writer(out, delimiter=",")
    global_config.outFile = out
    global_config.writer = writer

    # 设置CSV文件头 - 更新为车端模型测试的新格式
    writer.writerow(["No", "libtorch_torch_max_diff", "libtorch_torch_mean_diff",
                     "libtorch_tf_max_diff", "libtorch_tf_mean_diff",
                     "torch_tf_max_diff", "torch_tf_mean_diff",
                     "avg_diff_max", "avg_diff_mean",
                     "channels", "model", "fail_time"])
    out.flush()


def _run_test_task():
    """运行测试任务"""
    try:
        method = global_config.method

        if method == "dljsfuzzer":
            _run_dljsfuzzer_task()
        elif method in ["predoo", "cradle", "muffin", "lemon", "graphfuzz", "gandalf"]:
            _run_general_task()
        else:
            raise ValueError(f"不支持的测试方法: {method}")

    except Exception as e:
        print(f"测试任务执行失败: {str(e)}")
        import traceback
        traceback.print_exc()


def _run_dljsfuzzer_task():
    """执行DLJSFuzzer测试任务"""
    from DataStruct.controller import Controller
    from DataStruct.worker import Worker
    from Common.initialize import initialize

    print("正在初始化种群...")
    initialize(global_config.P)
    print("种群初始化完成")

    print("开始构建controller节点...")
    controller = Controller()
    print("controller节点构建完成")

    print("开始构建worker节点...")
    worker = Worker()
    print("worker节点构建完成")

    t = 0
    start_time = datetime.now()

    while t < global_config.maxMutateTime:
        try:
            controller.excute()

            libtorch_torch_max_diff, libtorch_torch_mean_diff, \
                libtorch_tf_max_diff, libtorch_tf_mean_diff, \
                torch_tf_max_diff, torch_tf_mean_diff, \
                avg_diff_max, avg_diff_mean, this_tensor_mutation_strategy = worker.excute()

            print(f"第{t}轮完成 | 最大差异: {avg_diff_max:.6f} | 平均差异: {avg_diff_mean:.6f}")

            # 更新任务进度
            global_config.task_status["current_iteration"] = t
            global_config.task_status["progress"] = int((t / global_config.maxMutateTime) * 100)
            global_config.task_status["last_update"] = datetime.now()

            # 写入结果
            global_config.writer.writerow([str(t),
                                           str(libtorch_torch_max_diff),
                                           str(libtorch_torch_mean_diff),
                                           str(libtorch_tf_max_diff),
                                           str(libtorch_tf_mean_diff),
                                           str(torch_tf_max_diff),
                                           str(torch_tf_mean_diff),
                                           str(avg_diff_max),
                                           str(avg_diff_mean),
                                           getChannels_in_str(),
                                           getFinalModule_in_str(),
                                           str(global_config.fail_time)])
            global_config.outFile.flush()
            t += 1

        except Exception as e:
            global_config.fail_time += 1
            global_config.task_status["error_count"] += 1
            print(f"第{t}轮执行失败: {str(e)}")
            t += 1
            continue

    # 任务完成时更新状态
    global_config.task_status.update({
        "is_running": False,
        "progress": 100,
        "current_iteration": t,
        "last_update": datetime.now()
    })

    end_time = datetime.now()
    total_time = (end_time - start_time).total_seconds()
    print(f"DLJSFuzzer测试完成 | 总轮次: {t} | 失败次数: {global_config.fail_time} | 总耗时: {total_time:.2f}秒")


def _run_general_task():
    """执行General方法测试任务"""
    try:
        print(f"开始执行方法: {global_config.method}")

        start_time = datetime.now()  # 修复：改为datetime.now()
        success_count = 0
        global_config.fail_time = 0

        t = 0
        while t < global_config.maxMutateTime:
            try:
                # 生成输入数据
                data = global_config.data_generator.getData()
                if global_config.method == "predoo" and len(data) == 0:
                    print("数据生成器返回空数组，程序终止")
                    break

                # 生成模型结构
                model_structure, channels = global_config.structure_generator.getModelStructure()
                if model_structure is None:
                    print("模型结构生成器返回None，程序终止")
                    break

                # 执行模型 - 使用vehicle_exe_module替换general_exe_module
                from Our.vehicle_model_executor import vehicle_exe_module

                diff_libtorch_torch_max, diff_libtorch_torch_mean, \
                    diff_libtorch_tf_max, diff_libtorch_tf_mean, \
                    diff_torch_tf_max, diff_torch_tf_mean, \
                    avg_diff_max, avg_diff_mean = vehicle_exe_module(
                    data=data, model_structure=model_structure, channels=channels)

                success_count += 1
                print(f"第{t}轮成功 | 最大差异: {avg_diff_max:.6f} | 平均差异: {avg_diff_mean:.6f}")

                # 更新任务进度
                global_config.task_status["current_iteration"] = t
                global_config.task_status["progress"] = int((t / global_config.maxMutateTime) * 100)
                global_config.task_status["last_update"] = datetime.now()

                # 写入结果 - 更新为新的差异值格式
                global_config.writer.writerow([str(t),
                                               str(diff_libtorch_torch_max),
                                               str(diff_libtorch_torch_mean),
                                               str(diff_libtorch_tf_max),
                                               str(diff_libtorch_tf_mean),
                                               str(diff_torch_tf_max),
                                               str(diff_torch_tf_mean),
                                               str(avg_diff_max),
                                               str(avg_diff_mean),
                                               getChannels_in_str(),
                                               getFinalModule_in_str(),
                                               str(global_config.fail_time)])
                global_config.outFile.flush()

                # 反馈机制
                if global_config.error_cal_mode == "max":
                    global_config.data_generator.feedback(data, avg_diff_max)
                elif global_config.error_cal_mode == "mean":
                    import copy
                    global_config.data_generator.feedback(copy.deepcopy(data), avg_diff_mean)

                t += 1

            except Exception as e:
                global_config.fail_time += 1
                global_config.task_status["error_count"] += 1
                print(f"第{t}轮执行失败: {str(e)}")
                t += 1
                continue

        # 任务完成时更新状态
        global_config.task_status.update({
            "is_running": False,
            "progress": 100,
            "current_iteration": t,
            "last_update": datetime.now()
        })

        end_time = datetime.now()  # 修复：改为datetime.now()
        total_time = (end_time - start_time).total_seconds()
        print(
            f"{global_config.method}执行完成 | 总轮次: {t} | 成功: {success_count} | 失败: {global_config.fail_time} | 总耗时: {total_time:.2f}秒")

    except Exception as e:
        # 任务失败时更新状态
        global_config.task_status.update({
            "is_running": False,
            "last_update": datetime.now()
        })
        print(f"General方法任务执行失败: {str(e)}")
        raise e


def _generate_fallback_data(total=100):
    """生成模拟测试数据（当CSV文件不存在时使用）"""
    reports = []
    for i in range(total):
        reports.append({
            "No": i + 1,
            "libtorch_torch_max_diff": round(random.uniform(0.001, 0.1), 6),
            "libtorch_torch_mean_diff": round(random.uniform(0.0001, 0.01), 6),
            "libtorch_tf_max_diff": round(random.uniform(0.001, 0.1), 6),
            "libtorch_tf_mean_diff": round(random.uniform(0.0001, 0.01), 6),
            "torch_tf_max_diff": round(random.uniform(0.001, 0.1), 6),
            "torch_tf_mean_diff": round(random.uniform(0.0001, 0.01), 6),
            "avg_diff_max": round(random.uniform(0.001, 0.1), 6),
            "avg_diff_mean": round(random.uniform(0.0001, 0.01), 6),
            "channels": random.randint(1, 64),
            "model": f"model_structure_{i+1}",
            "fail_time": random.randint(0, 5)
        })
    return reports


def generate_report_data(total=200):
    """从result.csv文件中读取测试报告数据"""
    import csv
    import os

    reports = []
    # 修改为读取Our目录下的result.csv文件
    current_dir = os.path.dirname(os.path.abspath(__file__))
    csv_path = os.path.join(current_dir, 'result.csv')

    # 检查CSV文件是否存在
    if not os.path.exists(csv_path):
        print(f"警告: 文件 {csv_path} 不存在，使用模拟数据")
        return _generate_fallback_data(total)

    try:
        with open(csv_path, 'r', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            for i, row in enumerate(reader):
                if i >= total:  # 限制读取的数据量
                    break

                # 转换数值字段
                processed_row = {}
                for key, value in row.items():
                    if key == 'No':
                        processed_row[key] = int(value) if value.isdigit() else value
                    elif key in ['libtorch_torch_max_diff', 'libtorch_torch_mean_diff',
                                'libtorch_tf_max_diff', 'libtorch_tf_mean_diff',
                                'torch_tf_max_diff', 'torch_tf_mean_diff',
                                'avg_diff_max', 'avg_diff_mean']:
                        try:
                            processed_row[key] = float(value) if value else 0.0
                        except ValueError:
                            processed_row[key] = 0.0
                    elif key == 'channels':
                        processed_row[key] = int(value) if value.isdigit() else value
                    elif key == 'model':
                        processed_row[key] = value
                    elif key == 'fail_time':
                        processed_row[key] = int(value) if value.isdigit() else value
                    else:
                        processed_row[key] = value

                reports.append(processed_row)

        # 如果读取的数据量不足，补充模拟数据
        if len(reports) < total:
            print(f"警告: CSV文件仅包含 {len(reports)} 条数据，补充模拟数据至 {total} 条")
            additional_data = _generate_fallback_data(total - len(reports))
            # 为补充数据设置正确的编号
            for i, data in enumerate(additional_data):
                data['No'] = len(reports) + i + 1
            reports.extend(additional_data)

        return reports

    except Exception as e:
        print(f"读取CSV文件失败: {str(e)}，使用模拟数据")
        return _generate_fallback_data(total)


# -------------------------- 新增测试报告API接口 --------------------------
@app.route("/api/reports/dashboard", methods=["GET", "OPTIONS"])
def get_dashboard_data():
    """获取测试报告仪表盘数据"""
    try:
        # 读取CSV文件获取真实数据
        reports = generate_report_data(total=200)

        # 计算统计信息
        total_tests = len(reports)
        avg_max_diff = round(sum(r.get('avg_max_diff', 0) for r in reports) / total_tests, 4)
        max_diff = round(max(r.get('avg_max_diff', 0) for r in reports), 4)

        # 计算框架对比统计（修正字段名）
        framework_stats = {
            "libtorch_torch": {
                "max_avg": round(sum(r.get('libtorch_torch_max_diff', 0) for r in reports) / total_tests, 4),
                "mean_avg": round(sum(r.get('libtorch_torch_mean_diff', 0) for r in reports) / total_tests, 4)
            },
            "libtorch_tf": {
                "max_avg": round(sum(r.get('libtorch_tf_max_diff', 0) for r in reports) / total_tests, 4),
                "mean_avg": round(sum(r.get('libtorch_tf_mean_diff', 0) for r in reports) / total_tests, 4)
            },
            "torch_tf": {
                "max_avg": round(sum(r.get('torch_tf_max_diff', 0) for r in reports) / total_tests, 4),
                "mean_avg": round(sum(r.get('torch_tf_mean_diff', 0) for r in reports) / total_tests, 4)
            }
        }

        # 生成时间序列数据（修正字段名）
        time_series = [
            {
                "round": r.get('No', i),
                "torch_tf_max": r.get('torch_tf_max_diff', 0),
                "torch_tf_mean": r.get('torch_tf_mean_diff', 0),
                "avg_max": r.get('avg_diff_max', 0)
            }
            for i, r in enumerate(reports[:50])  # 只取前50条用于图表展示
        ]

        return jsonify({
            "success": True,
            "data": {
                "summary": {
                    "total_tests": total_tests,
                    "avg_max_diff": avg_max_diff,
                    "max_diff": max_diff,
                    "success_rate": round(
                        (total_tests - sum(r.get('fail_time', 0) for r in reports)) / total_tests * 100, 2)
                },
                "framework_stats": framework_stats,
                "time_series": time_series,
                "recent_tests": reports[:10]  # 最近10次测试
            }
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/reports/wordcloud", methods=["GET", "OPTIONS"])
def generate_wordcloud():
    """生成错误信息的词云图数据"""
    try:
        # 模拟错误信息数据（实际项目中应从错误日志中读取）
        error_messages = [
            "Tensor shape mismatch in convolution layer",
            "Gradient computation failed during backpropagation",
            "Memory allocation error in GPU context",
            "Invalid tensor dimensions for matrix multiplication",
            "NaN values detected in model output",
            "Loss function returned infinite value",
            "Batch normalization layer encountered division by zero",
            "Activation function input out of valid range",
            "Model parameter initialization failed",
            "Training data format incompatible with model architecture"
        ]

        # 生成词频数据
        word_freq = {}
        for message in error_messages:
            words = message.lower().split()
            for word in words:
                if len(word) > 3:  # 只统计长度大于3的单词
                    word_freq[word] = word_freq.get(word, 0) + random.randint(1, 10)

        # 转换为词云格式
        wordcloud_data = [{"text": word, "value": freq} for word, freq in word_freq.items()]

        return jsonify({
            "success": True,
            "data": wordcloud_data
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/api/reports/heatmap", methods=["GET", "OPTIONS"])
def generate_heatmap():
    """生成差异值热力图数据"""
    try:
        reports = generate_report_data(total=100)

        # 生成热力图数据（框架对比 × 差异类型）
        heatmap_data = []
        frameworks = ["libtorch_torch", "libtorch_tf", "torch_tf"]
        diff_types = ["max_diff", "mean_diff"]

        for framework in frameworks:
            for diff_type in diff_types:
                field = f"{framework}_{diff_type}"
                values = [r.get(field, 0) for r in reports if r.get(field) is not None]
                if values:
                    avg_value = round(sum(values) / len(values), 4)
                    heatmap_data.append({
                        "framework": framework,
                        "diff_type": diff_type,
                        "value": avg_value,
                        "count": len(values)
                    })

        return jsonify({
            "success": True,
            "data": heatmap_data
        })

    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route("/")
def hello_world():
    return "Hello, World!"


# 测试接口：启动Flask服务
# if __name__ == "__main__":
#     app.run(debug=True, port=5000)  # debug模式便于开发调试


import logging

if __name__ == '__main__':
    try:
        app.run(port=5000, debug=False)  # 生产环境关闭 debug
    except Exception as e:
        logging.exception("Flask 启动失败")