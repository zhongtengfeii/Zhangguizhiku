# atguigu/import_process/nodes/node_bge_embedding.py
import json

from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.bgem3_embedding_tool import get_bgem3_embeddings
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger


class NodeBGEEmbedding(NodeBase):
    """
    混合向量化节点：使用 BGE-M3 模型将文本转换为向量
    """

    name = "node_bge_embedding"

    def process(self, state: ImportGraphState):
        chunks = state.get("chunks")
        if not chunks:
            logger.error("chunks不能为空")
            raise Exception("chunks不能为空")

        #自己使用python对chunks实现批处理进行向量化
        #咱们这里其实没必要自己批处理，但是我们在说方法
        for i in range(0,len(chunks),3):
            chunk_k_list = chunks[i:i+3] #3个一批
            #把切出来的chunk要变成字符串列表,因为向量化工具要求字符串列表才能向量化
            chunk_k_str_list = [f"{item.get("item_name")}{item.get("content")}" for item in chunk_k_list] #双向量化（除了内容还有item_name） 拼接起来即可
            embeddings = get_bgem3_embeddings(chunk_k_str_list)#对这一批做向量化

            for idx,chunk in enumerate(chunk_k_list):
                chunk["dense_vector"] = embeddings.get("dense")[idx]
                chunk["sparse_vector"] = embeddings.get("sparse")[idx]

        # with open(r"D:\output\hak180产品安全手册\embedding_chunks.json","w",encoding="utf-8") as f:
        #     json.dump(chunks,f,ensure_ascii=False,indent=4)

        return {
            "chunks": chunks,
        }


if __name__ == '__main__':
    node = NodeBGEEmbedding()
    with open(r"D:\output\hak180产品安全手册\item_name_chunks.json", "r", encoding="utf-8") as f:
        chunks = json.load(f)
    init_state = {
        "chunks":chunks
    }
    result = node(init_state)
    logger.info(json_format(result))

