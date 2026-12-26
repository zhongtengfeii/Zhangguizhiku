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
        pdf_path = state.get("pdf_path")
        local_dir = state.get("local_dir")
        if not pdf_path:
            logger.error("pdf path can not be empty")
            raise Exception("pdf path can not be empty")
        if not local_dir:
            logger.error("local_dir can not be empty")
            raise Exception("local_dir can not be empty")
        pdf_path_obj = Path(pdf_path)
        local_dir_obj = Path(local_dir)
        if not pdf_path_obj.exists():
            logger.error("pdf not exist")
            raise Exception("pdf not exist")
        if not local_dir_obj.exists():
            logger.error("local dir not exist")
            raise Exception("local dir not exist")

        import requests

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
        response = requests.post(url, headers=header, json=data)
        if response.status_code != 200:
            logger.error("status code is not 200")
            raise Exception("status code is not 200")
        result = response.json()
        if result["code"] != 0:
            logger.error("result code is not 0")
            raise Exception("result code is not 0")
        batch_id = result["data"]["batch_id"]
        urls = result["data"]["file_urls"]
        for i in range(0, len(urls)):
            with open(file_path[i], 'rb') as f:
                res_upload = requests.put(urls[i], data=f)
                if res_upload.status_code == 200:
                    print(f"{urls[i]} upload success")
                else:
                    print(f"{urls[i]} upload failed")

        import requests

        token = MineruConfig.mineru_token
        batch_id = batch_id
        url = f"https://mineru.net/api/v4/extract-results/batch/{batch_id}"
        header = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}"
        }

        max_time = 300
        current_time = 0
        while True:
            start_time = time.time()
            try:
                res = requests.get(url, headers=header)
                if res.status_code != 200:
                    logger.error("status code is not 200")
                    raise Exception("status code is not 200")
                result = res.json()
                if result["code"] != 0:
                    logger.error("result code is not 0")
                    raise Exception("result code is not 0")
                data = result.get("data")
                if data.get("extract_result")[0].get("state") != "done":
                    logger.error("state is not done")
                    raise Exception("state is not done")
                url = data.get("extract_result")[0].get("full_zip_url")
                break
            except:
                time.sleep(2)
                end_time = time.time()
                current_time += end_time - start_time
                if current_time >= max_time:
                    logger.error("time exceed")
                    raise Exception("time exceed")
                continue


        import requests
        response = requests.get(url)
        if response.status_code != 200:
            logger.error("status code is not 200")
            raise Exception("status code is not 200")
        content = response.content
        zip_file_path = local_dir_obj / f"{pdf_path_obj.stem}.zip"
        with open(zip_file_path, "wb") as f:
            f.write(content)

        from zipfile import ZipFile
        unzip_file_path_obj = local_dir_obj / f"{pdf_path_obj.stem}"
        if unzip_file_path_obj.exists():
            shutil.rmtree(unzip_file_path_obj)
        unzip_file_path_obj.mkdir(parents=True,exist_ok=True)
        with ZipFile(zip_file_path, "r") as zip_ref:
            zip_ref.extractall(unzip_file_path_obj)

        old_file_path_obj = unzip_file_path_obj / "full.md"
        new_file_path_obj = old_file_path_obj.with_name(f"{pdf_path_obj.stem}.md")
        old_file_path_obj.rename(new_file_path_obj)

        with open(new_file_path_obj, "r",encoding="utf-8") as f:
            md_content = f.read()


        return {
            "md_content": md_content,
            "md_path":str(new_file_path_obj),
            "file_title":pdf_path_obj.stem,
        }

if __name__ == '__main__':
    init_state = {
        "pdf_path":r"D:\AI\0、Code\ZhiKu_copy\third\output\万用表RS-12的使用.pdf",
        "local_dir":r"D:\AI\0、Code\ZhiKu_copy\third\output"
    }
    node = NodePDFToMD()
    res = node(init_state)
    logger.info(res)