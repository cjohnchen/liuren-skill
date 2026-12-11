#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""案例库检索：壬占汇选 821 案 + 神言易 601 案（共 1422 案）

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
  python3 scripts/case_search.py --id sy:A:700          # 出全文
  python3 scripts/case_search.py --random --gate 财 --limit 3
  python3 scripts/case_search.py --gate 病 --json       # 机器可读

字段
  id        神言易 sy:<稿>:<号>｜汇选 hz:<号>
  gate      门（神言易才有：病/婚/宅/失/行/来意/财/试/官/讼/胎/比赛/天时/其他）
  day       日柱（甲午日）
  jiangshi  将时（午将申时）
  keti      课体（涉害/顾祖…）
  verdict   结局（吉/凶/?，神言易人工标注）
  seg       验案结局原文（神言易）
  text      盘＋原文断语（全文，--id 才出）
"""
import argparse, json, os, random, sys

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
FILES = {"hz": "rzhx_821.json", "sy": "sy_601.json"}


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


def norm(x):
    """统一成一套键，便于过滤与打印"""
    tag = x.get("src_tag")
    if tag == "sy":
        return {
            "id": x["id"], "tag": "神言易", "gate": x.get("gate", ""),
            "day": x.get("day", ""), "jiangshi": f'{x.get("jiang","")}将{x.get("shi","")}时',
            "keti": x.get("keti", ""), "q": x.get("q", ""),
            "book": x.get("sizhu", ""), "who": "", "obj": "",
            "verdict": x.get("verdict", "?"), "seg": x.get("seg", ""),
            "text": x.get("text", ""),
        }
    return {
        "id": x["id"], "tag": "汇选", "gate": x.get("obj", ""),
        "day": x.get("day", ""), "jiangshi": x.get("jiangshi", ""),
        "keti": "", "q": x.get("head", ""),
        "book": x.get("book", ""), "who": x.get("who", ""), "obj": x.get("obj", ""),
        "verdict": "", "seg": "", "text": x.get("text", ""),
    }


def hit(r, a):
    gate = r.get("gate") or r.get("obj") or ""
    if a.gate and a.gate not in gate:
        return False
    if a.day and not r.get("day", "").startswith(a.day):
        return False
    js = r.get("jiangshi") or ""
    if a.jiang:
        if r.get("src_tag") == "sy":
            js = f'{r.get("jiang","")}将'
        if not js.startswith(a.jiang):
            return False
    if a.shi:
        if r.get("src_tag") == "sy":
            js = f'{r.get("shi","")}时'
        if not js.endswith(a.shi + "时"):
            return False
    if a.keti and a.keti not in (r.get("keti") or ""):
        return False
    if a.book and a.book not in (r.get("book") or ""):
        return False
    if a.verdict and (r.get("verdict") or "") != a.verdict:
        return False
    if a.q:
        blob = (r.get("q") or "") + (r.get("head") or "") + (r.get("text") or "")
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
    if r["verdict"]:
        head += f'｜结局 {r["verdict"]}'
    if r["book"] and r["tag"] == "汇选":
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
    if r["keti"]:
        out.append("课体：" + r["keti"])
    if r["q"]:
        out.append("问：" + r["q"])
    if r["book"] and r["tag"] == "汇选":
        out.append(f'书：{r["book"]}　占者：{r["who"] or "—"}')
    out.append("—" * 30)
    out.append(r["text"])
    if r["seg"]:
        out.append("—" * 30)
        out.append("验：" + r["seg"])
    if r["verdict"]:
        out.append("结局：" + r["verdict"])
    return "\n".join(out)


def stats(rows):
    from collections import Counter
    sy = [x for x in rows if x["src_tag"] == "sy"]
    hz = [x for x in rows if x["src_tag"] == "hz"]
    print(f"总计 {len(rows)} 案：神言易 {len(sy)}｜壬占汇选 {len(hz)}")
    if sy:
        print("\n神言易·门")
        for k, v in Counter(x.get("gate") for x in sy).most_common():
            print(f"  {k:6s} {v}")
        print("神言易·结局")
        for k, v in Counter(x.get("verdict") for x in sy).most_common():
            print(f"  {k:4s} {v}")
    if hz:
        print("\n壬占汇选·书（前 15）")
        for k, v in Counter(x.get("book") for x in hz).most_common(15):
            print(f"  {k:16s} {v}")


def main():
    p = argparse.ArgumentParser(add_help=True, description="六壬案例库检索（1422 案）")
    p.add_argument("--stats", action="store_true", help="统计")
    p.add_argument("--gate", help="门：病/婚/宅/失/行/财/试/官/讼/胎/来意…")
    p.add_argument("--day", help="日柱，如 甲午")
    p.add_argument("--jiang", help="月将，如 午")
    p.add_argument("--shi", help="时支，如 寅")
    p.add_argument("--keti", help="课体，如 顾祖")
    p.add_argument("--book", help="书名（汇选）")
    p.add_argument("--verdict", help="结局：吉/凶/?（神言易）")
    p.add_argument("--q", help="关键词，搜问句与全文")
    p.add_argument("--id", help="取全文，如 sy:A:700 / hz:12")
    p.add_argument("--limit", type=int, default=8)
    p.add_argument("--random", action="store_true", help="随机抽样")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()

    rows = load()
    if not rows:
        sys.exit("找不到 data/ 下的案例库")
    if a.stats:
        return stats(rows)

    if a.id:
        for x in rows:
            if x["id"] == a.id or x["id"].endswith(":" + a.id):
                print(full(norm(x)))
                return
        sys.exit("没有这个 id：" + a.id)

    res = [norm(x) for x in rows if hit(x, a)]
    if a.random:
        random.shuffle(res)
    res = res[: a.limit]
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return
    if not res:
        print("没有命中。放宽条件，或用 --q 关键词搜。")
        return
    print(f"命中 {len(res)} 案（仅摘要；--id 取全文）\n")
    for r in res:
        print(brief(r))
        print()


if __name__ == "__main__":
    main()
