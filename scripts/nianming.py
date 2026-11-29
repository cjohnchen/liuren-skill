#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""年命：本命、行年、其上神与天将。行年＝男一岁丙寅顺行、女一岁壬申逆行。"""
import re, sys
sys.path.insert(0, "tools")
import engine as E
import blind as B

D = E.D
GAN = E.GAN
FEMALE = ["阴人", "女", "妻", "母", "婢", "妇", "姐", "妹", "娘", "婆", "媳"]
MALE = ["占父", "占子", "占夫", "翁", "男", "父病", "兄", "弟"]


CN = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def cn2num(t):
    """中文数字转整数：三十五、六十三、二十、十五"""
    if t.isdigit():
        return int(t)
    if "十" not in t:
        v = 0
        for ch in t:
            v = v * 10 + CN.get(ch, 0)
        return v
    a, _, b = t.partition("十")
    return (CN.get(a, 1) if a else 1) * 10 + (CN.get(b, 0) if b else 0)


def benming(raw):
    m = re.search(r"([甲乙丙丁戊己庚辛壬癸])([子丑寅卯辰巳午未申酉戌亥])(?:命|生)", raw[:400])
    return (m.group(1) + E.fx(m.group(2))) if m else None


def age(raw):
    m = re.search(r"([一二三四五六七八九十]{1,3}|\d{1,3})\s*岁", raw[:400])
    if not m:
        return None
    v = cn2num(m.group(1))
    return v if 1 <= v <= 100 else None


def sex(raw):
    h = raw[:200]
    if any(w in h for w in FEMALE):
        return "女"
    if any(w in h for w in MALE):
        return "男"
    return "男"      # 默认占者本人为男


def xingnian(n, s):
    """行年干支"""
    if s == "男":
        z = D[(D.index("寅") + n - 1) % 12]
        g = GAN[(GAN.index("丙") + n - 1) % 10]
    else:
        z = D[(D.index("申") - (n - 1)) % 12]
        g = GAN[(GAN.index("壬") - (n - 1)) % 10]
    return g + z


def show(raw, day, jiang, shi):
    """raw 只用于取年份与性别，性别只看标题行前 40 字"""
    """返回年命三行文本"""
    tp = E.tp(jiang, shi)
    jb, gui, gpos, fx_ = B.jiangbu(day, shi, tp)
    L = []
    bm = benming(raw)
    if bm:
        z = bm[1]
        up = tp[z]
        L.append(f"本命 {bm}（{z}）上见 {up}（{jb.get(up,'?')}／{B.liuqin(day[0],up)}），"
                 f"{B.changsheng(day[0],up)}")
    a = age(raw)
    s = sex(raw.split("\n")[0][:40])
    if a and 1 <= a <= 100:
        xn = xingnian(a, s)
        up = tp[xn[1]]
        L.append(f"行年 {xn}（虚岁{a}·{s}）上见 {up}（{jb.get(up,'?')}／{B.liuqin(day[0],up)}）")
    else:
        L.append("行年 未载")
    return "\n".join(L)


if __name__ == "__main__":
    import json
    d = json.load(open("data/cases3.json", encoding="utf-8"))
    # 验证：王县丞案（甲戌生35岁男，应行年在子）
    for x in d:
        if "王县丞" in x["raw"][:80]:
            i = E.parse(x["raw"])
            print("王县丞案：", x["raw"][:60])
            print(show(x["raw"], i["day"], i["jiang"], i["shi"]))
            break
    for x in d:
        if "程东起" in x["raw"][:80]:
            i = E.parse(x["raw"])
            print("\n程东起案：", x["raw"][:60])
            print(show(x["raw"], i["day"], i["jiang"], i["shi"]))
            break
