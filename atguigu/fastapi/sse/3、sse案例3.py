"""
每个消息改为字典，里面有data,还有event，event可能是process处理中的消息，也可能是end结束的消息，event其实就是代表消息的事件类型
"""
from queue import Queue

import uvicorn
from fastapi import FastAPI, Body, Path, BackgroundTasks
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
q_dict = {}
def get_data(session_id):
    if session_id not in q_dict:
        q_dict[session_id] = Queue()

    q = q_dict.get(session_id)

    q.put({"event": "progress", "data": "我爱杨幂"})
    q.put({"event": "progress", "data": "我爱赵丽颖"})
    q.put({"event": "progress", "data": "我爱迪丽热巴"})
    q.put({"event": "progress", "data": "我爱刘诗诗"})
    q.put({"event": "progress", "data": "我爱柳岩"})
    q.put({"event": "final", "data": "我不爱了"})

class querybody(BaseModel):
    session_id: str = Field(...,description="session_id")
    query: str = Field(...,description="query")

@app.get("/startwork")
def startwork(
        backgroundtesks:BackgroundTasks,
        query_body: querybody=Body(...,description="query_body")
):
    session_id = query_body.session_id
    query = query_body.query
    backgroundtesks.add_task(get_data,session_id,query)
    return {"msg":"ok"}

if __name__ == '__main__':
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000
    )