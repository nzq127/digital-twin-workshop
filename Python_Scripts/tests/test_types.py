"""防线2：类型 — 校验契约 JSON 的字段与类型（quantity 必须是整数而非字符串等）"""
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent


def load(name):
    return json.loads((BASE / "Output_Data" / name).read_text(encoding="utf-8"))


errors = []
order = load("gearbox_order.json")
if isinstance(order["quantity"], bool) or not isinstance(order["quantity"], int):
    errors.append("gearbox_order.quantity 必须是整数（字符串会断裂数据管道）")
for k in ["orderId", "module", "z1", "z2", "faceWidth", "bore", "housing", "bearing", "fasteners"]:
    if k not in order:
        errors.append(f"gearbox_order 缺字段 {k}")

layout = load("layout.json")
for k in ["meta", "grid", "zones", "blocked", "waypoints", "journey"]:
    if k not in layout:
        errors.append(f"layout.json 缺字段 {k}")
if not layout["blocked"] or not all(isinstance(b, list) and len(b) == 2 for b in layout["blocked"]):
    errors.append("layout.blocked 必须是非空 [[c,r],...] 列表")
for wp in layout["journey"]:
    if wp not in layout["waypoints"]:
        errors.append(f"journey 航点 {wp} 不在 waypoints 中")
for name, pos in layout["waypoints"].items():
    if not (isinstance(pos, list) and len(pos) == 2 and all(isinstance(v, (int, float)) for v in pos)):
        errors.append(f"waypoint {name} 坐标格式错误")

sched = load("schedule_result.json")
for k in ["makespan", "statesExplored", "steps"]:
    if k not in sched:
        errors.append(f"schedule_result 缺字段 {k}")
for st in sched["steps"]:
    for k in ["seq", "partId", "op", "machine", "time", "switch", "cumulative"]:
        if k not in st:
            errors.append(f"排产步骤缺字段 {k}")
            break

fast = load("fasteners.json")
if len(fast["fasteners"]) != 3:
    errors.append("紧固件规格表应为 3 种（螺栓/螺母/垫圈）")
for f in fast["fasteners"]:
    for k in ["id", "name", "spec", "std", "qty", "orientations"]:
        if k not in f:
            errors.append(f"紧固件 {f.get('id', '?')} 缺字段 {k}")

calc = load("gearbox_calc.json")
if abs(calc["ratio"] - order["z2"] / order["z1"]) > 1e-9:
    errors.append("gearbox_calc.ratio 与订单齿数比不一致")
if abs(calc["centerDistance"] - order["module"] * (order["z1"] + order["z2"]) / 2) > 1e-9:
    errors.append("gearbox_calc.centerDistance 计算错误")

routes = load("process_routes.json")
for p in routes["parts"]:
    for op in p["route"]:
        if not isinstance(op["time"], (int, float)) or op["time"] <= 0:
            errors.append(f"零件 {p['id']} 工序时间非法")

if errors:
    print("类型防线：FAIL")
    for e in errors:
        print("  -", e)
    sys.exit(1)
print("类型防线：全部契约字段与类型校验通过")