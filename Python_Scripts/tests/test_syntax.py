"""防线1：语法 — 编译所有 Python 脚本"""
import py_compile
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
files = sorted(set((BASE / "Python_Scripts").glob("*.py")) | set((BASE / "Python_Scripts" / "tests").glob("*.py")))
failed = []
for f in files:
    try:
        py_compile.compile(str(f), doraise=True)
        print(f"  OK  {f.relative_to(BASE)}")
    except py_compile.PyCompileError as exc:
        failed.append(str(f))
        print(f"  FAIL {f.relative_to(BASE)}: {exc}")
print(f"语法防线：{len(files) - len(failed)}/{len(files)} 通过")
sys.exit(1 if failed else 0)