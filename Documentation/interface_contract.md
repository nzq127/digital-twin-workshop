# 接口契约（M1 冻结）

所有契约文件位于 `Output_Data/`，字段冻结后各模块独立开发、不互相等待。

## 1. gearbox_order.json — MES 订单（项目二输入）

| 字段 | 类型 | 说明 |
|------|------|------|
| orderId | string | 订单号 |
| module | number | 模数 m（>0） |
| z1 / z2 | int | 小/大齿轮齿数（>=12，z2>z1，避免根切） |
| faceWidth | number | 齿宽（>0） |
| bore | number | 齿轮孔径 |
| keyway | {width, depth} | 键槽宽×深 |
| housing | {L,W,H,wall,centerHole,boltHoles{count,diameter},cornerR} | 箱体参数 |
| bearing | {innerD,outerD,width,count} | 轴承参数 |
| fasteners | {bolt,nut,washer,qty{...}} | 紧固件规格与数量（项目一） |
| **quantity** | **int** | **必须是整数——字符串 "20" 会断裂数据管道（课件考点）** |

齿轮公式：`d=m·z`，`da=m·(z+2)`，`df=m·(z-2.5)`，中心距 `a=m·(z1+z2)/2`，减速比 `i=z2/z1`。

## 2. layout.json — 车间布局（G2 产出）

| 字段 | 类型 | 说明 |
|------|------|------|
| meta | {name,unit,cellSize,width,height,source,generated} | 元信息，单位 mm |
| grid | {cols,rows} | 网格尺寸（60×40，cellSize=10mm） |
| zones | {name:{x,y,w,h}} | 五个功能分区 |
| blocked | [[c,r],...] | 障碍栅格单元（设备/货架占用） |
| waypoints | {name:[x,y]} | 航点（mm 坐标） |
| journey | [name,...] | 标准参观/执行顺序 |

## 3. fasteners.json — 紧固件规格表（项目一）

每种紧固件：`id / name / spec / std / 尺寸参数 / qty / orientations`。
朝向五选：`up / down / left / right / 朝图纸`（前四者用 INSERT 旋转，朝图纸用端面视图块）。

## 4. process_routes.json — 工艺路线（G3 输入）

`parts[]`：每个零件 `{id, name, route[]}`，route 为工序序列 `{op, machine, time}`；
`switchCost`：换型成本（ consecutive 工序不同机床时加入 g）。

## 5. schedule_result.json — A* 排产结果（G3 产出）

`{generator, heuristic, switchCost, makespan, statesExplored, steps[]}`；
steps 含 `seq / partId / partName / op / machine / time / switch / cumulative`。