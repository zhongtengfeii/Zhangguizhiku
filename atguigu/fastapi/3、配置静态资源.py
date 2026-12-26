from pathlib import Path

from fastapi import FastAPI
from starlette.staticfiles import StaticFiles

app = FastAPI(
    title="这个是测试的接口",
    version="0.0.1",
    description="这些接口就是来测试fastapi简单入门"
) #创建的fastapi应用对象，这些参数都是为了在接口文档上可以看到

BASE_DIR = Path(__file__).parent
static_dir = BASE_DIR / "static"
#以后发请求如果路径是以/static开头，那么就去找static目录当中的资源
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")



if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)