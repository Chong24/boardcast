"""FastAPI 应用入口。"""
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from api.routes import router
from config import OUTPUT_DIR, PORT

app = FastAPI(
    title="自媒体博主视频生成器",
    description="输入主题，自动生成对话体文稿 + 双声轨配音 + 竖屏视频",
    version="0.1.0",
)

# 允许前端跨域访问（开发期）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 挂载生成产物为静态资源
os.makedirs(OUTPUT_DIR, exist_ok=True)
app.mount("/api/output", StaticFiles(directory=OUTPUT_DIR), name="output")

# 注册业务路由
app.include_router(router)


@app.get("/")
def health_check() -> dict:
    return {"status": "ok", "service": "broadcast-backend", "port": PORT}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=PORT, reload=True, timeout_keep_alive=600)
