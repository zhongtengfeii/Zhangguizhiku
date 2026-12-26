from langgraph.constants import START, END
from langgraph.graph import StateGraph

from atguigu.import_process.nodes.node_bge_embedding import NodeBGEEmbedding
from atguigu.import_process.nodes.node_document_split import NodeDocumentSplit
from atguigu.import_process.nodes.node_entry import NodeEntry
from atguigu.import_process.nodes.node_import_milvus import NodeImportMilvus
from atguigu.import_process.nodes.node_item_name_recognition import NodeItemNameRecognition
from atguigu.import_process.nodes.node_md_img import NodeMDImg
from atguigu.import_process.nodes.node_pdf_to_md import NodePDFToMD
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.logger import logger

# #第三步 实例化获取构建器
# builder = StateGraph(state_schema=ImportGraphState)
#
# #第四步 添加节点
# builder.add_node(NodeEntry.name,NodeEntry())
# builder.add_node(NodePDFToMD.name,NodePDFToMD())
# builder.add_node(NodeMDImg.name,NodeMDImg())
# builder.add_node(NodeDocumentSplit.name,NodeDocumentSplit())
# builder.add_node(NodeItemNameRecognition.name,NodeItemNameRecognition())
# builder.add_node(NodeBGEEmbedding.name,NodeBGEEmbedding())
# builder.add_node(NodeImportMilvus.name,NodeImportMilvus())
#
# #第五步 添加边
# def after_entry_router(state):
#     is_pdf_read_enabled = state.get("is_pdf_read_enabled")
#     is_md_read_enabled = state.get("is_md_read_enabled")
#
#     if is_pdf_read_enabled:
#         return "yangmi"
#     elif is_md_read_enabled:
#         return "zhaoliying"
#     else:
#         return "liushishi"
#
#
# # builder.add_edge(START,NodeEntry.name)
# builder.set_entry_point(NodeEntry.name)
#
# # 我们在添加条件边的时候卡住了，因为没有判断条件，所以得先去实现入口节点逻辑
# builder.add_conditional_edges(NodeEntry.name,after_entry_router,{
#     "yangmi":NodePDFToMD.name,
#     "zhaoliying":NodeMDImg.name,
#     "liushishi":END
# })
#
# builder.add_edge(NodePDFToMD.name, NodeMDImg.name)
# builder.add_edge(NodeMDImg.name,NodeDocumentSplit.name)
# builder.add_edge(NodeDocumentSplit.name,NodeItemNameRecognition.name)
# builder.add_edge(NodeItemNameRecognition.name,NodeBGEEmbedding.name)
# builder.add_edge(NodeBGEEmbedding.name,NodeImportMilvus.name)
# builder.add_edge(NodeImportMilvus.name,END)
#
#
# # 第六步
# graph = builder.compile()
#
# # 第七步 执行图
# init_state = {
#     "local_file_path":r"D:\output\hak180产品安全手册.pdf"
# }
# result = graph.invoke(input=init_state)
# logger.info(result)




#把整个执行流程之前的思想全部封装变成类
class MainGraphRunner:
    def __init__(self):
        self.builder = StateGraph(state_schema=ImportGraphState)
        self.add_nodes()
        self.add_edges()
        self.graph = None

    def add_nodes(self):
        self.builder.add_node(NodeEntry.name, NodeEntry())
        self.builder.add_node(NodePDFToMD.name, NodePDFToMD())
        self.builder.add_node(NodeMDImg.name, NodeMDImg())
        self.builder.add_node(NodeDocumentSplit.name, NodeDocumentSplit())
        self.builder.add_node(NodeItemNameRecognition.name, NodeItemNameRecognition())
        self.builder.add_node(NodeBGEEmbedding.name, NodeBGEEmbedding())
        self.builder.add_node(NodeImportMilvus.name, NodeImportMilvus())

    def after_entry_router(self,state):
        is_pdf_read_enabled = state.get("is_pdf_read_enabled")
        is_md_read_enabled = state.get("is_md_read_enabled")

        if is_pdf_read_enabled:
            return "yangmi"
        elif is_md_read_enabled:
            return "zhaoliying"
        else:
            return "liushishi"


    def add_edges(self):
        self.builder.set_entry_point(NodeEntry.name)

        # 我们在添加条件边的时候卡住了，因为没有判断条件，所以得先去实现入口节点逻辑
        self.builder.add_conditional_edges(NodeEntry.name, self.after_entry_router, {
            "yangmi": NodePDFToMD.name,
            "zhaoliying": NodeMDImg.name,
            "liushishi": END
        })

        self.builder.add_edge(NodePDFToMD.name, NodeMDImg.name)
        self.builder.add_edge(NodeMDImg.name, NodeDocumentSplit.name)
        self.builder.add_edge(NodeDocumentSplit.name, NodeItemNameRecognition.name)
        self.builder.add_edge(NodeItemNameRecognition.name, NodeBGEEmbedding.name)
        self.builder.add_edge(NodeBGEEmbedding.name, NodeImportMilvus.name)
        self.builder.add_edge(NodeImportMilvus.name, END)


    def run(self,state):
        #1、懒加载
        if self.graph is None:
            self.graph = self.builder.compile()
        result = self.graph.invoke(state)
        return result

    @classmethod
    def create_and_run(cls,state):
        return cls().run(state)


if __name__ == '__main__':
    #这个 用法比较麻烦 得先实例化对象，再次调用run才能进行
    # main_graph = MainGraphRunner()
    # init_state = {
    #     "local_file_path": r"D:\output\hak180产品安全手册.pdf"
    # }
    # result = main_graph.run(init_state)
    # logger.info(result)


    # 直接拿类调用类方法即可
    init_state = {
        "local_dir": r"D:\output",
        "local_file_path": r"D:\output\万用表RS-12的使用.pdf"
    }
    result = MainGraphRunner.create_and_run(init_state)
    logger.info(result)










