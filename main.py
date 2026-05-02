from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from contextlib import asynccontextmanager
from sqlalchemy.exc import OperationalError
import os

from app.database import engine, Base
from app.redis_client import redis_client
from app.middleware import RateLimitMiddleware, SecurityHeadersMiddleware
from app.routes import auth, polls, voting
from app.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        Base.metadata.create_all(bind=engine)
    except OperationalError:
        pass
    
    try:
        await redis_client.init_redis()
    except Exception:
        pass
    
    yield
    
    await redis_client.close_redis()


app = FastAPI(
    title="在线投票系统",
    description="一个功能完整的在线投票系统，支持单选/多选、实时统计、防刷票等功能",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(RateLimitMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

app.include_router(auth.router)
app.include_router(polls.router)
app.include_router(voting.router)

static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory="static"), name="static")


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": "请求参数验证失败",
            "errors": exc.errors()
        }
    )


@app.get("/", response_class=HTMLResponse)
async def root():
    html_path = os.path.join(os.path.dirname(__file__), "static", "index.html")
    if os.path.exists(html_path):
        with open(html_path, "r", encoding="utf-8") as f:
            return f.read()
    
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>在线投票系统</title>
        <style>
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                max-width: 800px;
                margin: 50px auto;
                padding: 20px;
                text-align: center;
            }
            h1 { color: #2563eb; }
            .features {
                text-align: left;
                margin-top: 30px;
                padding: 20px;
                background: #f8fafc;
                border-radius: 10px;
            }
            .features li { margin: 10px 0; }
        </style>
    </head>
    <body>
        <h1>在线投票系统 API</h1>
        <p>欢迎使用在线投票系统</p>
        <div class="features">
            <h3>功能特性：</h3>
            <ul>
                <li>✅ 投票创建与编辑</li>
                <li>✅ 单选/多选配置</li>
                <li>✅ 时效管控</li>
                <li>✅ 用户登录/游客投票</li>
                <li>✅ 权限区分（管理员/普通用户）</li>
                <li>✅ 实时数据展示（Redis）</li>
                <li>✅ 结果权限管控</li>
                <li>✅ 访问限流与安全防护</li>
                <li>✅ IP限制与防重复投票</li>
            </ul>
        </div>
        <p style="margin-top: 30px;">
            <a href="/docs" style="color: #2563eb; text-decoration: none;">查看 API 文档</a>
        </p>
    </body>
    </html>
    """


@app.get("/health")
async def health_check():
    return {"status": "ok", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
