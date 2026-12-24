"""GraphClaw 默认能力目录 seed（首启幂等：表空才插，重启不重复）。"""
import logging
from datetime import datetime, timedelta

from shared.models.graphclaw import GraphClawSkill, GraphClawTask, GraphClawTaskRun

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

# 3 条示例自动化任务（与前端 mock 对齐）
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

# 示例自动化的执行历史（hours_ago 相对当前时间，最新在前）
DEFAULT_TASK_RUNS = {
    "每日法规快报": [
        {"status": "success", "source": "schedule", "hours_ago": 25,
         "summary": "检索到 3 条最新法规，已生成要点摘要并推送",
         "duration_ms": 8600},
        {"status": "success", "source": "schedule", "hours_ago": 49,
         "summary": "检索到 2 条最新法规，已生成要点摘要并推送",
         "duration_ms": 7900},
        {"status": "failed", "source": "schedule", "hours_ago": 73,
         "summary": "法规数据源请求超时，本次未生成摘要",
         "duration_ms": 30000},
    ],
    "周度案例追踪": [
        {"status": "success", "source": "schedule", "hours_ago": 120,
         "summary": "跟踪劳动纠纷新增判例 12 条，汇总趋势已推送",
         "duration_ms": 21400},
        {"status": "success", "source": "schedule", "hours_ago": 288,
         "summary": "跟踪劳动纠纷新增判例 9 条，汇总趋势已推送",
         "duration_ms": 19800},
    ],
    "文书模板巡检": [
        {"status": "failed", "source": "schedule", "hours_ago": 216,
         "summary": "2 个文书模板链接校验失败（请求超时），其余 4 个通过",
         "duration_ms": 15100},
        {"status": "success", "source": "schedule", "hours_ago": 936,
         "summary": "全部 6 个文书模板链接与条款引用校验通过",
         "duration_ms": 9800},
    ],
}


async def seed_graphclaw() -> tuple[int, int]:
    """表空才写默认数据；返回 (skills, tasks) 的最终条数。"""
    if await GraphClawSkill.all().count() == 0:
        for data in DEFAULT_SKILLS:
            await GraphClawSkill.create(**data)
        logger.info("GraphClaw 技能连接器已初始化 %d 条", len(DEFAULT_SKILLS))

    if await GraphClawTask.all().count() == 0:
        for data in DEFAULT_TASKS:
            await GraphClawTask.create(**data)
        logger.info("GraphClaw 自动化任务已初始化 %d 条", len(DEFAULT_TASKS))

    # 执行历史：表空时给示例自动化补上历史；用户新建的任务没有历史是正常的
    if await GraphClawTaskRun.all().count() == 0:
        now = datetime.now()
        seeded_runs = 0
        for task_name, runs in DEFAULT_TASK_RUNS.items():
            task = await GraphClawTask.filter(name=task_name).first()
            if not task:
                continue
            for run in runs:
                await GraphClawTaskRun.create(
                    task=task,
                    status=run["status"],
                    source=run.get("source", "schedule"),
                    summary=run["summary"],
                    duration_ms=run.get("duration_ms", 0),
                    executed_at=now - timedelta(hours=run.get("hours_ago", 1)),
                )
                seeded_runs += 1
        if seeded_runs:
            logger.info("GraphClaw 自动化执行历史已初始化 %d 条", seeded_runs)

    return (
        await GraphClawSkill.all().count(),
        await GraphClawTask.all().count(),
    )
