"""兼容层：聊天模型已迁至 shared.models.chat（平台通用）。

保留此模块仅用于兼容旧导入路径；新代码请直接 import shared.models.chat。
"""
from shared.models.chat import ChatMessageRecord, ChatSession

__all__ = ["ChatSession", "ChatMessageRecord"]
