import uvicorn
from fastapi import FastAPI

app = FastAPI(
    title="fastapi",
    description="this is a test fastapi",
    version="0.0.1",
)

@app.get("/")
def fastapi_test():
    return {"msg":"ok"}

if __name__ == '__main__':
    uvicorn.run(
        app=app,
        host="0.0.0.0",
        port=8000,
    )


