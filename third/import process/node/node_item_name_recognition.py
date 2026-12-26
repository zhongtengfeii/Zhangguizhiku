# atguigu/import_process/nodes/node_item_name_recognition.py
import json

from langchain.chat_models import init_chat_model

from atguigu.config.config import LLMConfig
from atguigu.config.prompt import ITEM_NAME_SYSTEM_PROMPT, ITEM_NAME_USER_PROMPT_TEMPLATE
from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.bgem3_embedding_tool import get_bgem3_embeddings
from atguigu.tool.logger import logger

class NodeItemNameRecognition(NodeBase):
    """
    主体识别节点：主体识别与标签提取
    """

    name = "node_item_name_recognition"

    def process(self, state: ImportGraphState):
        chunks = state.get("chunks")
        if not chunks:
            logger.error("chunks can not be empty")
            raise Exception("chunks can not be empty")
        file_title = state.get("file_title")
        if not file_title:
            logger.error("file_title can not be empty")
            raise Exception("file_title can not be empty")

        chunks_list = chunks[:10]
        chunks_str = ""
        for chunk in chunks_list:
            title = chunk.get("title")
            content = chunk.get("content")
            chunk_content = f"{file_title}\n{title}\n{content}"
            chunks_str += chunk_content
            if len(chunks_str) > 10000:
                break
        chunks_str = chunks_str[:10000]


        llm = init_chat_model(
            model=LLMConfig.item_model,
            model_provider="openai",
            api_key=LLMConfig.openai_api_key,
            base_url=LLMConfig.openai_api_base,
            temperature=LLMConfig.llm_default_temperature
        )
        messages = [
            {"role": "system", "content": ITEM_NAME_SYSTEM_PROMPT},
            {"role": "user", "content":
                ITEM_NAME_USER_PROMPT_TEMPLATE.format(file_title=file_title, context=chunks_str)},
        ]
        res = llm.invoke(input=messages)
        print(type(res.content))
        item_name = res.content.replace(" ","").replace("\t", "")
        # print(item_name)
        # 向量化存milvus
        # item_name_embedding = get_bgem3_embeddings(
        #     text_list=[item_name],
        # )


        return state

if __name__ == '__main__':
    with open(r"D:\AI\0、Code\ZhiKu_copy\third\output\万用表RS-12的使用\万用表RS-12的使用.json","r",encoding="utf-8") as f:
        json_data = json.load(f)
    init_state = {
        "chunks":json_data,
        "file_title":"万用表RS-12的使用"
    }
    node = NodeItemNameRecognition()
    res = node(init_state)
    logger.info(res)