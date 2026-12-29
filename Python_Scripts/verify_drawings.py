# -*- coding: utf-8 -*-
"""图纸精度验收：理论值 vs 图元实测、渐开线偏差、哈希一致性、图层/标注/图元数。"""
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gear_drawing as gd

ALPHA = gd.ALPHA


def measure(p, svg):
    outline, f1, radii = gd.gear_outline(p)
    m, z = p["m"], p["z"]
    ra_meas = max(math.hypot(x, y) for x, y in outline) * 2
    rf_meas = min(math.hypot(x, y) for x, y in outline) * 2
    db_meas = 2 * float(re.search(r'class="rb" r="([\d.]+)"', svg).group(1))
    rb = m * z / 2 * math.cos(ALPHA)
    halfbase = math.pi / (2 * z) + gd.inv(ALPHA)
    dev = 0
    for x, y in f1:
        rk = math.hypot(x, y)
        ak = math.acos(min(1, rb / rk))
        off_exp = halfbase - gd.inv(ak)
        off_act = abs(math.atan2(abs(y), x))
        dev = max(dev, abs(off_act - off_exp) * rk)
    return {
        "da_t": m * (z + 2), "da_m": ra_meas,
        "db_t": m * z * math.cos(ALPHA), "db_m": db_meas,
        "df_t": m * (z - 2.5), "df_m": rf_meas,
        "flank_n": len(f1), "dev": dev, "outline_n": len(outline),
    }


def layers_count(svg):
    pre = set()
    for i in range(1, 7):
        if ('id="L%d' % i) in svg:
            pre.add(i)
    return len(pre)


def dims_count(svg):
    if 'id="L3-dim"' not in svg:
        return 0
    seg = svg.split('id="L3-dim"')[1].split('</g>')[0]
    return seg.count('<text')


if __name__ == "__main__":
    man = gd.build_all()
    print("== 哈希表（同 id 两次生成）==")
    for zid in gd.PARAMS:
        h1 = gd.getDrawingById(zid)["hash"]
        h2 = gd.getDrawingById(zid)["hash"]
        print("%-12s %s  stable=%s" % (zid, h1[:16], h1 == h2))
    print("== 去重（图元哈希）==")
    hs = [man[k]["hash"] for k in gd.PARAMS]
    print("unique=%d / total=%d" % (len(set(hs)), len(hs)))
    print("== 齿轮精度（理论 vs 实测, mm）==")
    for zid in ("gear-pinion", "gear-wheel"):
        p = gd.PARAMS[zid]
        d = gd.getDrawingById(zid)
        r = measure(p, d["svg"])
        print(zid, "z=%d" % p["z"],
              "da %.4f/%.4f(%.4f) db %.4f/%.4f(%.4f) df %.4f/%.4f(%.4f) flank=%d dev=%.5f outline=%d"
              % (r["da_t"], r["da_m"], abs(r["da_t"] - r["da_m"]),
                 r["db_t"], r["db_m"], abs(r["db_t"] - r["db_m"]),
                 r["df_t"], r["df_m"], abs(r["df_t"] - r["df_m"]),
                 r["flank_n"], r["dev"], r["outline_n"]))
    print("== 图层/标注/图元随 z 增长 ==")
    for zid in ("gear-pinion", "gear-wheel"):
        d = gd.getDrawingById(zid)
        print(zid, "layers=%d dims=%d outline=%d" % (layers_count(d["svg"]), dims_count(d["svg"]), d["entities"]["outline"]))
    print("== 全图对照表（id → 图元/图层/标注/哈希）==")

    def tagcount(svg):
        return sum(len(re.findall(r"<%s[\s>]" % t, svg)) for t in ["line", "circle", "rect", "path", "text", "polygon"])
    for zid in gd.PARAMS:
        d = gd.getDrawingById(zid)
        print("%-12s ent=%d layers=%d dims=%d hash=%s" % (zid, tagcount(d["svg"]), layers_count(d["svg"]), dims_count(d["svg"]), d["hash"][:10]))