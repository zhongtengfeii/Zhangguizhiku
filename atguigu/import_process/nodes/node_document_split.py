# atguigu/import_process/nodes/node_document_split.py
import re
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter

from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger


class NodeDocumentSplit(NodeBase):
    """
    文档切分节点：智能文档切片
    """

    name = "node_document_split"

    def process(self, state: ImportGraphState):
        # todo 一、获取测试给的md内容及文件标题 内容需要进行换行符统一
        file_title, md_content = self.get_md_content(state)

        # todo 二、 粗切 根据每行是不是标题来进行粗切，以标题和它所属内容组成大块
        section_list = self.get_section_list(file_title, md_content)

        # todo 三、 细切（长切短合） 遍历上面粗切出来的每个大块进行判断长切短合
        final_chunk_list = self.get_final_chunk_list(file_title, section_list)

        return {
            "chunks":final_chunk_list
        }

    def get_final_chunk_list(self, file_title: str, section_list: list[dict]) -> list[dict]:
        # 准备好切割器
        spliter = RecursiveCharacterTextSplitter(
            separators=["\n\n", "\n", "。", "！", "？", "；", "!", "?", ";", " "],
            chunk_size=300,
            chunk_overlap=50,  # 防止语义切断才会有
            length_function=len,
            add_start_index=True  # 在切分前如果使用加载器，就有metadata，这个字典里面就会添加上每个chunk在内容当中的起始位置
            # 目前写不写没作用，因为我们根本没用到加载器
        )

        # 遍历粗切完的每个字典，进行判断细切
        final_chunk_list = []
        for section in section_list:
            title = section.get("title")
            content = section.get("content")
            real_content = content[len(title) + 2:] if content.startswith("#") else content

            # 判断当前这个区块section要不要切分
            # 1、看长度
            if len(real_content) <= 300:
                final_chunk_list.append({
                    **section,
                    "part": 0
                    # 这个数据加上仅仅是为了我们可以溯源（如果为0代表这个section没切过）
                    # 如果是1开始，代表chunk是切过的第一个
                })
                continue

            # 2、长度满足但是不能有表格
            if "<table" in real_content:
                final_chunk_list.append({
                    **section,
                    "part": 0
                    # 这个数据加上仅仅是为了我们可以溯源（如果为0代表这个section没切过）
                    # 如果是1开始，代表chunk是切过的第一个
                })
                continue

            for idx, split_text in enumerate(spliter.split_text(real_content), start=1):
                final_chunk_list.append({
                    "title": title,
                    "content": title + "\n\n" + split_text,
                    "file_title": file_title,
                    "part": idx
                })

        # 备份chunk的列表到一个json文件，供下个节点测试使用
        # 把这个chunk列表序列化为json写入到json文件
        # with open(r"D:\output\hak180产品安全手册\split_chunks.json", "w", encoding="utf-8") as f:
        #     # json.dump(final_chunk_list, f,ensure_ascii=False,indent=4)
        #     # f.write(json.dumps(final_chunk_list, ensure_ascii=False))
        #     f.write(json_format(final_chunk_list))
        return final_chunk_list

    def get_section_list(self, file_title: str, md_content: str) -> list[dict]:
        splite_line_list = md_content.split("\n")  # 按行切分获取到行的列表（每行都是一个字符串）
        is_block = False  # 初始化行不在代码块
        code_pattern = r"^(`{3,}|~{3,})"  # 详细文档了解分组捕获
        marker = None  # 专门用来存储开始的时候匹配到的字符要么就是三飘要么就是三浪
        title_pattern = r'^\s*#{1,6}\s+.+'
        start_index = 0
        temp_section_list = []  # todo 最终是一个二维列表 切分出来的临时列表
        for idx, splite_line in enumerate(splite_line_list):
            # 判断这个行是不是标题，如果是切它前面的组成一个大的临时chunk
            # 判断标题，在md当中必须保证两个条件
            # 1、不能在代码块当中（代码围栏）
            # 2、标题是不是符合标题正则  #
            splite_line = splite_line.strip()
            match = re.match(code_pattern, splite_line)
            if match:
                if not is_block:
                    is_block = True  # 代表代码围栏开始
                    marker = match.group(1)  # 存储起来是为了下一次遇到做判断是不是结束
                else:
                    if marker == match.group(1):
                        # 代码围栏结束
                        is_block = False
                        marker = None

            # is_block为True代表这行在代码块，为False 代表不在代码块
            if not is_block and re.match(title_pattern, splite_line):
                # 才代表你是标题
                temp = splite_line_list[start_index:idx]
                start_index = idx
                temp_section_list.append(temp)

        temp_section_list.append(splite_line_list[start_index:])  # 最后一个循环当中没切到需要补上

        # todo 把临时列表当中的区块小列表，整理成字典存储到粗切的最终列表
        section_list = []  # 这里面存储的是整理好字典的区块
        for temp_section in temp_section_list:
            content = "\n".join(temp_section)
            title = temp_section[0] if content.startswith("#") else "无标题"
            section_list.append({
                "title": title,
                "content": content,
                "file_title": file_title,
            })
        return section_list

    def get_md_content(self, state: ImportGraphState) -> tuple[str, str]:
        md_path = state.get("md_path")
        file_title = state.get("file_title")
        if not md_path:
            logger.error("文件路径不能为空")
            raise ValueError("文件路径不能为空")

        md_path_obj = Path(md_path)
        if not md_path_obj.exists():
            logger.error("文件不存在")
            raise ValueError("文件不存在")

        if not file_title:
            logger.error("文件名不能为空")
            raise ValueError("文件名不能为空")

        with open(md_path_obj, "r", encoding="utf-8") as f:
            md_content = f.read()  # 获取到内容准备切分

        # 我们需要把内容统一一下换行符 因为后期我们需要使用split方法去切
        # str.split("\n") 返回的就是列表
        md_content = md_content.replace("\r\n", "\n").replace("\r", "\n")
        return file_title, md_content


if __name__ == '__main__':
    node = NodeDocumentSplit()
    init_state = {
        "md_path":r"D:\output\hak180产品安全手册\hak180产品安全手册_new.md",
        "file_title":"hak180产品安全手册" #后期是为了增强chunk的语义
    }
    result = node(init_state)
    logger.info(json_format(result))

