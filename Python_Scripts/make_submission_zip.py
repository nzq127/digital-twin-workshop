"""H57 提交 ZIP 打包：Python_Scripts + CAD_Models + Documentation
用法：python Python_Scripts/make_submission_zip.py
"""
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "Capstone_submission.zip"
DIRS = ["Python_Scripts", "CAD_Models", "Documentation"]

names = []
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for d in DIRS:
        for p in sorted((BASE / d).rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                z.write(p, p.relative_to(BASE))
                names.append(str(p.relative_to(BASE)))
print(f"已打包 {OUT.name}：{OUT.stat().st_size / 1024:.0f} KB，{len(names)} 个文件")