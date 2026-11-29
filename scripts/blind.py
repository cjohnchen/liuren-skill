#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""盲测工具：抽案、遮答案、机械排盘。判断留给人，排盘交给机器。"""
import json, re, random, sys, os

D = "子丑寅卯辰巳午未申酉戌亥"
GAN = "甲乙丙丁戊己庚辛壬癸"

# 天干寄宫（丙戊寄巳，丁己寄未，壬寄亥，癸寄丑，乙寄辰，辛寄戌，庚寄申，甲寄寅）
JI = {"甲": "寅", "乙": "辰", "丙": "巳", "丁": "未", "戊": "巳",
      "己": "未", "庚": "申", "辛": "戌", "壬": "亥", "癸": "丑"}

# 阳贵/阴贵（贵人歌）
GUI = {"甲": ("丑", "未"), "戊": ("丑", "未"), "庚": ("丑", "未"),
       "乙": ("子", "申"), "己": ("子", "申"),
       "丙": ("亥", "酉"), "丁": ("亥", "酉"),
       "壬": ("巳", "卯"), "癸": ("巳", "卯"),
       "辛": ("午", "寅")}

JIANG12 = ["贵人", "螣蛇", "朱雀", "六合", "勾陈", "青龙",
           "天空", "白虎", "太常", "玄武", "太阴", "天后"]

# 十二长生：六壬用「五行长生」，不分阴阳、一律顺行——
#   木同起亥（甲乙）、火同起寅（丙丁）、金同起巳（庚辛）、水同起申（壬癸）、
#   土同起申（戊己，随水）。
# 依据：壬占主流用五行派；本库 160 条戊己断言五行派 76.2%（申起）。
# 2026-11-29 订正：旧表按「十干派」（阴干逆行，辛起子）布，导致辛日
#   巳＝死、辰＝墓、子＝长生、亥＝沐浴，四值全反。十干派只作括号对照，
#   见 changsheng_shigan()，不再作正断。
CS = {"甲": "亥", "乙": "亥", "丙": "寅", "丁": "寅", "戊": "申",
      "己": "申", "庚": "巳", "辛": "巳", "壬": "申", "癸": "申"}
# 旧派（十干长生）：阳干顺行、阴干逆行，起点各自不同——戊寅／己酉、辛子、丁酉。
# 2026-11-29 二次订正：原 changsheng_shigan() 误用五行派起点 CS 再阴逆，
#   与五行派只差「半个表」，辛见巳算出「衰」而非「死」——对照栏因此恒错，
#   必须单列 CS10。十干派只作括号对照，正断一律取 changsheng()（五行派）。
CS10 = {"甲": "亥", "乙": "午", "丙": "寅", "丁": "酉", "戊": "寅",
        "己": "酉", "庚": "巳", "辛": "子", "壬": "申", "癸": "卯"}
# 戊己旧派另一种排法（戊寅、己酉），保留以便 A/B 与回退
CS_ALT = {"戊": ("寅", True), "己": ("酉", False)}
CS12 = ["长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养"]

ZHI_WX = {"寅": "木", "卯": "木", "巳": "火", "午": "火",
          "申": "金", "酉": "金", "亥": "水", "子": "水",
          "辰": "土", "戌": "土", "丑": "土", "未": "土"}
# 地支藏干（只取本气，够用）
CANG = {"子": "癸", "丑": "己", "寅": "甲", "卯": "乙", "辰": "戊", "巳": "丙",
        "午": "丁", "未": "己", "申": "庚", "酉": "辛", "戌": "戊", "亥": "壬"}

XUN_KONG = {}  # 由旬首推算

def kong(day_ganzhi):
    """返回该日空亡二支"""
    g = GAN.index(day_ganzhi[0]); z = D.index(day_ganzhi[1])
    # 旬首
    head_z = (z - g) % 12
    # 旬首甲X，空亡为 head_z+10, head_z+11
    return D[(head_z + 10) % 12] + D[(head_z + 11) % 12]

def tianpan(jiang, shi):
    """月将加占时 → 地盘→天盘映射"""
    ji, si = D.index(jiang), D.index(shi)
    return {D[d]: D[(d + ji - si) % 12] for d in range(12)}

def sike(day, tp):
    g, z = day[0], day[1]
    jg = JI[g]
    a = tp[jg]
    b = tp[a]
    c = tp[z]
    d = tp[c]
    return [a, b, c, d]

def jiangbu(day, shi, tp):
    """排十二天将：返回 {天盘支: 将}"""
    g = day[0]
    yang, yin = GUI[g]
    gui = yang if shi in "卯辰巳午未申" else yin
    # 贵人临地盘
    inv = {v: k for k, v in tp.items()}
    pos = inv[gui]
    fwd = pos in "亥子丑寅卯辰"
    out = {}
    idx = D.index(pos)
    for i in range(12):
        p = D[(idx + i) % 12] if fwd else D[(idx - i) % 12]
        out[tp[p]] = JIANG12[i]
    return out, gui, pos, ("顺" if fwd else "逆")

def changsheng(gan, zhi):
    """五行派长生：不分阴阳，一律顺行（正断）。"""
    zhi = fixz(zhi)
    if zhi not in D: return "?"
    st = CS[gan]
    i = (D.index(zhi) - D.index(st)) % 12
    return CS12[i]


def changsheng_shigan(gan, zhi):
    """十干派长生：阳顺阴逆，起点取 CS10（只作括号对照，不作断）。"""
    zhi = fixz(zhi)
    if zhi not in D: return "?"
    st = CS10.get(gan, CS[gan])
    i = (D.index(zhi) - D.index(st)) % 12
    if gan in "甲丙戊庚壬":
        return CS12[i]
    return CS12[(-i) % 12]


def changsheng_alt(gan, zhi):
    """旧派长生（戊寅起、己酉起逆行），供 A/B"""
    if gan not in CS_ALT:
        return changsheng_shigan(gan, zhi)
    st, fwd = CS_ALT[gan]
    i = (D.index(fixz(zhi)) - D.index(st)) % 12
    return CS12[i] if fwd else CS12[(-i) % 12]

def liuqin(gan, zhi):
    zhi = fixz(zhi)
    if zhi not in ZHI_WX: return "?"
    gw = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
          "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}[gan]
    zw = ZHI_WX[zhi]
    sx = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
    ke = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
    if zw == gw: return "兄弟"
    if sx[gw] == zw: return "子孙"
    if sx[zw] == gw: return "父母"
    if ke[gw] == zw: return "妻财"
    return "官鬼"

MONTH = {"正": "寅", "一": "寅", "二": "卯", "三": "辰", "四": "巳", "五": "午", "六": "未",
         "七": "申", "八": "酉", "九": "戌", "十": "亥", "十一": "子", "十二": "丑"}

# 材料常见讹字 → 地支
FIXZ = {"西": "酉", "卵": "卯", "已": "巳", "戍": "戌", "末": "未",
        "玄": "亥", "戍": "戌", "卬": "卯", "酉": "酉"}

def fixz(s):
    return "".join(FIXZ.get(ch, ch) for ch in s)

def parse(raw):
    """从 raw 解析出 年月日/将/时/占类/命/三传"""
    info = {}
    head = raw[:200]
    m = re.search(r"([甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥])日\s*([子丑寅卯辰巳午未申酉戌亥])将\s*([子丑寅卯辰巳午未申酉戌亥])时", head)
    if not m:
        m = re.search(r"([子丑寅卯辰巳午未申酉戌亥])将\s*([子丑寅卯辰巳午未申酉戌亥])时", head)
    if m and len(m.groups()) == 3:
        info["day"], info["jiang"], info["shi"] = [fixz(x) for x in m.groups()]
    elif m:
        info["jiang"], info["shi"] = [fixz(x) for x in m.groups()]
        dm = re.search(r"([甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥])日", head)
        info["day"] = dm.group(1) if dm else None
    mm = re.search(r"([正一二三四五六七八九十]{1,2})月", head)
    if mm:
        k = mm.group(1)
        info["month"] = MONTH.get(k, "")
    mn = re.search(r"([甲乙丙丁戊己庚辛壬癸])[亥子丑寅卯辰巳午未申酉戌]生\s*(\d+)?岁?", raw)
    if mn:
        info["benming"] = mn.group(0)
    # 三传
    ch = re.search(r"三传\s*[：:]\s*(.)[^→\n]{0,12}→\s*(.)[^→\n]{0,12}→\s*(.)", raw)
    if ch:
        info["chuan"] = [fixz(ch.group(1)), fixz(ch.group(2)), fixz(ch.group(3))]
    else:
        ch2 = re.search(r"三传\s*[：:]\s*([子丑寅卯辰巳午未申酉戌亥])", raw)
        info["chuan"] = [fixz(ch2.group(1))] if ch2 else []
    # 占类
    km = re.search(r"占([^\s（(：:]{1,8})", raw)
    info["kind"] = ("占" + km.group(1)) if km else ""
    return info

def pan(info):
    """机械排盘，返回可读文本"""
    if not info.get("day") or not info.get("jiang"):
        return None
    day, jiang, shi = info["day"], info["jiang"], info["shi"]
    tp = tianpan(jiang, shi)
    sk = sike(day, tp)
    jb, gui, gpos, fx = jiangbu(day, shi, tp)
    kg = kong(day)
    L = []
    L.append(f"日 {day}　将 {jiang}　时 {shi}　月 {info.get('month','?')}　空亡 {kg}")
    L.append(f"贵人 {gui} 临地盘{gpos}（{fx}行）")
    L.append("四课：" + "　".join(f"{i+1}.{x}" for i, x in enumerate(sk)))
    L.append("　将：" + "　".join(f"{i+1}.{jb[x]}" for i, x in enumerate(sk)))
    if info.get("chuan"):
        cs_ = " → ".join(f"{c}({jb.get(c,'?')}/{liuqin(day[0],c)})" for c in info["chuan"])
        L.append(f"三传：{cs_}")

        def _cs(x, g=day[0]):
            a, b = changsheng(g, x), changsheng_shigan(g, x)
            return f"{x}={a}" + ("" if a == b else f"(十干:{b})")
        L.append("　长生：" + " ".join(_cs(c) for c in info["chuan"]))
    if info.get("month"):
        L.append("日干" + day[0] + "在" + info["month"] + "月：" +
                 f"{changsheng(day[0], info['month'])}")
    # 四课神长生
    L.append("四课长生：" + " ".join(_cs(x) for x in sk))
    # 本命上神
    bm = re.search(r"([甲乙丙丁戊己庚辛壬癸])([子丑寅卯辰巳午未申酉戌亥])生", info.get("benming", ""))
    if bm:
        bz = bm.group(2)
        L.append(f"本命{bz}上见 {tp[bz]}（{jb.get(tp[bz],'?')}／{liuqin(day[0],tp[bz])}）")
    return "\n".join(L)

def main():
    cases = json.load(open("data/shao_cases.json", encoding="utf-8"))
    # 排除已读过的案（上文出现过的关键词）
    BAD = ["范蠡", "徐次宾", "朽木", "异棺", "纸钱", "涉三渊", "倒拔", "录囚",
           "王字", "金刀", "水旁", "同音", "拆字", "冯机宜"]
    def qtext(raw, n=560):
        """题面：三传行必须保留；技法/断语处截断"""
        head = raw[:n]
        m3 = re.search(r"三传\s*[：:]", head)
        if not m3:
            return None
        start = m3.start()
        cuts = []
        for pat in [r"\n\s*#{1,3}\s*技法", r"【技法", r"技法\s*0?\d", r"邵氏断", r"邵公断",
                    r"断\s*[：:]", r"故断"]:
            m = re.search(pat, head[start:])
            if m:
                cuts.append(start + m.start())
        cut = min(cuts) if cuts else len(head)
        return raw[:cut].strip()

    LEAK = ["必中", "主中", "断曰", "邵氏断", "邵公断", "故断"]
    pool, seen = [], set()
    for i, c in enumerate(cases):
        raw = c["raw"]
        if any(b in raw[:400] for b in BAD):
            continue
        info = parse(raw)
        if not (info.get("day") and info.get("jiang") and info.get("chuan")):
            continue
        if len(raw) < 500:
            continue
        q = qtext(raw)
        if not q:
            continue
        if any(k in q for k in LEAK):
            continue
        # 去重：日+将+时+占类 指纹
        fp = (info["day"], info["jiang"], info["shi"], info["kind"])
        if fp in seen:
            continue
        seen.add(fp)
        pool.append((i, info, q))
    print("可用池", len(pool), file=sys.stderr)
    # 分层：按占类前缀
    import collections
    buckets = collections.defaultdict(list)
    for i, info, _q in pool:
        k = re.sub(r"[0-9一二三四五六七八九十].*", "", info["kind"])[:4] or "其他"
        buckets[k].append((i, info))
    print("占类分布", {k: len(v) for k, v in sorted(buckets.items(), key=lambda x: -len(x[1]))[:14]}, file=sys.stderr)
    random.seed(20261125)
    picked, seen = [], set()
    # 每个大类先取 2，再补足
    for k, v in sorted(buckets.items(), key=lambda x: -len(x[1])):
        random.shuffle(v)
        for x in v[:2]:
            picked.append(x); seen.add(x[0])
    rest = [x for x in pool if x[0] not in seen]
    random.shuffle(rest)
    for x in rest:
        if len(picked) >= 50: break
        picked.append(x); seen.add(x[0])
    picked = picked[:50]
    qmap = {i: q for i, _info, q in pool}
    out = []
    for n, (i, info) in enumerate(picked, 1):
        c = cases[i]
        raw = c["raw"]
        q = qmap[i]
        a = raw[len(q):].strip()
        out.append({"n": n, "idx": i, "q": q, "a": a, "info": info, "pan": pan(info)})
    json.dump(out, open("data/blind50.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("已抽", len(out), "案 → data/blind50.json", file=sys.stderr)
    print("占类覆盖：", collections.Counter(o["info"]["kind"] for o in out), file=sys.stderr)

if __name__ == "__main__":
    main()
