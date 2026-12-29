# -*- coding: utf-8 -*-
"""为车间各铭牌生成专属 CAD 线框图（一对一、互不重复）。输出 CAD_Models/render/<zone>.svg。"""
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "CAD_Models", "render")
os.makedirs(OUT, exist_ok=True)

ZH = {"warehouse": "仓库", "finished": "成品", "cnc": "数控加工",
      "assembly": "装配", "charging": "充电"}


class S:
    def __init__(self, w=900, h=620):
        self.w, self.h = w, h
        self.e = ['<?xml version="1.0"?>',
                  '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % (w, h, w, h),
                  '<rect width="%d" height="%d" fill="#ffffff"/>' % (w, h),
                  '<rect x="10" y="10" width="%d" height="%d" fill="none" stroke="#222" stroke-width="2"/>' % (w - 20, h - 20)]

    def line(self, x0, y0, x1, y1, sw=1.5):
        self.e.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#222" stroke-width="%.2f"/>' % (x0, y0, x1, y1, sw))

    def rect(self, x, y, w, h, sw=1.5):
        self.e.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="none" stroke="#222" stroke-width="%.2f"/>' % (x, y, w, h, sw))

    def circle(self, cx, cy, r, sw=1.5):
        self.e.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="#222" stroke-width="%.2f"/>' % (cx, cy, r, sw))

    def text(self, x, y, t, size=13):
        self.e.append('<text x="%.1f" y="%.1f" font-size="%d" fill="#111" font-family="Microsoft YaHei">%s</text>' % (x, y, size, t))

    def dimH(self, x0, x1, y, t):
        self.line(x0, y, x1, y); self.line(x0, y - 4, x0, y + 4); self.line(x1, y - 4, x1, y + 4)
        self.text((x0 + x1) / 2 - 16, y - 6, t)

    def dimV(self, x, y0, y1, t):
        self.line(x, y0, x, y1); self.line(x - 4, y0, x + 4, y0); self.line(x - 4, y1, x + 4, y1)
        self.text(x - 40, (y0 + y1) / 2 + 4, t)

    def gear(self, cx, cy, r, teeth=24):
        pts = []
        for i in range(teeth):
            a = i / teeth * 2 * math.pi
            rr = r if i % 2 else r * 1.12
            pts.append("%.1f,%.1f" % (cx + rr * math.cos(a), cy + rr * math.sin(a)))
        self.e.append('<polygon points="%s" fill="none" stroke="#222" stroke-width="2"/>' % " ".join(pts))

    def title(self, zone):
        self.rect(self.w - 270, self.h - 80, 260, 70)
        self.text(self.w - 260, self.h - 60, "图号 DWG-" + zone.upper())
        self.text(self.w - 260, self.h - 40, "比例 1:1 单位 mm")
        self.text(self.w - 260, self.h - 20, ZH[zone] + " · 专属图纸")

    def save(self, zone):
        self.title(zone)
        self.e.append('</svg>')
        p = os.path.join(OUT, zone + ".svg")
        with open(p, "w", encoding="utf-8") as f:
            f.write("\n".join(self.e))
        return p


def warehouse():
    s = S(); cx = 300
    for i in range(2):  # 立柱
        s.rect(cx - 150 + i * 300, 150, 10, 270)
    for i in range(3):  # 层板
        s.rect(cx - 150, 170 + i * 90, 310, 10)
    for i in range(3):  # 货
        for j in range(3):
            s.rect(cx - 140 + j * 100, 185 + i * 90, 85, 60)
    s.dimV(cx + 180, 150, 420, "H=270")
    s.dimH(cx - 150, cx + 160, 450, "W=310")
    s.text(cx - 40, 130, "立体料架")
    return s.save("warehouse")


def finished():
    s = S(); cx = 300
    s.rect(cx - 115, 400, 230, 16)  # 托盘
    for i in range(3):
        s.rect(cx - 95, 355 - i * 55, 190, 45)
    s.dimV(cx + 140, 245, 416, "堆高=171")
    s.dimH(cx - 115, cx + 115, 450, "托盘=230")
    s.text(cx - 60, 225, "成品托盘码放")
    return s.save("finished")


def cnc():
    s = S(); cx, cy = 300, 280
    s.gear(cx, cy, 110)
    s.circle(cx, cy, 33); s.circle(cx, cy, 12)
    s.rect(cx - 4, cy - 40, 8, 16)  # 键槽示意
    s.dimH(cx - 123, cx + 123, cy + 150, "da=148")
    s.dimH(cx - 110, cx + 110, cy + 182, "d=144")
    s.dimV(cx + 150, cy - 110, cy + 110, "df=139")
    s.text(cx - 50, cy - 140, "齿轮零件图")
    return s.save("cnc")


def assembly():
    s = S(); cx, cy = 300, 280
    s.gear(cx - 90, cy, 80); s.gear(cx + 90, cy, 110)
    s.circle(cx - 90, cy, 24); s.circle(cx + 90, cy, 30)
    s.rect(cx - 170, cy - 150, 340, 300, 2)  # 箱体
    s.rect(cx - 170, cy - 158, 340, 8)       # 顶盖
    s.dimH(cx - 90, cx + 90, cy + 180, "a=96")
    s.text(cx - 60, cy - 175, "齿轮箱装配图")
    return s.save("assembly")


def charging():
    s = S(); cx = 300
    s.rect(cx - 45, 160, 90, 210, 2)   # 桩体
    s.rect(cx - 28, 182, 56, 44)       # 屏
    s.rect(cx - 12, 300, 24, 40)       # 接口
    s.e.append('<path d="M %.1f %.1f A 40 40 0 0 1 %.1f %.1f" fill="none" stroke="#222" stroke-width="1.5"/>'
               % (cx + 45, 340, cx + 125, 340))  # 电缆
    s.rect(cx + 125, 320, 90, 40)      # AGV
    s.circle(cx + 145, 365, 8); s.circle(cx + 195, 365, 8)
    s.dimV(cx - 80, 160, 370, "H=210")
    s.text(cx - 60, 140, "AGV 充电桩")
    return s.save("charging")


if __name__ == "__main__":
    for fn in (warehouse, finished, cnc, assembly, charging):
        p = fn()
        print(os.path.basename(p), os.path.getsize(p), "bytes")