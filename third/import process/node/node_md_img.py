# atguigu/import_process/nodes/node_md_img.py
import base64
import os
import re
import time
from collections import deque
from pathlib import Path

from langchain.chat_models import init_chat_model
from minio.deleteobjects import DeleteObject

from atguigu.config.config import LLMConfig, MinioConfig
from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.logger import logger
from atguigu.tool.minio_client_tool import get_minio_client


class NodeMDImg(NodeBase):
    """
    MarkDown图片处理节点：多模态图片理解
    """

    name = "node_md_img"

    def process(self, state: ImportGraphState):
        md_path = state.get("md_path")
        if not md_path:
            logger.error("md path can not be empty")
            raise Exception("md path can not be empty")
        md_path_obj = Path(md_path)
        if not md_path_obj.exists():
            logger.error(f"md file not exist")
            raise Exception("md file not exist")

        file_title = md_path_obj.stem
        with open(md_path_obj, "r", encoding="utf-8") as f:
            md_content = f.read()

        images_path_obj = md_path_obj.parent / "images"
        if not images_path_obj.exists():
            logger.warning(f"images file not exist")
            return {
                "md_path":md_path,
                "file_title":file_title,
                "md_content":md_content,
            }

        image_file_list = os.listdir(images_path_obj)
        # print(image_file_list)
        image_pre_post_content_list = []
        IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
        for image_file in image_file_list:
            image_file_path = images_path_obj / image_file
            image_suffix = Path(image_file).suffix.lower()
            if image_suffix not in IMAGE_EXTENSIONS:
                logger.warning("image file suffix error")
                continue
            pattern = re.compile(r"!\[.*?\]\(.*?" + re.escape(image_file) + r"\)")
            search_image = pattern.search(md_content)
            if not search_image:
                logger.warning("image file not match")
                continue
            start,end = search_image.span()
            pre_content = md_content[min(start-200,0):start]
            post_content = md_content[end:min(end+200,len(md_content))]
            image_pre_post_content_list.append({
                "pre_content":pre_content,
                "post_content":post_content,
                "image_file_path":str(image_file_path),
                "image_name":image_file
            })

        llm = init_chat_model(
            model=LLMConfig.vl_model,
            model_provider="openai",
            api_key=LLMConfig.openai_api_key,
            base_url=LLMConfig.openai_api_base,
            temperature=LLMConfig.llm_default_temperature
        )


        image_content_list = []
        for temp in image_pre_post_content_list:
            dq = deque(maxlen = 100)
            current_time = time.time()
            while dq and current_time - dq[0] > 60:
                dq.popleft()
            if len(dq) > dq.maxlen:
                wait_time = 60 - (current_time - dq[0])
                if wait_time > 0:
                    time.sleep(wait_time)
                current_time = time.time()
                while dq and current_time - dq[0] > 60:
                    dq.popleft()
            dq.append(current_time)

            with open(temp.get("image_file_path"), "rb") as f:
                base64_data = base64.b64encode(f.read()).decode("utf-8")

            messages = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{base64_data}"
                            },
                        },
                        {
                            "type": "text",
                            "text": f"""这是一张图片，图片上文部分为"{temp.get("pre_content")}"，
                                                下文部分为"{temp.get("post_content")}"，
                                                请用中文简要总结这张图片的摘要,字数在50字以内。"""
                        }
                    ],
                },
            ]

            res = llm.invoke(input = messages)
            print(res.content)
            image_content_list.append({
                "image_file_path": str(temp.get("image_file_path")),
                "image_name": temp.get("image_name"),
                "image_content":res.content
            })

        # 上传minio
        minio_client = get_minio_client()
        bucket_name = MinioConfig.minio_bucket_name
        upload_path = f"{MinioConfig.minio_img_dir} / {file_title}"
        old_upload_path = minio_client.list_objects(
            bucket_name=bucket_name,
            prefix=upload_path,
            recursive=False,
        )
        delete_object_list = [
            DeleteObject(temp.object_name)
            for temp in old_upload_path
        ]
        minio_client.remove_objects(
            bucket_name=bucket_name,
            delete_object_list=delete_object_list,
        )
        image_url_list = []
        for image_content in image_content_list:
            minio_client.fput_object(
                bucket_name=bucket_name,
                object_name=upload_path + "/" + image_content.get("image_name"),
                file_path=image_content.get("image_file_path"),
            )

            url = f"http://{MinioConfig.minio_endpoint}/{bucket_name}/{upload_path}/{image_content.get('image_name')}"

            image_url_list.append({
                **image_content,
                "url":url
            })


        for image_url in image_url_list:
            pattern = re.compile(r"!\[.*?\]\(.*?" + re.escape(image_url.get("image_name")) + r"\)")
            md_content = pattern.sub(lambda _:f"![{image_url.get("image_content")}]({image_url.get("url")})",md_content)

        new_md_path_obj = md_path_obj.parent / f"{file_title}_new.md"
        with open(new_md_path_obj,"w",encoding="utf-8") as f:
            f.write(md_content)

        return {
            "file_title":file_title,
            "md_path":str(new_md_path_obj),
            "md_content":md_content
        }

if __name__ == '__main__':
    init_state = {
        "md_path":r"D:\AI\0、Code\ZhiKu_copy\third\output\万用表RS-12的使用\万用表RS-12的使用.md"
    }
    node = NodeMDImg()
    res = node(init_state)
    logger.info(res)