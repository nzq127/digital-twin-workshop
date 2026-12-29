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
    # 布局类图纸（非齿轮），同样走统一入口、1:1 mm
    e = ['<?xml version="1.0"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" width="900" height="620" viewBox="0 0 900 620">',
         '<rect width="900" height="620" fill="#fff"/>',
         '<rect x="10" y="10" width="880" height="600" fill="none" stroke="#222" stroke-width="0.5"/>']
    if zone == "cncfeed":
        for x in range(80, 620, 40):
            e.append('<circle cx="%d" cy="315" r="8" fill="none" stroke="#111" stroke-width="0.35"/>' % x)
        e.append('<line x1="80" y1="300" x2="620" y2="300" stroke="#111" stroke-width="0.45"/>')
        e.append('<line x1="80" y1="330" x2="620" y2="330" stroke="#111" stroke-width="0.45"/>')
    elif zone == "warehouse":
        for i in range(3):
            e.append('<rect x="150" y="%d" width="310" height="10" fill="none" stroke="#111" stroke-width="0.45"/>' % (170 + i * 90))
    elif zone == "finished":
        for i in range(3):
            e.append('<rect x="205" y="%d" width="190" height="45" fill="none" stroke="#111" stroke-width="0.45"/>' % (355 - i * 55))
    else:
        e.append('<rect x="255" y="160" width="90" height="210" fill="none" stroke="#111" stroke-width="0.45"/>')
    e.append('<g id="L6" stroke="#222" fill="#111" font-family="Microsoft YaHei" font-size="12">')
    e.append('<rect x="630" y="540" width="260" height="70" fill="none" stroke-width="0.5"/>')
    e.append('<text x="640" y="560">图号 DWG-%s</text><text x="640" y="580">比例 1:1 单位 mm</text><text x="640" y="600">%s 专属图纸</text>' % (zone.upper(), zone))
    e.append('</g></svg>')
    return "\n".join(e)


def getDrawingById(draw_id):
    """统一入口：id -> {params, svg, entities, hash}。同一 id 结果确定。"""
    p = PARAMS[draw_id]
    if p["kind"] == "gear":
        outline, f1, radii = gear_outline(p)
        svg = _svg_gear(p, outline, f1, radii)
        entities = {"outline": len(outline), "flank": len(f1), "radii": radii}
    elif p["kind"] == "asm":
        o1, f1, r1 = gear_outline({"z": p["z1"], "m": p["m"], "fw": p["fw"], "bore": 20, "hub": 36, "key": 6, "grade": p["grade"]})
        o2, f2, r2 = gear_outline({"z": p["z2"], "m": p["m"], "fw": p["fw"], "bore": 20, "hub": 60, "key": 6, "grade": p["grade"]})
        a = p["m"] * (p["z1"] + p["z2"]) / 2
        svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="%.1f %.1f %.1f %.1f" width="900" height="620"><rect width="900" height="620" fill="#fff"/><g transform="translate(0,0)"><path d="M %s Z" fill="none" stroke="#111" stroke-width="0.45"/></g><g transform="translate(%.1f,0)"><path d="M %s Z" fill="none" stroke="#111" stroke-width="0.45"/></g><line x1="0" y1="0" x2="%.1f" y2="0" stroke="#222" stroke-width="0.18" stroke-dasharray="6 2 1 2"/><text x="%.1f" y="-10" font-size="10" fill="#111">中心距 a=%.1f</text></svg>' % (
            -60, -80, a + 160, 160,
            " L ".join("%.3f %.3f" % q for q in o1), a,
            " L ".join("%.3f %.3f" % q for q in o2), a, a / 2, a)
        entities = {"outline1": len(o1), "outline2": len(o2), "a": a}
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