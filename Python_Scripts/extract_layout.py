"""车间 DXF → workshop.csv → layout.json（G2 产出）
解析 ZONE_*/OBSTACLE/WAYPOINT_* 图层，把设备障碍栅格化为 blocked 单元。
契约字段：meta / grid / zones / blocked / waypoints / journey
"""
import csv
import json
from datetime import datetime
from pathlib import Path

import ezdxf

BASE = Path(__file__).resolve().parent.parent
CELL = 10.0
WIDTH, HEIGHT = 600.0, 400.0
JOURNEY = ["warehouse_pick", "cnc_load", "assembly", "finished_store", "charging"]


def bbox_of(e):
    t = e.dxftype()
    if t == "LWPOLYLINE":
        pts = [(p[0], p[1]) for p in e.get_points()]
    elif t == "CIRCLE":
        c, r = e.dxf.center, e.dxf.radius
        pts = [(c.x - r, c.y - r), (c.x + r, c.y + r)]
    elif t == "LINE":
        pts = [(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)]
    elif t == "TEXT":
        pts = [(e.dxf.insert.x, e.dxf.insert.y)]
    else:
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def main():
    doc = ezdxf.readfile(BASE / "CAD_Models" / "workshop.dxf")
    msp = doc.modelspace()
    csv_rows = []
    zones, obstacles, waypoints = {}, [], {}
    for e in msp:
        layer, t = e.dxf.layer, e.dxftype()
        bb = bbox_of(e)
        note = e.dxf.text if t == "TEXT" else ""
        if bb:
            csv_rows.append([layer, t, round(bb[0], 2), round(bb[1], 2), round(bb[2], 2), round(bb[3], 2), note])
        else:
            csv_rows.append([layer, t, "", "", "", "", note])
        if t == "LWPOLYLINE" and layer.startswith("ZONE_"):
            x1, y1, x2, y2 = bb
            zones[layer[len("ZONE_"):]] = {"x": x1, "y": y1, "w": round(x2 - x1, 2), "h": round(y2 - y1, 2)}
        elif t == "LWPOLYLINE" and layer == "OBSTACLE":
            obstacles.append(bb)
        elif t == "CIRCLE" and layer.startswith("WAYPOINT_"):
            waypoints[layer[len("WAYPOINT_"):]] = [round(e.dxf.center.x, 2), round(e.dxf.center.y, 2)]

    csv_path = BASE / "Output_Data" / "workshop.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["layer", "type", "x1", "y1", "x2", "y2", "note"])
        writer.writerows(csv_rows)

    cols, rows = int(WIDTH / CELL), int(HEIGHT / CELL)
    blocked = set()
    for x1, y1, x2, y2 in obstacles:
        for c in range(int(x1 // CELL), int((x2 - 0.01) // CELL) + 1):
            for r in range(int(y1 // CELL), int((y2 - 0.01) // CELL) + 1):
                if 0 <= c < cols and 0 <= r < rows:
                    blocked.add((c, r))

    # 闭合轮廓校验（H57：CAD质量=CAM质量——未闭合多段线会导致刀路生成失败）
    # 仅校验制造轮廓（OBSTACLE/ZONE 图层）；JOURNEY 为导航路线，设计上即开放线
    open_polys = []
    n_poly = 0
    for e in msp:
        if e.dxftype() == "LWPOLYLINE" and not e.dxf.layer.startswith("JOURNEY"):
            n_poly += 1
            if not e.closed:
                open_polys.append(e.dxf.layer)
    quality = {
        "checked_polylines": n_poly,
        "open_polylines": sorted(set(open_polys)),
        "closed_ok": not open_polys,
        "note": "CAM 只认封闭轮廓；未闭合多段线 = 刀路失败 = 停机（H57 CAD质量=CAM质量）",
        "generated": datetime.now().isoformat(timespec="seconds"),
    }
    (BASE / "Output_Data" / "quality_report.json").write_text(
        json.dumps(quality, ensure_ascii=False, indent=2), encoding="utf-8")
    if open_polys:
        print(f"警告：{len(open_polys)} 条未闭合多段线（图层 {sorted(set(open_polys))}），CAM 刀路将失败")

    layout = {
        "meta": {"name": "数字孪生车间", "unit": "mm", "cellSize": CELL,
                 "width": WIDTH, "height": HEIGHT, "source": "CAD_Models/workshop.dxf",
                 "generated": datetime.now().isoformat(timespec="seconds")},
        "grid": {"cols": cols, "rows": rows},
        "zones": zones,
        "blocked": [[c, r] for c, r in sorted(blocked)],
        "waypoints": waypoints,
        "journey": JOURNEY,
    }
    out = BASE / "Output_Data" / "layout.json"
    out.write_text(json.dumps(layout, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"已生成 workshop.csv（{len(csv_rows)} 行）与 layout.json："
          f"{cols}x{rows} 网格 / 障碍单元 {len(blocked)} / 航点 {len(waypoints)} / 分区 {len(zones)}")


if __name__ == "__main__":
    main()