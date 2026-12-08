"""Nova 通用数字员工 = Hermes AIAgent 实例（阶段 1 接入，跑通 chat()）。

Hermes 不发布 wheel，本项目通过 `pyproject.toml` 的 editable path 依赖
（`vendor/hermes-agent`）把源码装进后端 venv，因此这里可以直接
`from run_agent import AIAgent`，不需要手工改 sys.path。

线程安全（Hermes 官方要求）：**每个线程/任务新建一个 AIAgent 实例**。
本模块不缓存实例，`ask()` 每次新建、用完立即 close。
"""
from __future__ import annotations

import logging
from typing import Any

from shared.config import settings

logger = logging.getLogger(__name__)

# Nova 的平台人设：通用数字员工，不是法律助手
DEFAULT_SYSTEM_PROMPT = (
    "你是 Hermesgx（Hermsgx）平台的通用数字员工 Nova。"
    "你负责完成用户交办的通用任务：信息查询、文本处理、代码与文件操作等。"
    "回答保持简洁、准确、可执行；不确定时明确说明，不要编造。"
)

# provider -> OpenAI 兼容端点（仅在 .env 没配 LLM_API_BASE 时兜底）
_PROVIDER_BASE_URLS = {
    "deepseek": "https://api.deepseek.com/v1",
    "openai": "https://api.openai.com/v1",
}


def _resolve_base_url() -> str:
    """项目 .env 的 LLM_API_BASE 优先；否则按 provider 取官方端点。"""
    if settings.LLM_API_BASE:
        return settings.LLM_API_BASE
    base_url = _PROVIDER_BASE_URLS.get(settings.LLM_PROVIDER)
    if not base_url:
        raise ValueError(
            f"未配置 LLM_API_BASE，且 provider={settings.LLM_PROVIDER!r} 没有内置端点"
        )
    return base_url


def create_agent(
    *,
    system_prompt: str | None = None,
    enabled_toolsets: list[str] | None = None,
    model: str | None = None,
    max_iterations: int = 10,
) -> Any:
    """按平台通用员工配置创建一个 Hermes AIAgent（调用方负责 close）。"""
    # 延迟导入：Hermes 初始化会读环境、建目录，避免拖慢 app 模块导入
    from run_agent import AIAgent

    return AIAgent(
        model=model or settings.LLM_MODEL,
        api_key=settings.LLM_API_KEY,
        base_url=_resolve_base_url(),
        quiet_mode=True,  # 官方强制：否则 CLI spinner 污染服务端日志
        ephemeral_system_prompt=system_prompt or DEFAULT_SYSTEM_PROMPT,
        enabled_toolsets=list(enabled_toolsets or []),  # 阶段 1 最小对话：不挂工具
        skip_memory=True,  # 无状态 API 端点：不读写持久记忆
        skip_context_files=True,  # 不加载 AGENTS.md
        skip_background_review=True,
        max_iterations=max_iterations,
    )


def ask(
    message: str,
    *,
    system_prompt: str | None = None,
    enabled_toolsets: list[str] | None = None,
) -> str:
    """单轮无状态对话，返回最终文本。

    阻塞调用：在 FastAPI 中请用 ``asyncio.to_thread(ask, ...)`` 包装。
    """
    agent = create_agent(
        system_prompt=system_prompt,
        enabled_toolsets=enabled_toolsets,
    )
    try:
        return agent.chat(message)
    finally:
        try:
            agent.close()
        except Exception:
            logger.warning("Nova agent close 失败（不影响本轮结果）", exc_info=True)
