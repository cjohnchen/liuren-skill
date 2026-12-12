#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第三轮：发用取法 + 三传生成，全库自动核对。
规则由人（我）写出，机器只负责跑；命中率即能力分数。
"""
import json, re, sys, collections

D = "子丑寅卯辰巳午未申酉戌亥"
GAN = "甲乙丙丁戊己庚辛壬癸"
JI = {"甲": "寅", "乙": "辰", "丙": "巳", "丁": "未", "戊": "巳",
      "己": "未", "庚": "申", "辛": "戌", "壬": "亥", "癸": "丑"}
WXZ = {"寅": "木", "卯": "木", "巳": "火", "午": "火", "申": "金", "酉": "金",
       "亥": "水", "子": "水", "辰": "土", "戌": "土", "丑": "土", "未": "土"}
WXG = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
       "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}   # A 克 B
HE = {"甲": "己", "己": "甲", "乙": "庚", "庚": "乙", "丙": "辛", "辛": "丙",
      "丁": "壬", "壬": "丁", "戊": "癸", "癸": "戊"}
MA = {"申": "寅", "子": "寅", "辰": "寅", "寅": "申", "午": "申", "戌": "申",
      "巳": "亥", "酉": "亥", "丑": "亥", "亥": "巳", "卯": "巳", "未": "巳"}
SANHE = [set("申子辰"), set("亥卯未"), set("寅午戌"), set("巳酉丑")]
MENG = set("寅申巳亥"); ZHONG = set("子午卯酉")
XING = {"子": "卯", "卯": "子", "寅": "巳", "巳": "申", "申": "寅", "丑": "戌",
        "戌": "未", "未": "丑", "辰": "辰", "午": "午", "酉": "酉", "亥": "亥"}


def chong(z):
    return D[(D.index(z) + 6) % 12]


def xing(z):
    """刑；自刑者取冲（伏吟行刑不能自刑）"""
    x = XING[z]
    return chong(z) if x == z else x

FLAGS = {"xing": True, "mao": True, "bazhuan": True, "jianji": True, "moxiu": True}

# 涉害取用规则：
#   "meng"  孟仲季优先——临孟取（见机）→ 临仲取（察微）→ 余取（缀瑕），
#           同类内再比涉害深浅；全同则复等（刚日干上、柔日支上）。
#   "depth" 涉害深浅优先——先比涉害重数，深浅同再按孟→仲→季（旧法，保留）。
SHEHAI_RULE = "meng"


def set_shehai_rule(rule):
    """切换涉害取用规则；返回切换后的规则名。"""
    global SHEHAI_RULE
    r = str(rule or "").strip().lower()
    if r in ("meng", "孟", "孟仲季", "jianji"):
        SHEHAI_RULE = "meng"
    elif r in ("depth", "深浅", "涉害深浅", "shenqian"):
        SHEHAI_RULE = "depth"
    else:
        raise ValueError("涉害规则只能是 meng（孟仲季）或 depth（涉害深浅）")
    return SHEHAI_RULE

FIXZ = {"西": "酉", "卵": "卯", "已": "巳", "戍": "戌", "末": "未", "卬": "卯"}


def fx(s):
    return "".join(FIXZ.get(c, c) for c in (s or ""))


def tp(jiang, shi):
    j, s = D.index(jiang), D.index(shi)
    return {D[d]: D[(d + j - s) % 12] for d in range(12)}


def ke(a, b):
    return KE.get(a) == b


def sike(day, t):
    g, z = day[0], day[1]
    a = t[JI[g]]; b = t[a]; c = t[z]; d = t[c]
    return [(WXG[g], a), (WXZ[a], b), (WXZ[z], c), (WXZ[c], d)]   # (下五行, 上神)


def yang(day):
    return day[0] in "甲丙戊庚壬"


def bi(day, zhi):
    """与日干比：同阴阳"""
    return (GAN.index(day[0]) % 2) == (D.index(zhi) % 2)


def shehai(day, t, cand):
    """涉害深浅：从天盘支所临地盘位起，顺行归本家，途中被地盘支克者计深"""
    inv = {v: k for k, v in t.items()}
    sc = {}
    for X in cand:
        i0 = D.index(inv[X]); i1 = D.index(X)
        n = (i1 - i0) % 12
        cnt = 0
        for k in range(1, n + 1):
            z = D[(i0 + k) % 12]
            if ke(WXZ[z], WXZ[X]):
                cnt += 1
        sc[X] = cnt
    return sc


def _uniq(seq):
    out = []
    for x in seq:
        if x not in out:
            out.append(x)
    return out


def _deepest(pool, sc):
    mx = max(sc[u] for u in pool)
    return [u for u in pool if sc[u] == mx]


def _tie(day, t, cand, tag, sc):
    """同类候选：先比涉害深浅；仍同则复等（刚日干上、柔日支上）。"""
    if len(cand) == 1:
        return cand[0], tag, str(sc)
    deep = _deepest(cand, sc)
    if len(deep) == 1:
        return deep[0], tag, str(sc)
    gu = t[JI[day[0]]]          # 干上神
    zhi = t[day[1]]             # 支上神
    pref, other = (gu, zhi) if yang(day) else (zhi, gu)
    if pref in deep:
        return pref, tag, str(sc)
    if other in deep:
        return other, tag, str(sc)
    return deep[0], tag, str(sc)


def pick(day, t, us, tag, rule=None):
    """多候选：比用 → 涉害。

    rule="meng"（默认）：孟仲季优先——临孟取（见机）→ 临仲取（察微）→
                         余取（缀瑕）；同类内再比涉害深浅。
    rule="depth"       ：涉害深浅优先——先比深浅，深浅同再按孟→仲→季（旧法）。
    """
    rule = SHEHAI_RULE if rule is None else rule
    if rule not in ("meng", "depth"):
        raise ValueError("涉害规则只能是 meng 或 depth")
    if len(us) == 1:
        return us[0], tag + "独用", ""
    bs = [u for u in us if bi(day, u)]
    if len(bs) == 1:
        return bs[0], tag + "比用", ""
    pool = bs if bs else us

    if rule == "meng":
        cands = _uniq(pool)
        sc = shehai(day, t, cands)
        inv = {v: k for k, v in t.items()}
        for cats, nm in ((MENG, "见机"), (ZHONG, "察微")):
            sub = [u for u in cands if inv[u] in cats]   # 临地盘孟／仲位
            if sub:
                return _tie(day, t, sub, tag + "涉害" + nm, sc)
        return _tie(day, t, cands, tag + "涉害缀瑕", sc)

    # 旧法：涉害深浅优先，保留原样
    sc = shehai(day, t, pool)
    mx = max(sc.values())
    deep = [u for u in pool if sc[u] == mx]
    if len(deep) == 1:
        return deep[0], tag + "涉害", str(sc)
    inv2 = {v: k for k, v in t.items()}
    mg = [u for u in deep if (inv2[u] if FLAGS["jianji"] else u) in MENG]   # 临地盘孟位（见机）
    if mg:
        return mg[0], tag + "涉害见机", str(sc)
    zh = [u for u in deep if (inv2[u] if FLAGS["jianji"] else u) in ZHONG]  # 临地盘仲位（察微）
    if zh:
        return zh[0], tag + "涉害察微", str(sc)
    return deep[0], tag + "涉害缀瑕", str(sc)


def chu(day, jiang, shi, rule=None):
    """定初传，返回 (初传, 取用法名, 说明)；rule 见 pick()。"""
    t = tp(jiang, shi)
    sk = sike(day, t)
    zei = [u for dn, u in sk if ke(dn, WXZ[u])]
    kk = [u for dn, u in sk if ke(WXZ[u], dn)]
    if jiang == shi:                                     # 伏吟
        if zei or kk:
            return pick(day, t, zei or kk, "伏吟有克-", rule)
        return (t[JI[day[0]]] if yang(day) else t[day[1]]), "伏吟-自任自信", ""
    if (D.index(jiang) - D.index(shi)) % 12 == 6:        # 返吟
        if zei or kk:
            return pick(day, t, zei or kk, "返吟有克-", rule)
        return MA[day[1]], "返吟-无亲取马", ""
    # 贼克
    us = zei if zei else kk
    if us:
        return pick(day, t, us, ("贼克-" if zei else "克克-"), rule)
    # 八专：干支同位，止有二课，无克则刚日干上顺数三、柔日四课上逆数三
    if JI[day[0]] == day[1] and FLAGS["bazhuan"]:
        if yang(day):
            return D[(D.index(t[JI[day[0]]]) + 2) % 12], "八专-刚日顺三", ""
        return D[(D.index(sk[3][1]) - 2) % 12], "八专-柔日逆三", ""
    # 遥克
    ups = [u for _, u in sk[1:]]
    yao = [u for u in ups if ke(WXZ[u], WXG[day[0]])]
    if yao:
        if len(yao) == 1:
            return yao[0], "遥克-蒿矢", ""
        bs = [u for u in yao if bi(day, u)]
        return (bs or yao)[0], "遥克-蒿矢比用", ""
    fan = [u for u in ups if ke(WXG[day[0]], WXZ[u])]
    if fan:
        if len(fan) == 1:
            return fan[0], "遥克-弹射", ""
        bs = [u for u in fan if bi(day, u)]
        return (bs or fan)[0], "遥克-弹射比用", ""
    # 别责（不备）：四课有重复，实止三课。必须在"无克、无遥克"之后判——
    # 置于遥克之前会抢走本应走遥克的课（回归中 8/10 例如此）。
    if len({u for _, u in sk}) < 4 and FLAGS["bazhuan"]:
        if yang(day):
            return t[JI[HE[day[0]]]], "别责-刚日干合", ""
        return D[(D.index(day[1]) + 4) % 12], "别责-柔日支前三合", ""
    # 昴星
    inv = {v: k for k, v in t.items()}
    if yang(day):
        return t["酉"], "昴星-虎视", ""
    return inv["酉"], "昴星-冬蛇掩目", ""


def sanchuan(day, jiang, shi, rule=None):
    c1, mode, note = chu(day, jiang, shi, rule)
    if not c1:
        return None, mode
    t = tp(jiang, shi)
    gu = t[JI[day[0]]]          # 干上神
    zh = t[day[1]]              # 支上神
    if jiang == shi and FLAGS["xing"]:     # 伏吟：行刑
        # 初传自刑者（辰午酉亥）不能自刑成链，中传改取"另一上神"（刚日支上、柔日干上），
        # 末传仍取中传之刑（自刑取冲）。实证三例：壬午亥→午→子、乙酉辰→酉→卯、
        # 辛酉酉→戌→未；初传非自刑者仍走刑链（11/11 全对）。
        if XING[c1] == c1:
            c2 = zh if c1 == gu else gu     # 取"另一上神"：初在干上则取支上，反之取干上
        else:
            c2 = xing(c1)
        c3 = xing(c2)
    elif "虎视" in mode and FLAGS["mao"]:  # 昴星刚日：中支上、末干上
        c2, c3 = zh, gu
    elif "冬蛇" in mode and FLAGS["mao"]:  # 昴星柔日：中干上、末支上
        c2, c3 = gu, zh
    elif "别责" in mode and FLAGS["mao"]:  # 别责：中末皆取干上
        c2 = c3 = gu
    elif "八专" in mode and FLAGS["bazhuan"]:  # 八专：四课止二神，中末皆取干上
        c2 = c3 = gu
    elif "返吟-无亲取马" in mode:   # 返吟无克（无亲）：初取马，中取支上、末取干上。
        # 实证：丁未日午将子时童巡检案，原文巳→丑→丑。
        # 注意：返吟"有克"型仍走递传——127 例返吟课例里递传对 118、支上干上对 1（就是这例）。
        c2, c3 = zh, gu
    else:
        c2, c3 = t[c1], t[c1]
        c2 = t[c1]; c3 = t[c2]
    return [c1, c2, c3], mode


def parse(raw):
    head = raw[:220]
    info = {}
    m = re.search(r"([甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥])日\s*([子丑寅卯辰巳午未申酉戌亥])将\s*([子丑寅卯辰巳午未申酉戌亥])时", head)
    if m:
        info["day"], info["jiang"], info["shi"] = [fx(x) for x in m.groups()]
    m3 = re.search(r"三传\s*[：:]\s*([^\n【]{0,80})", raw)
    if m3:
        seg = re.sub(r"[（(][^）)]*[）)]", "", m3.group(1))      # 去括号内六亲/天将
        if FLAGS["moxiu"]:
            seg = seg.replace("末传", "").replace("初传", "").replace("中传", "")
            seg = re.sub(r"^\s*末", "", seg)
        seg = fx(seg)
        zs = [c for c in seg if c in D]
        if len(zs) >= 3:
            info["chuan"] = zs[:3]
    return info


if __name__ == "__main__":
    d = json.load(open("data/cases3.json", encoding="utf-8"))
    st = collections.Counter()
    bad = collections.defaultdict(list)
    for i, x in enumerate(d):
        info = parse(x["raw"])
        if not (info.get("day") and info.get("jiang") and info.get("shi") and info.get("chuan")):
            st["无法解析"] += 1; continue
        pred, mode = sanchuan(info["day"], info["jiang"], info["shi"])
        if not pred:
            st["引擎未定"] += 1; continue
        true = info["chuan"]
        ok1 = pred[0] == true[0]
        ok3 = pred == true
        st["用例"] += 1
        st["初传对" if ok1 else "初传错"] += 1
        st["三传全对" if ok3 else "三传错"] += 1
        if not ok1:
            bad[mode].append((i, info["day"], info["jiang"], info["shi"], true, pred))
    tot = st["用例"]
    print(f"用例 {tot}  初传命中 {st['初传对']} ({st['初传对']/tot:.1%})  三传全中 {st['三传全对']} ({st['三传全对']/tot:.1%})")
    print("取用法错误分布：")
    for k, v in sorted(bad.items(), key=lambda x: -len(x[1])):
        print(f"  {k:22s} {len(v):4d}")
