"""防线3：边界值 — 齿轮计算/A* 排产的边界与异常输入"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE / "Python_Scripts"))

from gearbox_calc import calc_gear, validate_order
from schedule_astar import search

errors = []


def expect_error(fn, *args, label=""):
    try:
        fn(*args)
        errors.append(f"应报错但未报：{label or args}")
    except (ValueError, TypeError):
        pass


def expect_eq(actual, expected, label):
    if actual != expected:
        errors.append(f"{label}: 期望 {expected}，实际 {actual}")


# 齿轮计算边界
expect_error(calc_gear, 2, 11, 20, label="z=11 应触发根切警告")
expect_error(calc_gear, 0, 24, 20, label="m=0 非法")
expect_error(calc_gear, -1, 24, 20, label="m<0 非法")
expect_error(calc_gear, 2, 24, 0, label="齿宽=0 非法")
g = calc_gear(2, 12, 20)
expect_eq(g["d"], 24, "z=12 分度圆")
expect_eq(g["da"], 28, "z=12 齿顶圆")
expect_eq(round(g["df"], 1), 19.0, "z=12 齿根圆")

# 订单校验边界（课件考点：quantity 字符串 "20" 会断裂管道）
base_order = {"orderId": "T", "module": 2, "z1": 24, "z2": 72, "faceWidth": 20, "bore": 20,
              "housing": {}, "bearing": {}, "fasteners": {}, "quantity": 1}
bad = dict(base_order, quantity="20")
expect_error(validate_order, bad, label='quantity="20" 字符串')
expect_error(validate_order, dict(base_order, z2=24), label="z2<=z1")
expect_error(validate_order, dict(base_order, quantity=0), label="quantity=0")
validate_order(base_order)

# A* 排产边界
single = [{"id": "p", "name": "P", "route": [{"op": "a", "machine": "M1", "time": 3}]}]
r = search(single, 2)
expect_eq(r["makespan"], 3, "单工序 makespan")
expect_eq(len(r["steps"]), 1, "单工序步数")

empty = [{"id": "p", "name": "P", "route": []}]
r2 = search(empty, 2)
expect_eq(r2["makespan"], 0, "空路线 makespan")

# 换型成本边界：switchCost=0 时同机床连续无成本
two = [
    {"id": "a", "name": "A", "route": [{"op": "x", "machine": "M1", "time": 5}, {"op": "y", "machine": "M1", "time": 5}]},
    {"id": "b", "name": "B", "route": [{"op": "z", "machine": "M1", "time": 5}]},
]
r3 = search(two, 0)
expect_eq(r3["makespan"], 15, "switchCost=0 全同机床")

if errors:
    print("边界值防线：FAIL")
    for e in errors:
        print("  -", e)
    sys.exit(1)
print("边界值防线：全部通过")