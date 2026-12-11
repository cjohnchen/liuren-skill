#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""案例库检索：邵案 342 案 + 神言易 601 案 + 壬占汇选 821 案（共 1764 案）

搜索是旁证，不是判据。案例只能用来「看古人遇到同样结构怎么读」，
不许拿它压本门判据，也不许把案例里的断语当成本课结论。

用法
  python3 scripts/case_search.py --stats
  python3 scripts/case_search.py --gate 病 --limit 5
  python3 scripts/case_search.py --gate 病 --keti 顾祖
  python3 scripts/case_search.py --day 甲午
  python3 scripts/case_search.py --day 己亥 --jiang 午 --shi 寅
  python3 scripts/case_search.py --q 肺癌
  python3 scripts/case_search.py --book 指南 --limit 10
  python3 scripts/case_search.py --id shao:12 / sy:A:700 / hz:12   # 出全文
  python3 scripts/case_search.py --random --gate 财 --limit 3
  python3 scripts/case_search.py --gate 病 --json       # 机器可读

字段
  id        邵案 shao:<号>｜神言易 sy:<稿>:<号>｜汇选 hz:<号>
  gate      门（病/婚/宅/失/行/来意/财/试/官/讼/胎/天时/其他…）
  day       日柱（甲午日）
  jiangshi  将时（午将申时）
  keti      课体（邵案原文点名＋神言易标注）
  keti_tool 工具枚举命中的课体（只是候选，原文没点名不算读）
  verdict   结局：神言易「吉/凶/?」（人工标注）
  res_old   邵案旧结局标注（成/凶/?），机器初标未核准，只作粗筛
  seg       验案结局原文（神言易）
  text      盘＋原文断语（全文，--id 才出）

三库口径
  邵案 342＝1018 条按案指纹去重后的唯一案（原书 1326 条、跨书重出 676 条）
  神言易 601、汇选 821 原样；三库有重叠，统计须按唯一课去重，不按条数
"""
import argparse, json, os, random, re, sys
from collections import Counter

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
FILES = {"shao": "shao_342.json", "sy": "sy_601.json", "hz": "rzhx_821.json"}
TAGS = {"shao": "邵案", "sy": "神言易", "hz": "汇选"}


def load():
    rows = []
    for tag, fn in FILES.items():
        p = os.path.join(DATA, fn)
        if not os.path.exists(p):
            continue
        for x in json.load(open(p, encoding="utf-8")):
            x.setdefault("src_tag", tag)
            rows.append(x)
    return rows


def split_js(s):
    """「午将申时」→ ('午','申')"""
    m = re.search(r"([子丑寅卯辰巳午未申酉戌亥])\s*将\s*([子丑寅卯辰巳午未申酉戌亥])\s*时", s or "")
    return (m.group(1), m.group(2)) if m else ("", "")


def norm(x):
    """统一成一套键，便于过滤与打印"""
    tag = x.get("src_tag")
    if tag == "shao":
        j, s = x.get("jiang", ""), x.get("shi", "")
        g = x.get("gate", "")
        if g == "胎产":
            g = "胎"
        return {
            "id": x["id"], "tag": TAGS[tag], "gate": g,
            "day": x.get("day", ""), "jiang": j, "shi": s,
            "jiangshi": f"{j}将{s}时" if j and s else "",
            "keti": x.get("keti", ""), "keti_tool": x.get("keti_tool", ""),
            "q": x.get("q", ""), "book": x.get("book", ""), "who": "",
            "verdict": "", "seg": "",
            "res_old": x.get("res_old", ""),
            "kind": x.get("kind", ""),
            "text": x.get("text", ""),
        }
    if tag == "sy":
        j, s = x.get("jiang", ""), x.get("shi", "")
        return {
            "id": x["id"], "tag": TAGS[tag], "gate": x.get("gate", ""),
            "day": x.get("day", ""), "jiang": j, "shi": s,
            "jiangshi": f"{j}将{s}时" if j and s else "",
            "keti": x.get("keti", ""), "keti_tool": "",
            "q": x.get("q", ""), "book": x.get("sizhu", ""), "who": "",
            "verdict": x.get("verdict", "?"), "seg": x.get("seg", ""),
            "res_old": "", "kind": "",
            "text": x.get("text", ""),
        }
    j, s = split_js(x.get("jiangshi", ""))
    return {
        "id": x["id"], "tag": TAGS[tag], "gate": x.get("obj", ""),
        "day": x.get("day", ""), "jiang": j, "shi": s,
        "jiangshi": x.get("jiangshi", ""),
        "keti": "", "keti_tool": "",
        "q": x.get("head", ""), "book": x.get("book", ""), "who": x.get("who", ""),
        "verdict": "", "seg": "", "res_old": "", "kind": "",
        "text": x.get("text", ""),
    }


def hit(r, a):
    if a.src and r.get("src_tag") != a.src:
        return False
    if a.gate and a.gate not in (r.get("gate") or ""):
        return False
    if a.day and not (r.get("day") or "").startswith(a.day):
        return False
    if a.jiang and r.get("jiang") != a.jiang:
        return False
    if a.shi and r.get("shi") != a.shi:
        return False
    if a.keti and a.keti not in (r.get("keti") or "") and a.keti not in (r.get("keti_tool") or ""):
        return False
    if a.book and a.book not in (r.get("book") or ""):
        return False
    if a.verdict and (r.get("verdict") or "") != a.verdict:
        return False
    if a.q:
        blob = (r.get("q") or "") + (r.get("text") or "")
        if a.q not in blob:
            return False
    return True


def brief(r, n=110):
    t = " ".join(r["text"].split())
    if len(t) > n:
        t = t[:n] + "…"
    head = f'[{r["id"]}] {r["tag"]}'
    if r["gate"]:
        head += f'｜{r["gate"]}'
    if r["day"]:
        head += f'｜{r["day"]}'
    if r["jiangshi"]:
        head += f'｜{r["jiangshi"]}'
    if r["keti"]:
        head += f'｜课体 {r["keti"]}'
    elif r["keti_tool"]:
        head += f'｜工具标记 {r["keti_tool"]}'
    if r["verdict"]:
        head += f'｜结局 {r["verdict"]}'
    if r.get("res_old"):
        head += f'｜旧标 {r["res_old"]}（未核准）'
    if r.get("kind"):
        head += f'｜［{r["kind"]}］'
    if r["book"] and r["tag"] != "神言易":
        head += f'｜{r["book"]}'
    out = [head]
    if r["q"]:
        out.append("　问：" + " ".join(r["q"].split())[:80])
    out.append("　" + t)
    if r["seg"]:
        out.append("　验：" + " ".join(r["seg"].split())[:120])
    return "\n".join(out)


def full(r):
    out = [f'[{r["id"]}] {r["tag"]}｜{r["gate"]}｜{r["day"]}{r["jiangshi"]}']
    if r.get("kind"):
        out.append("类型：" + r["kind"] + "（非单案，引用须说明）")
    if r["keti"]:
        out.append("课体：" + r["keti"])
    if r["keti_tool"]:
        out.append("工具标记：" + r["keti_tool"] + "（候选，未点名不算读）")
    if r["q"]:
        out.append("问：" + r["q"])
    if r["book"]:
        out.append(f'{r["book"]}　占者：{r["who"] or "—"}')
    out.append("—" * 30)
    out.append(r["text"])
    if r["seg"]:
        out.append("—" * 30)
        out.append("验：" + r["seg"])
    if r["verdict"]:
        out.append("结局：" + r["verdict"])
    if r.get("res_old"):
        out.append(f'旧标结局：{r["res_old"]}（机器初标，未逐案核准，以原文为准）')
    return "\n".join(out)


def stats(rows):
    print(f"总计 {len(rows)} 案：" + "｜".join(
        f'{TAGS[t]} {sum(1 for x in rows if x["src_tag"] == t)}'
        for t in FILES if any(x["src_tag"] == t for x in rows)))
    for tag in ("shao", "sy"):
        sub = [norm(x) for x in rows if x["src_tag"] == tag]
        if not sub:
            continue
        print(f"\n{TAGS[tag]}·门")
        for k, v in Counter(x["gate"] for x in sub).most_common():
            print(f"  {str(k or '—'):6s} {v}")
        key = "res_old" if tag == "shao" else "verdict"
        print(f"{TAGS[tag]}·结局" + ("（旧标，未核准）" if tag == "shao" else ""))
        for k, v in Counter(x.get(key) or "?" for x in sub).most_common():
            print(f"  {str(k or '—'):4s} {v}")
    hz = [norm(x) for x in rows if x["src_tag"] == "hz"]
    if hz:
        print("\n汇选·书（前 15）")
        for k, v in Counter(x["book"] for x in hz).most_common(15):
            print(f"  {k:16s} {v}")
    nk = sum(1 for x in rows if x.get("src_tag") == "shao" and x.get("keti"))
    nt = sum(1 for x in rows if x.get("src_tag") == "shao" and x.get("keti_tool"))
    print(f"\n邵案课体：原文点名 {nk}／工具标记 {nt}（共 342）")


def main():
    p = argparse.ArgumentParser(add_help=True, description="六壬案例库检索（1764 案）")
    p.add_argument("--stats", action="store_true", help="统计")
    p.add_argument("--src", choices=list(FILES), help="限定库：shao／sy／hz")
    p.add_argument("--gate", help="门：病/婚/宅/失/行/财/试/官/讼/胎/来意…")
    p.add_argument("--day", help="日柱，如 甲午")
    p.add_argument("--jiang", help="月将，如 午")
    p.add_argument("--shi", help="时支，如 寅")
    p.add_argument("--keti", help="课体，如 顾祖（含工具标记，输出会标注）")
    p.add_argument("--book", help="书名（邵案/汇选）")
    p.add_argument("--verdict", help="结局：成/凶/?（邵案）｜吉/凶/?（神言易）")
    p.add_argument("--q", help="关键词，搜问句与全文")
    p.add_argument("--id", help="取全文，如 shao:12 / sy:A:700 / hz:12")
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--random", action="store_true", help="随机抽样")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()

    rows = load()
    if not rows:
        sys.exit("找不到 data/ 下的案例库")
    if a.stats:
        return stats([x for x in rows if not a.src or x["src_tag"] == a.src])

    if a.id:
        for x in rows:
            if x["id"] == a.id or x["id"].endswith(":" + a.id):
                print(full(norm(x)))
                return
        sys.exit("没有这个 id：" + a.id)

    res = [norm(x) for x in rows if hit(x, a)]
    total = len(res)
    if a.random:
        random.shuffle(res)
    res = res[: a.limit]
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return
    if not res:
        print("没有命中。放宽条件，或用 --q 关键词搜。")
        return
    print(f"命中 {total} 案，显示 {len(res)}（--id 取全文）\n")
    for r in res:
        print(brief(r))
        print()


if __name__ == "__main__":
    main()
