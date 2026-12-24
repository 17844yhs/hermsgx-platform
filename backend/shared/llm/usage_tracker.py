"""Token 成本计量 — 平台通用件（无 langchain 依赖）

- trace_id_var：请求级 traceId ContextVar（ASGI 中间件 set → 业务/回调 get）
- RequestUsage / usage_var：请求级 token 累计器（SSE 结束时随 usage 事件发给前端）
- MODEL_PRICING / _estimate_cost：按元/百万 token 估算成本（可观测性，不做计费）

LangChain 回调适配（TokenUsageHandler，继承 langchain_core.BaseCallbackHandler）
属于法律助手专属件，见 employees/legal/llm/usage_tracker.py。
"""
# Python 3.7+ 内置，用于在异步任务中传递上下文变量（类似 threading.local 的异步版本-协程传递）。
from contextvars import ContextVar

# traceId 桥接：ASGI中间件 set → FastAPI 请求链里的回调/日志 get
trace_id_var: ContextVar[str | None] = ContextVar("trace_id", default=None)


class RequestUsage:
    """请求级 token 累计器：一次请求内所有 LLM 调用（意图/澄清/问答/元数据）自动归集"""
    # __slots__ 限制实例属性，节省内存。
    __slots__ = ("input_tokens", "output_tokens", "calls")

    def __init__(self):
        self.input_tokens = 0
        self.output_tokens = 0
        self.calls = 0

    def add(self, input_tokens: int, output_tokens: int) -> None:
        self.input_tokens += input_tokens
        self.output_tokens += output_tokens
        self.calls += 1

    def to_dict(self) -> dict:
        return {
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.input_tokens + self.output_tokens,
            "calls": self.calls,
        }


usage_var: ContextVar[RequestUsage | None] = ContextVar("request_usage", default=None)

# 元/百万 token（官网牌价，估算用）；未收录模型 cost 显示为 "-"
MODEL_PRICING: dict[str, dict[str, float]] = {
    "deepseek-chat": {"input": 2.0, "output": 8.0},
    "deepseek-v4-flash": {"input": 1.0, "output": 4.0},
}


def _estimate_cost(model: str, input_tokens: int, output_tokens: int) -> str:
    price = MODEL_PRICING.get(model)
    if not price:
        return "-"
    cost = (input_tokens * price["input"] + output_tokens * price["output"]) / 1_000_000
    return f"¥{cost:.4f}"
