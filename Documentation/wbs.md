# WBS · 工作分解结构与里程碑（H57 硬性要求：≥8 任务节点 + 4 里程碑 + 每任务工时估算）

## 四个里程碑

| # | 里程碑 | 时间窗 | 验收标准 |
|---|--------|--------|----------|
| M1 | 契约与图纸冻结 | 第 1–4h | layout.json / 齿轮箱 MES JSON / 紧固件规格表字段冻结；车间+齿轮箱+紧固件 DXF 初稿 |
| M2 | 数据与算法原型 | 第 5–9h | layout.json 齐全；齿轮箱参数化生成可用；A* 搜出最优加工优先级（makespan） |
| M3 | 通信与联调 | 第 10–14h | MQTT 可达；排产决策能在车间布局上渲染 |
| M4 | 部署与演示 | 第 15–20h | 全流程本地跑通 + GitHub Pages 链接 + 演示演练 |

## 任务节点（10 个 ≥ 8）

| ID | 任务 | 负责人（角色） | 产出 | 工时 |
|----|------|----------------|------|------|
| T1 | 接口契约冻结 | G2 + 全员 | 四份契约 JSON + interface_contract.md | 1h |
| T2 | 车间 DXF 生成与几何校验（含闭合轮廓） | G1（CAD建模负责人） | workshop.dxf + quality_report.json | 2h |
| T3 | 齿轮箱参数化装配 DXF + BOM | G1/G2 | gearbox_asm.dxf + BOM.csv | 2h |
| T4 | 紧固件块库（3 种 × 五朝向） | G1 | fastener_blocks.dxf + fasteners.json | 1.5h |
| T5 | DXF→CSV→layout.json 提取 | G2（Python开发负责人） | workshop.csv + layout.json | 2h |
| T6 | A* 排产决策搜索 + 甘特/搜索树 | G3（Python开发负责人） | schedule_result.json + g3 页 | 3h |
| T7 | MQTT 主题体系 + 发布/订阅 + 回退 | G4（Python开发负责人） | publisher/subscriber + mqtt.js + mqtt_topics.md | 2h |
| T8 | 仪表板集成（Canvas + 动画 + 报警） | G5（组长/架构师） | index.html 仪表板 | 3h |
| T9 | 四道防线测试 | G3/G5 + AI | 四个测试脚本全绿 | 1.5h |
| T10 | GitHub Pages 部署 + 六页演示 + PPT/视频 | G5（文档/展示负责人） | Pages 链接 + 6 份 PPT + 演示视频 | 2h |

合计工时 ≈ 20h，与分工表 18–20h 一致。

## 角色映射（G1–G5 ↔ H57 四角色）

| 我们角色 | H57 角色 | 职责对应 |
|----------|----------|----------|
| G1 图纸与几何 | CAD建模负责人 | AutoCAD/ezdxf 建模、pyautocad 脚本调试 |
| G2 数据与网格 | Python开发负责人 | 提取脚本与数据契约 |
| G3 排查决策与算法 | Python开发负责人 | A* 排产与校验 |
| G4 通信与主题 | Python开发负责人 | MQTT 与回退逻辑 |
| G5 集成与呈现 | 组长/架构师 + 文档/展示负责人 | 仓库管理、接口设计、集成测试、部署；README/PPT/视频 |

## 提交清单（H57）

- **今晚**：仓库链接 + WBS 截图（本文件）+ 角色分工表 + GitHub Project 看板建 4 个里程碑
- **H63 前**：ZIP（Python_Scripts + CAD_Models + Documentation）、Capstone Report PDF（双语标题 + Prompt Log）、所有脚本可独立运行 + 中文注释