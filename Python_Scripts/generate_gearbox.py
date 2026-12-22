"""齿轮箱参数化装配生成（项目二核心）
读 Output_Data/gearbox_order.json → 齿轮计算 → dxf/gearbox_asm.dxf + Output_Data/BOM.csv + Output_Data/gearbox_calc.json
装配中 INSERT 项目一的紧固件块（螺栓端面视图 ×4 + 五朝向演示条）
"""
import csv
import json
import math
from pathlib import Path

import ezdxf

from gearbox_calc import load_order, calc_train
from fastener_geo import insert_fastener

BASE = Path(__file__).resolve().parent.parent

BOLT_ID, NUT_ID, WASHER_ID = "BOLT_M8x30", "NUT_M8", "WASHER_8"


def add_rounded_rect(msp, cx, cy, length, width, radius, layer):
    x1, y1 = cx - length / 2, cy - width / 2
    x2, y2 = cx + length / 2, cy + width / 2
    r = min(radius, length / 2 - 0.1, width / 2 - 0.1)
    msp.add_line((x1 + r, y1), (x2 - r, y1), dxfattribs={"layer": layer})
    msp.add_line((x2, y1 + r), (x2, y2 - r), dxfattribs={"layer": layer})
    msp.add_line((x2 - r, y2), (x1 + r, y2), dxfattribs={"layer": layer})
    msp.add_line((x1, y2 - r), (x1, y1 + r), dxfattribs={"layer": layer})
    msp.add_arc((x2 - r, y1 + r), r, 270, 360, dxfattribs={"layer": layer})
    msp.add_arc((x2 - r, y2 - r), r, 0, 90, dxfattribs={"layer": layer})
    msp.add_arc((x1 + r, y2 - r), r, 90, 180, dxfattribs={"layer": layer})
    msp.add_arc((x1 + r, y1 + r), r, 180, 270, dxfattribs={"layer": layer})


def draw_gear(msp, cx, cy, gear, bore, keyway):
    rp, ra, rf = gear["d"] / 2, gear["da"] / 2, gear["df"] / 2
    msp.add_circle((cx, cy), rp, dxfattribs={"layer": "CENTERLINE"})
    msp.add_circle((cx, cy), ra, dxfattribs={"layer": "GEAR"})
    msp.add_circle((cx, cy), rf, dxfattribs={"layer": "GEAR_ROOT"})
    msp.add_circle((cx, cy), bore / 2, dxfattribs={"layer": "SHAFT"})
    kw, kd = keyway["width"], keyway["depth"]
    msp.add_lwpolyline([(cx - kw / 2, cy + bore / 2), (cx + kw / 2, cy + bore / 2),
                        (cx + kw / 2, cy + bore / 2 + kd), (cx - kw / 2, cy + bore / 2 + kd)],
                       close=True, dxfattribs={"layer": "SHAFT"})
    n = min(gear["z"], 20)
    for k in range(n):
        ang = 2 * math.pi * k / n
        msp.add_line((cx + rf * math.cos(ang), cy + rf * math.sin(ang)),
                     (cx + ra * math.cos(ang), cy + ra * math.sin(ang)),
                     dxfattribs={"layer": "GEAR"})


def draw_shaft(msp, y, length, bore, keyway):
    r = bore / 2
    msp.add_line((-length / 2, y - r), (length / 2, y - r), dxfattribs={"layer": "SHAFT"})
    msp.add_line((-length / 2, y + r), (length / 2, y + r), dxfattribs={"layer": "SHAFT"})
    msp.add_line((-length / 2, y - r), (-length / 2, y + r), dxfattribs={"layer": "SHAFT"})
    msp.add_line((length / 2, y - r), (length / 2, y + r), dxfattribs={"layer": "SHAFT"})
    kw, kd = keyway["width"], keyway["depth"]
    msp.add_lwpolyline([(60 - kw / 2, y + r), (60 + kw / 2, y + r),
                        (60 + kw / 2, y + r + kd), (60 - kw / 2, y + r + kd)],
                       close=True, dxfattribs={"layer": "SHAFT"})


def draw_bearing(msp, x, y, bearing):
    msp.add_circle((x, y), bearing["innerD"] / 2, dxfattribs={"layer": "BEARING"})
    msp.add_circle((x, y), bearing["outerD"] / 2, dxfattribs={"layer": "BEARING"})


def main():
    order = load_order(BASE / "Output_Data" / "gearbox_order.json")
    calc = calc_train(order)
    housing, bearing, keyway = order["housing"], order["bearing"], order["keyway"]
    L, W = housing["L"], housing["W"]
    a = calc["centerDistance"]
    qty = order["quantity"]

    doc = ezdxf.new("R2010", setup=True)
    for name, color, lt in [("HOUSING", 4, None), ("GEAR", 2, None), ("GEAR_ROOT", 3, "DASHED"),
                            ("SHAFT", 7, None), ("BEARING", 6, None), ("FASTENER", 1, None),
                            ("CENTERLINE", 8, "CENTER"), ("TEXT", 7, None)]:
        attrs = {"color": color}
        if lt:
            attrs["linetype"] = lt
        doc.layers.add(name, **attrs)
    msp = doc.modelspace()

    add_rounded_rect(msp, 0, 0, L, W, housing["cornerR"], "HOUSING")
    add_rounded_rect(msp, 0, 0, L - 2 * housing["wall"], W - 2 * housing["wall"],
                     max(housing["cornerR"] - housing["wall"], 2), "HOUSING")
    msp.add_circle((0, 0), housing["centerHole"] / 2, dxfattribs={"layer": "HOUSING"})
    for sx in (-1, 1):
        for sy in (-1, 1):
            msp.add_circle((sx * (L / 2 - 25), sy * (W / 2 - 25)),
                           housing["boltHoles"]["diameter"] / 2, dxfattribs={"layer": "HOUSING"})

    shaft_len = L + 60
    draw_shaft(msp, a / 2, shaft_len, order["bore"], keyway)
    draw_shaft(msp, -a / 2, shaft_len, order["bore"], keyway)
    draw_gear(msp, -30, a / 2, calc["pinion"], order["bore"], keyway)
    draw_gear(msp, -30, -a / 2, calc["gear"], order["bore"], keyway)
    for sx in (-1, 1):
        for sy in (-1, 1):
            draw_bearing(msp, sx * 110, sy * a / 2, bearing)

    for ang in (45, 135, 225, 315):
        bx = 32 * math.cos(math.radians(ang))
        by = 32 * math.sin(math.radians(ang))
        insert_fastener(msp, doc, BOLT_ID, "朝图纸", bx, by)

    demo_x = L / 2 + 80
    msp.add_text("紧固件五朝向演示（INSERT 块引用 · 项目一）",
                 dxfattribs={"layer": "TEXT", "height": 8}).set_placement((demo_x - 30, 120))
    for i, (cn, _key, _rot) in enumerate([("up", 0, 0), ("down", 0, 180), ("left", 0, 90),
                                          ("right", 0, 270), ("朝图纸", 0, 0)]):
        x = demo_x + i * 42
        insert_fastener(msp, doc, BOLT_ID, cn, x, 70)
        insert_fastener(msp, doc, NUT_ID, cn, x, 25)
        insert_fastener(msp, doc, WASHER_ID, cn, x, 5)
        msp.add_text(cn, dxfattribs={"layer": "TEXT", "height": 5}).set_placement((x - 8, -12))

    lines = [
        f"齿轮箱参数表（项目二 · 参数化生成） 订单号 {order['orderId']}",
        f"模数 m={order['module']}  齿数 z1={order['z1']} z2={order['z2']}  减速比 i={calc['ratio']:.1f}",
        f"中心距 a={a:.1f}  齿宽={order['faceWidth']}  孔⌀{order['bore']} 键槽{keyway['width']}×{keyway['depth']}",
        f"小齿轮 d{calc['pinion']['d']:.0f} / da{calc['pinion']['da']:.0f} / df{calc['pinion']['df']:.1f}",
        f"大齿轮 d{calc['gear']['d']:.0f} / da{calc['gear']['da']:.0f} / df{calc['gear']['df']:.1f}",
        f"箱体 {L}×{W}×{housing['H']} 壁厚{housing['wall']} 中心孔⌀{housing['centerHole']}",
    ]
    for i, line in enumerate(lines):
        msp.add_text(line, dxfattribs={"layer": "TEXT", "height": 7}).set_placement((-L / 2, 150 + i * 12))

    bom = [
        ["零件", "规格", "数量", "材料", "工艺路线", "来源"],
        ["大齿轮", f"m{order['module']} z{order['z2']} 齿宽{order['faceWidth']}", qty, "45钢", "粗车毛坯→滚齿→质检", "自制"],
        ["小齿轮轴", f"m{order['module']} z{order['z1']} 齿宽{order['faceWidth']}", qty, "45钢", "车削→滚齿→质检", "自制"],
        ["传动轴", f"⌀{order['bore']}×{shaft_len} 键槽{keyway['width']}×{keyway['depth']}", 2 * qty, "45钢", "车削→铣键槽→质检", "自制"],
        ["箱体盖", f"{L}×{W}×{housing['H']} 壁厚{housing['wall']}", qty, "HT200", "铣削→镗孔→质检", "自制"],
        ["箱体座", f"{L}×{W}×{housing['H']} 壁厚{housing['wall']}", qty, "HT200", "铣削→镗孔→质检", "自制"],
        ["滚动轴承", f"{bearing['innerD']}×{bearing['outerD']}×{bearing['width']}", bearing["count"] * qty, "GCr15", "标准件领料", "外购标准件"],
        ["六角螺栓", "M8×30 GB/T 5783", order["fasteners"]["qty"]["bolt"] * qty, "钢 8.8级", "标准件领料", "外购标准件"],
        ["六角螺母", "M8 GB/T 6170", order["fasteners"]["qty"]["nut"] * qty, "钢 8级", "标准件领料", "外购标准件"],
        ["平垫圈", "8 GB/T 97.1", order["fasteners"]["qty"]["washer"] * qty, "钢", "标准件领料", "外购标准件"],
    ]
    bom_path = BASE / "Output_Data" / "BOM.csv"
    with open(bom_path, "w", newline="", encoding="utf-8") as fh:
        csv.writer(fh).writerows(bom)

    calc_path = BASE / "Output_Data" / "gearbox_calc.json"
    calc_path.write_text(json.dumps({**calc, "bomRows": len(bom) - 1}, ensure_ascii=False, indent=2), encoding="utf-8")

    out = BASE / "CAD_Models" / "gearbox_asm.dxf"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(out)
    print(f"已生成 {out.name}（{i + 1} 个朝向演示）、Output_Data/BOM.csv（{len(bom) - 1} 行）、Output_Data/gearbox_calc.json")


if __name__ == "__main__":
    main()