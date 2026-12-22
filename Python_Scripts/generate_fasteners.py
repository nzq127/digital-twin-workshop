"""生成紧固件块库 dxf/fastener_blocks.dxf + 规格表 Output_Data/fasteners.json（项目一 / G1+G2）
演示阵列：3 种紧固件 × 5 朝向（up/down/left/right/朝图纸）
"""
import ezdxf
from pathlib import Path

from fastener_geo import (FASTENERS, ORIENTATIONS, ensure_side_block,
                          ensure_face_block, insert_fastener, write_spec_json)

BASE = Path(__file__).resolve().parent.parent


def main():
    doc = ezdxf.new("R2010", setup=True)
    doc.layers.add("TEXT", color=7)
    msp = doc.modelspace()
    for row, f in enumerate(FASTENERS):
        ensure_side_block(doc, f)
        ensure_face_block(doc, f)
        y = 160 - row * 80
        msp.add_text(f"{f['name']} {f['spec']}  {f['std']}  每箱数量:{f['qty']}",
                     dxfattribs={"layer": "TEXT", "height": 9}).set_placement((15, y + 38))
        for col, (cn, _key, _rot) in enumerate(ORIENTATIONS):
            x = 45 + col * 60
            insert_fastener(msp, doc, f["id"], cn, x, y)
            msp.add_text(cn, dxfattribs={"layer": "TEXT", "height": 6}).set_placement((x - 10, y - 30))
    out = BASE / "CAD_Models" / "fastener_blocks.dxf"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(out)
    write_spec_json(BASE / "Output_Data" / "fasteners.json")
    print(f"已生成 {out.name}（{len(FASTENERS) * 2} 个块）与 Output_Data/fasteners.json")


if __name__ == "__main__":
    main()