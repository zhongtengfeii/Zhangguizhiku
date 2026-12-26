# atguigu/import_process/nodes/node_pdf_to_md.py
import shutil
import time
from pathlib import Path

from atguigu.config.config import MineruConfig
from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.logger import logger


class NodePDFToMD(NodeBase):
    """
    PDF 转 Markdown 节点：PDF结构化解析
    """

    name = "node_pdf_to_md"

    def process(self, state: ImportGraphState):
        # todo 一、从state当中获取初始化数据
        local_dir_obj, pdf_path, pdf_path_obj = self.check_pdf_file(state)

        #todo 二、上传文件到mineru  就是发送http请求
        batch_id = self.upload_pdf_file(pdf_path, pdf_path_obj)

        #todo 三、 轮询获取mineru解析的md的压缩包url地址

        url = self.get_md_zip_url(batch_id)

        #todo 四、 下载zip存到本地  解压zip到指定目录  修改full.md的名字  保存md内容
        md_content, new_file_path_obj = self.handler_md_zip(local_dir_obj, pdf_path_obj, url)

        return {
            "md_path":str(new_file_path_obj),
            "md_content":md_content
        }

    def handler_md_zip(self, local_dir_obj: Path, pdf_path_obj: Path, url) -> tuple[Path, str]:
        # todo 下载zip压缩包保存到本地
        import requests
        response = requests.get(url)
        if response.status_code != 200:
            logger.error("下载md的zip压缩包请求失败")
            raise Exception("下载md的zip压缩包请求失败")

        zip_content = response.content  # 拿到压缩文件的内容 在内存里面 没有在硬盘
        zip_path_obj = local_dir_obj / f"{pdf_path_obj.stem}.zip"  # Path对象通过/拼出来的还是Path对象
        with open(zip_path_obj, 'wb') as f:
            f.write(zip_content)

        # todo 解压压缩包解压到一个位置
        # 怎么解压 用啥工具？
        # 解压到哪？
        import zipfile
        unzip_file_path_obj = local_dir_obj / f"{pdf_path_obj.stem}"
        # 目录一定要判断，不存在要自己手动创建，这里我们是判断在就删除，再创建
        # 幂等性：无论做多少次，结果都一样
        if unzip_file_path_obj.exists():
            shutil.rmtree(unzip_file_path_obj)
        unzip_file_path_obj.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(zip_path_obj) as zf:  # 打开压缩包拿到操作对象
            zf.extractall(unzip_file_path_obj)  # 把压缩包当中内容解压到指定的目录

        # todo 从这个位置找到full.md 改名改成我们要的文件名
        old_file_path_obj = unzip_file_path_obj / "full.md"  # 找到源文件的Path对象
        new_file_path_obj = old_file_path_obj.with_name(f"{pdf_path_obj.stem}.md")  # 改名没落盘
        old_file_path_obj.rename(new_file_path_obj)  # 真正的落盘

        # 这里其实拿这个内容没必要，只是state当中需要这个中间数据，我们只是存一份罢了
        with open(new_file_path_obj, "r", encoding="utf-8") as f:
            md_content = f.read()
        return md_content, new_file_path_obj

    def get_md_zip_url(self, batch_id):
        import requests
        token = MineruConfig.mineru_token
        url = f"https://mineru.net/api/v4/extract-results/batch/{batch_id}"
        header = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}"
        }

        total_time = 300
        current_time = 0
        while True:
            start_time = time.time()
            res = requests.get(url, headers=header)
            try:
                if res.status_code != 200:
                    logger.error("获取解析结果请求出错")
                    raise Exception("获取解析结果请求出错")

                result = res.json()
                if result.get("code") != 0:
                    logger.error("获取解析结果请求的数据出错")
                    raise Exception("获取解析结果请求的数据出错")

                # 代表数据拿到了，再去判断数据是不是我要的
                data = result.get("data")
                if data.get("extract_result")[0].get("state") != "done":
                    logger.error("获取解析结果请求的数据不是最终数据")
                    raise Exception("获取解析结果请求的数据不是最终数据")
                url = data.get("extract_result")[0].get("full_zip_url")
                # print(url)
                break
            except:
                time.sleep(2)
                end_time = time.time()
                current_time += (end_time - start_time)
                if current_time > total_time:
                    raise Exception("mineru解析文件超时或者服务器有问题")
                continue
        return url

    def upload_pdf_file(self, pdf_path: str, pdf_path_obj: Path):
        import requests  # 发请求的工具库
        token = MineruConfig.mineru_token
        url = "https://mineru.net/api/v4/file-urls/batch"
        header = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}"
        }
        data = {
            "files": [
                {"name": f"{pdf_path_obj.name}", "data_id": "abcd"}
            ],
            "model_version": "vlm"
        }
        file_path = [pdf_path]
        # 发送http请求，获取响应
        response = requests.post(url, headers=header, json=data)
        if response.status_code != 200:
            logger.error("上传文件请求出错")
            raise Exception("上传文件请求出错")

        # 请求成功获取响应当中的数据
        result = response.json()
        if result["code"] != 0:
            logger.error("上传文件请求的数据出错")
            raise Exception("上传文件请求的数据出错")

        # 其实后面我们还得看考虑一层判断，判断数据拿到的是不是我要的数据，这个数据可能是实时数据（随时在变化的数据）

        batch_id = result["data"]["batch_id"]  # 数据对了就去获取数据
        urls = result["data"]["file_urls"]
        for i in range(0, len(urls)):
            with open(file_path[i], 'rb') as f:
                res_upload = requests.put(urls[i], data=f)
                if res_upload.status_code == 200:
                    logger.info(f"{urls[i]}上传成功")
                else:
                    logger.warning(f"{urls[i]}上传失败")
        return batch_id

    def check_pdf_file(self, state: ImportGraphState) -> tuple[Path, str, Path]:
        local_dir = state.get("local_dir")
        pdf_path = state.get("pdf_path")
        if not pdf_path:
            logger.error("pdf文件路径不能为空")
            raise Exception("pdf文件路径不能为空")

        pdf_path_obj = Path(pdf_path)
        if not pdf_path_obj.exists():
            logger.error("pdf文件不存在")
            raise Exception("pdf文件不存在")

        if not local_dir:
            logger.error("输出目录路径不能为空")
            raise ValueError("输出目录路径不能为空")

        local_dir_obj = Path(local_dir)
        if not local_dir_obj.exists():
            # parents=True代表创建的时候递归创建 exist_ok=True即使存在也不报错
            local_dir_obj.mkdir(parents=True, exist_ok=True)
        return local_dir_obj, pdf_path, pdf_path_obj


if __name__ == '__main__':
    node = NodePDFToMD()
    init_state = {
        "local_dir":r"D:\output\20261117",  #输出的文件放哪
        "pdf_path":r"D:\output\20261117\万用表RS-12的使用.pdf" #上传给mineru解析的文件路径
    }
    result = node(init_state)
    logger.info(result)



