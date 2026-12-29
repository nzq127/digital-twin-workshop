# -*- coding: utf-8 -*-
"""把 CAD_Models 下的 DXF 直接渲染成线框 SVG（CAD 风格：白底黑线+图框+标题栏）。"""
import os
import ezdxf

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "CAD_Models")
OUT = os.path.join(SRC, "render")
os.makedirs(OUT, exist_ok=True)

NAMES = ["workshop", "gearbox_asm", "fastener_blocks"]


def render(name):
    doc = ezdxf.readfile(os.path.join(SRC, name + ".dxf"))
    msp = doc.modelspace()
    els, pts = [], []
    for e in msp:
        t = e.dxftype()
        if t == "LINE":
            a = (e.dxf.start.x, e.dxf.start.y); b = (e.dxf.end.x, e.dxf.end.y)
            els.append(("L", a, b)); pts += [a, b]
        elif t == "LWPOLYLINE":
            p = [(x, y) for x, y, *_ in e.get_points()]
            els.append(("P", p, bool(e.closed))); pts += p
        elif t == "CIRCLE":
            c = (e.dxf.center.x, e.dxf.center.y); r = e.dxf.radius
            els.append(("C", c, r)); pts += [(c[0]-r, c[1]-r), (c[0]+r, c[1]+r)]
        elif t == "ARC":
            c = (e.dxf.center.x, e.dxf.center.y); r = e.dxf.radius
            els.append(("A", c, r, e.dxf.start_angle, e.dxf.end_angle))
            pts += [(c[0]-r, c[1]-r), (c[0]+r, c[1]+r)]
        elif t == "TEXT":
            els.append(("T", (e.dxf.insert.x, e.dxf.insert.y), e.dxf.text, e.dxf.height))
            pts.append((e.dxf.insert.x, e.dxf.insert.y))
    if not pts:
        return None
    minX = min(p[0] for p in pts); maxX = max(p[0] for p in pts)
    minY = min(p[1] for p in pts); maxY = max(p[1] for p in pts)
    w = max(maxX - minX, 1); h = max(maxY - minY, 1)
    pad = 30
    s = min(960 / w, 640 / h)
    W, H = w * s + 2 * pad, h * s + 2 * pad

    def X(x): return (x - minX) * s + pad
    def Y(y): return (maxY - y) * s + pad

    out = ['<?xml version="1.0"?>',
           '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (W, H, W, H),
           '<rect width="%d" height="%d" fill="#ffffff"/>' % (W, H),
           '<rect x="6" y="6" width="%d" height="%d" fill="none" stroke="#222" stroke-width="2"/>' % (W - 12, H - 12)]
    sw = max(1.2, 2 / s)
    for el in els:
        k = el[0]
        if k == "L":
            out.append('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="#222" stroke-width="%.2f"/>'
                       % (X(el[1][0]), Y(el[1][1]), X(el[2][0]), Y(el[2][1]), sw))
        elif k == "P":
            p = el[1]; tag = "polygon" if el[2] else "polyline"
            out.append('<%s points="%s" fill="none" stroke="#222" stroke-width="%.2f"/>'
                       % (tag, " ".join("%.2f,%.2f" % (X(q[0]), Y(q[1])) for q in p), sw))
        elif k == "C":
            out.append('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="none" stroke="#222" stroke-width="%.2f"/>'
                       % (X(el[1][0]), Y(el[1][1]), el[2] * s, sw))
        elif k == "A":
            c, r, a0, a1 = el[1], el[2], el[3], el[4]
            import math
            x0 = c[0] + r * math.cos(math.radians(a0)); y0 = c[1] + r * math.sin(math.radians(a0))
            x1 = c[0] + r * math.cos(math.radians(a1)); y1 = c[1] + r * math.sin(math.radians(a1))
            out.append('<path d="M %.2f %.2f A %.2f %.2f 0 0 1 %.2f %.2f" fill="none" stroke="#222" stroke-width="%.2f"/>'
                       % (X(x0), Y(y0), r * s, r * s, X(x1), Y(y1), sw))
        elif k == "T":
            out.append('<text x="%.2f" y="%.2f" font-size="%.2f" fill="#111" font-family="Microsoft YaHei">%s</text>'
                       % (X(el[1][0]), Y(el[1][1]), el[3] * s, el[2]))
    # 标题栏
    tbw, tbh = 260, 70
    out.append('<rect x="%d" y="%d" width="%d" height="%d" fill="none" stroke="#222" stroke-width="1.5"/>'
               % (W - tbw - 10, H - tbh - 10, tbw, tbh))
    out.append('<text x="%d" y="%d" font-size="14" fill="#111" font-family="Microsoft YaHei">图号 DWG-%s</text>'
               % (W - tbw, H - tbh + 12, name.upper()))
    out.append('<text x="%d" y="%d" font-size="12" fill="#111" font-family="Microsoft YaHei">比例 1:1 单位 mm DXF 渲染</text>'
               % (W - tbw, H - tbh + 32))
    out.append('<text x="%d" y="%d" font-size="12" fill="#111" font-family="Microsoft YaHei">数字孪生车间 · 当前加工图纸</text>'
               % (W - tbw, H - tbh + 52))
    out.append('</svg>')
    path = os.path.join(OUT, name + ".svg")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    return path


if __name__ == "__main__":
    for n in NAMES:
        p = render(n)
        print(n, "->", p, os.path.getsize(p) if p else 0, "bytes")