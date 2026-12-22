"""A* 排产决策搜索（G3）：节点=排产状态（各零件工序进度+上次机床），转移=工序分配，f=g+h
h=剩余工序时间之和（可容许启发）；产出 data/schedule_result.json
注意：这里的"路径"是决策路径（加工优先级顺序），不是地理路线。
"""
import heapq
import itertools
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def load_routes(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data["parts"], data.get("switchCost", 2)


def _remaining(route, progress):
    return sum(op["time"] for op in route[progress:])


def search(parts, switch_cost=2):
    routes = [p["route"] for p in parts]
    n = len(parts)
    goal = tuple(len(r) for r in routes)
    h0 = sum(_remaining(r, 0) for r in routes)
    counter = itertools.count()
    start = ((0,) * n, None)
    open_heap = [(h0, next(counter), 0, start, ())]
    best = {}
    explored = 0
    while open_heap:
        _f, _tie, g, state, path = heapq.heappop(open_heap)
        if state in best:
            continue
        best[state] = g
        explored += 1
        progress, last_m = state
        if progress == goal:
            return {"makespan": g, "steps": list(path), "statesExplored": explored}
        for i, route in enumerate(routes):
            if progress[i] >= len(route):
                continue
            op = route[progress[i]]
            sw = switch_cost if (last_m is not None and op["machine"] != last_m) else 0
            add = op["time"] + sw
            new_progress = list(progress)
            new_progress[i] += 1
            new_state = (tuple(new_progress), op["machine"])
            if new_state in best:
                continue
            h = sum(_remaining(routes[j], new_progress[j]) for j in range(n))
            step = {"partId": parts[i]["id"], "partName": parts[i]["name"],
                    "op": op["op"], "machine": op["machine"], "time": op["time"], "switch": sw}
            heapq.heappush(open_heap, (g + add + h, next(counter), g + add, new_state, path + (step,)))
    raise RuntimeError("搜索无解")


def main():
    parts, switch_cost = load_routes(BASE / "Output_Data" / "process_routes.json")
    result = search(parts, switch_cost)
    steps = []
    cumulative = 0
    for seq, step in enumerate(result["steps"], 1):
        cumulative += step["time"] + step["switch"]
        steps.append({"seq": seq, "cumulative": cumulative, **step})
    output = {
        "generator": "scripts/schedule_astar.py",
        "heuristic": "剩余工序时间之和（可容许）",
        "switchCost": switch_cost,
        "makespan": result["makespan"],
        "statesExplored": result["statesExplored"],
        "steps": steps,
    }
    out = BASE / "Output_Data" / "schedule_result.json"
    out.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"A* 排产完成：makespan={output['makespan']}，搜索状态={output['statesExplored']}，共 {len(steps)} 道工序")
    for s in steps:
        print(f"  {s['seq']:>2}. {s['partName']} · {s['op']}（{s['machine']}，{s['time']}u"
              f"{'+换型' + str(s['switch']) if s['switch'] else ''}）累计 {s['cumulative']}u")


if __name__ == "__main__":
    main()