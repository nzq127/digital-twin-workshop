# 项目三：数字孪生车间 — 路径规划（完整成品）

W14 Capstone 3（高级 ★★★★），按老师要求整合：
- **项目一**：国标紧固件库（螺栓/螺母/垫圈 × 五朝向，INSERT 块引用）
- **项目二**：MES 齿轮箱参数化设计（m/z/减速比 → 齿轮计算 → 装配 DXF + BOM）
- **项目三**：数字孪生车间路径规划（ezdxf + A* + MQTT + 仪表板）

完整闭环：**订单 → 齿轮箱参数化生成 → 车间取料 → CNC 加工 → 合装（含紧固件）→ 入库 → 充电**，全程 MQTT 上报并在网页仪表板可视化。

## 目录结构

```
digital_twin/
├── index.html              ← 仪表板入口（GitHub Pages 直接可用）
├── css/style.css
├── js/
│   ├── astar.js            ← A* 双算法：网格路径规划 + 排产决策搜索
│   ├── mqtt.js             ← MQTT 接入层：公共 broker + 本地模拟兜底
│   ┡── dashboard.js        ← 仪表板主控（渲染/动画/状态面板）
├── Output_Data/
│   ├── gearbox_order.json      ← MES 订单契约（参数化输入）
│   ├── process_routes.json    ← 零件工艺路线契约
│   ├── layout.json             ← 车间布局契约（G2 产出）
│   ├── fasteners.json          ← 紧固件规格表（项目一）
│   ├── schedule_result.json    ← A* 排产结果（G3 产出）
│   ├── gearbox_calc.json       ← 齿轮计算结果
│   ├── BOM.csv                 ← 物料清单（项目二）
│   ├── workshop.csv            ← DXF 提取中间数据（DXF→CSV）
│   └── simulation_log.json     ← 端到端模拟消息日志
├── CAD_Models/
│   ├── workshop.dxf          ← 车间布局图（G1）
│   ├── gearbox_asm.dxf       ← 齿轮箱参数化装配图（G1+项目二）
│   └── fastener_blocks.dxf   ← 紧固件块库（G1+项目一）
├── Python_Scripts/                  ← Python 生成与模拟脚本
├── Python_Scripts/publisher.py         ← MQTT 发布器（G4）
├── Python_Scripts/subscriber.py        ← MQTT 订阅器（G4）
├── Python_Scripts/tests/                    ← 四道防线测试
└── Documentation/                     ← 接口契约 + MQTT 主题文档
```

## 快速开始（本地）

```powershell
# 1. 依赖（已完成则跳过）
pip install ezdxf paho-mqtt

# 2. 按顺序生成全部数据与图纸
python Python_Scripts/generate_workshop.py     # 车间 DXF
python Python_Scripts/extract_layout.py        # DXF→CSV→layout.json
python Python_Scripts/generate_fasteners.py    # 紧固件块库 + 规格表
python Python_Scripts/generate_gearbox.py      # 齿轮箱装配 DXF + BOM + 计算结果
python Python_Scripts/schedule_astar.py        # A* 排产决策搜索
python Python_Scripts/run_simulation.py --no-mqtt   # 端到端本地模拟
python Python_Scripts/pyautocad_export.py           # AutoCAD COM 导出 DWG（H57 技术栈）
python Python_Scripts/make_submission_zip.py        # H57 提交 ZIP 打包
python Python_Scripts/build_report_pdf.py           # Capstone Report 转 PDF

# 3. 启动仪表板（必须用 http 服务，直接双击 html 会被浏览器 CORS 拦截 fetch）
python -m http.server 8000
# 浏览器打开 http://localhost:8000
```

点 **开始** 即可看到：AGV 沿 A* 网格路径取料→加工→合装→入库→充电；
温度超过 82°C 时轴承变红并触发报警（对应课件 H56 的"数字影子 L2"）。

## 两个 A*（注意区分）

| 算法 | 位置 | "路径"含义 |
|------|------|-----------|
| `astarSchedule` | js/astar.js + Python_Scripts/schedule_astar.py | **决策路径**：节点=排产状态，转移=工序分配，f=g+h（h=剩余工序时间），搜索最优加工优先级顺序（makespan=95） |
| `astarGridPath` | js/astar.js | **地理路径**：车间网格 4 邻域绕障，AGV 实际移动路线 |

JS 版与 Python 版排产算法同构，仪表板会实时重算并对比两者 makespan 是否一致。

## MQTT（G4）

- 主题体系、payload 示例、broker 候选见 `Documentation/mqtt_topics.md`
- 仪表板优先连公共 broker（WebSocket），**全部失败自动回退本地模拟**，演示不中断
- 本地联调：`python Python_Scripts/publisher.py` + `python Python_Scripts/subscriber.py`（另开窗口）

## 四道防线（Python_Scripts/tests/）

```powershell
python Python_Scripts/tests/test_syntax.py     # 语法：编译全部脚本
python Python_Scripts/tests/test_types.py      # 类型：契约字段校验（quantity 必须是整数等）
python Python_Scripts/tests/test_boundary.py   # 边界值：齿轮计算/A* 异常输入
python Python_Scripts/tests/test_spot.py       # 抽查：文件/DXF/块数/A* 对照暴力解
```

## 部署到 GitHub Pages

1. 在 GitHub 新建空仓库（如 `digital-twin-workshop`），**不要**勾选 README
2. 本地执行：
   ```powershell
   cd D:\新建文件夹\项目3\digital_twin
   git remote add origin https://github.com/<你的用户名>/digital-twin-workshop.git
   git branch -M main
   git push -u origin main
   ```
3. 仓库 **Settings → Pages → Source 选 "Deploy from a branch"，Branch 选 `main` / `(root)` → Save**
4. 等 1–2 分钟，老师打开 `https://<你的用户名>.github.io/digital-twin-workshop/` 即可看到仪表板

## 角色分工映射（5 人一人一岗）

| 角色 | 职责 | 对应文件 |
|------|------|----------|
| G1 图纸与几何 | 车间/齿轮箱/紧固件 DXF + 几何校验 | Python_Scripts/generate_workshop.py、generate_gearbox.py、generate_fasteners.py、CAD_Models/* |
| G2 数据与网格 | DXF→CSV→layout.json、齿轮参数→MES JSON | Python_Scripts/extract_layout.py、gearbox_calc.py、Output_Data/*.json |
| G3 排产决策与算法 | A* 状态搜索 + 优先级校验 | Python_Scripts/schedule_astar.py、js/astar.js、Output_Data/schedule_result.json |
| G4 通信与主题 | MQTT 发布/订阅 + 回退逻辑 | Python_Scripts/*.py、js/mqtt.js、Documentation/mqtt_topics.md |
| G5 集成与呈现 | 管道编排 + 仪表板 + 部署 | index.html、js/dashboard.js、css/style.css、本 README |

## 验收清单（对照分工表 M1–M5）

- [x] M1 接口契约冻结：layout.json / gearbox_order.json / fasteners.json / process_routes.json（Documentation/interface_contract.md）
- [x] M2 数据与搜索原型：layout.json 齐全；齿轮箱参数化生成；A* 搜出最优优先级（makespan=95 < 暴力对照 115）
- [x] M3 通信与联调：MQTT 主题体系 + 发布/订阅脚本 + 回退；决策与布局可渲染
- [x] M4 端到端集成：run_simulation.py 全流程跑通（134 条消息，含超温报警）
- [ ] M5 部署与演示：按上面 GitHub Pages 步骤拿链接（需要你们的 GitHub 账号）

## 风险与兜底（已实现）

| 风险 | 兜底实现 |
|------|----------|
| 公共 broker 不稳 | js/mqtt.js 多 broker 候选 + 超时自动回退本地模拟 |
| 时间超支 | 紧固件/齿轮箱按"简化复用"处理，工时重心留给 A* 与仪表板 |
| 部署平台故障 | GitHub Pages 静态托管，无后端依赖 |