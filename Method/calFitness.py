# coding=utf-8

from .flatMap import toFlatMap


# 通过调用module_executor.py计算DLJSFuzzer模型的适应度。
def calFitness(g):
    #todo
    toFlatMap(g)
    #一定要用到的时候再import，否则会初始化错误的值
    from Method.module_executor import exe_module
    diff_libtorch_torch_max, diff_libtorch_torch_mean, \
    diff_libtorch_tf_max, diff_libtorch_tf_mean, \
    diff_torch_tf_max, diff_torch_tf_mean, \
    avg_diff_max, avg_diff_mean, this_tensor_mutation_strategy = exe_module()
    return diff_libtorch_torch_max, diff_libtorch_torch_mean, \
            diff_libtorch_tf_max, diff_libtorch_tf_mean, \
            diff_torch_tf_max, diff_torch_tf_mean, \
            avg_diff_max, avg_diff_mean, this_tensor_mutation_strategy