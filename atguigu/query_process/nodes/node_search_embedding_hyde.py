# atguigu/query_process/nodes/node_search_embedding_hyde.py
import json

from langchain.chat_models import init_chat_model
from sympy.physics.units import temperature

from atguigu.config.config import LLMConfig, MilvusConfig
from atguigu.config.prompt import HYDE_PROMPT
from atguigu.query_process.base import NodeBase
from atguigu.query_process.state import QueryGraphState
from atguigu.tool.bgem3_embedding_tool import get_bgem3_embeddings
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger
from atguigu.tool.milvus_client_tool import get_req_list, hybrid_search


class NodeSearchEmbeddingHyde(NodeBase):
    """
    节点功能：HyDE (Hypothetical Document Embedding)
    先让 LLM 生成假设性答案，再对答案进行向量检索，提高召回率。
    """

    # 覆盖基类的 name 属性，标识节点名称
    name: str = "node_search_embedding_hyde"

    def process(self, state: QueryGraphState):
        #如果混合向量检索会了，那么这个检索就是在混合向量检索之前，把问题先交给大模型，让大模型先脑补一个答案
        #然后再把问题和答案一起进行向量化，再次进行混合向量检索
        rewritten_query = state.get("rewritten_query")
        item_names = state.get("item_names")

        llm = init_chat_model(
            model=LLMConfig.llm_default_model,
            model_provider="openai",
            base_url=LLMConfig.openai_api_base,
            api_key=LLMConfig.openai_api_key,
            temperature=LLMConfig.llm_default_temperature
        )

        messages = [
            {"role":"user","content":HYDE_PROMPT.format(rewritten_query=rewritten_query)}
        ]

        res = llm.invoke(input=messages)
        hyde_answer = res.content
        # print(hyde_answer)
        #把重写问题和假设答案拼接到一起作为新的问题，开始检索
        query = rewritten_query + "\n" + hyde_answer

        # 对重写的问题进行向量化
        embeddings = get_bgem3_embeddings([query])
        dense = embeddings.get("dense")[0]
        sparse = embeddings.get("sparse")[0]
        # filter_item_names = [
        #     item.replace("\\","\\\\").replace("\'","\\'").replace('\"','\\"')
        #     for item in item_names
        # ]
        expr = f"item_name in {json.dumps(item_names)}"

        # 混合检索相似度高的chunks
        reqs = get_req_list(
            dense_data=dense,
            sparse_data=sparse,
            dense_anns_field="dense_vector",
            sparse_anns_field="sparse_vector",
            expr=expr
        )

        res = hybrid_search(
            collection_name=MilvusConfig.chunks_collection,
            reqs=reqs,
            output_fields=["id", "item_name", "file_title", "content", "title"],
            ranker=(0.7, 0.3)
        )
        # print(json_format(res))

        # 把混合检索到的chunks整理成自己需要的
        chunks = [
            {
                **item.get("entity"),
                "score": item.get("distance"),
                "source": "local"
            }
            for item in res[0]
        ]

        return {
            "hyde_embedding_chunks": chunks
        }


# atguigu/query_process/node_search_embedding_hyde.py

if __name__ == "__main__":
    init_state = {
        "rewritten_query": "关于RSPRORS-12数字万用表如何使用",
        "item_names": ["RSPRORS-12数字万用表"]
    }
    node_search_embedding_hyde = NodeSearchEmbeddingHyde()
    result = node_search_embedding_hyde(init_state)
    logger.info(json_format(result))