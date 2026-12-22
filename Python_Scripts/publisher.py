"""MQTT 发布器（G4）：发布订单、遥测、温度；broker 不可达时回退本地打印
用法：python mqtt/publisher.py [--broker broker.emqx.io] [--port 1883] [--seconds 30]
"""
import argparse
import json
import math
import time
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def make_client():
    import paho.mqtt.client as mqtt
    if hasattr(mqtt, "CallbackAPIVersion"):
        return mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
    return mqtt.Client()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--broker", default="broker.emqx.io")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--seconds", type=float, default=30)
    args = ap.parse_args()

    order = json.loads((BASE / "Output_Data" / "gearbox_order.json").read_text(encoding="utf-8"))
    layout = json.loads((BASE / "Output_Data" / "layout.json").read_text(encoding="utf-8"))
    wp = layout["waypoints"]

    try:
        client = make_client()
        client.connect(args.broker, args.port, 5)
        client.loop_start()
        print(f"已连接 {args.broker}:{args.port}")
    except Exception as exc:
        print(f"broker 不可达（{exc}）→ 本地打印模式")
        client = None

    def pub(topic, payload):
        text = json.dumps(payload, ensure_ascii=False)
        if client:
            client.publish(topic, text)
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {topic} {text[:100]}")

    pub("factory/gearbox/order", order)
    keys = list(wp)
    t0 = time.time()
    i = 0
    while time.time() - t0 < args.seconds:
        name = keys[i % len(keys)]
        x, y = wp[name]
        pub("factory/workshop/telemetry", {"agent": "AGV-01", "state": "moving", "task": f"巡检:{name}", "pos": [x, y]})
        pub("factory/gearbox/temp", round(45 + 20 * math.sin(i / 3), 1))
        i += 1
        time.sleep(1)
    if client:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()