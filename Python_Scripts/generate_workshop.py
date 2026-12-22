"""生成车间布局 dxf/workshop.dxf（G1 产出）：分区、设备障碍、航点、参观路线"""
import ezdxf
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

ZONES = [
    ("warehouse", "原料库", (20, 240, 160, 380)),
    ("cnc", "CNC加工区", (200, 240, 400, 380)),
    ("assembly", "装配区", (440, 240, 580, 380)),
    ("finished", "成品库", (20, 40, 160, 180)),
    ("charging", "充电桩", (440, 40, 580, 180)),
]

OBSTACLES = [
    (30, 250, 60, 370), (70, 250, 100, 370), (110, 250, 140, 370),
    (210, 250, 260, 300), (280, 250, 330, 300), (210, 320, 260, 370),
    (280, 320, 330, 370), (350, 250, 390, 290),
    (450, 250, 500, 290), (520, 250, 570, 290),
    (30, 50, 60, 170), (70, 50, 100, 170), (110, 50, 140, 170),
    (450, 50, 470, 90), (490, 50, 510, 90), (530, 50, 550, 90),
]

WAYPOINTS = [
    ("home", "出发点", (300, 200)),
    ("warehouse_pick", "取料点", (80, 215)),
    ("cnc_load", "上料点", (300, 215)),
    ("assembly", "合装点", (510, 215)),
    ("finished_store", "入库点", (250, 110)),
    ("charging", "充电点", (510, 130)),
]

JOURNEY = ["warehouse_pick", "cnc_load", "assembly", "finished_store", "charging"]


def rect(msp, x1, y1, x2, y2, layer):
    return msp.add_lwpolyline([(x1, y1), (x2, y1), (x2, y2), (x1, y2)],
                              close=True, dxfattribs={"layer": layer})


def main():
    doc = ezdxf.new("R2010", setup=True)
    doc.layers.add("BORDER", color=7)
    doc.layers.add("OBSTACLE", color=8)
    doc.layers.add("JOURNEY", color=4)
    doc.layers.add("TEXT", color=7)
    for key, _label, _rect in ZONES:
        doc.layers.add(f"ZONE_{key}", color=3)
    for key, _label, _pos in WAYPOINTS:
        doc.layers.add(f"WAYPOINT_{key}", color=1)
    msp = doc.modelspace()

    rect(msp, 0, 0, 600, 400, "BORDER")
    for key, label, (x1, y1, x2, y2) in ZONES:
        rect(msp, x1, y1, x2, y2, f"ZONE_{key}")
        msp.add_text(label, dxfattribs={"layer": "TEXT", "height": 10}).set_placement((x1 + 5, y2 - 16))
    for x1, y1, x2, y2 in OBSTACLES:
        rect(msp, x1, y1, x2, y2, "OBSTACLE")
    wp_map = {}
    for key, label, (x, y) in WAYPOINTS:
        wp_map[key] = (x, y)
        msp.add_circle((x, y), 4, dxfattribs={"layer": f"WAYPOINT_{key}"})
        msp.add_text(label, dxfattribs={"layer": "TEXT", "height": 7}).set_placement((x + 6, y + 6))
    msp.add_lwpolyline([wp_map[k] for k in JOURNEY], dxfattribs={"layer": "JOURNEY"})

    out = BASE / "CAD_Models" / "workshop.dxf"
    out.parent.mkdir(parents=True, exist_ok=True)
    doc.saveas(out)
    print(f"已生成 {out.name}：{len(ZONES)} 分区 / {len(OBSTACLES)} 障碍 / {len(WAYPOINTS)} 航点")


if __name__ == "__main__":
    main()