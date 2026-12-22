"""齿轮箱参数化计算模块（项目二核心）
公式：d=m*z  da=m*(z+2)  df=m*(z-2.5)  a=m*(z1+z2)/2  i=z2/z1
"""
import json
from pathlib import Path

REQUIRED_KEYS = ["orderId", "module", "z1", "z2", "faceWidth", "bore",
                 "housing", "bearing", "fasteners", "quantity"]


def validate_order(order):
    missing = [k for k in REQUIRED_KEYS if k not in order]
    if missing:
        raise ValueError(f"订单缺少字段: {missing}")
    if isinstance(order["quantity"], bool) or not isinstance(order["quantity"], int):
        raise TypeError('quantity 必须是整数（字符串 "20" 会导致数据管道断裂），'
                        f'当前为 {type(order["quantity"]).__name__}')
    if order["quantity"] <= 0:
        raise ValueError("quantity 必须为正整数")
    if float(order["module"]) <= 0:
        raise ValueError("模数 m 必须为正数")
    if int(order["z1"]) < 12 or int(order["z2"]) < 12:
        raise ValueError("齿数 z 必须 >= 12（避免根切）")
    if int(order["z2"]) <= int(order["z1"]):
        raise ValueError("大齿轮齿数 z2 必须大于小齿轮齿数 z1")
    if float(order["faceWidth"]) <= 0:
        raise ValueError("齿宽必须为正数")


def calc_gear(m, z, face_width):
    if m <= 0:
        raise ValueError("模数 m 必须为正数")
    if z < 12:
        raise ValueError("齿数 z 必须 >= 12（避免根切）")
    if face_width <= 0:
        raise ValueError("齿宽必须为正数")
    return {
        "module": m, "z": z, "faceWidth": face_width,
        "d": m * z,
        "da": m * (z + 2),
        "df": m * (z - 2.5),
    }


def calc_train(order):
    validate_order(order)
    m = float(order["module"])
    z1, z2 = int(order["z1"]), int(order["z2"])
    fw = float(order["faceWidth"])
    return {
        "orderId": order["orderId"],
        "pinion": calc_gear(m, z1, fw),
        "gear": calc_gear(m, z2, fw),
        "centerDistance": m * (z1 + z2) / 2.0,
        "ratio": z2 / z1,
        "housing": order["housing"],
        "bearing": order["bearing"],
    }


def load_order(path):
    with open(path, encoding="utf-8") as fh:
        order = json.load(fh)
    validate_order(order)
    return order


if __name__ == "__main__":
    base = Path(__file__).resolve().parent.parent
    result = calc_train(load_order(base / "Output_Data" / "gearbox_order.json"))
    print(json.dumps(result, ensure_ascii=False, indent=2))