"""GraphClaw 默认能力目录 seed（首启幂等：表空才插，重启不重复）。"""
import logging

from shared.models.graphclaw import GraphClawSkill, GraphClawTask

logger = logging.getLogger("app.services.graphclaw")

# 与前端 GraphClaw.vue 原有 mock 对齐（8 条技能连接器）
DEFAULT_SKILLS = [
    {"name": "文档生成 Skill", "type": "Skill", "scope": None,
     "desc": "按模板产出结构化 Word/PDF 文书", "enabled": False},
    {"name": "法律检索 MCP", "type": "MCP", "scope": "local",
     "desc": "连接 LegalMind 知识库，支持法条与案例检索", "enabled": True},
    {"name": "本地文件 MCP", "type": "MCP", "scope": "local",
     "desc": "读写本地工作区文件，供 RAG 检索与文书生成取材", "enabled": False},
    {"name": "邮件通知 MCP", "type": "MCP", "scope": "remote",
     "desc": "任务完成后向指定邮箱推送结果摘要", "enabled": False},
    {"name": "网页搜索", "type": "Tool", "scope": "remote",
     "desc": "实时联网检索，获取最新资讯与政策动态", "enabled": True},
    {"name": "代码解释器", "type": "Plugin", "scope": None,
     "desc": "沙箱执行 Python，用于数据统计与文件处理", "enabled": False},
    {"name": "图表生成", "type": "Plugin", "scope": None,
     "desc": "将数据渲染为可视化图表（折线/柱状/饼图）", "enabled": False},
    {"name": "OCR 识别", "type": "Plugin", "scope": None,
     "desc": "扫描件与图片中的文字提取，支持表格还原", "enabled": False},
]

# 3 条示例定时任务（与前端 mock 对齐）
DEFAULT_TASKS = [
    {"name": "每日法规快报", "schedule": "每天 09:00",
     "instruction": "检索最新发布的法律法规并生成 3 条要点摘要",
     "enabled": True, "next_run": "明天 09:00", "last_result": "success"},
    {"name": "周度案例追踪", "schedule": "每周一 08:30",
     "instruction": "跟踪劳动纠纷领域新增判例，汇总趋势",
     "enabled": True, "next_run": "下周一 08:30", "last_result": "pending"},
    {"name": "文书模板巡检", "schedule": "每月 1 日",
     "instruction": "校验文书模板链接与条款引用有效性",
     "enabled": False, "next_run": "—", "last_result": "failed"},
]


async def seed_graphclaw() -> tuple[int, int]:
    """表空才写默认数据；返回 (skills, tasks) 的最终条数。"""
    if await GraphClawSkill.all().count() == 0:
        for data in DEFAULT_SKILLS:
            await GraphClawSkill.create(**data)
        logger.info("GraphClaw 技能连接器已初始化 %d 条", len(DEFAULT_SKILLS))

    if await GraphClawTask.all().count() == 0:
        for data in DEFAULT_TASKS:
            await GraphClawTask.create(**data)
        logger.info("GraphClaw 定时任务已初始化 %d 条", len(DEFAULT_TASKS))

    return (
        await GraphClawSkill.all().count(),
        await GraphClawTask.all().count(),
    )
