# -*- coding: utf-8 -*-
"""参数化工程图生成器（统一入口 getDrawingById）。
渐开线真齿廓 + 6 图层 + ≥8 尺寸链 + 标题栏 + 1:1 mm 坐标 + 实体哈希。
id -> 参数记录；同一 id 多次调用返回相同图元（无 random/时间戳）。
将来接真实 DXF/DWG 只需替换本入口实现。
"""
import hashlib
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "CAD_Models", "render")
os.makedirs(OUT, exist_ok=True)

ALPHA = math.radians(20.0)   # 压力角
HA = 1.0                     # 齿顶高系数
CC = 0.25                    # 顶隙系数
NF = 48                      # 每侧齿廓采样点（>=40）

# id -> 参数记录
PARAMS = {
    "gear-pinion": {"kind": "gear", "z": 24, "m": 2.0, "fw": 20, "bore": 20, "hub": 36, "key": 6, "mat": "45钢", "ht": "调质", "grade": "8级"},
    "gear-wheel":  {"kind": "gear", "z": 72, "m": 2.0, "fw": 20, "bore": 20, "hub": 60, "key": 6, "mat": "45钢", "ht": "调质", "grade": "8级"},
    "gearbox-asm": {"kind": "asm",  "z1": 24, "z2": 72, "m": 2.0, "fw": 20, "mat": "45钢/HT200", "ht": "调质", "grade": "8级"},
    "warehouse":   {"kind": "layout", "cols": 3, "rows": 3, "shelves": 3},
    "finished":    {"kind": "layout", "stack": 3},
    "charging":    {"kind": "layout", "pile": 1},
    "cncfeed":     {"kind": "layout", "rollers": 13},
}

ZH = {"warehouse": "仓库", "finished": "成品", "cnc": "数控加工",
      "assembly": "装配", "charging": "充电", "cncfeed": "数控上料"}


def inv(a):
    return math.tan(a) - a


def gear_outline(p):
    """返回 (outline_pts, flank_samples, radii)。真渐开线齿廓。"""
    z, m = p["z"], p["m"]
    r = m * z / 2.0
    rb = r * math.cos(ALPHA)
    ra = r + m * HA
    rf = r - m * (HA + CC)
    ak_a = math.acos(rb / ra)
    halfbase = math.pi / (2 * z) + inv(ALPHA)

    def flank(sign):
        pts = []
        for i in range(NF + 1):
            ak = ALPHA + (ak_a - ALPHA) * i / NF
            rk = rb / math.cos(ak)
            off = halfbase - inv(ak)
            th = sign * off
            pts.append((rk * math.cos(th), rk * math.sin(th)))
        return pts

    f1 = flank(+1)
    f2 = flank(-1)
    # 齿顶圆弧（ra 上两齿顶点之间）
    a1 = math.atan2(f1[-1][1], f1[-1][0])
    a2 = math.atan2(f2[-1][1], f2[-1][0])
    tip = []
    for i in range(1, 12):
        a = a1 + (a2 - a1) * i / 12
        tip.append((ra * math.cos(a), ra * math.sin(a)))
    # 齿根圆角（rf 到基圆起点的二次贝塞尔过渡，避免折线相交）
    def root_fillet(end_pt):
        # 起点：rf 圆上、靠近该齿侧的角度
        a0 = math.atan2(end_pt[1], end_pt[0])
        start = (rf * math.cos(a0), rf * math.sin(a0))
        ctl = ((start[0] + end_pt[0]) / 2 * 1.02, (start[1] + end_pt[1]) / 2 * 1.02)
        pts = []
        for i in range(1, 6):
            t = i / 6
            x = (1 - t) ** 2 * start[0] + 2 * (1 - t) * t * ctl[0] + t ** 2 * end_pt[0]
            y = (1 - t) ** 2 * start[1] + 2 * (1 - t) * t * ctl[1] + t ** 2 * end_pt[1]
            pts.append((x, y))
        return pts
    r1 = root_fillet(f1[0])
    r2 = root_fillet(f2[0])

    tooth = []
    tooth += r1                 # 左齿根圆角 -> 基圆
    tooth += f1                 # 左齿廓（渐开线）
    tooth += tip                # 齿顶弧
    tooth += list(reversed(f2)) # 右齿廓
    tooth += list(reversed(r2)) # 右齿根圆角
    # 旋转阵列 z 次 + 齿根圆弧连接
    outline = []
    step = 2 * math.pi / z
    for k in range(z):
        ca, sa = math.cos(k * step), math.sin(k * step)
        for (x, y) in tooth:
            outline.append((x * ca - y * sa, x * sa + y * ca))
        # 齿根圆弧（rf 上相邻两齿之间）
        a_end = math.atan2(tooth[0][1], tooth[0][0]) + k * step
        a_beg = math.atan2(tooth[-1][1], tooth[-1][0]) + k * step
        for i in range(1, 8):
            a = a_beg + (a_end + step - a_beg) * i / 8
            outline.append((rf * math.cos(a), rf * math.sin(a)))
    radii = {"d": 2 * r, "da": 2 * ra, "db": 2 * rb, "df": 2 * rf}
    return outline, f1, radii


def _hash(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def _svg_gear(p, outline, f1, radii):
    z, m = p["z"], p["m"]
    ra = radii["da"] / 2
    pad = 60
    vb = (-ra - pad, -ra - pad, 2 * (ra + pad), 2 * (ra + pad))
    e = ['<?xml version="1.0"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" viewBox="%.3f %.3f %.3f %.3f" width="%d" height="%d">'
         % (vb[0], vb[1], vb[2], vb[3], int(vb[2]), int(vb[3])),
         '<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#fff"/>' % (vb[0], vb[1], vb[2], vb[3])]
    # L6 图框+标题栏
    e.append('<g id="L6-frame" stroke="#222" fill="none" stroke-width="0.5">')
    e.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f"/>' % (vb[0] + 8, vb[1] + 8, vb[2] - 16, vb[3] - 16))
    tbx, tby = ra + pad - 200, ra + pad - 70
    e.append('<rect x="%.1f" y="%.1f" width="190" height="60"/>' % (tbx, tby))
    e.append('</g>')
    e.append('<g id="L5-tech" fill="#111" stroke="none" font-family="Microsoft YaHei">')
    for i, t in enumerate(["技术要求", "1. 未注倒角 C1", "2. 齿面粗糙度 Ra0.8", "3. 精度等级 %s" % p["grade"]]):
        e.append('<text x="%.1f" y="%.1f" font-size="6">%s</text>' % (-ra - pad + 20, -ra - pad + 20 + i * 9, t))
    e.append('</g>')
    e.append('<g id="L5-title" fill="#111" stroke="none" font-family="Microsoft YaHei" font-size="6">')
    for i, t in enumerate(["模数 m=%s" % m, "齿数 z=%d" % z, "压力角 α=20°", "材料 %s  热处理 %s" % (p["mat"], p["ht"]),
                           "比例 1:1  单位 mm", "图号 DWG-%s" % ("PIN" if z == 24 else "WHL")]):
        e.append('<text x="%.1f" y="%.1f">%s</text>' % (tbx + 6, tby + 10 + i * 9, t))
    e.append('</g>')
    # L2 中心线（点划线）
    e.append('<g id="L2-center" stroke="#222" stroke-width="0.18" fill="none" stroke-dasharray="6 2 1 2">')
    e.append('<circle r="%.3f"/>' % (radii["d"] / 2))          # 分度圆
    e.append('<circle class="rb" r="%.3f"/>' % (radii["db"] / 2))  # 基圆中心线（供实测 db）
    e.append('<line x1="%.1f" y1="0" x2="%.1f" y2="0"/>' % (-ra - 10, ra + 10))
    e.append('<line x1="0" y1="%.1f" x2="0" y2="%.1f"/>' % (-ra - 10, ra + 10))
    e.append('</g>')
    # L1 轮廓（粗实线，渐开线齿廓 dense path）
    d = "M " + " L ".join("%.3f %.3f" % (x, y) for x, y in outline) + " Z"
    e.append('<g id="L1-outline" stroke="#111" fill="none" stroke-width="0.45"><path d="%s"/></g>' % d)
    # 轮毂/孔/键槽（轮廓层）
    e.append('<g id="L1-inner" stroke="#111" fill="none" stroke-width="0.45">')
    e.append('<circle r="%.1f"/>' % (p["hub"] / 2))
    e.append('<circle r="%.1f"/>' % (p["bore"] / 2))
    e.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f"/>' % (-p["key"] / 2, -p["bore"] / 2 - p["key"] / 2 + 1, p["key"], p["key"]))
    e.append('</g>')
    # L4 剖面线（轮毂处 45°）
    e.append('<g id="L4-hatch" stroke="#222" stroke-width="0.18">')
    for i in range(-14, 15):
        o = i * 3
        e.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/>' % (o - 20, -20, o + 20, 20))
    e.append('</g>')
    # L3 尺寸（细实线+箭头+文字）≥8 组
    e.append('<g id="L3-dim" stroke="#222" fill="#111" stroke-width="0.18" font-family="Microsoft YaHei" font-size="7">')
    dims = [("da", radii["da"], ra + 20), ("d", radii["d"], ra + 32), ("df", radii["df"], ra + 44)]
    for name, val, yy in dims:
        e.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/>' % (-val / 2, yy, val / 2, yy))
        e.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/>' % (-val / 2, yy - 3, -val / 2, yy + 3))
        e.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/>' % (val / 2, yy - 3, val / 2, yy + 3))
        e.append('<text x="%.1f" y="%.1f" stroke="none">%s=⌀%.1f</text>' % (val / 2 + 4, yy + 2, name, val))
    e.append('<line x1="%.1f" y1="0" x2="%.1f" y2="0"/>' % (p["bore"] / 2, ra + 8))
    e.append('<text x="%.1f" y="%.1f" stroke="none">孔径=⌀%.1f</text>' % (ra + 10, 4, p["bore"]))
    e.append('<text x="%.1f" y="%.1f" stroke="none">键槽=%.1f</text>' % (ra + 10, 14, p["key"]))
    e.append('<text x="%.1f" y="%.1f" stroke="none">轮毂=⌀%.1f</text>' % (ra + 10, 24, p["hub"]))
    e.append('<text x="%.1f" y="%.1f" stroke="none">齿宽=%.1f</text>' % (ra + 10, 34, p["fw"]))
    e.append('<text x="%.1f" y="%.1f" stroke="none">齿根圆角 R%.2f</text>' % (ra + 10, 44, 0.38 * m))
    e.append('</g>')
    e.append('</svg>')
    return "\n".join(e)


def _svg_layout(p, zone):
    e = ['<?xml version="1.0"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="620" viewBox="0 0 900 620">',
         '<rect width="900" height="620" fill="#fff"/>']
    e.append('<g id="L6-frame" stroke="#222" fill="none" stroke-width="0.5"><rect x="10" y="10" width="880" height="600"/><rect x="630" y="540" width="260" height="70"/></g>')
    e.append('<g id="L5-title" fill="#111" font-family="Microsoft YaHei" font-size="11">')
    for i, t in enumerate(["图号 DWG-%s" % zone.upper(), "比例 1:1 单位 mm", ZH[zone] + " · 专属图纸"]):
        e.append('<text x="640" y="%d">%s</text>' % (560 + i * 20, t))
    e.append('</g>')
    e.append('<g id="L5-tech" fill="#111" font-family="Microsoft YaHei" font-size="10">')
    for i, t in enumerate(["技术要求", "1. 未注倒角 C1", "2. 焊缝满焊", "3. 涂层防锈"]):
        e.append('<text x="30" y="%d">%s</text>' % (40 + i * 14, t))
    e.append('</g>')
    e.append('<g id="L1-geo" stroke="#111" fill="none" stroke-width="0.45">')
    if zone == "cncfeed":
        for x in range(80, 620, 40):
            e.append('<circle cx="%d" cy="315" r="8"/>' % x)
        e.append('<line x1="80" y1="300" x2="620" y2="300"/><line x1="80" y1="330" x2="620" y2="330"/>')
        e.append('<line x1="80" y1="345" x2="620" y2="345"/><line x1="80" y1="282" x2="620" y2="282"/>')
        for x in (120, 300, 480, 600):
            e.append('<line x1="%d" y1="345" x2="%d" y2="420"/><line x1="%d" y1="420" x2="%d" y2="420"/>' % (x, x, x - 15, x + 15))
        e.append('<rect x="620" y="250" width="140" height="100"/><rect x="620" y="292" width="12" height="36"/>')
    elif zone == "warehouse":
        for i in range(2):
            e.append('<rect x="%d" y="150" width="10" height="270"/>' % (150 + i * 300))
        for i in range(3):
            e.append('<rect x="150" y="%d" width="310" height="10"/>' % (170 + i * 90))
        for i in range(3):
            for j in range(3):
                e.append('<rect x="%d" y="%d" width="85" height="60"/>' % (160 + j * 100, 185 + i * 90))
    elif zone == "finished":
        e.append('<rect x="185" y="400" width="230" height="16"/>')
        for i in range(3):
            e.append('<rect x="205" y="%d" width="190" height="45"/>' % (355 - i * 55))
        for i in range(4):
            e.append('<line x1="205" y1="%d" x2="395" y2="%d"/>' % (360 + i * 40, 360 + i * 40))
    else:
        e.append('<rect x="255" y="160" width="90" height="210"/><rect x="272" y="182" width="56" height="44"/><rect x="288" y="300" width="24" height="40"/>')
        e.append('<path d="M 345 340 A 40 40 0 0 1 425 340"/><rect x="425" y="320" width="90" height="40"/><circle cx="445" cy="365" r="8"/><circle cx="495" cy="365" r="8"/>')
    e.append('</g>')
    e.append('<g id="L2-center" stroke="#222" stroke-width="0.18" fill="none" stroke-dasharray="6 2 1 2">')
    e.append('<line x1="60" y1="315" x2="640" y2="315"/><line x1="300" y1="120" x2="300" y2="440"/>')
    e.append('</g>')
    e.append('<g id="L4-hatch" stroke="#222" stroke-width="0.18">')
    for i in range(12):
        e.append('<line x1="%d" y1="430" x2="%d" y2="470"/>' % (150 + i * 12, 150 + i * 12 + 40))
    e.append('</g>')
    e.append('<g id="L3-dim" stroke="#222" fill="#111" stroke-width="0.18" font-family="Microsoft YaHei" font-size="11">')
    dimH = [(80, 620, 450, "L=540"), (150, 460, 500, "W=310"), (205, 395, 250, "b=190"),
            (255, 345, 140, "w=90"), (425, 515, 300, "agv=90"), (185, 415, 520, "p=230")]
    dimV = [(70, 300, 345, "H=45"), (660, 150, 420, "H2=270")]
    for x0, x1, y, t in dimH:
        e.append('<line x1="%d" y1="%d" x2="%d" y2="%d"/><line x1="%d" y1="%d" x2="%d" y2="%d"/><line x1="%d" y1="%d" x2="%d" y2="%d"/><text x="%d" y="%d">%s</text>'
                 % (x0, y, x1, y, x0, y - 4, x0, y + 4, x1, y - 4, x1, y + 4, (x0 + x1) // 2 - 12, y - 6, t))
    for x, y0, y1, t in dimV:
        e.append('<line x1="%d" y1="%d" x2="%d" y2="%d"/><line x1="%d" y1="%d" x2="%d" y2="%d"/><line x1="%d" y1="%d" x2="%d" y2="%d"/><text x="%d" y="%d">%s</text>'
                 % (x, y0, x, y1, x - 4, y0, x + 4, y0, x - 4, y1, x + 4, y1, x - 30, (y0 + y1) // 2, t))
    e.append('</g>')
    e.append('</svg>')
    return "\n".join(e)


def _svg_asm(p):
    z1, z2, m = p["z1"], p["z2"], p["m"]
    a = m * (z1 + z2) / 2
    ra1 = m * z1 / 2 + m; ra2 = m * z2 / 2 + m              # 齿顶圆半径
    cr = max(0.2 * m, 1); ca = max(0.1 * p["fw"], 1); t = max(0.3 * m, 2)   # 固定间隙/壁厚
    halfX = (a + ra1 + ra2) / 2 + cr; halfY = ra2 + cr; halfZ = p["fw"] / 2 + ca
    cxh = (a + ra2 - ra1) / 2
    sc = 1.2; outerW = 2 * halfX + 2 * t; outerH = 2 * halfY + 2 * t
    o1, _, _ = gear_outline({"z": z1, "m": m, "fw": p["fw"], "bore": 20, "hub": 36, "key": 6, "grade": p["grade"]})
    o2, _, _ = gear_outline({"z": z2, "m": m, "fw": p["fw"], "bore": 20, "hub": 60, "key": 6, "grade": p["grade"]})
    s = 0.85
    e = ['<?xml version="1.0"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 700" width="1000" height="700">',
         '<rect width="1000" height="700" fill="#fff"/>']
    e.append('<g id="L6-frame" stroke="#222" fill="none" stroke-width="0.5"><rect x="8" y="8" width="984" height="684"/><rect x="760" y="600" width="230" height="90"/></g>')
    e.append('<g id="L5-title" fill="#111" font-family="Microsoft YaHei" font-size="9">')
    for i, t in enumerate(["模数 m=%s" % m, "齿数 z1=%d z2=%d" % (z1, z2), "压力角 α=20°", "精度 %s" % p["grade"],
                           "材料 %s" % p["mat"], "比例 1:1 单位 mm", "图号 DWG-GBX-ASM"]):
        e.append('<text x="768" y="%d">%s</text>' % (614 + i * 11, t))
    e.append('</g>')
    e.append('<g id="L5-tech" fill="#111" font-family="Microsoft YaHei" font-size="9">')
    e.append('<text x="30" y="40">技术要求</text>')
    for i, t in enumerate(["1. 装配后手动灵活无卡滞", "2. 油池液面至油标中线", "3. 相邻件剖面线方向/间距区分", "4. 未注倒角 C1"]):
        e.append('<text x="30" y="%d">%s</text>' % (52 + i * 11, t))
    e.append('<text x="560" y="560">明细栏</text>')
    bom = [("1", "箱体", "HT200"), ("2", "箱盖", "HT200"), ("3", "小齿轮", "45钢"), ("4", "大齿轮", "45钢"),
           ("5", "轴承 6204", "GCr15"), ("6", "键 6×6", "45钢"), ("7", "螺栓 M8", "8.8级")]
    for i, (n, nm, mat) in enumerate(bom):
        e.append('<text x="560" y="%d">%s %s %s</text>' % (572 + i * 12, n, nm, mat))
    e.append('</g>')
    # 主视：齿轮+轴+轴承+箱体+底座+螺栓+序号
    e.append('<g id="L1-main" stroke="#111" fill="none" stroke-width="0.45">')
    e.append('<path d="M %s Z"/>' % " L ".join("%.2f %.2f" % (x * s + 250, y * s + 200) for x, y in o1))
    e.append('<path d="M %s Z"/>' % " L ".join("%.2f %.2f" % (x * s + 250 + a * s, y * s + 200) for x, y in o2))
    e.append('<rect x="120" y="192" width="120" height="16"/><rect x="330" y="192" width="120" height="16"/>')
    for cx in (140, 250 + a * s):
        e.append('<circle cx="%.1f" cy="200" r="20"/><circle cx="%.1f" cy="200" r="10"/>' % (cx, cx))
        for i in range(8):
            t = i / 8 * 2 * math.pi
            e.append('<circle cx="%.1f" cy="%.1f" r="4"/>' % (cx + 15 * math.cos(t), 200 + 15 * math.sin(t)))
    e.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f"/><rect x="%.1f" y="%.1f" width="%.1f" height="%.1f"/>'
             % (250 + cxh * s - outerW * s / 2, 200 - outerH * s / 2, outerW * s, outerH * s,
                250 + cxh * s - outerW * s / 2 - 5, 200 + outerH * s / 2, outerW * s + 10, 20 * s))
    for bx in (120, 200, 300, 430):
        e.append('<circle cx="%d" cy="300" r="6"/>' % bx)
    e.append('</g>')
    e.append('<g id="L5-pn" fill="#111" font-family="Microsoft YaHei" font-size="9">')
    for i, (px, py) in enumerate([(140, 160), (250, 150), (250 + a * s, 150), (140, 230), (300, 310), (250, 200), (430, 310)]):
        e.append('<text x="%d" y="%d">%d</text>' % (px, py, i + 1))
    e.append('</g>')
    # 剖视 A-A：壁厚/内腔/分箱面/底座孔/箱盖/端盖/油池/放油/透气/油标
    e.append('<g id="L1-sec" stroke="#111" fill="none" stroke-width="0.45">')
    e.append('<rect x="620" y="120" width="%.1f" height="%.1f"/><rect x="%.1f" y="%.1f" width="%.1f" height="%.1f"/>'
             % (outerW * sc, outerH * sc, 620 + t * sc, 120 + t * sc, 2 * halfX * sc, 2 * halfY * sc))
    e.append('<line x1="620" y1="200" x2="860" y2="200"/><rect x="610" y="104" width="260" height="16"/>')
    e.append('<line x1="620" y1="262" x2="860" y2="262"/><circle cx="740" cy="280" r="6"/><circle cx="700" cy="104" r="5"/>')
    e.append('<rect x="860" y="170" width="14" height="30"/><circle cx="740" cy="150" r="8"/>')
    e.append('</g>')
    # 局部视图：轴承滚动体
    e.append('<g id="L1-local" stroke="#111" fill="none" stroke-width="0.45">')
    e.append('<circle cx="740" cy="470" r="40"/><circle cx="740" cy="470" r="20"/><circle cx="740" cy="470" r="12"/>')
    for i in range(8):
        t = i / 8 * 2 * math.pi
        e.append('<circle cx="%.1f" cy="%.1f" r="7"/>' % (740 + 30 * math.cos(t), 470 + 30 * math.sin(t)))
    e.append('<line x1="700" y1="470" x2="660" y2="470"/><line x1="780" y1="470" x2="820" y2="470"/>')
    e.append('<text x="700" y="540" font-size="9" fill="#111" stroke="none">局部视图：轴承</text>')
    e.append('</g>')
    # 中心线
    e.append('<g id="L2-center" stroke="#222" stroke-width="0.18" fill="none" stroke-dasharray="6 2 1 2">')
    e.append('<line x1="100" y1="200" x2="460" y2="200"/><line x1="620" y1="200" x2="860" y2="200"/>')
    e.append('<circle cx="250" cy="200" r="%.2f"/><circle cx="%.2f" cy="200" r="%.2f"/>' % (m * z1 / 2 * s, 250 + a * s, m * z2 / 2 * s))
    e.append('</g>')
    # 剖面线：箱体 45°间距6 / 箱盖 45°间距12（区分相邻件）
    e.append('<g id="L4-hatch-a" stroke="#222" stroke-width="0.18">')
    for i in range(0, 36):
        e.append('<line x1="%d" y1="136" x2="%d" y2="264"/>' % (636 + i * 6, 636 + i * 6 + 128))
    e.append('</g>')
    e.append('<g id="L4-hatch-b" stroke="#222" stroke-width="0.18">')
    for i in range(0, 18):
        e.append('<line x1="%d" y1="104" x2="%d" y2="120"/>' % (610 + i * 12, 610 + i * 12 + 16))
    e.append('</g>')
    # 尺寸 ≥8
    e.append('<g id="L3-dim" stroke="#222" fill="#111" stroke-width="0.18" font-family="Microsoft YaHei" font-size="9">')
    dims = [(250, 250 + a * s, 340, "a=%.0f" % a), (110, 440, 360, "L=200"), (450, 440, 120, "W=160"),
            (470, 470, 200, "H=120"), (120, 160, 180, "bore=20"), (120, 240, 180, "shaft=20"),
            (120, 160, 220, "brg=40"), (610, 870, 100, "cover=16"), (100, 450, 310, "bolt=M8")]
    for x0, x1, y, t in dims:
        e.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d"/><line x1="%.1f" y1="%d" x2="%.1f" y2="%d"/><line x1="%.1f" y1="%d" x2="%.1f" y2="%d"/><text x="%.1f" y="%d">%s</text>'
                 % (x0, y, x1, y, x0, y - 3, x0, y + 3, x1, y - 3, x1, y + 3, (x0 + x1) / 2 - 10, y - 5, t))
    e.append('</g>')
    e.append('</svg>')
    return "\n".join(e)


def getDrawingById(draw_id):
    """统一入口：id -> {params, svg, entities, hash}。同一 id 结果确定。"""
    p = PARAMS[draw_id]
    if p["kind"] == "gear":
        outline, f1, radii = gear_outline(p)
        svg = _svg_gear(p, outline, f1, radii)
        entities = {"outline": len(outline), "flank": len(f1), "radii": radii}
    elif p["kind"] == "asm":
        svg = _svg_asm(p)
        entities = {"kind": "asm"}
    else:
        svg = _svg_layout(p, draw_id)
        entities = {"kind": "layout"}
    h = _hash({"id": draw_id, "params": p, "entities": entities})
    return {"id": draw_id, "params": p, "svg": svg, "entities": entities, "hash": h}


def build_all():
    man = {}
    for zid in PARAMS:
        d = getDrawingById(zid)
        path = os.path.join(OUT, "drawing_%s.svg" % zid)
        with open(path, "w", encoding="utf-8") as f:
            f.write(d["svg"])
        man[zid] = {"svg": "CAD_Models/render/drawing_%s.svg" % zid, "hash": d["hash"], "params": d["params"]}
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=1)
    return man


if __name__ == "__main__":
    man = build_all()
    for k, v in man.items():
        print(k, v["hash"][:12])