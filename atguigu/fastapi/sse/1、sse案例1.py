"""
案例1
	1、客户前端发ajax请求要发邮件并携带session_id，服务端直接回复收到，制造邮件开始
	2、服务端就开始执行backgroundtask当中造邮件的函数，造的邮件全部放在队列当中
	3、客户端想直接拿到造的邮件内容，造一个拿一个，那么客户端需要去发送订阅sse请求
	4、服务端需要写sse回复接口，流式返回，流式返回就是把一个生成器对象返回
		生成器函数当中就是从queue_dict当中获取自己session_id的队列，从队列当中一个一个yield球

	注意：每个session_id对应自己的邮件队列

"""
import time
from queue import Queue

import uvicorn
from fastapi import FastAPI, Path, BackgroundTasks, Query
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

# 后台函数 id:队列
q_dir = {}
def background(session_id):
    if session_id not in q_dir:
        q_dir[session_id] = Queue()

    q= q_dir.get(session_id)
    q.put(f"{session_id}的第一封信")
    q.put(f"{session_id}的第二封信")
    q.put(f"{session_id}的第三封信")
    q.put(f"{session_id}的第四封信")
    q.put(f"{session_id}的第五封信")
    q.put(None)

# 第一次普通请求
@app.get("/starttest/{session_id}")
def starttest(
        background_tasks: BackgroundTasks,
        session_id: str = Path(...,description="session_id"),
):
    background_tasks.add_task(background,session_id)
    return {"msg":"ok"}


# 流式输出的生成器
def sse_generate(session_id):
     while session_id not in q_dir:
         time.sleep(1)

     q = q_dir.get(session_id)
     while True:
         data = q.get()
         time.sleep(1)
         yield f"data: {data}\n\n"
         if data is None:
             break

# 第二次sse请求
@app.get("/sse")
def sse(session_id:str=Query(...,description="session_id")):
    return StreamingResponse(sse_generate(session_id),media_type="text/event-stream")


if __name__ == '__main__':
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
    )
