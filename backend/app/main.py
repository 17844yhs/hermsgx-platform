"""FastAPI 应用主入口"""
import sys
import asyncio
import logging
from contextlib import asynccontextmanager

from shared.config import settings

# uvicorn 只配置自己的 logger，root logger 需要这里兜底，
# 否则 app.* 的业务日志（如全局异常处理器的堆栈日志）不会输出
logging.basicConfig(level=logging.INFO)


# Windows 上 psycopg（AsyncPostgresSaver）的 async 模式需要 SelectorEventLoop。
# uvicorn 0.49.0 的 get_loop_factory() 存在 bug：它调用 factory 函数后直接返回
# 事件循环对象，而不是返回 factory 函数本身。asyncio_run() 期望 loop_factory 是
# 可调用对象，导致 TypeError。修复方案：设置 SelectorEventLoop 策略，并让
# get_loop_factory() 返回 None，这样 asyncio.Runner 会使用 new_event_loop()
# 创建事件循环，而 new_event_loop() 会遵循全局的 event_loop_policy。
if sys.platform == "win32":
    try:
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        from uvicorn.config import Config
        Config.get_loop_factory = lambda self: None
    except ImportError:
        pass


from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from shared.db.database import init_db,close_db
from employees.legal.lifecycle import init_legal_infra, close_legal_infra
from shared.cache.redis_cache import ping_cache, close_cache
from shared.exceptions.handlers import register_exception_handlers, TraceIdMiddleware

logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(app:FastAPI):
    """应用生命周期：启动时连数据库，关闭时断开"""
    # 安全哨兵：生产环境默认密钥已在 Settings 校验中拒绝启动（config._security_sentinel）；
    # DEBUG 模式放行默认密钥便于本地联调，但仍打警告提醒
    if settings.SECRET_KEY == "secret-key":
        logger.warning(
            "SECRET_KEY 仍为默认值 'secret-key'——JWT 可被任意伪造！"
            "请在 .env 中配置强随机密钥（openssl rand -hex 32）"
        )
    await init_db()
    # GraphClaw 默认能力目录（幂等：表空才插，重启不重复）
    from app.services.graphclaw import seed_graphclaw
    skill_count, task_count = await seed_graphclaw()
    logger.info(
        "GraphClaw 能力目录初始化完成：skills=%d, tasks=%d", skill_count, task_count
    )
    # 缓存探测仅做观测日志：不可达时缓存层自动熔断降级，业务零感知
    if await ping_cache():
        logger.info("Redis 缓存已连接（意图/检索缓存生效）")
    else:
        logger.warning("Redis 不可达或缓存未启用，缓存自动降级直连")
    # 法律专属基础设施（向量库/checkpoint/store/LangSmith/检索预热）收归 legal 钩子
    await init_legal_infra()
    yield
    await close_db()
    await close_legal_infra()
    await close_cache()

app = FastAPI(
    title="LegalMind API",
    description="智能法律咨询系统 API",
    version="1.0.0",
    lifespan=lifespan
)

# 跨域配置：来源白名单来自配置（生产用 CORS_ORIGINS 环境变量收敛到部署域名）；
# 方法/头按实际需要显式列举，不用 "*"（13.5 安全加固）
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# 全局异常处理：所有错误响应统一走 RFC 9457 Problem Details 格式
register_exception_handlers(app)
# traceId 中间件：每个请求生成/透传排查 ID，响应头与错误体都会携带
app.add_middleware(TraceIdMiddleware)

from app.api import auth, chat, employees, graphclaw
from app.api import memory as platform_memory
from employees.legal.api import cases, documents
from employees.legal.api import memory as legal_memory

# API 版本化前缀：未来不兼容变更可并存 /api/v2，旧客户端不受影响
API_V1_PREFIX = "/api/v1"
app.include_router(auth.router, prefix=f"{API_V1_PREFIX}/auth", tags=["认证"])
app.include_router(employees.router, prefix=f"{API_V1_PREFIX}/employees", tags=["员工"])
app.include_router(chat.router, prefix=f"{API_V1_PREFIX}/chat", tags=["聊天"])
app.include_router(documents.router, prefix=f"{API_V1_PREFIX}/documents", tags=["文书"])
app.include_router(cases.router, prefix=f"{API_V1_PREFIX}/cases", tags=["案例"])
# 记忆中心（工作台数字员工：员工记忆/短期记忆/租户记忆）
app.include_router(platform_memory.router, prefix=f"{API_V1_PREFIX}/memory", tags=["记忆"])
# 法律员工「我的背景」：独立旧单层记忆（/memory 与 /memory/{key}）
app.include_router(legal_memory.router, prefix=f"{API_V1_PREFIX}/memory", tags=["法律-我的背景"])
app.include_router(
    graphclaw.router, prefix=f"{API_V1_PREFIX}/graphclaw", tags=["GraphClaw"]
)


@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": "1.0.0"}

'''
uv run uvicorn app.main:app --port 8000
'''
