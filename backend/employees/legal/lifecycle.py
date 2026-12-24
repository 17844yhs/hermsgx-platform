"""法律助手专属基础设施生命周期钩子。

平台入口（app/main.py）只调用 init_legal_infra / close_legal_infra，
不直接 import LangGraph 或法律 RAG 符号（架构边界见 PLATFORM_ROADMAP 4.5）。
"""
import asyncio
import logging
import os
import time

from employees.legal.config import legal_settings
from employees.legal.llm.checkpoint import (
    close_checkpointer,
    init_checkpointer,
    init_store,
)
from employees.legal.rag.vector_store import init_vector_store

logger = logging.getLogger("employees.legal.lifecycle")


def inject_langsmith_env() -> None:
    """LangSmith 追踪注入。

    LangChain 自动追踪检查的是 os.environ，不是 pydantic Settings，
    必须把配置值回写到环境变量，追踪才能真正生效。
    """
    if not legal_settings.LANGSMITH_TRACING:
        return
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_ENDPOINT"] = legal_settings.LANGSMITH_ENDPOINT
    os.environ["LANGCHAIN_API_KEY"] = legal_settings.LANGSMITH_API_KEY
    os.environ["LANGCHAIN_PROJECT"] = legal_settings.LANGSMITH_PROJECT


async def _prewarm_retrieval() -> None:
    """启动时预热检索链路（嵌入 + BM25 索引 + cross-encoder）+ 首次推理。

    RetrievalAgent 是懒加载单例：不预热的话，第一个请求要额外承担
    秒级~30s 的模型加载和 torch 首次推理初始化（内核自 tuning）。
    把成本移到启动阶段，服务器就绪即可全速服务。
    加载是同步 CPU 密集操作，扔线程池不阻塞事件循环；
    失败仅记日志不阻断启动——首个请求会走原懒加载路径兜底。
    """
    from employees.legal.agents.retrieval_agent import get_retrieval_agent

    t0 = time.perf_counter()
    try:
        agent = await asyncio.to_thread(get_retrieval_agent)
        # 一次端到端小检索：触发嵌入/BM25/rerank 的首次推理初始化
        await agent.retrieve("预热查询", top_k=2)
        logger.info("检索链路预热完成，耗时 %.1fs", time.perf_counter() - t0)
    except Exception:
        logger.exception("检索链路预热失败（首个请求将懒加载兜底）")


async def init_legal_infra() -> None:
    """法律专属基础设施初始化：LangSmith 注入 + 向量库 + checkpoint/store + 检索预热。"""
    inject_langsmith_env()
    await init_vector_store()
    await init_checkpointer()
    # 长期记忆 Store：复用 checkpointer 连接池，幂等建表（14.3 用户主权模式）
    await init_store()
    await _prewarm_retrieval()


async def close_legal_infra() -> None:
    """关闭法律专属资源（checkpoint/store 连接池等）。"""
    await close_checkpointer()
