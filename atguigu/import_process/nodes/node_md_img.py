# atguigu/import_process/nodes/node_md_img.py
import base64
import json
import os
import re
import time
from collections import deque
from datetime import datetime
from pathlib import Path

from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.prompts import prompt
from minio import Minio
from minio.deleteobjects import DeleteObject
from openai import api_key

from atguigu.config.config import LLMConfig, MinioConfig
from atguigu.import_process.base import NodeBase
from atguigu.import_process.state import ImportGraphState
from atguigu.tool.json_format_tool import json_format
from atguigu.tool.logger import logger
from atguigu.tool.minio_client_tool import get_minio_client


class NodeMDImg(NodeBase):
    """
    MarkDown图片处理节点：多模态图片理解
    """
    name = "node_md_img"

    def process(self, state: ImportGraphState):
        # print(time.time())
        # todo 一、 获取初始化数据，拿到md的内容
        md_content, md_path_obj = self.get_md_content(state)

        #根据文件获取图片的目录路径
        image_dir_path_obj = md_path_obj.parent / "images"
        if not image_dir_path_obj.exists():
            logger.warning("md文件当中没有图片")
            return {
                "md_content": md_content,
            }

        #需要把目录当中的所有文件名字获取到放入一个列表,包含目录
        image_names = os.listdir(image_dir_path_obj)
        if not image_names:
            logger.warning("md文件当中没有图片")
            return {
                "md_content": md_content,
            }

        # todo 二、循环遍历拿到每张图片的名字，根据这个图片的名字从内容当中根据正则匹配，找到图片的位置
        image_with_context_list = self.get_image_with_context_list(image_dir_path_obj, image_names, md_content)

        # todo 三、根据第二步生成的上下文和图片内容让大模型总结每个图片的摘要，并整理字典暂存到列表
        image_with_summary_list = self.get_image_with_summary_list(image_with_context_list)

        # todo 四、通过minio生成url 1、幂等性删除  2、上传拼接url整理字典暂存到列表
        image_with_summary_url_list = self.get_image_with_summary_url_list(image_with_summary_list, md_path_obj)

        print(json_format(image_with_context_list))

        # todo 五、把生成好的摘要和url替换到内容当中
        new_md_path_obj,md_content = self.replace_md_content(image_with_summary_url_list, md_content, md_path_obj)

        return {
            "md_content": md_content,
            "md_path":str(new_md_path_obj)
        }


    def replace_md_content(self, image_with_summary_url_list, md_content: str | Path, md_path_obj: str):
        for image_with_summary_url in image_with_summary_url_list:
            pattern = re.compile(r"!\[.*?\]\(.*?" + re.escape(image_with_summary_url["image_name"]) + r"\)")
            # md_content = pattern.sub(f"![{image_with_summary_url.get("summary")}]({image_with_summary_url.get("url")})",md_content)
            md_content = pattern.sub(
                lambda _: f"![{image_with_summary_url.get("summary")}]({image_with_summary_url.get("url")})",
                md_content)


        new_md_path_obj = md_path_obj.parent / f"{md_path_obj.stem}_new.md"
        with open(new_md_path_obj, "w", encoding="utf-8") as f:
            f.write(md_content)

        return new_md_path_obj,md_content

    def get_image_with_summary_url_list(self, image_with_summary_list, md_path_obj: str):
        # 先准备幂等性删除
        # 准备上传的目录 不包括桶
        image_with_summary_url_list = []

        upload_dir = f"{MinioConfig.minio_img_dir}/{datetime.now().strftime('%Y%m%d')}/{md_path_obj.stem}"
        minio_client = get_minio_client()
        # 找到老文件的列表，找到这些老文件对象的列表，然后再传给下面remove_objects
        old_file_generator = minio_client.list_objects(
            bucket_name=MinioConfig.minio_bucket_name,
            prefix=upload_dir,
            recursive=True
        )
        delete_object_list = [DeleteObject(item.object_name) for item in old_file_generator]

        # 真正的删除
        errors = minio_client.remove_objects(
            bucket_name=MinioConfig.minio_bucket_name,
            delete_object_list=delete_object_list  # 删除的老文件对象列表
        )
        # print(errors)
        for error in errors:
            logger.warning("error occurred when deleting object", error)

        for image_with_summary in image_with_summary_list:
            # 上传图片到minio,但是我们在上传minio之前都需要先把图片做幂等性删除
            minio_client.fput_object(
                bucket_name=MinioConfig.minio_bucket_name,
                object_name=upload_dir + "/" + image_with_summary.get("image_name"),  # 目录名拼接文件名 不包含桶
                file_path=image_with_summary.get("image_path"),
            )

            # url = minio_client.get_presigned_url(
            #     method="GET",
            #     bucket_name=MinioConfig.minio_bucket_name,
            #     object_name=upload_dir + image_with_summary.get("image_name"),
            # )
            # print(url)

            url = (f"http://"
                   f"{MinioConfig.minio_endpoint}"
                   f"/{MinioConfig.minio_bucket_name}"
                   f"/{upload_dir}"
                   f"/{image_with_summary.get("image_name")}")

            image_with_summary_url_list.append({
                **image_with_summary,
                "url": url
            })
        return image_with_summary_url_list

    def get_image_with_summary_list(self, image_with_context_list):
        # 初始化大模型对象
        llm = init_chat_model(
            model=LLMConfig.vl_model,
            model_provider="openai",
            api_key=LLMConfig.openai_api_key,
            base_url=LLMConfig.openai_api_base,
            temperature=LLMConfig.llm_default_temperature
        )

        dq = deque(maxlen=30)
        image_with_summary_list = []
        for image_with_context in image_with_context_list:
            # 其实如果什么都不考虑，我们就可以拿到图片的上下文和根据路径拿到图片的内容直接交给模型去总结摘要
            # 但是，尤其是视觉模型，有频率限定，不能直接调用大模型（本质是发请求）
            # 我们设计一个双端队列，这个队列的长度我们规定为1分钟的最大频率，一般是官方推荐的80%
            # 这个队列里面存储的是每个图片调用大模型的时间，如果时间能够存入队列，代表可以调大模型
            # 每个时间存入之后，代表一个图片能够调用大模型，在队列当中必须待够1分钟
            # 如果超出队列长度，里面没人出队（还没待够1分钟），那么这个最新的人就得等待，我们计算第一个人到期的时间
            current_time = time.time()
            # 盲清 把队列当中到期的全部清一波
            while dq and current_time - dq[0] > 60:
                dq.popleft()

            if len(dq) >= dq.maxlen:
                # 满了就得等
                need_wait_time = 60 - (current_time - dq[0])
                if need_wait_time > 0:
                    time.sleep(need_wait_time)

                current_time = time.time()
                while dq and current_time - dq[0] > 60:
                    dq.popleft()

            dq.append(current_time)

            # 这里就是调用大模型行的代码
            # 提示词消息要看官网

            # 对图片进行base64处理

            with open(image_with_context.get("image_path"), "rb") as f:
                base64_data = base64.b64encode(f.read()).decode("utf-8")
            messages = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                # 我们要把图片传递给大模型：1、可以传递网络路径 2、可以传递编码后的图片内容（base64编码）
                                "url": f"data:image/jpeg;base64,{base64_data}"
                            },
                        },
                        {
                            "type": "text",
                            "text": f"""这是一张图片，图片上文部分为"{image_with_context.get("pre_text")}"，
                                     下文部分为"{image_with_context.get("post_text")}"，
                                     请用中文简要总结这张图片的摘要,字数在50字以内。"""
                        }
                    ],
                },
            ]

            res = llm.invoke(input=messages)
            # print(res.content)
            image_with_summary_list.append({
                "image_name": image_with_context.get("image_name"),
                "image_path": str(image_with_context.get("image_path")),
                "summary": res.content
            })
        return image_with_summary_list

        print(json.dumps(image_with_summary_list, ensure_ascii=False, indent=4))

    def get_image_with_context_list(self, image_dir_path_obj, image_names: list[str] | list[bytes], md_content: Path):
        # 接着拿到图片的上下文，处理过程当中也有一些小的细节判断
        IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
        image_with_context_list = []  # 暂存找到上下文的字典
        for image_name in image_names:
            image_path_obj = image_dir_path_obj / image_name
            suffix = image_path_obj.suffix.lower()
            if not suffix in IMAGE_EXTENSIONS:
                logger.warning("md文件不能引用这种文件")
                continue

            # 正则的两种用法 1、编译正则对象（适用于后期正则不变）  2、re去使用（适用于正则不确定）
            # pattern1 = re.compile(r"!\[.*?\]\(.*?" + re.escape(image_name) + r"\)")
            # pattern2 = r"!\[.*?\]\(.*?" + re.escape(image_name) + r"\)"
            # pattern3= r"!\[.*?\]\(.*?" + re.escape(image_name) + r"\)"
            # pattern1.search(md_content)
            # re.search(pattern3, md_content)

            pattern = re.compile(r"!\[.*?\]\(.*?" + re.escape(image_name) + r"\)")
            match = pattern.search(md_content)  # search 查找第一个符合正则的就结束
            # print(match)
            if not match:
                logger.warning("内容没有引用这个图片")
                continue

            start, end = match.span()  # 获取到匹配的图片在内容当中的位置
            pre_text = md_content[max(start - 100, 0):start]
            post_text = md_content[end:min(end + 100, len(md_content))]

            image_with_context_list.append({
                "image_name": image_name,
                "image_path": str(image_path_obj),
                "pre_text": pre_text,
                "post_text": post_text,
            })
        # print(json.dumps(image_with_context_list, ensure_ascii=False, indent=4))
        return image_with_context_list

    def get_md_content(self, state: ImportGraphState) -> tuple[Path, str]:
        md_path = state.get("md_path")
        if not md_path:
            logger.error("路径不能为空")
            raise Exception("路径不能为空")

        md_path_obj = Path(md_path)
        if not md_path_obj.exists():
            logger.error("文件找不到")
            raise Exception("文件找不到")

        with open(md_path_obj, "r", encoding="utf-8") as f:
            md_content = f.read()
        return md_content, md_path_obj


if __name__ == '__main__':
    node = NodeMDImg()
    init_state = {
        "md_path":r"D:\output\hak180产品安全手册\hak180产品安全手册.md"
    }

    result = node(init_state)
    logger.info(result)


