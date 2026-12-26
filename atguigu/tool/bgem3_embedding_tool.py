# 1、获取到初始化的模型对象（单例）
from typing import List

from pymilvus.model.hybrid import BGEM3EmbeddingFunction

from atguigu.config.config import BGEM3Config
from atguigu.tool.json_format_tool import json_format

embedding_model = None

def get_embedding_model():
    global embedding_model
    if embedding_model is None:
        #初始化模型对象
        embedding_model = BGEM3EmbeddingFunction(
            model_name=BGEM3Config.bge_m3_path,
            device=BGEM3Config.bge_device,
            use_fp16=BGEM3Config.bge_fp16,
        )
    return embedding_model

# 2、使用模型对象调用向量化的方法对传递的数据进行向量化
def get_bgem3_embeddings(text_list: List[str]):
    embedding_model = get_embedding_model()
    result = embedding_model.encode_documents(text_list)
    # print(result,type(result))
    # #todo 一、 先分析稠密向量的数据类型 转化我们需要的数据类型
    # # print(result.get("dense"),type(result.get("dense"))) #列表
    # #列表当中放了两个元素，分别代表"我爱杨幂"的稠密和"我爱赵丽颖"的稠密
    # dense = result.get("dense")
    # print(dense[0],type(dense[0])) #打印某个稠密向量的类型
    # #列表当中放的两个稠密向量都是ndarray类型，我们要的是python的list类型
    # #我们可以继续往最内部去打印看看哪些小数是不是python的float
    # print(dense[0][0],type(dense[0][0])) #是numpy的float16类型
    # # # todo 我们要想办法把列表当中每个ndarray转化为list，而且要把ndarray当中的float16转化为python的float
    # # tolist不但把ndarray转为列表同时把ndarray的元素从float16转化为python的float
    # dense = [item.tolist() for item in dense]
    # print(dense[0], type(dense[0]))
    # print(dense[0][0],type(dense[0][0]))



    # todo 二、分析稀疏向量的数据类型和格式 整理成自己要的格式（字典的列表）
    # print(result.get("sparse"), type(result.get("sparse")))

    # 目前打印出来整个稀疏向量，只能大概了解意思，知道是一个csr_array这个类型的对象
    #如果我们想要看更详细的信息 1、尝试把对象转字典打印  2、debug
    # sparse = result.get("sparse")
    # print(sparse.__dict__)
    #主要可以看到整个稀疏向量数据，无论有几个数据做稀疏向量，整体就三个ndarray存储就可以完成，这个就是csr的存储规则

    #todo 循环遍历打印每个数据的稀疏向量转字典 上面打印的是整体
    # for item in sparse:
    #     print(item.__dict__)  可以看到每个数据的稀疏向量也是通过csr三个自己的ndarry存储
    # 整理转换成我们要的字典列表
    # for item in sparse:
    #     print(dict(zip(item.indices.tolist(),item.data.tolist())))
    # sparse = [dict(zip(item.indices.tolist(),item.data.tolist())) for item in sparse]

    return {
        "dense": [item.tolist() for item in result.get("dense")],
        "sparse": [dict(zip(item.indices.tolist(),item.data.tolist())) for item in result.get("sparse")]
    }


if __name__ == '__main__':
    res = get_bgem3_embeddings(["我爱杨幂","我爱赵丽颖"])
    print(json_format(res))





