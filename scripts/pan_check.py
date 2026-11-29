#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""盘面核验：把原文标的四课／三传，与按「月将＋时」重算的盘逐案比对。

为什么要有这一步：
  财门第 5 案（#473 己丑日）题面写「七月巳将 庚午时」，原文盘却是丑丑未未／丑戌未——
  这是伏吟盘，须「将＝时」。我照题面起盘，得子亥戌，整案判反。
  材料本身会错（月将标注、时将抄错、盘面抄错），起盘后必须核一遍。

用法：
  python3 pan_check.py                      # 全库统计（需 data/shenyan_cases.json）
  python3 pan_check.py 473 664              # 指定案号，附反解建议
  python3 pan_check.py --one 己丑 巳 午 丑戌未   # 单课：日 将 时 原文三传，直接核
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine as E

D = "子丑寅卯辰巳午未申酉戌亥"
G = "甲乙丙丁戊己庚辛壬癸"
JIANG12 = "贵后阴玄蛇朱合勾青空虎常"
QIN = "官财兄父子"

# 原文把「四课天将」与「四课地支」分成两行，故只按「支 支 支 支」抓
RE_SIKE = re.compile(r"([%s])\s+([%s])\s+([%s])\s+([%s])" % (D, D, D, D))
RE_CHUAN = re.compile(r"([%s])\s+([%s]?)\s*([%s])\s+([%s])" % (QIN, G, D, JIANG12))
RE_RI = re.compile(r"([%s][%s])日" % (G, D))


def parse_pan(raw):
    """返回 (四课四支, 三传三支, 三传三将, 三传三亲)；缺项给空。"""
    m = RE_SIKE.search(raw)
    sike = list(m.groups()) if m else []
    chuan, jiangs, qins = [], [], []
    for mm in RE_CHUAN.finditer(raw):
        q, _dun, z, j = mm.groups()
        if len(chuan) < 3:
            chuan.append(z); jiangs.append(j); qins.append(q)
    return sike, chuan, jiangs, qins


def one(day, jiang, shi, chuan):
    my3, mode = E.sanchuan(day, jiang, shi)
    my4 = [z for _w, z in E.sike(day, E.tp(jiang, shi))]
    ok = "".join(my3) == chuan
    print(f"{day}日 {jiang}将{shi}时：算四课 {''.join(my4)}｜算三传 {''.join(my3)}（{mode}）｜原文三传 {chuan} → "
          + ("一致" if ok else "**不符**"))
    if not ok:
        fix = [j for j in D if "".join(E.sanchuan(day, j, shi)[0]) == chuan]
        if fix:
            print("  反解月将＝" + "／".join(fix)
                  + ("　（含「将＝时」＝伏吟盘：原文按伏吟起课，题面月将标注有误）" if shi in fix else ""))
        else:
            print("  任何月将都排不出原文三传 → 材料有误，整案作废换课")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--one":
        one(*sys.argv[2:6])
        return
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "shenyan_cases.json")
    if not os.path.exists(path):
        print("未找到 data/shenyan_cases.json——单课核验请用："
              "python3 pan_check.py --one 己丑 巳 午 丑戌未")
        return
    cases = json.load(open(path, encoding="utf-8"))
    want = set(sys.argv[1:])

    tot = ok_chuan = ok_ke = 0
    mismatch = []
    for c in cases:
        p = c["sizhu"].split()
        if len(p) != 4 or not c["jiang"]:
            continue
        day, jiang, shi = p[2], c["jiang"], p[3][1]
        sike, chuan, jiangs, qins = parse_pan(c["raw"])
        if len(chuan) != 3:
            continue
        tot += 1
        my3, _mode = E.sanchuan(day, jiang, shi)
        same3 = list(my3) == chuan
        my4 = [z for _w, z in E.sike(day, E.tp(jiang, shi))]
        # 原文四课自右向左写：支阴、支上、干阴、干上
        same4 = bool(sike) and list(reversed(my4)) == sike
        ok_chuan += same3
        ok_ke += bool(same4)
        if not same3:
            fix = [j for j in D if list(E.sanchuan(day, j, shi)[0]) == chuan]
            mismatch.append((c["no"], day, jiang, shi, "".join(chuan), "".join(my3), fix))

    print(f"可解析 {tot} 案：三传一致 {ok_chuan}（{ok_chuan/tot:.1%}）、四课一致 {ok_ke}（{ok_ke/tot:.1%}）")
    print(f"三传不符 {len(mismatch)} 案")
    for no, day, jiang, shi, want3, got3, fix in mismatch[:40]:
        tip = ""
        if fix:
            tip = "反解月将＝" + "／".join(fix)
            if shi in fix:
                tip += "（含「将＝时」＝伏吟盘）"
        print(f"  #{no} {day} 标{jiang}将{shi}时 文{want3} 算{got3} {tip}")
    if want:
        print("\n指定案：")
        for no, day, jiang, shi, want3, got3, fix in mismatch:
            if no in want:
                print(f"  #{no} {day} {jiang}将{shi}时 → {want3} vs {got3} {fix}")


if __name__ == "__main__":
    main()
