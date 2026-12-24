"""架构边界静态守卫（PLATFORM_ROADMAP 4.5 / ARCHITECTURE §6）

用 AST 扫描 import，不依赖运行环境：
1. Hermes/平台路径（employees/nova.py、app/services/chat.py、shared/memory/、shared/llm/）
   不得 import langgraph / langchain / langchain_core / langgraph_postgres
2. shared/ 不得反向 import employees / app / core
3. employees/ 不得跨员工 import（legal 不 import nova，nova 不 import legal）
"""
import ast
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2]

LANGCHAIN_PREFIXES = ("langgraph", "langchain", "langchain_core", "langgraph_postgres")

HERMES_AND_PLATFORM_PATHS = [
    BACKEND_ROOT / "employees" / "nova.py",
    BACKEND_ROOT / "app" / "services" / "chat.py",
    BACKEND_ROOT / "shared" / "memory",
    BACKEND_ROOT / "shared" / "llm",
]


def _iter_py_files(path: Path):
    if path.is_file():
        yield path
    else:
        yield from sorted(path.rglob("*.py"))


def _iter_imports(path: Path):
    """返回 (lineno, module)；覆盖 import x 与 from x import y。"""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.lineno, node.module


def _matches(module: str, prefixes: tuple[str, ...]) -> bool:
    return any(module == p or module.startswith(f"{p}.") for p in prefixes)


def _violations(paths: list[Path], prefixes: tuple[str, ...]) -> list[str]:
    hits: list[str] = []
    for path in paths:
        for file in _iter_py_files(path):
            for lineno, module in _iter_imports(file):
                if _matches(module, prefixes):
                    rel = file.relative_to(BACKEND_ROOT)
                    hits.append(f"{rel}:{lineno} -> {module}")
    return hits


def test_hermes_path_has_no_langchain_or_langgraph_imports():
    """平台/Hermes 路径与 shared 通用件不得拖入 LangChain/LangGraph。"""
    assert _violations(HERMES_AND_PLATFORM_PATHS, LANGCHAIN_PREFIXES) == []


def test_shared_does_not_import_business_layers():
    """依赖单向：shared 不得反向 import employees / app / core。"""
    assert _violations([BACKEND_ROOT / "shared"], ("employees", "app", "core")) == []


def test_employees_do_not_cross_import():
    """两个员工运行时互不依赖：legal 不 import nova，nova 不 import legal。"""
    assert _violations(
        [BACKEND_ROOT / "employees" / "legal"], ("employees.nova",)
    ) == []
    assert _violations(
        [BACKEND_ROOT / "employees" / "nova.py"], ("employees.legal",)
    ) == []
