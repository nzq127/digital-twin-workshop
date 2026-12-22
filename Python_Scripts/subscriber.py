"""MQTT 订阅器（G4）：订阅 factory/# 全部主题，记录日志，温度>82°C 时报警
用法：python mqtt/subscriber.py [--broker broker.emqx.io] [--seconds 60]
"""
import argparse
import json
import time
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--broker", default="broker.emqx.io")
    ap.add_argument("--port", type=int, default=1883)
    ap.add_argument("--seconds", type=float, default=60)
    args = ap.parse_args()
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        print("需要安装 paho-mqtt：pip install paho-mqtt")
        return

    records = []

    def on_message(client, userdata, msg):
        try:
            payload = json.loads(msg.payload)
        except Exception:
            payload = msg.payload.decode("utf-8", "replace")
        ts = datetime.now().isoformat(timespec="seconds")
        records.append({"ts": ts, "topic": msg.topic, "payload": payload})
        alarm = ""
        if msg.topic == "factory/gearbox/temp" and isinstance(payload, (int, float)) and payload > 82:
            alarm = "  [报警] 温度超过 82°C 阈值！"
        print(f"{ts} {msg.topic} {json.dumps(payload, ensure_ascii=False)[:100]}{alarm}")

    if hasattr(mqtt, "CallbackAPIVersion"):
        client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
    else:
        client = mqtt.Client()
    client.on_message = on_message
    try:
        client.connect(args.broker, args.port, 5)
    except Exception as exc:
        print(f"broker 不可达（{exc}）")
        return
    client.subscribe("factory/#")
    client.loop_start()
    print(f"已订阅 factory/#（{args.seconds}s）")
    time.sleep(args.seconds)
    client.loop_stop()
    client.disconnect()
    log_path = BASE / "Output_Data" / "mqtt_log.jsonl"
    log_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records), encoding="utf-8")
    print(f"共收到 {len(records)} 条消息，已写入 data/mqtt_log.jsonl")


if __name__ == "__main__":
    main()