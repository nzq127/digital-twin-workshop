# MQTT 主题体系（G4 产出）

## 主题

| 主题 | 方向 | payload | 说明 |
|------|------|---------|------|
| `factory/gearbox/order` | 发布 | gearbox_order.json 全文 | MES 订单下发 |
| `factory/workshop/telemetry` | 发布 | `{agent,state,task,pos,step}` | AGV/设备状态上报 |
| `factory/gearbox/temp` | 发布 | number（°C） | 轴承温度；>82 触发报警+轴承变红 |
| `factory/alarm` | 发布 | `{level,code,message}` | 报警（warn/info） |
| `factory/workshop/cmd` | 订阅→发布 | `{cmd:start\|pause\|stop}` | 指令下发 |
| `factory/#` | 订阅 | — | 仪表板通配订阅全部工厂主题 |

## Broker 候选（仪表板按序尝试，全失败回退本地模拟）

1. `wss://broker.emqx.io:8080/mqtt`
2. `wss://broker.hivemq.com:8000/mqtt`
3. `ws://broker.emqx.io:8000/mqtt`（仅 http 页面）

Python 脚本默认 TCP：`broker.emqx.io:1883`（可用 `--broker/--port` 更换，如 HiveMQ `broker.hivemq.com:1883`）。

## 本地联调

```powershell
# 窗口1：订阅（先开着）
python Python_Scripts/subscriber.py --seconds 60
# 窗口2：发布
python Python_Scripts/publisher.py --seconds 30
# 窗口3：端到端模拟（走真实 MQTT，失败自动回退）
python Python_Scripts/run_simulation.py
```

## 回退逻辑

- 仪表板：`js/mqtt.js` 对每个候选 broker 限时 6s，连接失败换下一个；全部失败 → `mode=sim`，publish 本地回环给订阅者，演示不中断
- Python：connect 异常 → 打印模式（run_simulation 继续写 simulation_log.json）