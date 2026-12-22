"""pyautocad / AutoCAD COM 导出脚本（H57 技术栈：pyautocad = AutoCAD 建模自动化 COM 接口）
连接本机 AutoCAD：打开车间 DXF → 另存 DWG → 读取图层与实体统计。
AutoCAD 未安装或 COM 不可用时明确报错，并指引改用 ezdxf 离线路径。
用法：python Python_Scripts/pyautocad_export.py
"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DXF = BASE / "CAD_Models" / "workshop.dxf"
DWG = BASE / "CAD_Models" / "workshop.dwg"


def main():
    if not DXF.exists():
        print(f"缺少源文件 {DXF.name}，先运行 Python_Scripts/generate_workshop.py")
        return 1
    try:
        import pyautocad
    except ImportError:
        print("未安装 pyautocad：pip install pyautocad pywin32")
        return 1
    try:
        acad = pyautocad.Autocad.create()
    except Exception as exc:
        print(f"无法连接 AutoCAD COM（{exc}）")
        print("离线路径兜底：ezdxf 的 generate_workshop.py / extract_layout.py 不依赖 AutoCAD。")
        return 1
    try:
        doc = acad.app.Documents.Open(str(DXF))
        doc.SaveAs(str(DWG))
        layers = [ly.Name for ly in doc.Layers]
        n_ent = 0
        for blk in doc.Blocks:
            try:
                n_ent += len(blk)
            except Exception:
                pass
        print(f"AutoCAD 已打开 {DXF.name} 并另存 {DWG.name}")
        print(f"图层 {len(layers)} 个：{', '.join(layers[:8])} ...")
        print(f"块/实体粗统计：{n_ent}")
    except Exception as exc:
        print(f"COM 操作失败：{exc}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())