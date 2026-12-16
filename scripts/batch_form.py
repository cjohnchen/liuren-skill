#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按 keys.json 批量出盘：日／将／时／月建一律从原文四柱与「X将」取，**禁止手输**。

为什么要有这一步：
  比赛门首批（2026-11-26）我把日柱「乙未」手输成「癸未」（把年干的癸当成日干），
  整案按错盘断，还过了 lint（因为我连旬空都照错盘声明）。手输一次，全案皆错。
  另：月建一直按「月将+3」估，全库 352 案实测只中 49 案（13.9%）——
  月将随中气换、月建随节气换，差值 2～5 支不等，估不出来。

用法：
  python3 tools/batch_form.py data/bisai8_keys.json 比赛
  python3 tools/batch_form.py data/bisai8_keys.json 比赛 --out /tmp/bs
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import form as F
import pollution_guard as PG

GZ = "甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥"

_CASES = None


def cases():
    """案例集按需加载：优先 $LIUREN_CASES，其次 ../data/shenyan_cases.json。

    语料不随本 skill 包分发（体量与版权原因）。缺它只是「按案号批量」不可用，
    单课起盘 form.py 完全不受影响。
    """
    global _CASES
    if _CASES is None:
        p = os.environ.get("LIUREN_CASES") or os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "..", "data", "shenyan_cases.json")
        if not os.path.exists(p):
            # 回退到随包分发的检索库（字段名不同：text／id）
            alt = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "sy_601.json")
            if os.path.exists(alt):
                _CASES = {}
                for c in json.load(open(alt, encoding="utf-8")):
                    no = c["id"].split(":")[-1]
                    _CASES[no] = dict(c, no=no, raw=c.get("text", ""))
                return _CASES
            sys.exit("未找到案例数据集：%s\n"
                     "批量起盘需 data/shenyan_cases.json（或用环境变量 LIUREN_CASES 指向它）；\n"
                     "手上只有日／将／时，请改用：python3 form.py <日柱> <月将> <时支> <门> --jian <月建>"
                     % p)
        _CASES = {c["no"]: c for c in json.load(open(p, encoding="utf-8"))}
    return _CASES


def sizhu(raw):
    m = re.search(r"([%s]{2})年\s*([%s]{2})月\s*([%s]{2})日\s*([%s]{1,2})时" % (GZ, GZ, GZ, GZ), raw)
    if m:
        return m.groups()
    m = re.search(r"([%s]{2})\s+([%s]{2})\s+([%s]{2})\s+([%s]{2})" % (GZ, GZ, GZ, GZ), raw)
    return m.groups() if m else ("", "", "", "")


def sizhu_gu(raw):
    """古例（邵彦和断案）：四柱写成「己酉年正月十五甲午日子将卯时课」，
    没有连续四柱。退回按散字取：日干支、月将、时支、月名。
    月建按月名换算（正＝寅）——古例一律建寅历，这是它自己的规则，不是估。"""
    head = raw[:500]
    MON = {"正月": "寅", "二月": "卯", "三月": "辰", "四月": "巳", "五月": "午", "六月": "未",
           "七月": "申", "八月": "酉", "九月": "戌", "十月": "亥", "十一月": "子", "十二月": "丑"}
    d = re.search(r"([%s]{2})\s*日" % GZ, head)
    y = re.search(r"([%s]{2})\s*年" % GZ, head)
    mo = re.search(r"(正月|二月|三月|四月|五月|六月|七月|八月|九月|十月|十一月|十二月)", head)
    return (y.group(1) if y else "", MON.get(mo.group(1), "") if mo else "",
            d.group(1) if d else "", "")


def jiang_of(raw):
    """月将：有的材料写「巳将」，有的写「月将 寅」「月将: 午」，两种都要认。"""
    head = raw[:300]
    m = re.search(r"([子丑寅卯辰巳午未申酉戌亥])将", head)
    if m:
        return m.group(1)
    m = re.search(r"月将[：:\s]*([子丑寅卯辰巳午未申酉戌亥])", head)
    return m.group(1) if m else ""


def main():
    keys = json.load(open(sys.argv[1], encoding="utf-8"))
    gate = sys.argv[2]
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else None
    if out:
        os.makedirs(out, exist_ok=True)
    # 污染前置过滤：整批案号＋可选答案关键词，生成每案时剔除同批引例，只留方法句
    batch_nos = PG.norm_nos(k.get("no") for k in keys)
    batch_kws = PG.collect_keywords(keys)
    if "--answers" in sys.argv:
        _ap = sys.argv[sys.argv.index("--answers") + 1]
        batch_kws.extend(PG.collect_keywords(json.load(open(_ap, encoding="utf-8"))))
    batch_kws = list(dict.fromkeys(k for k in batch_kws if str(k).strip()))
    for k in keys:
        # 2026-11-27 其他门第四批立：allow 每案自带门。
        # 「其他」是抽题桶，不是门——一律按「其他」跑，婚门解离、考门志愿位、生死门墓门开全都不触发，
        # 上批「站错门」的根子就在这一行。keys 里有 gate 就以它为准。
        gate = k.get("gate") or sys.argv[2]
        c = cases()[k["no"]]
        y, mo, d, h = sizhu(c["raw"])
        if not (y and mo and d and h):
            # 古例格式：四柱散写，日／建从原文取，时支与月将取 keys（题面已核）
            y, mo, d, _ = sizhu_gu(c["raw"])
            h = k.get("shi") or ""
            j = k.get("jiang") or jiang_of(c["raw"])
        else:
            j = jiang_of(c["raw"])
        day, shi, jian = d, h[-1:], mo[-1:]
        bad = []
        if day != k.get("day"):
            bad.append(f"日柱 key={k.get('day')} 原文={day}")
        if (k.get("shi") or "")[-1:] != shi:
            bad.append(f"时支 key={k.get('shi')} 原文={shi}")
        if k.get("jiang") and j != k.get("jiang"):
            bad.append(f"月将 key={k.get('jiang')} 原文={j}")
        print("#" * 70)
        print(f"# 案{k['i']} #{k['no']}  {y} {mo} {d} {h}　{j}将{shi}时　月建{jian}（取四柱）")
        if bad:
            print("# **对不上**：" + "；".join(bad))
        # 年柱＝太岁（岁破检测要它）；本命／行年若 keys 里有也一并传
        txt = F.form(day, j, shi, gate, yuejian=jian, year=y if len(y) == 2 else None,
                     ming=(k.get("ming") or "")[-1:] or None,
                     nian=(k.get("nian") or "")[-1:] or None,
                     ming2=(k.get("ming2") or "")[-1:] or None,
                     nian2=(k.get("nian2") or "")[-1:] or None,
                     forbid_nos=batch_nos, forbid_keywords=batch_kws)
        print(txt)
        # 古例批：语料按「讼」字归类，实际问事是占平生／占宅／流年。
        # 再按 real_gate 跑一遍对应门的判据，两套并看，预测以实际问事为准。
        rg = k.get("real_gate")
        MAP = {"终身": "官", "身位": "官", "宅": "宅", "流年": "来意", "讼": "讼"}
        gate2 = MAP.get(rg, rg)
        if rg and gate2 and gate2 != gate:
            print("=" * 70)
            print(f"### 同一盘·按实际问事（{rg}）用「{gate2}」门判据")
            txt2 = F.form(day, j, shi, gate2, yuejian=jian, year=y if len(y) == 2 else None,
                          ming=(k.get("ming") or "")[-1:] or None,
                          nian=(k.get("nian") or "")[-1:] or None,
                          ming2=(k.get("ming2") or "")[-1:] or None,
                          nian2=(k.get("nian2") or "")[-1:] or None,
                          forbid_nos=batch_nos, forbid_keywords=batch_kws)
            print(txt2)
            txt += "\n" + "=" * 70 + "\n### 同一盘·按实际问事（%s）用「%s」门判据\n" % (rg, gate2) + txt2
        if out:
            open(os.path.join(out, f"{k['no']}.txt"), "w", encoding="utf-8").write(txt)


if __name__ == "__main__":
    main()
