"""端到端本地模拟（M4 验收）：按排产结果驱动 AGV 取料→加工→合装→入库→充电
MQTT 不可达时自动回退本地模式（分工表风险兜底）。
用法：python scripts/run_simulation.py [--no-mqtt] [--broker broker.emqx.io] [--speed 4]
"""
import argparse
import json
import math
import time
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def load(name):
    return json.loads((BASE / "Output_Data" / name).read_text(encoding="utf-8"))


def make_client():
    import paho.mqtt.client as mqtt
    if hasattr(mqtt, "CallbackAPIVersion"):
        return mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
    return mqtt.Client()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--broker", default="broker.emqx.io")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--no-mqtt", action="store_true")
    ap.add_argument("--speed", type=float, default=4.0)
    args = ap.parse_args()

    layout = load("layout.json")
    schedule = load("schedule_result.json")
    order = load("gearbox_order.json")
    wp = layout["waypoints"]

    client = None
    if not args.no_mqtt:
        try:
            client = make_client()
            client.connect(args.broker, args.port, 5)
            client.loop_start()
            print(f"MQTT 已连接 {args.broker}:{args.port}")
        except Exception as exc:
            print(f"MQTT 不可达（{exc}）→ 回退本地模拟模式")
            client = None

    log = []
    pos = list(wp["home"])

    def emit(topic, payload):
        entry = {"ts": datetime.now().isoformat(timespec="seconds"), "topic": topic, "payload": payload}
        log.append(entry)
        if client:
            client.publish(topic, json.dumps(payload, ensure_ascii=False))
        print(f"{entry['ts']} {topic} {json.dumps(payload, ensure_ascii=False)[:110]}")

    def move_to(target_name, task):
        nonlocal pos
        target = wp[target_name]
        dist = math.dist(pos, target)
        steps = max(2, int(dist / 20))
        for k in range(1, steps + 1):
            x = pos[0] + (target[0] - pos[0]) * k / steps
            y = pos[1] + (target[1] - pos[1]) * k / steps
            emit("factory/workshop/telemetry",
                 {"agent": "AGV-01", "state": "moving", "task": task, "pos": [round(x, 1), round(y, 1)]})
            time.sleep(0.05 / args.speed)
        pos = list(target)

    emit("factory/gearbox/order", order)
    emit("factory/workshop/telemetry", {"agent": "AGV-01", "state": "idle", "task": "开始执行排产决策路径", "pos": pos})

    temp = 42.0
    steps = schedule["steps"]
    for i, step in enumerate(steps):
        target = "warehouse_pick" if step["machine"] == "原料库" else "cnc_load"
        move_to(target, f"取料:{step['op']}")
        emit("factory/workshop/telemetry",
             {"agent": "AGV-01", "state": "processing", "task": step["op"],
              "partId": step["partId"], "machine": step["machine"], "pos": pos})
        temp += 4 + (3 if i == len(steps) // 2 else 0)
        emit("factory/gearbox/temp", round(temp, 1))
        if temp > 82:
            emit("factory/alarm", {"level": "warn", "code": "TEMP_HIGH",
                                   "message": f"轴承温度 {temp:.1f}°C 超过 82°C 阈值"})
            temp -= 10
        time.sleep(step["time"] * 0.15 / args.speed)

    move_to("assembly", "合装（含紧固件）")
    emit("factory/workshop/telemetry", {"agent": "AGV-01", "state": "assembly", "task": "齿轮箱合装", "pos": pos})
    time.sleep(1.5 / args.speed)
    move_to("finished_store", "成品入库")
    emit("factory/workshop/telemetry", {"agent": "AGV-01", "state": "stored", "task": "成品入库", "pos": pos})
    move_to("charging", "充电")
    emit("factory/workshop/telemetry", {"agent": "AGV-01", "state": "charging", "task": "AGV 充电", "pos": pos})
    emit("factory/alarm", {"level": "info", "code": "RUN_DONE", "message": "全流程模拟完成"})

    (BASE / "Output_Data" / "simulation_log.json").write_text(
        json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    if client:
        client.loop_stop()
        client.disconnect()
    print(f"模拟完成：{len(log)} 条消息已写入 Output_Data/simulation_log.json")


if __name__ == "__main__":
    main()