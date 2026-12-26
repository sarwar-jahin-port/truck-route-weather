import ast
import sys
from pathlib import Path

import planner.domain


def test_domain_code_uses_only_itself_and_the_standard_library() -> None:
    files = list(Path(planner.domain.__path__[0]).glob("*.py"))
    assert files

    for file in files:
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            modules: list[str] = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
            for module in modules:
                allowed = module.startswith("planner.domain") or (
                    module.split(".")[0] in sys.stdlib_module_names
                )
                assert allowed, f"{file.name} imports {module}"
