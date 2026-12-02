#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""盘面触发索引回扫：把「条文有、判时看不见」变成可报错的漏检清单。

读 references/25_盘面触发索引.md 的表格（单一来源，不另建副本），
从 form.py 输出（或 bing 系列 json）抽盘面原子，命中的规则逐条列出；
给了判词时，检查每条命中规则的「落点词」是否出现在判词里，没出现的报漏检。

用法：
  python3 scripts/triv.py --pan /tmp/pan_bing.txt           # 只列本盘命中项
  python3 scripts/triv.py --pan /tmp/pan_bing.txt --pred data/bing12_pred.md
  python3 scripts/triv.py --pan data/bing12.json --pred data/bing12_pred.md --case 3
  python3 scripts/triv.py --pan /tmp/pan.txt --pred /tmp/pred.md --strict   # 有漏检 exit 1

分工（与 lint_pred.py 不重叠）：
  lint_pred  查「判词有没有写该写的字段」——形式
  triv       查「盘上出现了、库里有专条的，判词有没有接住」——内容
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDX = os.path.join(ROOT, "references", "25_盘面触发索引.md")

POS = ["干上", "干阴", "支上", "支阴", "初传", "中传", "末传"]


# ---------------------------------------------------------------- 规则表
def load_rules(path=IDX):
    """解析 25 篇里的表格行：| ID | 触发 | 出处 | 落点 | 改判 |"""
    rules, seen = [], set()
    with open(path, encoding="utf-8") as f:
        for ln in f:
            ln = ln.strip()
            if not ln.startswith("|"):
                continue
            ln = ln.replace("\\|", "\x00")
            raw = [c.strip() for c in ln.strip("|").split("|")]
            cells = [c.replace("\x00", "|") for c in raw]
            if len(cells) < 5:
                continue
            rid = cells[0]
            if not re.fullmatch(r"B\d{2}", rid) or rid in seen:
                continue
            seen.add(rid)
            _lint_expr(cells[1], rid)
            rules.append({
                "id": rid,
                "trig": cells[1],
                "src": cells[2],
                "hit": [g.strip() for g in (raw[3] if len(raw) > 3 else "").split("\x00") if g.strip()],
                "note": cells[4],
            })
    return rules


SPECIAL = ("题面", "神煞", "旬空", "课名", "月建", "气局", "干", "三传", "禄", "救神")
TOKEN_RE = re.compile(r"^(?:%s)(?:[.~=!]\S*)?$" % "|".join(SPECIAL + tuple(POS)))


def _lint_expr(expr, rid):
    """触发表达式必须能被解析器读懂，否则报错——表里写错等于没写。"""
    for orpart in expr.split("|"):
        for t in orpart.split("+"):
            t = t.strip()
            if not t:
                continue
            if re.fullmatch(r"\S+?\.\S+?[=~!].*", t):
                continue
            if re.fullmatch(r"(题面|神煞|旬空|课名|月建|气局)[=~!].*", t):
                continue
            if t in SPECIAL or t in POS:
                continue
            raise ValueError("规则 %s 的触发片段无法解析：%r（见 25 篇「机器读法」）" % (rid, t))


# ---------------------------------------------------------------- 盘面解析
def _clean(s):
    return s.replace("\u3000", " ").strip()


def parse_form(text):
    """form.py 的 markdown 输出 → 盘面原子。"""
    pan = {"pos": {}, "chuan": [], "kong": "", "keme": "", "ju": "", "yy": "",
           "shensha": {}, "ming": "", "yuejian": "", "title": "", "raw": text}
    lines = text.splitlines()

    for ln in lines:
        t = _clean(ln)
        if t.startswith("###"):
            pan["title"] += t.lstrip("#").strip() + " "
        if re.match(r"^[-*\s]*(题面|背景)[：:]", t):
            pan["title"] += t + " "

    m = re.search(r"三传[：:]\s*([^\s（(]+)", text)
    if m:
        pan["chuan"] = [c for c in re.split(r"[→\-]+", m.group(1)) if c]
    m = re.search(r"旬空[：:]\s*([^\s｜|]*)", text)
    if m:
        pan["kong"] = m.group(1).strip()
    m = re.search(r"课名\*\*[：:]\s*([^（(\n]*)", text)
    if m:
        pan["keme"] = m.group(1).strip()
    m = re.search(r"\*\*气局\*\*[：:]\s*([^\n]*)", text)
    if m:
        pan["ju"] = m.group(1)
    m = re.search(r"三传阴阳\s*([^\s=＝]*)", text)
    if m:
        pan["yy"] = m.group(1)
    m = re.search(r"全阴", text)
    if m and not pan["yy"]:
        pan["yy"] = "全阴"
    m = re.search(r"月建([^\s＝=]+)", text)
    if m:
        pan["yuejian"] = m.group(1)
    m = re.search(r"行年[：:]?\s*([^\s｜|]*)", text)
    if m:
        pan["ming"] = m.group(1)

    # 主线表：位 | 支 | 临地盘 | 天将 | 类神 | 数 | 本支神煞 | 六亲 | 长生 | 空墓绝
    hdr = None
    for ln in lines:
        if not ln.strip().startswith("|"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if cells and cells[0] == "位":
            hdr = cells
            continue
        if hdr and cells and cells[0] in POS:
            d = {}
            for i, name in enumerate(hdr):
                if i < len(cells):
                    d[name] = cells[i]
            pos = cells[0]
            pan["pos"][pos] = {
                "支": d.get("支", ""),
                "将": d.get("天将", ""),
                "六亲": d.get("六亲", ""),
                "长生": d.get("长生", ""),
                "空墓绝": d.get("空墓绝", ""),
                "神煞": d.get("本支神煞", ""),
                "临": d.get("临地盘", ""),
            }
            if d.get("支"):
                pan.setdefault("_order", []).append(pos)

    # 神煞总览：**子**：贵人(干昼)…
    for m in re.finditer(r"\*\*([子丑寅卯辰巳午未申酉戌亥]{1,2})\*\*[：:]\s*([^\n]*)", text):
        pan["shensha"][m.group(1)] = m.group(2)
    return pan


GAN_WX = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
          "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
ZHI_WX = {"寅": "木", "卯": "木", "巳": "火", "午": "火", "申": "金", "酉": "金",
          "亥": "水", "子": "水", "辰": "土", "戌": "土", "丑": "土", "未": "土"}
SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
CS_START = {"木": "亥", "火": "寅", "金": "巳", "水": "申", "土": "申"}
CS_NAMES = ["长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养"]
ZHI12 = "子丑寅卯辰巳午未申酉戌亥"


def liuqin(day_gan, zhi):
    g, z = GAN_WX.get(day_gan), ZHI_WX.get(zhi)
    if not g or not z:
        return ""
    if g == z:
        return "兄弟"
    if SHENG[z] == g:
        return "父母"
    if SHENG[g] == z:
        return "子孙"
    if KE[z] == g:
        return "官鬼"
    if KE[g] == z:
        return "妻财"
    return ""


def changsheng(day_gan, zhi):
    wx = GAN_WX.get(day_gan)
    if not wx or zhi not in ZHI12:
        return ""
    st = ZHI12.index(CS_START[wx])
    i = (ZHI12.index(zhi) - st) % 12
    return CS_NAMES[i]


def parse_json_pan(obj):
    """bing12.json 一条目 → 盘面原子。全部从 pan 文本重算，避免依赖 json 的 lab。"""
    raw = obj.get("pan", "")
    pan = {"pos": {}, "chuan": [], "kong": "", "keme": obj.get("mode", "").split("-")[0],
           "ju": "", "yy": "", "shensha": {}, "ming": "", "yuejian": "",
           "title": obj.get("seg", ""), "raw": raw}

    m = re.search(r"日\s*([甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥])", raw)
    day = m.group(1) if m else ""
    gan = day[0] if day else ""
    m = re.search(r"空亡\s*([^\s]+)", raw)
    if m:
        pan["kong"] = m.group(1)

    # 四课
    m = re.search(r"四课[：:]\s*(.+)", raw)
    si = re.findall(r"([子丑寅卯辰巳午未申酉戌亥])", m.group(1)) if m else []
    m = re.search(r"将[：:]\s*(.+)", raw)
    js = re.findall(r"(螣蛇|腾蛇|太阴|太常|青龙|白虎|六合|天空|朱雀|勾陈|玄武|天后|贵人)", m.group(1)) if m else []

    # 三传：寅(螣蛇/官鬼) → 亥(太阴/妻财) → 申(白虎/子孙)
    tri = []
    m = re.search(r"三传[：:]\s*(.+)", raw)
    if m:
        for mm in re.finditer(r"([子丑寅卯辰巳午未申酉戌亥])\s*[(（]([^/／)）]*)[/／]([^)）]*)", m.group(1)):
            tri.append((mm.group(1), mm.group(2), mm.group(3)))
    if tri:
        pan["chuan"] = [t[0] for t in tri]

    # 长生行：寅=长生 亥=绝
    cs = {}
    for mm in re.finditer(r"([子丑寅卯辰巳午未申酉戌亥])\s*=\s*(长生|沐浴|冠带|临官|帝旺|衰|病|死|墓|绝|胎|养)", raw):
        cs.setdefault(mm.group(1), mm.group(2))

    def mk(z, j="", q=""):
        return {"支": z, "将": j, "六亲": q or liuqin(gan, z),
                "长生": cs.get(z) or changsheng(gan, z),
                "空墓绝": ("空" if z and z in pan["kong"] else "") +
                        ("墓" if cs.get(z) == "墓" or changsheng(gan, z) == "墓" else ""),
                "神煞": "", "临": ""}

    for i, pos in enumerate(["干上", "干阴", "支上", "支阴"]):
        if i < len(si):
            pan["pos"][pos] = mk(si[i], js[i] if i < len(js) else "")
    LU = {"甲": "寅", "乙": "卯", "丙": "巳", "丁": "午", "戊": "巳",
          "己": "午", "庚": "申", "辛": "酉", "壬": "亥", "癸": "子"}
    MA = {"申": "寅", "子": "寅", "辰": "寅", "寅": "申", "午": "申", "戌": "申",
          "巳": "亥", "酉": "亥", "丑": "亥", "亥": "巳", "卯": "巳", "未": "巳"}
    if gan in LU:
        pan["shensha"].setdefault(LU[gan], "日禄")
    if day and day[1] in MA:
        pan["shensha"].setdefault(MA[day[1]], "驿马")
    for i, pos in enumerate(["初传", "中传", "末传"]):
        if i < len(tri):
            z, j, q = tri[i]
            pan["pos"][pos] = mk(z, j, q)
        elif i < len(si):
            pass
    return pan


# ---------------------------------------------------------------- 断言求值
def _field(pan, pos, attr):
    d = pan["pos"].get(pos)
    if attr == "支":
        return pan["chuan"][POS.index(pos) - 4] if pos in ("初传", "中传", "末传") and len(pan["chuan"]) > POS.index(pos) - 4 else (d or {}).get("支", "")
    if attr == "空":
        return "1" if (d and "空" in (d.get("空墓绝", "") + d.get("临", ""))) else ""
    if attr == "空的":
        return "1" if (pan["kong"] and d and d.get("支") and d["支"] in pan["kong"]) else ""
    return (d or {}).get(attr, "")


def _eval_token(pan, tok):
    tok = tok.strip()
    m = re.fullmatch(r"(\S+?)\.(\S+?)([=~!])(.*)", tok)
    if not m:
        return _eval_special(pan, tok)
    pos, attr, op, val = m.group(1), m.group(2), m.group(3), m.group(4)
    if pos == "三传":
        vals = [pan.get("ju", ""), pan.get("yy", "")]
    elif pos == "旬空":
        vals = [pan.get("kong", "")]
    elif pos == "课名":
        vals = [pan.get("keme", "")]
    elif pos == "题面":
        vals = [pan.get("title", "")]
    elif pos == "月建":
        vals = [pan.get("yuejian", "")]
    elif pos == "神煞":
        vals = [" ".join(pan.get("shensha", {}).values())]
    elif pos == "禄":
        zs = [z for z, v in pan.get("shensha", {}).items() if "日禄" in v]
        vals = []
        for z in zs:
            if z in (pan.get("kong") or ""):
                vals.append("空")
            for p_, d_ in pan["pos"].items():
                if d_.get("支") == z:
                    vals += [d_.get("长生", ""), d_.get("空墓绝", "")]
    elif pos == "救神":
        vals = [_field(pan, p, "空墓绝") for p in POS if pan["pos"].get(p, {}).get("六亲") == "父母"]
        vals.append("" if not vals or any(vals) else "空")
    elif pos == "干":
        vals = [_field(pan, "干上", "长生"), _field(pan, "干上", "空墓绝")]
    elif pos == "三传" and attr == "阴阳":
        vals = [pan.get("yy", "")]
    else:
        vals = [_field(pan, pos, attr)]

    vals = [v for v in vals if v]
    if not vals:
        return False
    if op == "=":
        return any(v == val for v in vals)
    if op == "~":
        return any(val in v for v in vals)
    return all(v != val for v in vals)


BLOB = {
    "题面": lambda p: p.get("title", ""),
    "神煞": lambda p: " ".join(p.get("shensha", {}).values()),
    "旬空": lambda p: p.get("kong", ""),
    "课名": lambda p: p.get("keme", ""),
    "月建": lambda p: p.get("yuejian", ""),
    "气局": lambda p: p.get("ju", ""),
    "干": lambda p: p.get("title", ""),
}


def _eval_special(pan, tok):
    m = re.fullmatch(r"(题面|神煞|旬空|课名|月建|气局)([=~!])(.*)", tok)
    if m:
        blob = BLOB[m.group(1)](pan)
        op, val = m.group(2), m.group(3)
        if op == "=":
            return blob == val
        if op == "~":
            return val in blob
        return val not in blob
    m = re.fullmatch(r"(干|三传|旬空|课名|神煞|题面|月建)\.(\S+?)([=~!])(.*)", tok)
    if m:
        return _eval_token(pan, tok)
    # 裸 token：按 值 包含于 拼接文本
    blob = " ".join([pan.get("title", ""), pan.get("ju", ""), pan.get("keme", ""),
                     " ".join(pan.get("shensha", {}).values()), pan.get("raw", "")])
    m = re.fullmatch(r"神煞~(.+)", tok)
    if m:
        return m.group(1) in blob
    return tok in blob


def match(pan, expr):
    """AND 用 +，OR 用 |。括号不支持（表里已避免）。"""
    for orpart in expr.split("|"):
        if all(_eval_token(pan, t) for t in orpart.split("+") if t.strip()):
            return True
    return False


# ---------------------------------------------------------------- 主流程
def load_pred(path, case=None):
    txt = open(path, encoding="utf-8").read()
    if case is not None:
        # 从 markdown 表格里挑第 N 行（| 3 | ... |）
        for ln in txt.splitlines():
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            if cells and cells[0] == str(case) and len(cells) >= 3:
                return ln
        return txt
    return txt


def norm(s):
    return s.replace("（", "(").replace("）", ")").replace("\u3000", " ")


def main():
    args = sys.argv[1:]
    if not args or "--help" in args or "-h" in args:
        print(__doc__)
        return 0

    def opt(name, default=None):
        if name in args:
            i = args.index(name)
            if i + 1 < len(args):
                return args[i + 1]
        return default

    pan_path = opt("--pan")
    pred_path = opt("--pred")
    brief = opt("--brief")
    case = opt("--case")
    case = int(case) if case else None
    strict = "--strict" in args
    quiet = "--quiet" in args

    if not pan_path or not os.path.exists(pan_path):
        print("!! 缺 --pan 或文件不存在")
        return 2

    if pan_path.endswith(".json"):
        objs = json.load(open(pan_path, encoding="utf-8"))
        if case is not None:
            obj = next((o for o in objs if o.get("n") == case), None)
            if obj is None:
                print("!! json 里没有 n=%s" % case)
                return 2
            pan = parse_json_pan(obj)
        else:
            pan = parse_json_pan(objs[0])
    else:
        pan = parse_form(open(pan_path, encoding="utf-8").read())

    if brief:
        pan["title"] = pan.get("title", "") + " " + brief

    rules = load_rules()
    fired = [r for r in rules if match(pan, r["trig"])]

    head = "【%s】" % (pan.get("title", "").strip()[:40] or "盘")
    print("%s 命中 %d 项 / 规则共 %d 条" % (head, len(fired), len(rules)))
    if pan.get("keme"):
        print("  课名 %s｜旬空 %s｜气局 %s" % (pan["keme"], pan["kong"], pan["ju"][:40]))

    if not pred_path:
        for r in fired:
            print("  %s  %-28s ← %s" % (r["id"], r["trig"], r["src"]))
            print("      须出现：%s" % " / ".join(r["hit"]))
            print("      %s" % r["note"])
        return 0

    pred = norm(load_pred(pred_path, case))
    missed, kept = [], []
    for r in fired:
        if any(all(norm(w) in pred for w in g.split("&")) for g in r["hit"]):
            kept.append(r)
        else:
            missed.append(r)

    print("  接住 %d｜漏检 %d" % (len(kept), len(missed)))
    if not quiet:
        for r in kept:
            print("  ✓ %s %s" % (r["id"], r["trig"]))
    if missed:
        print("\n【漏检】下列 %d 项：盘上出现了、库里有专条，判词没接住" % len(missed))
        for r in missed:
            print("  ✗ %s  %-28s ← %s" % (r["id"], r["trig"], r["src"]))
            print("      须出现：%s" % " / ".join(r["hit"]))
            print("      会改：%s" % r["note"])
        print("\n处置：补进判词，或在判词末尾写「已查不适用：<ID>（因…）」。")
        if strict:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
