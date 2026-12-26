# atguigu/import_process/nodes/node_document_split.py
import json
import re
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter

from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.logger import logger

class NodeDocumentSplit(NodeBase):
    """
    文档切分节点：智能文档切片
    """

    name = "node_document_split"

    def process(self, state: ImportGraphState):
        md_path = state.get("md_path")
        file_title = state.get("file_title")
        if not md_path:
            logger.error("md path can not be empty")
            raise Exception("md path can not be empty")
        if not file_title:
            logger.error("file title can not be empty")
            raise Exception("file title can not be empty")
        md_path_obj = Path(md_path)
        if not md_path_obj.exists():
            logger.error("md path does not exist")
            raise Exception("md path does not exist")
        with open(md_path_obj,"r",encoding="utf-8") as f:
            md_content = f.read()

        md_content = md_content.replace("\n\n","\n").replace("\r","\n").replace("\r\n","\n")
        split_content = md_content.split("\n")
        # print(split_content)
        code_pattern = r"^(`{3,}|~{3,})"
        title_pattern = r'^\s*#{1,6}\s+.+'

        is_clock= False
        market = None
        start = 0
        split_content_list = []
        for idx,split in enumerate(split_content):
            march = re.match(code_pattern,split)
            if march:
                if not is_clock:
                    is_clock = True
                    market = march.group(1)
                else:
                    if market == march.group(1):
                        is_clock = False
                        market = None
            if not is_clock and re.match(title_pattern,split):
                split_list = split_content[start:idx]
                # print(split_list)
                start = idx
                split_content_list.append(split_list)
        split_content_list.append(split_content[start:])
        # print(split_content_list)

        split_tltle_content_list = []
        for split_content in split_content_list:
            content = "\n".join(split_content)
            split_title = [split_content[0] if content.startswith("#") else "not title"]
            split_tltle_content_list.append({
                "title":split_title,
                "content":content,
                "file_title":file_title
            })

        spliter = RecursiveCharacterTextSplitter(
            separators=["\n\n", "\n", "。", "！", "？", "；", "!", "?", ";", " "],
            chunk_size=300,
            chunk_overlap=50,  # 防止语义切断才会有
            length_function=len,
            add_start_index=True
        )
        chunks_list = []
        for temp in split_tltle_content_list:
            title = temp.get("title")
            content = temp.get("content")
            real_content = content[len(title)+2:] if content.startswith("#") else content
            if len(real_content)<300:
                chunks_list.append({
                    **temp,
                    "part":0
                })
                continue
            if "<table" in real_content:
                chunks_list.append({
                    **temp,
                    "part":0
                })
                continue
            for idx,temp in enumerate(spliter.split_text(real_content),start=1):
                chunks_list.append({
                    "title":title,
                    "content":fr"{title}\n\n{temp}",
                    "file_title": file_title,
                    "part":idx
                })


        json_path = md_path_obj.parent / f"{file_title}.json"
        with open(json_path,"w",encoding="utf-8") as f:
            json.dump(split_tltle_content_list,f,ensure_ascii=False,indent=4)


        return {
            "chunks":chunks_list
        }

if __name__ == '__main__':
    init_state = {
        "md_path":r"D:\AI\0、Code\ZhiKu_copy\third\output\万用表RS-12的使用\万用表RS-12的使用_new.md",
        "file_title":"万用表RS-12的使用"
    }
    node = NodeDocumentSplit()
    res = node(init_state)
    logger.info(res)