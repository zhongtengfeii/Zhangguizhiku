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
        if not local_file_path:
            logger.error("local file path can not be empty")
            raise Exception("local file path can not be empty")
        local_file_path_obj = Path(local_file_path)
        if not local_file_path_obj.exists():
            logger.error("local file can not be exist")
            raise Exception("local file can not be exist")

        file_stem = local_file_path_obj.stem
        file_suffix = local_file_path_obj.suffix
        if file_suffix == ".pdf":
            return {
                "is_pdf_read_enabled":True,
                "file_title":file_stem,
                "pdf_path":local_file_path
            }
        elif file_suffix == ".md":
            return {
                "is_md_read_enabled": True,
                "file_title": file_stem,
                "md_path": local_file_path
            }
        else:
            logger.error("file suffix can not be read")
            raise Exception("file suffix can not be read")

if __name__ == '__main__':
    init_state = {
        "local_file_path":r"D:\AI\0、Code\ZhiKu_copy\third\output\万用表RS-12的使用.pdf"
    }
    node = NodeEntry()
    res = node(init_state)
    logger.info(res)