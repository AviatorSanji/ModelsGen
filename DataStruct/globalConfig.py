# coding=utf-8

import numpy as np
from DataStruct.population import Population
from DataStruct.genetypeQueue import GenetypeQueue


#  包含DLJSFuzzer的方法选择(method = "dljsfuzzer")和消融模式配置(abalation_mode)。
class GlobalConfig:
    # alternative Method: in [predoo,dljsfuzzer,cradle,muffin,lemon]
    method = "muffin"
    # abalation study: in [dljsfuzzer, tensor_only, model_only, none]
    abalation_mode = "none"
    # data generator(except Dljsfuzzer)
    data_generator = None
    # structure generator(except Dljsfuzzer)
    structure_generator = None
    # tensor mutation strategy
    tensor_mutation_strategies = ["WDC","HDC","CDC","BDC","WDP","HDP","CDP","BDP","HWDT","RC","FT","DT","BFT"]
    # tensor mutation strategy weight
    tensor_mutation_strategy_weight = [1.0] * len(tensor_mutation_strategies)
    # Record of Model Construction Failure
    fail_time = 0
    # Present Size of Corpus
    N = 0
    # Total Layers of Hierarchical Structure
    L = 1
    # Number of Motifs Contained by Each Layer
    operatorNum = np.array([1])
    # Number of Vertexes of the Motifs in Each Layer
    pointNum = [10]
    # DAG Representation
    flatOperatorMaps = []
    # Total Mutation Time for Cell Search
    maxMutateTime = 10000
    # Record of how many rounds has been carried out
    alreadyMutatetime = 0
    # Corpus
    P = Population()
    # Selected Mutation Materials
    Q = GenetypeQueue()
    # Error Modes: max, avg are available, max is recommended
    error_cal_mode = "max"
    # Total Mutation Times Required in Initialization
    initModelNum = 1
    # Operator Sequence of Final Module
    final_module = []
    # Channels of Each Primitive Operator in Final Module
    channels = []
    # Applied Datasets: random, cifar10, mnist, fashion_mnist, imagenet, sinewave, price and predoo
    dataset = 'random'
    # Batch of Random
    batch = 1
    # Initial Channel for Random
    c0 = 3
    # Height of Random 8 de beishu
    h = 48
    # Width of Random 8 de beishu
    w = 48
    # K of Tournament Algorithm
    k = 1
    # Feedback mode: 0. Only primitive operators 1. Only composite operators 2. Both
    mode = 2
    # Result File
    outFile = None
    # Trigger of CSV Writer
    writer = None
    # Primitive Operators
    basicOps = ['identity', 'None', '1*1', 'depthwise_conv2D', 'separable_conv2D', 'max_pooling2D',
                'average_pooling2D', 'conv2D', 'conv2D_transpose', 'ReLU', 'sigmoid', 'tanh', 'leakyReLU',
                'PReLU', 'ELU', 'batch_normalization', 'CBR Block', 'maxpool_sigmoid', 'maxpool_softmax', 'reducemean',
                'transpose']
    # The weight of Primitive Operators(Containing None and Identity)
    basicWeights = [1] * len(basicOps)
    # Probability(tendency) of Selecting Primitive Operator
    basicProp = 0.8
    # address and port of your http-server
    HttpServer = "http://127.0.0.1:8000/"
    # To Save TFJS model or not
    save_TFJS_model = "FALSE" # TRUE or FALSE
    # Absolute Path of this project
    absolutePath = "/Users/denghui/Downloads/深度测试框架/ASE2024"

    # todo 修改相关配置
    # 修改为使用URL打开方式，避免重复打开新标签页
    Command_chrome_start = 'open -a "Google Chrome" --args --new-window "file:///Users/denghui/Downloads/ASE2024/TFJS/TFJS_Executor.html"'
    # Edge浏览器的备选命令，如果找不到Microsoft Edge则尝试使用默认浏览器
    Command_edge_start = 'open -a "Microsoft Edge" --args --new-window "file:///Users/denghui/Downloads/ASE2024/TFJS/TFJS_Executor.html" || open "file:///Users/denghui/Downloads/ASE2024/TFJS/TFJS_Executor.html"'
    Command_chrome_shut = 'pkill -f "Google Chrome"'
    Command_edge_shut = 'pkill -f "Microsoft Edge"'