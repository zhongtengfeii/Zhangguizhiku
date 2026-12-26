# from modelscope.models.nlp.mglm.process_grid import metric
from pymilvus import MilvusClient, AnnSearchRequest, RRFRanker, WeightedRanker
from atguigu.config.config import MilvusConfig

milvus_client = None
def get_milvus_client():
    global milvus_client
    if milvus_client is None:
        milvus_client = MilvusClient(
            uri=MilvusConfig.milvus_url
        )
    return milvus_client



#封装混合检索的工具
# 1、创建稠密向量和稀疏向量检索的请求对象
# AnnSearchRequest


# 2、根据创建的请求对象列表真正的去混合检索
def get_req_list(
        dense_data,
        sparse_data,
        dense_anns_field,
        sparse_anns_field,
        dense_param=None,
        sparse_param=None,
        limit=10,
        expr=None,
):
    if dense_param is None:
        dense_param = {
            "metric_type":"COSINE"
        }

    if sparse_param is None:
        sparse_param = {
            "metric_type":"IP"
        }

    dense_req = AnnSearchRequest(
        data=[dense_data], #后期检索时候，问题（大模型识别的某个商品名称）的稠密向量
        anns_field=dense_anns_field,#表里面检索找哪个字段检索
        param=dense_param,#向量在做检索的时候相似度用啥算法
        limit=limit,#topk
        expr=expr#后期要根据哪个标量字段过滤的表达式
    )
    sparse_req = AnnSearchRequest(
        data=[sparse_data],
        anns_field=sparse_anns_field,
        param=sparse_param,
        limit=limit,
        expr=expr
    )
    return [dense_req, sparse_req]



def hybrid_search(collection_name,reqs,limit=10,output_fields=[],ranker=(0.5,0.5)):
    milvus_client = get_milvus_client()
    weighted_ranker = WeightedRanker(*ranker) #加权排名排序器
    res = milvus_client.hybrid_search(
        collection_name=collection_name,#查的哪个表
        reqs=reqs,#上一步拿到的稠密和稀疏检索请求对象列表
        ranker=weighted_ranker,#排序器
        limit=limit,#topk
        output_fields=output_fields#检索的数据需要哪些字段
    )
    return res











