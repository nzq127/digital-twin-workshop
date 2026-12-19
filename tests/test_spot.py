"""防线4：抽查 — 文件存在性、DXF 可打开、实体/块数量、A* 与暴力解对照、确定性"""
import itertools
import json
import sys
from pathlib import Path

import ezdxf

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))
from schedule_astar import search

errors = []

required_files = [
    "dxf/workshop.dxf", "dxf/gearbox_asm.dxf", "dxf/fastener_blocks.dxf",
    "data/layout.json", "data/fasteners.json", "data/gearbox_order.json",
    "data/process_routes.json", "data/schedule_result.json", "data/gearbox_calc.json",
    "data/BOM.csv", "data/workshop.csv", "index.html",
    "js/astar.js", "js/mqtt.js", "js/dashboard.js", "css/style.css",
]
for p in required_files:
    if not (BASE / p).exists():
        errors.append(f"缺文件 {p}")

dxf_checks = [("workshop.dxf", 40), ("gearbox_asm.dxf", 60), ("fastener_blocks.dxf", 10)]
for name, min_entities in dxf_checks:
    path = BASE / "dxf" / name
    if path.exists():
        doc = ezdxf.readfile(path)
        n = len(doc.modelspace())
        if n < min_entities:
            errors.append(f"{name} 模型空间实体太少：{n} < {min_entities}")

if (BASE / "dxf" / "fastener_blocks.dxf").exists():
    doc = ezdxf.readfile(BASE / "dxf" / "fastener_blocks.dxf")
    blocks = [b.name for b in doc.blocks if not b.name.startswith("*")]
    if len(blocks) < 6:
        errors.append(f"紧固件块应 >=6（3 种×侧视/端面），实际 {len(blocks)}: {blocks}")

if (BASE / "data" / "BOM.csv").exists():
    lines = (BASE / "data" / "BOM.csv").read_text(encoding="utf-8").strip().splitlines()
    if len(lines) < 10:
        errors.append(f"BOM 应 >=9 行数据，实际 {len(lines) - 1}")

layout = json.loads((BASE / "data" / "layout.json").read_text(encoding="utf-8"))
if len(layout["blocked"]) == 0:
    errors.append("layout.blocked 为空（障碍未栅格化）")
if len(layout["waypoints"]) < 6:
    errors.append(f"waypoints 应 >=6，实际 {len(layout['waypoints'])}")

routes_data = json.loads((BASE / "data" / "process_routes.json").read_text(encoding="utf-8"))
parts, sw = routes_data["parts"], routes_data["switchCost"]
r1 = search(parts, sw)
r2 = search(parts, sw)
if r1["makespan"] != r2["makespan"]:
    errors.append("A* 结果不确定（两次运行不一致）")

best = None
for perm in itertools.permutations(range(len(parts))):
    t, last = 0, None
    for pi in perm:
        for op in parts[pi]["route"]:
            t += op["time"] + (sw if last is not None and op["machine"] != last else 0)
            last = op["machine"]
    if best is None or t < best:
        best = t
if r1["makespan"] > best:
    errors.append(f"A* makespan {r1['makespan']} > 暴力对照 {best}（A* 搜索空间应包含固定工序序排列）")

sched_file = BASE / "data" / "schedule_result.json"
if sched_file.exists():
    sched = json.loads(sched_file.read_text(encoding="utf-8"))
    if sched["makespan"] != r1["makespan"]:
        errors.append(f"schedule_result.json makespan {sched['makespan']} 与重算 {r1['makespan']} 不一致")
    cum = 0
    for st in sched["steps"]:
        cum += st["time"] + st["switch"]
        if st["cumulative"] != cum:
            errors.append(f"步骤 {st['seq']} 累计时间不连续")
            break

sim_log = BASE / "data" / "simulation_log.json"
if sim_log.exists():
    log = json.loads(sim_log.read_text(encoding="utf-8"))
    topics = {e["topic"] for e in log}
    for need in ["factory/gearbox/order", "factory/workshop/telemetry", "factory/gearbox/temp"]:
        if need not in topics:
            errors.append(f"simulation_log 缺少主题 {need}")

if errors:
    print("抽查防线：FAIL")
    for e in errors:
        print("  -", e)
    sys.exit(1)
print(f"抽查防线：全部通过（A* makespan={r1['makespan']}，暴力对照={best}，搜索状态={r1['statesExplored']}）")