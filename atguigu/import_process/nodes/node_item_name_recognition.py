# atguigu/import_process/nodes/node_item_name_recognition.py
import json

from langchain.chat_models import init_chat_model
from pymilvus import DataType
from sympy.physics.units import temperature

from atguigu.config.config import LLMConfig, MilvusConfig
from atguigu.config.prompt import ITEM_NAME_SYSTEM_PROMPT, ITEM_NAME_USER_PROMPT_TEMPLATE
from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.bgem3_embedding_tool import get_bgem3_embeddings
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger
from atguigu.tool.milvus_client_tool import milvus_client, get_milvus_client


class NodeItemNameRecognition(NodeBase):
    """
    主体识别节点：主体识别与标签提取
    """

    name = "node_item_name_recognition"

    def process(self, state: ImportGraphState):
        #todo 0、获取切分的chunks和文件名校验
        chunks, file_title = self.get_split_chunks(state)

        #todo 1、把chunks的前10个取出来，拼接成一个大串
        chunk_k_str = self.get_chunks_str(chunks, file_title)

        #todo 2、初始化大模型，对大串进行总结，识别出来我们的主体名（商品名）
        item_name = self.get_item_name(chunk_k_str, file_title)

        #todo 3、创建向量数据库的表
        collection_name, milvus_client = self.create_milvus_collection()

        #todo 4、把识别的商品名称进行幂等删除并插入到milvus表当中
        self.insert_item_name(collection_name, file_title, item_name, milvus_client)

        #todo 5、把识别出来的商品名回填给个chunk(提升语义)，保存chunks到一个新的json文件，下个节点使用
        self.back_item_name_to_chunk(chunks, item_name)

        return {
            "chunks":chunks,
            "item_name": item_name,
        }

    def back_item_name_to_chunk(self, chunks: list, item_name: str):
        for chunk in chunks:
            chunk["item_name"] = item_name
        # 再去备份回填完的chunks到json文件
        # with open(r"D:\output\hak180产品安全手册\item_name_chunks.json", "w", encoding="utf-8") as f:
        #     # json.dump(chunks, f, ensure_ascii=False, indent=4)
        #     f.write(json_format(chunks))

    def insert_item_name(self, collection_name, file_title: str, item_name: str, milvus_client: str | None):
        # 3、把识别出来的商品名向量化存库，后期要用
        embeddings = get_bgem3_embeddings([item_name])
        dense_vector = embeddings.get("dense")[0]
        sparse_vector = embeddings.get("sparse")[0]

        # 存储milvus的时候也得做幂等性删除，根据文件名称去过滤把同文件名的item_name全部删除掉
        # 再去重新添加我们新的item_name
        # 先从milvus当中删除，删除的时候必须先load加载这个表
        milvus_client.load_collection(collection_name=collection_name)
        # filter = "根基标量过滤的条件"

        # 把filte_title可能出现的特殊字符处理一下
        filter_file_title = (
            file_title.replace("\\", "\\\\")
            .replace("\'", "\\'")
            .replace('\"', '\\"')
        )

        filter = f"file_title == '{filter_file_title}'"
        milvus_client.delete(
            collection_name=collection_name,
            filter=filter
        )
        data = {
            "item_name": item_name,
            "file_title": file_title,
            "dense_vector": dense_vector,
            "sparse_vector": sparse_vector,
        }
        # data 如果是单条数据存储需要整理成字典 如果是多条数据需要整理成字典的列表
        res = milvus_client.insert(
            collection_name=collection_name,
            data=data,
        )
        # print(res)

    def create_milvus_collection(self):
        milvus_client = get_milvus_client()
        collection_name = MilvusConfig.item_name_collection
        if not milvus_client.has_collection(collection_name):
            # 创建表：1、创建结构  2、创建索引  3、创建表（创建表之前判断表在不在）
            schema = milvus_client.create_schema(
                auto_id=True,
            )
            schema.add_field(
                field_name="id",
                datatype=DataType.INT64,
                is_primary=True,  # 主键
            ).add_field(
                field_name="item_name",
                datatype=DataType.VARCHAR,
                max_length=100
            ).add_field(
                field_name="file_title",
                datatype=DataType.VARCHAR,
                max_length=100
            ).add_field(
                field_name="dense_vector",
                datatype=DataType.FLOAT_VECTOR,
                dim=1024  # 必须加维度
            ).add_field(
                field_name="sparse_vector",
                datatype=DataType.SPARSE_FLOAT_VECTOR,
                # 千万别加维度
            )

            # 创建索引
            index_params = milvus_client.prepare_index_params()
            # 稠密向量索引创建
            index_params.add_index(
                field_name="dense_vector",
                index_type="IVF_FLAT",
                index_name="dense_vector_index",
                metric_type="COSINE",  # 求相似度的算法
                params={
                    "nlist": 128,  # 把数据分成多少个簇（桶）
                    "nprobe": 10  # 找离query向量最近的几个桶
                }
            )
            index_params.add_index(
                field_name="sparse_vector",
                index_type="SPARSE_INVERTED_INDEX",
                index_name="sparse_vector_index",
                metric_type="IP",  # 求相似度的算法指标
                params={"inverted_index_algo": "DAAT_MAXSCORE"}
                # 也是为了提升效率
                # 把chunk在稀疏检索的时候分为两组，一组是包含问题关键字，另一组不包含
                # 查找的时候先去找包含问题关键字的这一组，效率就会提升
            )

            # 创建表
            milvus_client.create_collection(
                collection_name=collection_name,
                schema=schema,
                index_params=index_params,
            )
        return collection_name, milvus_client

    def get_item_name(self, chunk_k_str: str, file_title: str) -> str:
        llm = init_chat_model(
            model=LLMConfig.item_model,
            model_provider="openai",
            base_url=LLMConfig.openai_api_base,
            api_key=LLMConfig.openai_api_key,
            temperature=LLMConfig.llm_default_temperature
        )
        messages = [
            {"role": "system", "content": ITEM_NAME_SYSTEM_PROMPT},
            {"role": "user", "content":
                ITEM_NAME_USER_PROMPT_TEMPLATE.format(file_title=file_title, context=chunk_k_str)},
        ]

        res = llm.invoke(input=messages)
        # print(res.content)
        # 识别出来的商品名两个问题：1、不稳定  2、识别出来的商品名可能有空格
        # 问题1，不是问题 无法解决
        # 问题2，这个问题我们可以无脑去除空格 (可以考虑修改提示词)
        item_name = res.content.replace("\t", "").replace("\n", "").replace(" ", "")
        # print(item_name)
        if not item_name:
            item_name = file_title
        return item_name

    def get_chunks_str(self, chunks: list, file_title: str) -> str:
        # 进行主体识别
        chunk_k_list = chunks[:10]
        chunk_k_str = ""
        for idx, chunk in enumerate(chunk_k_list, start=1):
            title = chunk.get("title")
            content = chunk.get("content")
            chunk_str = f"[切片:{idx}]\n[标题:{title}]\n[文件名:{file_title}]\n[内容:{content}]\n\n"
            chunk_k_str += chunk_str
            if len(chunk_k_str) > 10000:
                break
        chunk_k_str = chunk_k_str[:10000]
        return chunk_k_str

    def get_split_chunks(self, state: ImportGraphState) -> tuple[list, str]:
        chunks = state.get("chunks")
        file_title = state.get("file_title")
        if not chunks:
            logger.error("chunks不能为空")
            raise ValueError("chunks不能为空")

        if not file_title:
            logger.error("文件名不能为空")
            raise ValueError("文件名不能为空")
        return chunks, file_title


if __name__ == '__main__':
    node = NodeItemNameRecognition()
    with open(r"D:\output\hak180产品安全手册\split_chunks.json", "r", encoding="utf-8") as f:
        chunks = json.load(f)

    init_state = {
        "chunks":chunks,
        "file_title":"hak180产品安全手册"
    }
    result = node(init_state)
    logger.info(json_format(result))




