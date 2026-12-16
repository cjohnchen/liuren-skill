#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""污染前置过滤：生成／审计 forms、cards、规则句时，剔除命中「本批案号／答案关键词」的引例，只留方法句。

规则（与判据库「污染前置过滤」一致）：
  - 生成时禁止保留与本批案号相同或同事件同案验的历史引例原句；
  - 命中即删除该引例（括号段／分句），只留方法句；
  - 生成后按本批案号／答案关键词扫描 forms 与 cards，再封存预测。

用法：
  # 生成期：batch_form.py 自动调用 filter_text；form.form() 也可传 forbid_nos / forbid_keywords
  python3 scripts/batch_form.py data/bisaiN_keys.json 比赛 --out /tmp/bs --answers answers.json
  # 封存前／开卷后扫描
  python3 scripts/pollution_guard.py --keys data/bisaiN_keys.json --forms /tmp/bs --cards /tmp/cards
  # 扫描并就地清理
  python3 scripts/pollution_guard.py --keys data/bisaiN_keys.json --forms /tmp/bs --fix
"""
import argparse
import json
import os
import re
import sys

_UNITS = "元万亿块岁年月日时分秒个次人条页字克斤米度％%"
_PAREN = re.compile(r"（[^（）]*）|\([^()]*\)")
_SENT = re.compile(r"(?<=[。；;!?！？])")
_HEADER = re.compile(r"^\s*#\s*案\s*\d+")  # batch_form 案头（本批案号本身，不算泄漏）


def _case_pattern(no):
    s = str(no).strip().lstrip("#＃")
    if not s:
        return None
    n = re.escape(s)
    return re.compile(
        r"(?:[#＃案]|现壬|神言易|邵案|No\.?)\s*" + n + r"(?!\d)"
        r"|(?<![\d.])" + n + r"(?![\d.])\s*(?=[\u4e00-\u9fff])(?![" + re.escape(_UNITS) + r"])"
    )


def _compile(nos=(), keywords=()):
    pats = [p for p in (_case_pattern(x) for x in (nos or ())) if p]
    kws = [str(x) for x in (keywords or ()) if str(x).strip()]
    return pats, kws


def _hit(text, pats, kws):
    if any(p.search(text) for p in pats):
        return True
    return any(k in text for k in kws)


def _filter_line(line, pats, kws):
    if not _hit(line, pats, kws):
        return line, False
    # 先删命中引例的括号段（方法句常在括号外）
    s = _PAREN.sub(lambda m: "" if _hit(m.group(0), pats, kws) else m.group(0), line)
    if _hit(s, pats, kws):
        # 再按句号／分号切句，删命中分句
        parts = _SENT.split(s)
        keep = [p for p in parts if p and not _hit(p, pats, kws)]
        s = "".join(keep)
    if _hit(s, pats, kws):
        # 仍命中：整行删除，宁缺不泄
        return "", True
    return s, True


def filter_text(text, nos=(), keywords=()):
    """删除命中本批案号／关键词的引例，只留方法句；返回清理后的文本。"""
    pats, kws = _compile(nos, keywords)
    if not pats and not kws:
        return text
    out = []
    for line in text.split("\n"):
        if not line.strip():
            out.append(line)
            continue
        s, _ = _filter_line(line, pats, kws)
        if s.strip():
            out.append(s.rstrip())
    return "\n".join(out)


def filter_text_count(text, nos=(), keywords=()):
    """同 filter_text，另返回被清理的行数（用于生成日志／审计）。"""
    pats, kws = _compile(nos, keywords)
    if not pats and not kws:
        return text, 0
    out, n = [], 0
    for line in text.split("\n"):
        if not line.strip():
            out.append(line)
            continue
        s, removed = _filter_line(line, pats, kws)
        if removed:
            n += 1
        if s.strip():
            out.append(s.rstrip())
    return "\n".join(out), n


def scan_text(text, nos=(), keywords=()):
    """返回命中行列表 [(行号, 行内容)]，用于封存前扫描／开卷后复审计。"""
    pats, kws = _compile(nos, keywords)
    hits = []
    if not pats and not kws:
        return hits
    for i, line in enumerate(text.split("\n"), 1):
        if line.strip() and not _HEADER.match(line) and _hit(line, pats, kws):
            hits.append((i, line.strip()))
    return hits


def norm_nos(nos):
    out = []
    for x in nos or ():
        s = str(x).strip().lstrip("#＃")
        if s:
            out.append(s)
    return out


def keys_nos(path):
    data = json.load(open(path, encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("keys", [])
    return norm_nos(k.get("no") for k in data if isinstance(k, dict))


def collect_keywords(obj):
    kws = []

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ("answer_keywords", "keywords", "事件签名", "答案关键词"):
                    if isinstance(v, str):
                        kws.append(v)
                    elif isinstance(v, list):
                        kws.extend(str(i) for i in v if str(i).strip())
                else:
                    walk(v)
        elif isinstance(x, list):
            for i in x:
                walk(i)

    walk(obj)
    return [k for k in dict.fromkeys(kws) if k.strip()]


def _iter_files(paths):
    for p in paths or ():
        if os.path.isfile(p):
            yield p
        elif os.path.isdir(p):
            for root, _, names in os.walk(p):
                for name in sorted(names):
                    yield os.path.join(root, name)


def main():
    ap = argparse.ArgumentParser(description="污染前置过滤／扫描")
    ap.add_argument("--keys", help="本批 keys.json（取案号，可带 answer_keywords）")
    ap.add_argument("--answers", help="可选：答案关键词 JSON（含 keywords／answer_keywords 字段）")
    ap.add_argument("--nos", help="逗号分隔案号（补充或替代 --keys）")
    ap.add_argument("--keywords", help="逗号分隔答案／事件关键词（补充）")
    ap.add_argument("--forms", action="append", help="forms 目录或文件（可多次）")
    ap.add_argument("--cards", action="append", help="cards 目录或文件（可多次）")
    ap.add_argument("--text", action="append", help="待扫文本文件（可多次）")
    ap.add_argument("--fix", action="store_true", help="就地清理命中文件（默认只扫描）")
    a = ap.parse_args()

    nos = []
    kws = []
    if a.keys:
        nos.extend(keys_nos(a.keys))
        kws.extend(collect_keywords(json.load(open(a.keys, encoding="utf-8"))))
    if a.answers:
        kws.extend(collect_keywords(json.load(open(a.answers, encoding="utf-8"))))
    if a.nos:
        nos.extend(norm_nos(a.nos.split(",")))
    if a.keywords:
        kws.extend(x for x in a.keywords.split(",") if x.strip())
    nos = norm_nos(dict.fromkeys(nos))
    kws = list(dict.fromkeys(kws))
    if not nos and not kws:
        sys.exit("✗ 未提供任何本批案号或关键词（--keys／--nos／--answers／--keywords）")

    targets = list(_iter_files((a.forms or []) + (a.cards or []) + (a.text or [])))
    if not targets:
        sys.exit("✗ 未找到待扫文件（--forms／--cards／--text）")
    total_hits = 0
    for f in targets:
        try:
            txt = open(f, encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue
        hits = scan_text(txt, nos, kws)
        if not hits:
            continue
        total_hits += len(hits)
        if a.fix:
            new, n = filter_text_count(txt, nos, kws)
            open(f, "w", encoding="utf-8").write(new)
            print("FIX %s：清理 %d 行（原命中 %d 行）" % (f, n, len(hits)))
        else:
            for ln, line in hits:
                print("HIT %s:%d  %s" % (f, ln, line[:160]))
    if a.fix:
        print("已清理 %d 行；案号=%s 关键词=%s" % (total_hits, ",".join(nos), ",".join(kws)))
        return 0
    if total_hits:
        print("FAIL：命中 %d 行，封存前必须清理（可加 --fix 或重跑 batch_form）" % total_hits)
        sys.exit(1)
    print("OK：无污染命中（扫描 %d 个文件；案号=%s 关键词=%s）" % (len(targets), ",".join(nos), ",".join(kws)))


if __name__ == "__main__":
    main()
