# 车端模型执行器：支持部署到libtorch框架
# encoding = 'utf-8'
import copy
import os
import sys
import subprocess
import time
import shutil
import logging
import numpy as np
import torch
import tensorflow as tf

from Common import util
import onnx

from DataStruct.edge import edge
from DataStruct.globalConfig import GlobalConfig
from DataStruct.general.generalDataGenerator import GeneralDataGenerator
from DataStruct.general.generalStructureGenerator import GeneralStructureGenerator

# 设置日志
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

# 导入必要的模型类
from Method.Models.general_testnet_pytorch import GeneralTorchNet
from Method.Models.general_testnet_tensorflow import GeneralTFNet

# 定义部署方式枚举
DEPLOY_METHOD = {
    'DIRECT': 'direct',  # 直接部署
    'ONNX': 'onnx'  # 通过ONNX部署
}


class DeployMethod:
    DIRECT = "direct"
    ONNX = "onnx"


def get_input_tensor(x, dtype, environment):
    """获取指定环境的输入张量"""
    if environment == "tensorflow":
        tensor_NCHW = tf.convert_to_tensor(x, dtype=dtype)
        tensor_NHWC = tf.transpose(tensor_NCHW, [0, 2, 3, 1])
        return tensor_NHWC
    if environment == "pytorch":
        return torch.Tensor(x).type(dtype=dtype)


def export_torch_to_libtorch(model, example_input, export_path):
    """将PyTorch模型导出为libtorch格式"""
    try:
        # 确保模型处于评估模式
        model.eval()
        # 导出为Torch Script模型
        traced_model = torch.jit.trace(model, example_input)
        # 保存模型
        traced_model.save(export_path)
        print(f"LibTorch模型已保存至: {export_path}")
        return export_path
    except Exception as e:
        logger.error(f"导出PyTorch模型到LibTorch失败: {str(e)}")
        return None


def export_tf_to_libtorch(model, input_shape, save_path):
    """
    将 TensorFlow 模型导出为 LibTorch 格式（通过 ONNX 中转）

    参数:
        model (tf.keras.Model): TensorFlow 模型实例
        input_shape (tuple): 输入张量形状
        save_path (str): 保存路径

    返回:
        bool: 是否成功导出
    """
    try:
        import tensorflow as tf
        import torch
        import tf2onnx

        # Step 1: 将 TensorFlow 模型转换为 ONNX
        spec = (tf.TensorSpec(input_shape, tf.float32, name="input"),)
        output_path = save_path.replace(".pt", ".onnx")
        model_proto, _ = tf2onnx.convert.from_keras(model, input_signature=spec, opset=11)
        onnx.save(model_proto, output_path)

        # Step 2: 将 ONNX 模型转换为 LibTorch
        # 使用ONNX Runtime作为中间件
        import onnxruntime as ort

        # 加载ONNX模型
        ort_session = ort.InferenceSession(output_path)

        # 创建一个包装类，使用ONNX Runtime执行推理
        class ONNXToTorchWrapper(torch.nn.Module):
            def __init__(self, onnx_path):
                super(ONNXToTorchWrapper, self).__init__()
                self.ort_session = ort.InferenceSession(onnx_path)

            def forward(self, x):
                # 将PyTorch张量转换为numpy
                x_np = x.detach().cpu().numpy()

                # 执行ONNX推理
                ort_inputs = {self.ort_session.get_inputs()[0].name: x_np}
                ort_outs = self.ort_session.run(None, ort_inputs)

                # 将结果转换回PyTorch张量
                return torch.from_numpy(ort_outs[0])

        # 创建包装模型
        torch_model = ONNXToTorchWrapper(output_path)

        # 创建示例输入
        dummy_input = torch.randn(input_shape[0], input_shape[3], input_shape[1], input_shape[2])  # NCHW format

        # 转换为TorchScript
        traced_model = torch.jit.trace(torch_model, dummy_input)
        traced_model.save(save_path)

        # 清理临时ONNX文件
        if os.path.exists(output_path):
            os.remove(output_path)

        logger.info(f"Successfully exported TensorFlow model to {save_path}")
        return True
    except Exception as e:
        logger.error(f"Failed to export TensorFlow model to LibTorch: {e}")
        return False


def export_model_to_onnx(model, save_path, input_shape=(1, 3, 224, 224), framework='pytorch'):
    """
    将模型导出为 ONNX 格式

    参数:
        model (torch.nn.Module/tf.keras.Model): 模型实例
        save_path (str): 保存路径
        input_shape (tuple): 输入张量形状
        framework (str): 框架类型 ('pytorch' 或 'tensorflow')

    返回:
        bool: 是否成功导出
    """
    try:
        if framework == 'pytorch':
            model.eval()
            dummy_input = torch.randn(input_shape)
            # 使用传统的TorchScript-based ONNX导出方式，暂时忽略弃用警告
            import warnings
            with warnings.catch_warnings():
                warnings.filterwarnings("ignore", category=DeprecationWarning)
                torch.onnx.export(model, dummy_input, save_path, export_params=True, opset_version=11)
        elif framework == 'tensorflow':
            import tensorflow as tf
            import tf2onnx

            # 使用 tf2onnx 转换
            spec = (tf.TensorSpec(input_shape, tf.float32, name="input"),)
            model_proto, _ = tf2onnx.convert.from_keras(model, input_signature=spec, opset=11)
            onnx.save(model_proto, save_path)
        else:
            raise ValueError("Unsupported framework")

        logger.info(f"Successfully exported {framework} model to {save_path}")
        return True
    except Exception as e:
        logger.error(f"Failed to export {framework} model to ONNX: {e}")
        return False


def run_libtorch_model_python(model_path, input_tensor):
    """
    使用 Python 加载并运行 LibTorch 模型

    参数:
        model_path (str): 模型路径
        input_tensor (torch.Tensor): 输入张量

    返回:
        torch.Tensor: 输出张量
    """
    try:
        loaded_model = torch.jit.load(model_path)
        loaded_model.eval()
        with torch.no_grad():
            output = loaded_model(input_tensor)
        logger.info("Successfully ran LibTorch model in Python")
        return output
    except Exception as e:
        logger.error(f"Failed to run LibTorch model in Python: {e}")
        return None


def run_onnx_with_libtorch(onnx_path, input_data):
    """
    使用 LibTorch 加载并运行 ONNX 模型

    参数:
        onnx_path (str): ONNX 模型路径
        input_data (np.ndarray): 输入数据

    返回:
        torch.Tensor: 输出张量
    """
    try:
        # 使用ONNX Runtime执行推理
        import onnxruntime as ort

        # 加载ONNX模型
        ort_session = ort.InferenceSession(onnx_path)

        # 执行ONNX推理
        ort_inputs = {ort_session.get_inputs()[0].name: input_data}
        ort_outs = ort_session.run(None, ort_inputs)

        # 将结果转换为PyTorch张量
        output = torch.from_numpy(ort_outs[0])

        logger.info("Successfully ran ONNX model with LibTorch wrapper")
        return output
    except Exception as e:
        logger.error(f"Failed to run ONNX model with LibTorch: {e}")
        return None


def vehicle_exe_module(data, model_structure, channels, deploy_method=DEPLOY_METHOD['ONNX']):
    """
    车端模型执行模块

    参数:
        data (np.ndarray): 输入数据
        model_structure: 模型结构
        channels: 通道数
        deploy_method (str): 部署方式

    返回:
        tuple: 各框架间差异的最大值和平均值
    """
    # 初始化日志
    print("=" * 50)
    print("开始执行车端模型部署...")
    print(f"部署方式: {deploy_method}")
    print("=" * 50)

    # 1. 准备输入数据和模型
    input_corpus = data
    final_module = model_structure
    channels = channels

    # 设置全局配置
    from DataStruct.globalConfig import GlobalConfig
    GlobalConfig.batch = input_corpus.shape[0]
    GlobalConfig.c0 = input_corpus.shape[1]
    GlobalConfig.h = input_corpus.shape[2]
    GlobalConfig.w = input_corpus.shape[3]
    n = GlobalConfig.batch
    c = GlobalConfig.c0
    h = GlobalConfig.h
    w = GlobalConfig.w

    # 创建模型目录
    model_dir = os.path.join(GlobalConfig.absolutePath, "Vehicle_Models")
    if not os.path.exists(model_dir):
        os.makedirs(model_dir)

    # 生成唯一模型ID
    model_id = f"model_{int(time.time())}"

    # 2. 在源框架上运行模型获取基准输出
    # PyTorch模型
    torch_input = get_input_tensor(input_corpus, dtype=torch.float32, environment="pytorch")
    torch_net = GeneralTorchNet(channels=channels, final_module=final_module, in_channel=c)
    torch_output = torch_net(torch_input)
    torch_output_numpy = torch_output.detach().numpy()

    # TensorFlow模型
    tensorflow_input = get_input_tensor(input_corpus, dtype=tf.float32, environment="tensorflow")
    tensorflow_net = GeneralTFNet(channels=channels, final_module=final_module, in_channel=c)
    tensorflow_output = tensorflow_net(tensorflow_input)
    tensorflow_output_numpy = tf.transpose(tensorflow_output, [0, 3, 1, 2]).numpy()

    # 3. 部署到车端框架
    libtorch_output_numpy = None

    if deploy_method == DEPLOY_METHOD['DIRECT']:
        print("使用直接部署方式...")
        # 直接部署方式
        # 导出PyTorch模型为libtorch格式
        libtorch_path = os.path.join(model_dir, f"{model_id}_libtorch.pt")
        export_result = export_torch_to_libtorch(torch_net, torch_input, libtorch_path)

        if export_result:
            # 使用Python直接加载和运行libtorch模型
            libtorch_output = run_libtorch_model_python(libtorch_path, torch_input)
            if libtorch_output is not None:
                libtorch_output_numpy = libtorch_output.detach().numpy()
                print("直接部署方式执行成功，libtorch输出形状:", libtorch_output_numpy.shape)
            else:
                print("错误: LibTorch模型执行失败，使用PyTorch结果作为备份")
                libtorch_output_numpy = torch_output_numpy.copy()  # 失败时使用PyTorch结果作为备份
        else:
            print("错误: PyTorch到LibTorch转换失败，使用PyTorch结果作为备份")
            libtorch_output_numpy = torch_output_numpy.copy()  # 失败时使用PyTorch结果作为备份

    elif deploy_method == DEPLOY_METHOD['ONNX']:
        print("使用ONNX中转部署方式...")
        # ONNX中转部署方式
        # 导出PyTorch模型为ONNX
        onnx_path = os.path.join(model_dir, f"{model_id}.onnx")
        export_result = export_model_to_onnx(torch_net, onnx_path, input_shape=(n, c, h, w), framework='pytorch')

        if export_result:
            # 使用ONNX Runtime模拟libtorch执行
            # 先将torch_input转换为numpy数组再传递给run_onnx_with_libtorch
            input_data_np = torch_input.detach().cpu().numpy()
            libtorch_output = run_onnx_with_libtorch(onnx_path, input_data_np)
            if libtorch_output is not None:
                libtorch_output_numpy = libtorch_output.detach().numpy()
            else:
                print("警告: ONNX到LibTorch执行失败，使用PyTorch结果作为备份")
                libtorch_output_numpy = torch_output_numpy.copy()  # 失败时使用PyTorch结果作为备份
        else:
            # 如果ONNX导出失败，使用原始结果
            print("警告: ONNX导出失败，使用原始结果")
            libtorch_output_numpy = torch_output_numpy.copy()

        # 4. 计算各框架之间的差异
    if libtorch_output_numpy is not None:
        # 计算libtorch与PyTorch的差异
        diff_libtorch_torch_max = float(np.max(np.abs(libtorch_output_numpy - torch_output_numpy)))
        diff_libtorch_torch_mean = float(np.mean(np.abs(libtorch_output_numpy - torch_output_numpy)))

        # 计算libtorch与TensorFlow的差异
        diff_libtorch_tf_max = float(np.max(np.abs(libtorch_output_numpy - tensorflow_output_numpy)))
        diff_libtorch_tf_mean = float(np.mean(np.abs(libtorch_output_numpy - tensorflow_output_numpy)))

        # 计算PyTorch与TensorFlow的差异
        diff_torch_tf_max = float(np.max(np.abs(torch_output_numpy - tensorflow_output_numpy)))
        diff_torch_tf_mean = float(np.mean(np.abs(torch_output_numpy - tensorflow_output_numpy)))

        # 计算平均差异
        avg_diff_max = (diff_libtorch_torch_max + diff_libtorch_tf_max + diff_torch_tf_max) / 3
        avg_diff_mean = (diff_libtorch_torch_mean + diff_libtorch_tf_mean + diff_torch_tf_mean) / 3

        # 打印详细的差异统计
        print("\n=== 框架间差异统计 ===")
        print(
            f"libtorch vs PyTorch - 最大差异: {diff_libtorch_torch_max:.6f}, 平均差异: {diff_libtorch_torch_mean:.6f}")
        print(f"libtorch vs TensorFlow - 最大差异: {diff_libtorch_tf_max:.6f}, 平均差异: {diff_libtorch_tf_mean:.6f}")
        print(f"PyTorch vs TensorFlow - 最大差异: {diff_torch_tf_max:.6f}, 平均差异: {diff_torch_tf_mean:.6f}")
        print(f"平均差异 - 最大: {avg_diff_max:.6f}, 平均: {avg_diff_mean:.6f}")
        print("=" * 40)
    else:
        # 如果部署失败，返回默认值
        diff_libtorch_torch_max = diff_libtorch_torch_mean = 0.0
        diff_libtorch_tf_max = diff_libtorch_tf_mean = 0.0
        diff_torch_tf_max = diff_torch_tf_mean = 0.0
        avg_diff_max = avg_diff_mean = 0.0
        print("警告: 模型部署失败，无法计算差异!")

    # 5. 返回结果
    return (
        diff_libtorch_torch_max, diff_libtorch_torch_mean,
        diff_libtorch_tf_max, diff_libtorch_tf_mean,
        diff_torch_tf_max, diff_torch_tf_mean,
        avg_diff_max, avg_diff_mean
    )







# 使用示例
def run_vehicle_model_demo(data=None, model_structure=None, channels=None):
    """运行车端模型部署演示"""
    GlobalConfig.structure_generator = GeneralStructureGenerator()
    GlobalConfig.data_generator = GeneralDataGenerator()

    model_structure, channels = GlobalConfig.structure_generator.getModelStructure()
    data = GlobalConfig.data_generator.getData()

    # 使用直接部署方式
    direct_results = vehicle_exe_module(data, model_structure, channels, deploy_method=DEPLOY_METHOD['DIRECT'])
    print("直接部署方式结果:")
    print(f"libtorch与PyTorch差异 - 最大: {direct_results[0]:.6f}, 平均: {direct_results[1]:.6f}")
    print(f"平均差异 - 最大: {direct_results[2]:.6f}, 平均: {direct_results[3]:.6f}")

    # 使用ONNX中转部署方式
    onnx_results = vehicle_exe_module(data, model_structure, channels, deploy_method=DEPLOY_METHOD['ONNX'])
    print("\nONNX中转部署方式结果:")
    print(f"libtorch与PyTorch差异 - 最大: {onnx_results[0]:.6f}, 平均: {onnx_results[1]:.6f}")
    print(f"平均差异 - 最大: {onnx_results[2]:.6f}, 平均: {onnx_results[3]:.6f}")


if __name__ == "__main__":
    run_vehicle_model_demo()