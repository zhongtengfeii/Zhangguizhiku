"""
目标：后端先接收查询请求，后台处理，SSE 推送处理结果

案例2 使用post请求加异步操作
	1、前端发请求传递一个query，再传递一个session_id  两个参数到后端进行请求体接收
	2、后端写一个接口获取这两个参数，并返回给前端收到的消息，并启动task造消息
	3、前端订阅sse请求
	4、服务端需要写sse回复接口，从task当中获取自己的队列，从队列当中一个一个yield答案
"""
import time
from asyncio import Queue

import uvicorn
from fastapi import FastAPI, Body, BackgroundTasks, Query
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware
from starlette.responses import StreamingResponse

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


q_dict= {}
async def make_data(session_id,query):
    if session_id not in q_dict:
        q_dict[session_id] = Queue()
    q = q_dict.get(session_id)
    await q.put("我")
    await q.put("爱")
    await q.put("杨")
    await q.put("幂")
    await q.put(None)


class body_num(BaseModel):
    session_id: str=Field(...,description="session_id")
    query: str=Field(...,description="query")

@app.post("/startwork")
def startwork(
        backgroundtasks: BackgroundTasks,
        bodynum: body_num=Body(...,description="body")
):
    session_id = bodynum.session_id
    query=bodynum.query
    backgroundtasks.add_task(make_data,session_id,query)
    return {"msg","ok"}


async def sse_generate(session_id):
    while session_id not in q_dict:
        time.sleep(1)

    q = q_dict.get(session_id)
    while True:
        data = await q.get()
        time.sleep(1)
        yield f"data: {data}\n\n"
        if data is None:
            break

@app.get("/sse")
def sse(session_id:str=Query(...,description="session_id")):
    return StreamingResponse(sse_generate(session_id),media_type="text/event-stream")


if __name__ == '__main__':
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
    )