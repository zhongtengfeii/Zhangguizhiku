# atguigu/import_process/nodes/node_entry.py
from pathlib import Path

from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.logger import logger


class NodeEntry(NodeBase):
    """
    入口节点：任务分发
    """

    name = "node_entry"

    def process(self, state: ImportGraphState):
        local_file_path = state.get("local_file_path")
        if not local_file_path: #用来判断文件路径字符串
            logger.error("上传文件路径不能为空")
            raise ValueError("上传文件路径不能为空")

        local_file_path_obj = Path(local_file_path) #用来判断文件的
        if not local_file_path_obj.exists():
            logger.error("上传文件不能为空")
            raise ValueError("上传文件不能为空")

        #路径和文件对应都存在
        # print(local_file_path_obj.stem)
        # print(local_file_path_obj.name)
        # print(local_file_path_obj.suffix)

        file_title = local_file_path_obj.stem
        suffix = local_file_path_obj.suffix
        if suffix.lower() == ".pdf":
            return {
                "file_title": file_title,
                "is_pdf_read_enabled":True,
                "pdf_path":local_file_path
            }
        elif suffix.lower() == ".md":
            return {
                "file_title": file_title,
                "is_md_read_enabled": True,
                "md_path": local_file_path
            }
        else:
            logger.error("目前不支持此类型文件")
            raise Exception(f"目前不支持此类型文件")

if __name__ == '__main__':
    node = NodeEntry()
    init_state = {
        "local_file_path":r"D:\output\hak180产品安全手册.pdf"
    }
    result = node(init_state)
    logger.info(result)
