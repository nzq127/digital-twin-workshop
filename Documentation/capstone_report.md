# Capstone Report — 数字孪生车间路径规划系统
# Capstone Report — Digital Twin Workshop Path-Planning System

（双语标题 ✓ · H57 通用提交要求）

## 1. 选题定位

选择 H57 选项 **C「数字孪生工厂」** 为主干，整合 **A「减速器」** 参数化设计与 **F「标准件库」**：
齿轮箱是车间制造的"产品"，紧固件是装配的"标准件"，仪表板是最终呈现层。
制造锚点：三维可视化与实时监控（C）+ MES 数据驱动设计（A）+ 设计与生产标准化接口（F）。

## 2. 系统架构（四层管道 + A* 决策）

```
图纸层 CAD_Models/workshop.dxf（ezdxf / pyautocad）
  → 提取层 Output_Data/workshop.csv（坐标/障碍/闭合轮廓质检）
  → 数据层 Output_Data/layout.json（grid/blocked/waypoints 契约）
  → 通信层 MQTT（telemetry / cmd / temp，C3 必选）
  → 呈现层 index.html 仪表板（Canvas 渲染 + 动画 + 报警）
＋ A* 排产决策：layout.json → 加工优先级顺序（决策路径）→ 驱动 AGV 执行层
```

## 3. 实现与验证结果

- **A* 排产**：makespan=95（16 工序、5707 展开状态）；暴力对照（固定工序序）=115 → 交错+机床分组优化有效
- **闭合轮廓校验**：quality_report.json 全闭合（H57：CAD质量=CAM质量，未闭合线=刀路失败）
- **四道防线测试**：语法 15/15 · 类型 · 边界值 · 抽查 全绿（A*≤暴力、确定性、累计连续）
- **端到端模拟**：130+ 条遥测消息；轴承温度 >82°C 变红 + 报警三动作（H56 数字影子 L2）
- **数字孪生等级**：L2 数字影子（单向叠加）→ L3 数字孪生（cmd 反向控制，g5 页在线自动升级）
- **部署**：GitHub Pages https://nzq127.github.io/digital-twin-workshop/ （index + g1–g5 六页）

## 4. 技术栈（对齐 H57）

| 工具 | 用途 | 本项目 |
|------|------|--------|
| ezdxf | DXF 离线读写与数据提取 | 车间/齿轮箱/紧固件 DXF 生成与解析 ✓ |
| pyautocad | AutoCAD 建模自动化（COM） | pyautocad_export.py：DXF→DWG 导出+图层统计 ✓ |
| MQTT | 设备消息通信（C3 必选） | 主题体系+回退 ✓ |
| AI 结对（Kilo，对应 opencode 角色） | 生成与调试全部脚本 | 全程 ✓，见 Prompt Log |

## 5. Prompt Log（完整版）

| # | 阶段 | 提示词要点 | 主要产出 |
|---|------|------------|----------|
| 1 | 项目理解 | 通读项目三转录/分工表/课件，确认四大 Capstone 任务与 G1–G5 分工 | 闭环认知：订单→参数化→排产→执行→telemetry→仪表板 |
| 2 | 分工修订 | 把项目一紧固件库 + 项目二齿轮箱参数化整合进分工表 | 角色产出/技术路线/里程碑更新 |
| 3 | 图纸生成 | ezdxf 参数化绘制车间/齿轮箱/紧固件 DXF（闭合轮廓、INSERT 五朝向） | CAD_Models 三 DXF + fasteners.json |
| 4 | 数据提取 | DXF→CSV→layout.json 网格栅格化 + 闭合轮廓质检 | Output_Data/layout.json + quality_report.json |
| 5 | 排产算法 | A* 状态搜索（状态/转移/g/h/f）+ 甘特/搜索树 + 故障重排 + 变型传播 | schedule_result.json（makespan=95） |
| 6 | 通信层 | MQTT 主题体系 + 发布/订阅 + 坏数据容错 + 超时回退 | mqtt_topics.md + publisher/subscriber + mqtt.js |
| 7 | 呈现层 | 仪表板 Canvas + 物料动画 + 轴承变红 + L2→L3 徽章 | index.html 仪表板 |
| 8 | 演示深化 | G1–G5 角色专属示意图（啮合剖视/装配剖视/三视图/Schema/拓扑/时序/架构/闭环） | 六个演示页 |
| 9 | 汇报材料 | 六份 PPT + 视频风格 G5 + Pillow 渲染 + ffmpeg 过渡视频 | 6 份 PPT + 演示 MP4 |
| 10 | 质量保障 | 四道防线测试（语法/类型/边界值/抽查） | 四个测试脚本全绿 |
| 11 | 部署 | GitHub 合并冲突解决、Pages 发布、mqtt.min.js 本地化 | Pages 链接可用 |
| 12 | H57 合规 | 四文件夹模板重组、WBS、角色映射、报告骨架、ZIP 打包 | wbs.md + capstone_report + Capstone_submission.zip |

（完整会话记录可作为附录导出）

## 6. 提交清单

- ZIP：`Python_Scripts/` + `CAD_Models/` + `Documentation/`（运行 `Python_Scripts/make_submission_zip.py`）
- Report PDF：本文件转 PDF（双语标题 ✓ + Prompt Log ✓）
- 所有 Python 脚本可独立运行 + 中文注释 ✓
- 目录模板：CAD_Models / Python_Scripts / Output_Data / Documentation（全小写+下划线，无中文空格）