
import pathlib
import shutil
import uuid
from datetime import datetime

import uvicorn
from fastapi import FastAPI, Path, Query, Body, Depends, UploadFile, File
from minio.deleteobjects import DeleteObject
from pydantic import BaseModel, Field
from starlette.requests import Request

from atguigu.config.config import MinioConfig
from atguigu.tool.minio_client_tool import get_minio_client

app = FastAPI(
    title="fastapi",
    description="this is a test fastapi",
    version="0.0.1",
)

# 路径请求
@app.get("/userpath/{id}/{name}")
def userpath(
        id: int=Path(...,description="user id"),
        name: str=Path(...,description="user name")
):
    return {"id": id, "name": name}

# 查询请求
@app.get("/userquery")
def userquery(
        id: int=Query(...,description="user id"),
        name: str=Query(...,description="user name")
):
    return {"id": id, "name": name}

# 请求体
class User(BaseModel):
    id: int=Field(...,description="user id")
    name: str=Field(...,description="user name")

@app.post("/userpost")
def userpost(
    user: User=Body(...,description="user id")
):
    # return {"id": user.id, "name": user.name}
    return user

# 综合请求第一种
class User(BaseModel):
    username: str=Field(...,description="user name"),
    userid: int=Field(...,description="user id")


@app.post("/userall/{id}")
def userall(
        id: int = Path(...,description="user id"),
        name: str=Query(...,description="user name"),
        age: int=Query(...,description="user age"),
        user: User=Body(...,description="body")
):
    return {"id": id, "name": name, "age": age, "user": user}

# 综合请求第二种
class User(BaseModel):
    username: str=Field(...,description="user name"),
    userid: int=Field(...,description="user id")

class com_user:
    def __init__(self,id,name,age):
        self.id = id
        self.name = name
        self.age = age

@app.post("/userall2/{id}")
def userall(
        comuser: com_user=Depends(com_user),
        user: User=Body(...,description="body")
):
    return {"id": comuser.id, "name": comuser.name, "age": comuser.age, "user": user}

# 请求头
@app.get("/postheader")
def postheader(
        request: Request,
):
    print(request.headers.get("token"))
    print(request.headers.get("host"))
    return {"msg":"ok"}

# 请求文件
@app.post("/postfile")
def get_file(
        file:UploadFile=File(...,description="file"),
):
    image_dir = pathlib.Path(__file__).parent / "image"
    if not image_dir.exists():
        image_dir.mkdir(parents=True,exist_ok=True)
    image_content = file.file
    image_name =str(uuid.uuid4())[:9] + file.filename
    image_path = image_dir / image_name
    with open(image_path,"wb") as f:
        shutil.copyfileobj(image_content,f,1024*1024)

    # 上传到minio
    minio_client = get_minio_client()
    minio_path = f"{MinioConfig.minio_img_dir} / {datetime.now().strftime('%Y%m%d')} / image"
    old_minio_client=minio_client.list_objects(
        bucket_name=MinioConfig.minio_bucket_name,
        prefix=minio_path,
        recursive=True,
    )

    delete_object_list=[DeleteObject(item.object_name) for item in old_minio_client]
    minio_client.remove_objects(
        bucket_name=MinioConfig.minio_bucket_name,
        delete_object_list=delete_object_list
    )
    minio_client.fput_object(
        bucket_name=MinioConfig.minio_bucket_name,
        object_name=minio_path + "/" + image_name,
        file_path=image_path,
    )

    url = f"http://{MinioConfig.minio_endpoint}/{MinioConfig.minio_bucket_name}/{minio_path}/{image_name}"


    return {"msg":"ok","url":url}






if __name__ == '__main__':
    uvicorn.run(
        app=app,
        host="0.0.0.0",
        port=8000,
    )
