"""法律助手专属配置（LangSmith 追踪）。平台通用配置仍在 shared/config.py。"""
from pydantic_settings import BaseSettings


class LegalSettings(BaseSettings):
    # LangSmith 追踪（法律专属观测，随 legal 生命周期钩子注入环境变量）
    LANGSMITH_TRACING: bool = True
    LANGSMITH_ENDPOINT: str = "https://api.smith.langchain.com"
    LANGSMITH_API_KEY: str = ""
    LANGSMITH_PROJECT: str = "legal"

    class Config:
        env_file = ".env"
        case_sensitive = True
        extra = "ignore"


legal_settings = LegalSettings()
