"""紧固件几何构建模块（项目一核心）
螺栓/螺母/垫圈 × 五朝向：up/down/left/right 用 INSERT 旋转实现，朝图纸用端面视图块。
侧视图局部坐标：轴线沿 +Y（指向"上"），头部/底面在原点附近。
"""
import json
import math
from pathlib import Path

FASTENERS = [
    {"id": "BOLT_M8x30", "name": "六角螺栓", "spec": "M8x30", "std": "GB/T 5783",
     "threadD": 8.0, "length": 30.0, "headWidth": 13.0, "headHeight": 5.3, "qty": 4},
    {"id": "NUT_M8", "name": "六角螺母", "spec": "M8", "std": "GB/T 6170",
     "threadD": 8.0, "acrossFlats": 13.0, "height": 6.8, "qty": 4},
    {"id": "WASHER_8", "name": "平垫圈", "spec": "8", "std": "GB/T 97.1",
     "innerD": 8.4, "outerD": 16.0, "thickness": 1.6, "qty": 8},
]

ORIENTATIONS = [("up", "UP", 0), ("down", "DOWN", 180), ("left", "LEFT", 90),
                ("right", "RIGHT", 270), ("朝图纸", "FACE", 0)]

ROTATIONS = {"up": 0, "down": 180, "left": 90, "right": 270, "朝图纸": 0}


def _by_id(fid):
    for f in FASTENERS:
        if f["id"] == fid:
            return f
    raise KeyError(fid)


def _hex_points(cx, cy, across_flats):
    radius = across_flats / math.sqrt(3.0)
    return [(cx + radius * math.cos(math.radians(30 + 60 * k)),
             cy + radius * math.sin(math.radians(30 + 60 * k))) for k in range(6)]


def build_side(block, f):
    if f["id"].startswith("BOLT"):
        hw, hh = f["headWidth"] / 2, f["headHeight"]
        d, length = f["threadD"] / 2, f["length"]
        block.add_lwpolyline([(-hw, -hh), (hw, -hh), (hw, 0), (-hw, 0)], close=True)
        block.add_lwpolyline([(-d, 0), (d, 0), (d, length - 1), (0, length), (-d, length - 1)], close=True)
        for k in range(1, 5):
            y = length * k / 6
            block.add_line((-d, y), (d, y))
    elif f["id"].startswith("NUT"):
        s, h = f["acrossFlats"] / 2, f["height"]
        block.add_lwpolyline([(-s, 0), (s, 0), (s, h), (-s, h)], close=True)
        block.add_line((-s, h * 0.3), (s, h * 0.3))
        block.add_line((-s, h * 0.7), (s, h * 0.7))
    else:
        ro, ri, t = f["outerD"] / 2, f["innerD"] / 2, f["thickness"]
        block.add_lwpolyline([(-ro, 0), (ro, 0), (ro, t), (-ro, t)], close=True)
        block.add_line((-ri, 0), (-ri, t))
        block.add_line((ri, 0), (ri, t))


def build_face(block, f):
    if f["id"].startswith("BOLT") or f["id"].startswith("NUT"):
        flats = f.get("headWidth") or f.get("acrossFlats")
        block.add_lwpolyline(_hex_points(0, 0, flats), close=True)
        block.add_circle((0, 0), f["threadD"] / 2)
    else:
        block.add_circle((0, 0), f["innerD"] / 2)
        block.add_circle((0, 0), f["outerD"] / 2)


def ensure_side_block(doc, f):
    name = f"{f['id']}_SIDE"
    if doc.blocks.get(name) is None:
        build_side(doc.blocks.new(name), f)
    return name


def ensure_face_block(doc, f):
    name = f"{f['id']}_FACE"
    if doc.blocks.get(name) is None:
        build_face(doc.blocks.new(name), f)
    return name


def insert_fastener(layout, doc, fid, orient, x, y):
    f = _by_id(fid)
    if orient == "朝图纸":
        name, rot = ensure_face_block(doc, f), 0
    else:
        name, rot = ensure_side_block(doc, f), ROTATIONS[orient]
    attrs = {"rotation": rot} if rot else {}
    return layout.add_blockref(name, (x, y), dxfattribs=attrs)


def spec_dict():
    return [{**f, "orientations": [o[0] for o in ORIENTATIONS]} for f in FASTENERS]


def write_spec_json(path):
    Path(path).write_text(
        json.dumps({"version": "1.0", "fasteners": spec_dict()}, ensure_ascii=False, indent=2),
        encoding="utf-8")


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    write_spec_json(base / "Output_Data" / "fasteners.json")
    print("已生成 data/fasteners.json")