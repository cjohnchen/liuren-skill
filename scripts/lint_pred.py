#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""预测文件自检：每案必须实际写下这些字串，否则判不合格。
不是提醒，是卡口——过不了 lint 的判定不算数。

分门：
  single（默认）单事门：五类必查项（年命/空亡/类神/禄马/墓绝）——多路验证同一结论
  life   终身门：三查（排他句/贴身二神/末传或发用依据）——只许答一件事，答到底

流程卡口（2026-11-30 后新增，--legacy 跳过）：
  神煞点名／局／偏向／此刻·终局／限／凶结构／p 分辨率／另一读／合冲
  次客／易简／夹拱／课眼／罗网财（条件触发：写了标记才校验）
  五宫（干／支／初／中／末，无条件必填）
  命题卡／三态／候选表／校准（2026-12-16 十批共性执行硬化，默认强制）

用法：
  python3 tools/lint_pred.py data/rej12_pred.md
  python3 tools/lint_pred.py --gate life data/life4_pred.md
"""
import re, sys

REQ_SINGLE = [
    ("年命", r"行年|本命|原文无年命|无年命", "未查行年/本命"),
    ("空亡", r"旬空|落空|空亡|不空", "未把旬空与三传/干支上神对一遍"),
    ("类神", r"类神|为婢|为马|为牛|为田|为井|为灶|为门户|为舟|为血|为坟墓|为寺|为足", "未做类神落地"),
    ("禄马", r"禄|驿马|天马", "未查禄马"),
    ("墓绝", r"墓|绝|长生|临官|帝旺", "未查墓/绝/长生"),
]

# 终身门：不查齐全，查"浓度"——一条主断＋一条排他＋一条依据链
REQ_LIFE = [
    ("排他", r"只利|余不利|不能别作|只能|别无|止此|再无", "未写排他句（原书终身断必封死其余路）"),
    ("贴身二神", r"干上|干阴", "未用干上/干阴定贴身之事"),
    ("依据链", r"末传|发用|初传", "未落到末传或发用的具体类神"),
]


# 胎产门：四问固定（男女／期／母／子），不套单事门五项
REQ_BIRTH = [
    ("男女", r"\*\*男女\*\*|男|女", "未断男女"),
    ("产期", r"产期|日生|时生|月.{0,3}生|产在", "未定产期"),
    ("母", r"\*\*母\*\*|母", "未论母"),
    ("子", r"\*\*子\*\*|子|胎", "未论子"),
]

# 跨门卡口（2026-11-30 立，136 批 5/8 错在同一处）：
# 断前必须从神煞总览点名读三样——胎神／血支／游都，且至少一样要进判词。
# 136 批八案每案都抄了一行「神煞：干上…｜支上…」，断的时候一个没用
# （68 支上胎神＋死气、603 干上血支、277 支上游都、48 支阴午白虎、821 遁丁）。
SHEN3 = ["胎神", "血支", "游都"]


def check_shen(blk):
    """神煞点名：一行「神煞点名：胎神＝X｜血支＝X｜游都＝X｜本门＝…」＋判词里至少用过一样。
    点不出名字＝没读；抄了不用＝白读。两条都算不合格。"""
    m = re.search(r"神煞点名[*\s]*[：:]([^\n]*)", blk)
    if not m:
        return ["未写「神煞点名」行（胎神／血支／游都三样没点）"]
    errs = []
    # 病门／胎产门：固定三样之外必点「死气」（2026-11-30 第七批立）
    # 337 死气临官鬼判成"命可保"、674 死气发用没点名——两案同一缺项。
    title = blk.split("\n", 1)[0]
    need = list(SHEN3)
    if ("病" in title) or ("产" in title) or ("胎" in title):
        need.append("死气")
    miss = [s for s in need if s not in m.group(1)]
    if miss:
        errs.append("点名行缺：" + "、".join(miss))
    rest = blk[:m.start()] + blk[m.end():]
    # 「用过」两条路：判词正文引用了神名，或点名行内直接写了处置（用／改轴／存疑）。
    # 放宽原因（2026-11-30）：真实预测常把处置写在行内（「胎神＝酉（用：妻孕）」），
    # 只要求正文再提一次会误报。
    handled = re.search(r"不用|(?<![不])用|改轴|存疑|不报", m.group(1))  # 「不用」是四选一里的正式处置，不能漏
    if not any(s in rest for s in SHEN3) and not handled:
        errs.append("三样点了但既无处置、判词里也没用（抄了不用）")
    return errs


# 局声明（2026-11-30 立，34/42）：三传成局先报局名；不成局写「不成局」。
# 34 工具已打印「气局：三合金局；克我（官鬼局）」，我整行跳过，拆成六亲顺生。
# 2026-11-30 第七批：补「我生」（泄气）与「三会」（方局，寅卯辰一类）——两者都是合法局向，不该误报。
JU = re.compile(r"(?:气)?局[*\s]*[：:]([^\n]*)")
JU_OK = ("三合", "不成局", "克我", "生我", "我克", "我生", "同气", "比", "六合", "三会")


def check_ju(blk):
    m = JU.search(blk)
    if not m:
        return ["未写「局：」行（成局先报局名，不成局写「不成局」）"]
    if not any(k in m.group(1) for k in JU_OK):
        return ["局行看不出局名或对日干的关系"]
    return []


def check_sex(blk):
    """胎产门硬句：男女＝报 0.5，无例外（567 判反后立）。
    674 我写 p(生女)=0.55，违反自己立的规矩——卡口补上。"""
    for m in re.finditer(r"p\((?:生)?(?:男|女)[^)]*\)\s*=\s*([0-9.]+)", blk):
        v = float(m.group(1))
        if abs(v - 0.5) > 1e-9:
            return ["男女概率写成 %s——本门硬句：男女＝报 0.5，无例外" % m.group(1)]
    return []


# 偏向声明（2026-11-30 立，铁律 71）：每案 p 之前须有一行「偏向：…」。
# 第七批五错四因是取值偏好——不是没看见，是看见了往好处读。卡口拦不住偏向，
# 只能拦"根本没写"。写了偏向，偏好的方向就先摆在台面上。
BIAS = re.compile(r"偏向[*\s]*[：:]\s*([^\n]*)")
BIAS_OK = ("好处", "坏处", "不偏")


def check_bias(blk):
    m = BIAS.search(blk)
    if not m:
        return ["未写「偏向：」行（往好处偏／往坏处偏／不偏，须写理由）"]
    if not any(k in m.group(1) for k in BIAS_OK):
        return ["偏向行看不出方向（须含「往好处／往坏处／不偏」之一）"]
    return []


# 此刻／终局分列（2026-11-30 立，铁律 72）：第八批四错全是"把此刻当终局"。
# 空、墓、网、阻、马未动——都是过程位；二值只能按终局落。
LAY = re.compile(r"(此刻|終局|终局)[*\s]*[：:]([^\n]*)")


def check_layer(blk):
    errs = []
    now = re.search(r"此刻[*\s]*[：:]\s*([^\n]*)", blk)
    end = re.search(r"终局[*\s]*[：:]\s*([^\n]*)", blk)
    if not now:
        errs.append("未写「此刻：」行（空/墓/网/阻/马未动属过程位）")
    if not end:
        errs.append("未写「终局：」行（二值只能按终局落）")
    return errs


# 主象之后必读「限」（2026-11-30 立，铁律 73）：第九批三错都是只读主象那一句。
# 113「然…却不能迁」、265「幸卯命克土」、725「末传长生」，三次都停在转折之前。
LIM = re.compile(r"限[*\s]*[：:]\s*([^\n]*)")


def check_limit(blk):
    m = LIM.search(blk)
    if not m:
        return ["未写「限：」行（转折句／年命救／末传反救，无则写「无」）"]
    if not m.group(1).strip():
        return ["「限：」行过短，须写出内容或写「无」"]
    return []


# 凶结构先扫（2026-11-30 立，第十批六错同根）：
# 六案都是先抓一格吉神（禄/马/长生/青龙），同盘刑、鬼临、死气、墓、空坐克全跳过。
XIONG = re.compile(r"凶结构[*\s]*[：:]")


def check_xiong(blk):
    if not XIONG.search(blk):
        return ["未写「凶结构：」行（刑／鬼临／死气／墓／空坐克先扫，再写吉神）"]
    return []


# p 分辨率（2026-11-30 立，第十一批 163 案）：
# 160/163 案 p 落在 0.38-0.62，无一个 >=0.7 或 <=0.3——"没读懂就报中间"。
# 卡口不逼你判对，只逼你承认"读不出"：p 在 0.45-0.55 之间，必须明写读不出/两可。
PRES = re.compile(r"p\s*=\s*([0-9.]+)")


def check_pres(blk):
    m = PRES.search(blk.split("\n", 1)[0])
    if not m:
        return []
    v = float(m.group(1))
    if 0.45 <= v <= 0.55:
        if re.search(r"读不出|两可|无分辨率|不敢定", blk):
            return []
        return ["p=%s 落在中间区（0.45-0.55）却没写「读不出／两可」——要么给到 ≤0.3／≥0.7，要么承认读不出" % m.group(1)]
    return []


# 另一读（2026-11-30 立，44 错案回测）：
# D1 方向读反占错案 40.9%、跨全部十批、从未治好——因为"判据有两面"一直只是认知，不是字段。
# 铁律 74 把 D3 压到 0 靠的是判词第一行物理写出「凶结构：」，照此给 D1 一个必填字段。
DUAL = re.compile(r"另一读[*\s]*[：:]")


def check_dual(blk):
    if not DUAL.search(blk):
        return ["未写「另一读：」（同结构若往反方向读，依据是什么、为什么否掉）"]
    return []


# 合冲必答（2026-11-30 立，古籍主题审计补 B+ 后）：
# 17_冲合总表 的组合层原来只是"查阅型"——同一处「合处逢冲」，讼门读散、行门读改期、
# 婚门读先恩爱后分手、返吟见合读"根本没去"。分门差异靠记忆，必错（475 判取消、
# 696 判不散、414 判散，三案都是把合冲读成单一方向）。
# 按铁律 86：不能变成字段的规则不算生效。故要求一行写清三件事，无则明写"无合无冲"。
HH = re.compile(r"合冲[*\s]*[：:]\s*([^\n]*)")
# 注意：字段名「合冲」自身含「冲」字，不能用 `"冲" in line` 判——删掉冲位也照样过。
# 必须按标签匹配：合＝／合在，冲＝／冲在。整句否认的「无合无冲」单列一路。
HH_NONE = re.compile(r"无合无冲|无合亦无冲|合冲皆无")


def check_hh(blk):
    m = HH.search(blk)
    if not m:
        return ["未写「合冲：」行（合在哪／冲在哪／读作什么；无则写「无合无冲」）"]
    line = m.group(1)
    if HH_NONE.search(line):
        return []
    errs = []
    if not re.search(r"合\s*[＝=：:]|合在|合于", line):
        errs.append("合冲行没写清「合在哪」（用「合＝…」或「合在…」）")
    if not re.search(r"冲\s*[＝=：:]|冲在|冲于", line):
        errs.append("合冲行没写清「冲在哪」（用「冲＝…」或「冲在…」）")
    if not re.search(r"读作|读为|判为|不作", line):
        errs.append("合冲行没写读法（读作／判为／不作）")
    return errs


# 次客／易简（2026-11-30 立，用户口述，见 references/18_次客与易简.md）
# 与 check_hh 不同，这两项是**弱卡口**：写了标记才校验格式，不写不报错。
# 理由：它们不是每案都走的步骤——次客只在问两人以上时用，易简只在问事极具体时用。
# 弱卡口的局限：防得了「半截话」，防不了「该用不用」。后者只能靠实战批次测。
CK = re.compile(r"次客[*\s]*[：:]\s*([^\n]*)")
YJ = re.compile(r"易简[*\s]*[：:]\s*([^\n]*)")


def check_ck(blk):
    m = CK.search(blk)
    if not m:  # 未出现不报错——条件触发
        return []
    line = m.group(1)
    errs = []
    if not re.search(r"干|起课人|提问", line):
        errs.append("次客行没写「干读谁」——同一课上谁在问，必须交代")
    if not re.search(r"年命|本命|行年", line):
        errs.append("次客行没写年命——次客靠年命分人，不写等于没分")
    segs = [s for s in re.split(r"[｜|；;]", line) if s.strip()]
    who = re.findall(r"本人|自己|其母|其父|其妻|其夫|其子|其女|他|她|母|父|妻|夫|子|女|兄|弟|友|对方", line)
    if len(segs) < 2 and len(who) < 2:
        errs.append("次客行没分列结论——两人各一句，不许合并成一个总体吉凶")
    return errs


def check_yj(blk):
    m = YJ.search(blk)
    if not m:
        return []
    line = m.group(1)
    errs = []
    # 类神／年命仍要求都交代，但允许明写「无」——易简是两点直看：一点发传，另一点作校验。
    if "类神" not in line and not re.search(r"(类神)\s*[＝=：:]?\s*无", line):
        errs.append("易简行缺类神——问的是什么东西/什么人，不写就无从直看（确无类神须明写「类神＝无」）")
    if not re.search(r"年命|本命|行年", line):
        errs.append("易简行缺年命——问的是谁，不写就无从直看（不问人须明写「年命＝无」）")
    # 发用一栏是易简唯一已定的环节（2026-12-01 口述：以类神或年命发出三传），必须点明从谁发。
    if not re.search(r"发用\s*[＝=]", line):
        errs.append("易简行没写发用＝（从类神发还是从年命发）——已定的那一环不写，等于退回到未定")
    elif not re.search(r"发用\s*[＝=]\s*[^｜|；;]{0,6}?(类神|年命|本命|行年)", line):
        errs.append("易简行写了发用却没点明从类神发还是从年命发——只给一个地支，看不出起点")
    if not re.search(r"三传|初传|直看|直读|读作|判为", line):
        errs.append("易简行没写读法（初传／三传／直读／读作）")
    return errs


# 夹拱（2026-11-30 立，见 references/21_夹拱.md）——弱卡口，条件触发。
# 为什么不是无条件必填：引从／夹定不是每案都有，多数盘没有，硬要求会逼出「无」的空话。
JG = re.compile(r"夹拱[*\s]*[：:]\s*([^\n]*)")
JG_NO_YC = re.compile(r"无引从|引从\s*[＝=：:]?\s*无")
JG_NO_JD = re.compile(r"无夹定|夹定\s*[＝=：:]?\s*无")


def check_jg(blk):
    m = JG.search(blk)
    if not m:
        return []
    line = m.group(1)
    errs = []
    if "引从" in line and not JG_NO_YC.search(line):
        if not re.search(r"引\s*[＝=：:]|（引）|\(引\)", line):
            errs.append("引从没写清「引」是哪一支")
        # 坑：字段名「引从」自带「从」字，「从＝」会匹配到「引从＝」，缺「从」也照过。
        # 与 check_hh 同型（字段名含关键字）。必须用负向后顾排除「引从＝」。
        if not re.search(r"(?<!引)从\s*[＝=：:]|（从）|\(从\)", line):
            errs.append("引从没写清「从」是哪一支")
    if "夹定" in line and not JG_NO_JD.search(line):
        # 夹定分两型（21 篇）：①连串型（三支以上连成串、串内居中者被夹）不问虚格；
        # ②夹定虚一格（两位夹住一位、缺什么）必须写虚。旧规则一律要「虚」，把连串型误判。
        if "虚" not in line and not re.search(r"连串|一串|串内", line):
            errs.append("夹定没写「虚的那一格是什么」（缺什么就看虚位）；"
                        "若为连串型夹定（三支以上连成串），请写明「连串」二字，免与夹定虚格混同")
    return errs


# 课眼（2026-12-01 立，用户口述「课传结构根据占事产生意义后的关键点，以此可知吉凶和趋避」）：
# 旧定义只有「灵魂」二字，没法校验，所以一直不落字段；新定义给了四要件，可校验了。
# 弱卡口：不写不算错（多数案按常规断），写了就必须四段齐全——事／眼／吉凶／趋避。
# 防的是「只报吉凶不报趋避」（旧法通病：断完凶就没了），不防「该用不用」。
KY = re.compile(r"课眼[*\s]*[：:]\s*([^\n]*)")


def check_ky(blk):
    m = KY.search(blk)
    if not m:
        return []
    line = m.group(1)
    errs = []
    if not re.search(r"事\s*[＝=]|门\s*[＝=]|问(病|讼|财|婚|行|孕|产|官|失物|梦|终身|考试)", line):
        errs.append("课眼行没写「事＝」——眼由事定，事先不说，眼无从谈起")
    if not re.search(r"眼\s*[＝=]", line):
        errs.append("课眼行没写「眼＝」——落在哪一位、哪个结构，必须点名")
    if not re.search(r"吉|凶|成|不成|生|死|危|安|利|不利", line):
        errs.append("课眼行没写吉凶——眼不知吉凶，等于没断")
    if not re.search(r"避|趋|宜|忌|勿|莫|可救|不可为|此前|过此|几时", line) and "半个眼" not in line:
        errs.append("课眼行没写趋避（避什么／趋什么／几时）——只报吉凶是半个眼，须明标「半个眼」")
    return errs


# 罗网财（2026-12-02 立，丁未课判反）：
# 三条件合取——罗网未破 ＋ 干休囚死 ＋ 末传归墓——只许判「守不住、全失」。
# 这是本库第一条「禁措辞」卡口：条件齐时，块内出现骑墙词即报错，不管格式写得多齐。
# 起因：我引了 450「身弱财旺如何能担负」，转头判「能回七成」，实际一分未回。
LN = re.compile(r"罗网财[*\s]*[：:]\s*([^\n]*)")
LN_SNEAK = re.compile(r"能回|拿回|追回|挽回|要回|讨回|退回|一部分|部分|大半|七成|六成|八成|非全额|不全额")
LN_BAN = re.compile(r"[^。；\n｜|]*(不许|不得|禁|勿|莫|不可|不能|不要)[^。；\n｜|]*")


def check_ln(blk):
    m = LN.search(blk)
    if not m:
        return []
    line = m.group(1)
    errs = []
    if not re.search(r"罗网\s*[＝=]\s*(未破|破)", line):
        errs.append("罗网财行没写「罗网＝破／未破」——不答破不破，等于没查门")
    if not re.search(r"身\s*[＝=]", line):
        errs.append("罗网财行没写「身＝」——干旺还是干衰，是担不担得起的分界")
    if not re.search(r"末\s*[＝=]", line):
        errs.append("罗网财行没写「末＝」——末传入不入墓，定「到此为止」还是「还有下文」")
    if not re.search(r"判\s*[＝=]", line):
        errs.append("罗网财行没写「判＝」")
    _unbroken = bool(re.search(r"罗网\s*[＝=]\s*未破", line))
    _weak = bool(re.search(r"身\s*[＝=][^｜|\n]*?(休|囚|死)", line))
    _tomb = bool(re.search(r"末\s*[＝=][^｜|\n]*?(归墓|入墓|墓)", line))
    if _unbroken and _weak and _tomb:
        # 只看"骑墙词"，不因"别处写了全失"而豁免——否则字段写全失、正文偷给七成，照样漏检。
        # 三类句子先剔除，避免把"假设句／禁令句"当成"主张句"：
        #   ① 另一读行（本身就是反面对照，必然含反面结论）
        #   ② 「若…则…」假设句
        #   ③ 「不许给部分／禁给部分」禁令句
        probe = re.sub(r"^.*另一读.*$", "", blk, flags=re.M)
        probe = re.sub(r"若[^。；\n]{0,40}?(则|即|便|就)[^。；\n]*", "", probe)
        probe = LN_BAN.sub("", probe)
        if LN_SNEAK.search(probe):
            errs.append("三条件齐（未破＋干衰＋末墓）仍出现「能回／一部分／七成」——"
                        "这一课结构上没有「部分」：财旺是负担（450）、成局是一锅端（432）、"
                        "支旺干休优先（264）。只许判「守不住、全失」（23 篇）")
    return errs



# 生死题（2026-12-02 乙未日课判反后立，24 篇）：判死须过三门槛
SS = re.compile(r"生死[*\s]*[：:]\s*([^\n]*)")
SS_DEATH = re.compile(r"难回|不治|必死|准备后事|窗口已闭|无可救|回天无力|断死|主死|判死")
SS_NEG = re.compile(r"[^。；\n｜|]*(不许|不得|不足以|不判|不作|禁|勿|莫|不可|不能|不要|非)[^。；\n｜|]*")
SS_WEAK = re.compile(r"门槛\s*[＝=]\s*(不足|无|仅\s*C|C\s*级)")


def check_ss(blk):
    m = SS.search(blk)
    if not m:
        return []
    line = m.group(1)
    errs = []
    if not re.search(r"命题\s*[＝=]\s*(忧疑|求成)", line):
        errs.append("生死行没写「命题＝忧疑／求成」——命题不定，全盘空亡可能全读反"
                    "（乙未课五条俱过关却判「难回」，24 篇四节第 1 步）")
    if not re.search(r"门槛\s*[＝=]", line):
        errs.append("生死行没写「门槛＝」——判死须过三门槛（A级或硬线／题面／反方），不写等于没验（24 篇）")
    if not re.search(r"判\s*[＝=]", line):
        errs.append("生死行没写「判＝」")
    probe = re.sub(r"^.*另一读.*$", "", blk, flags=re.M)
    probe = SS_NEG.sub("", probe)
    death = bool(SS_DEATH.search(probe))
    if SS_WEAK.search(line):
        if death:
            errs.append("门槛＝不足（只有 C 级）却仍判死——第 38 条：C 级只许作提醒，不许单独判死判活；"
                        "把概率压低不算守规（0.62 仍是判死）。改判「关口」并报过关之日（24 篇三节）")
    elif death:
        for k, msg in (("题面", "判死缺「题面＝」（须写病危型原词：能否撑过／昏迷／已抢救／几时去世）"),
                       ("反方", "判死缺「反方＝」（近病逢空／药爻带生气／活眼／铸印生气／墓在病位，逐条驳并引原句）")):
            if k not in line:
                errs.append(msg)
    if death and re.search(r"近病|当日|急症|自尽|服毒|新发", blk) and "近病逢空" not in blk:
        errs.append("近病（新发／当日事）判死，却未驳「近病逢空不死」（529 婴儿救回）——"
                    "近病空读不死，不读救神无着（02 病门第四问）")
    return errs

# 五宫（2026-12-01 立，用户口述「宫位是指干、支、三传这五个宫位」）：
# 干宫／支宫／初宫／中宫／末宫，每案必写五格。库内词频 干上756 支上768 初426 中129 末696——
# 中传只有末传的 1/5，不是我漏看一两次，是整宫没看。这一段做成字段才卡得住（铁律 86）。
WG = re.compile(r"宫位[*\s]*[：:]\s*([^\n]*)")
WG_LABELS = [("干宫", "干", "我"), ("支宫", "支", "彼"),
             ("初宫", "初", "起"), ("中宫", "中", "变"), ("末宫", "末", "结")]


def check_wg(blk):
    """五宫：干／支／初／中／末各写一句，缺一宫即不合格。
    用「干宫＝」这种带宫字的标签，避免与「干支＝」「中途」等撞字（合冲、引从两次栽过的坑）。"""
    m = WG.search(blk)
    if not m:
        return ["未写「宫位：」行（干宫／支宫／初宫／中宫／末宫，五宫各一句）"]
    line = m.group(1)
    errs = []
    for lab, short, role in WG_LABELS:
        mm = re.search(lab + r"\s*[＝=：:]\s*([^｜|]*)", line)
        if not mm:
            errs.append(f"宫位行缺「{short}宫＝」（{role}）")
        elif not mm.group(1).strip().strip("＿_ "):
            errs.append(f"宫位行「{short}宫」没写内容（写「无」也要写）")
    return errs


# 终身门四轴（2026-11-30 立，603 判反后）：身／寿／业／家口逐轴表态。
# 603 原文答「血症＋寿不永」，我按旧模板只答职业（无官、靠同辈）——空着的轴就是没看的轴。
AX5 = ["身", "寿", "业", "家口", "父母"]
# 2026-11-30：第五轴「父母·祖业」从 308 案补（「天罡加亥，斗系日本，父母早亡，祖业空虚」）


def check_axes(blk):
    """终身门：必须有「终身五轴：身＝…｜寿＝…｜业＝…｜家口＝…｜父母＝…」一行，五轴全在。
    无信息写「不报」，但不许整轴缺失。"""
    m = re.search(r"终身[四五]轴[*\s]*[：:]([^\n]*)", blk)
    if not m:
        return ["未写「终身五轴」行（身／寿／业／家口／父母逐轴表态）"]
    miss = [a for a in AX5 if a not in m.group(1)]
    return ["五轴行缺：" + "、".join(miss)] if miss else []


def blocks(txt):
    out = {}
    for blk in re.split(r"(?:^|\n)## ", txt)[1:]:
        m = re.match(r"(?:案\s*)?([A-Za-z]+\d*|\d+)", blk)
        if m:
            out[m.group(1)] = blk
    return out


def xunkong_of(blk):
    """案内声明的旬空两字：甲午旬 辰巳空 / 旬空：辰巳 / 辰巳空"""
    m = re.search(r"旬\s*([子丑寅卯辰巳午未申酉戌亥]{2})\s*空", blk)
    if m:
        return set(m.group(1))
    m = re.search(r"([子丑寅卯辰巳午未申酉戌亥]{2})\s*空", blk)
    if m:
        return set(m.group(1))
    return None


KONG_CLAIM = re.compile(r"(?:发用|初传|中传|末传)\s*([子丑寅卯辰巳午未申酉戌亥])\s*空")


# ---- 断法总纲三行（2026-12-03 立，27 篇落地）------------------------------
# 为什么立：21 案判反 9 起，5 起（56%）错在「人是谁」没定对，4 起错在「这个象
# 在这门里取哪一面」。这两条都是 27 篇的定位与取舍，原来只是口径，判时看不见。
# 现在不查「判得对不对」，只查「这三行写没写、填没填、有没有留占位」——
# 可报错的那部分，才是能落地的部分。
DW_DEF = re.compile(r"^[^\n]{0,6}定位\*{0,2}\s*[：:]", re.M)
DW_GQ = re.compile(r"^[^\n]{0,6}关窍\*{0,2}\s*[：:]", re.M)
DW_QS = re.compile(r"^[^\n]{0,6}取舍\*{0,2}\s*[：:]", re.M)
DW_EMPTY = re.compile(r"[＿_]{2,}|\?\?|待定|未定|TBD|xxx", re.I)
FA7 = ("干支", "课传", "类象", "宗门", "位次", "理气", "年命")
LIUQIN = re.compile(r"占(母|父|妻|夫|子|女|兄|弟|姐|妹|祖母|祖父|岳母|岳父|甥|侄)")


def _dw_line(blk, rx):
    m = rx.search(blk)
    if not m:
        return ""
    j = blk.find("\n", m.end())
    return blk[m.end(): j if j > 0 else len(blk)].strip()


def check_dw(blk):
    m1, m2, m3 = DW_DEF.search(blk), DW_GQ.search(blk), DW_QS.search(blk)
    # 0 行＝老判词；只 1 行（多为 bisai8 那种「定位：干＝…支＝…」）也是老写法，一并豁免。
    # 2 行以上才算启用新格式，三行必须齐——这样不回改旧案，又不会让半截写法漏过去。
    if sum(bool(x) for x in (m1, m2, m3)) <= 1:
        return []
    bad = []
    if not m1:
        bad.append("缺「定位：」行——甲＝谁、乙＝谁没写")
    if not m2:
        bad.append("缺「关窍：」行——本门必须先定的那个字没写")
    if not m3:
        bad.append("缺「取舍：」行——取哪面、舍哪面、因什么，没写")
    pos, gq, qs = _dw_line(blk, DW_DEF), _dw_line(blk, DW_GQ), _dw_line(blk, DW_QS)
    if pos:
        if not re.search(r"甲\s*[＝=]|干\s*[＝=]", pos):
            bad.append("定位行没有「甲＝」（或旧写法「干＝」）——不算定位")
        if not re.search(r"乙\s*[＝=]|支\s*[＝=]|独问|单人|只一人|无乙", pos):
            bad.append("定位行没有「乙＝」；独问一人也要明写「独问一人，无乙」——两人以上不定位必栽")
        if not (any(f in pos for f in FA7) or re.search(r"干\s*[＝=]|支\s*[＝=]|干为主|支为客", pos)):
            bad.append("定位行未写七法之一（干支／课传／类象／宗门／位次／理气／年命）——没写法＝没定位")
        if DW_EMPTY.search(pos):
            bad.append("定位行还留着占位符没填")
    if gq:
        if not re.search(r"[＝=]", gq):
            bad.append("关窍行没有「＝」，只写了门名")
        if DW_EMPTY.search(gq):
            bad.append("关窍行还留着占位符没填")
    if qs:
        if not re.search(r"因|依据|凭|据", qs):
            bad.append("取舍行没有「因…」——只取舍不写因＝自造判据")
        if DW_EMPTY.search(qs):
            bad.append("取舍行还留着占位符没填")
    # 占六亲时乙不能空：占他人必有两方（我＋他）。甲＝日干是正常的（甲是问者），
    # 错的是把甲当病人——那不是脚本能判的，脚本只能逼出「乙是谁」这一句。
    # 原写法「占六亲却甲＝日干」会误伤（案12 正确写法也是甲＝日干），已撤。
    if LIUQIN.search(blk) and pos and re.search(r"乙\s*[＝=]\s*(无|独问|单人|只一人|/|—|－)", pos):
        bad.append("题面占六亲，乙却写「无」——占他人必有两方（我＋他），乙不能空（案12／#233）")
    return bad


def check_kong(blk):
    """旬空自洽：pred 说「末传卯空」，卯就得真在这旬的空亡里。
    lint 原来只查'有没有写空亡'，不查'空得对不对'——本批案4 就是这样漏过去的。"""
    xk = xunkong_of(blk)
    if not xk:
        return []
    bad = []
    for m in KONG_CLAIM.finditer(blk):
        z = m.group(1)
        if z not in xk:
            bad.append((z, "".join(sorted(xk))))
    return bad


def labeled_val(line, label):
    """取「标签＝值」的值，值到下一个｜/|/；/; 或行尾止。"""
    m = re.search(label + r"\s*[＝=]\s*([^｜|；;\n]*)", line)
    return m.group(1).strip() if m else None


# ---- 十批共性执行硬化：四项交卷前硬检（2026-12-16 立，默认强制；--legacy 跳过）----
# 十批共性复盘见 /data/xianren_blind/common_issues_10.md：
# 1) 命题卡（多域多主体多阶段没拆）2) 三态（唯一否决不成立反推成失败）
# 3) 候选表（方向对细项错吃掉 28 个 0.5）4) 校准（p 均值系统性低于基率）
# 它们此前只是总则文字，没有字段；现在必须逐案写成可校验行。
PLACEHOLDER = re.compile(r"[＿_]{2,}|\?\?|待定|TBD|xxx", re.I)
PLACEHOLDER_STRICT = re.compile(r"[＿_]{2,}|\?\?|待定|未定|TBD|xxx", re.I)

PROP = re.compile(r"命题卡[*\s]*[：:]\s*([^\n]*)")
ST3 = re.compile(r"三态[*\s]*[：:]\s*([^\n]*)")
CAND = re.compile(r"候选表[*\s]*[：:]\s*([^\n]*)")
CALIB = re.compile(r"校准[*\s]*[：:]\s*([^\n]*)")
CAND_TIME = re.compile(r"何时|何日|几时|什么时候|什么时间|应期|产期|哪天|哪日|多久|几月|何月|几年|几号")


def check_propcard(blk):
    m = PROP.search(blk)
    if not m:
        return ["未写「命题卡：」行（主问＝…｜对象＝…｜阶段＝…｜子问＝…）"]
    line = m.group(1)
    errs = []
    for lab in ("主问", "对象", "阶段", "子问"):
        v = labeled_val(line, lab)
        if v is None:
            errs.append(f"命题卡缺「{lab}＝」")
        elif not v.strip() or PLACEHOLDER_STRICT.search(v):
            errs.append(f"命题卡「{lab}」为空或留着占位符")
    return errs


def check_santai(blk):
    m = ST3.search(blk)
    if not m:
        return ["未写「三态：」行（第一否决＝成立／不成立／不适用｜核心位＝…｜核心判＝成／不成／未定）"]
    line = m.group(1)
    errs = []
    fv = labeled_val(line, "第一否决")
    cp = labeled_val(line, "核心位")
    cj = labeled_val(line, "核心判")
    if fv is None:
        errs.append("三态行缺「第一否决＝」（成立／不成立／不适用）")
    elif not re.match(r"^(成立|不成立|不适用)(?=$|[（(：:\s，,。；;／/])", fv):
        errs.append("三态行「第一否决」须为 成立／不成立／不适用 之一")
    if cp is None or not cp.strip() or PLACEHOLDER.search(cp):
        errs.append("三态行缺「核心位＝」（须点名本门核心成败位与盘面实空旺衰，不得空写）")
    if cj is None:
        errs.append("三态行缺「核心判＝」（成／不成／未定）")
    elif not re.match(r"^(成|不成|未定)(?=$|[（(：:\s，,。；;／/])", cj):
        errs.append("三态行「核心判」须为 成／不成／未定 之一")
    if fv and re.match(r"^(不成立|不适用)", fv) and "仍未定" not in line:
        errs.append("第一否决为不成立／不适用，须写「仍未定」并继续过核心成败位（禁止反推成终局失败）")
    return errs


def check_cand(blk):
    m = CAND.search(blk)
    if not m:
        return ["未写「候选表：」行（应期＝…｜位置＝…｜数量＝…｜类型＝…；不适用写「不适用」或「无」）"]
    line = m.group(1)
    errs = []
    vals = {}
    for lab in ("应期", "位置", "数量", "类型"):
        v = labeled_val(line, lab)
        if v is None:
            errs.append(f"候选表缺「{lab}＝」")
        elif not v.strip() or PLACEHOLDER_STRICT.search(v):
            errs.append(f"候选表「{lab}」为空或留着占位符")
        vals[lab] = v or ""
    yq = vals.get("应期", "").strip()
    if yq:
        is_na = bool(re.match(r"^(不适用|无)(?=$|[（(：:\s，,。；;／/、])", yq))
        # 只看题面（标题行＋命题卡行），免得判词正文里的「应期」把非应期题也卡死
        qhead = blk.split("\n", 1)[0]
        pm = PROP.search(blk)
        if pm:
            qhead += "\n" + pm.group(0)
        if CAND_TIME.search(qhead) and is_na:
            errs.append("题面问时间（何时／何日／应期／产期／多久等），候选表应期不得写不适用／无")
        if not is_na and len([x for x in re.split(r"[/／、；;，,]", yq) if x.strip()]) < 2:
            errs.append("候选表应期须列 ≥2 个候选（用「／」或「、」分隔），禁止单点硬押")
    return errs


def check_calib(blk):
    m = CALIB.search(blk)
    if not m:
        return ["未写「校准：」行（起点＝…｜调整＝…｜p＝…）"]
    line = m.group(1)
    errs = []
    start = labeled_val(line, "起点")
    adj = labeled_val(line, "调整")
    pv = labeled_val(line, r"[pP]")
    if start is None or not start.strip() or PLACEHOLDER_STRICT.search(start):
        errs.append("校准行缺「起点＝」（写池／门基率；无基率写「无，按0.5」）")
    elif not re.search(r"基率|池|门|0\.5", start):
        errs.append("校准行「起点」须写池／门基率（无则写「无，按0.5」）")
    if adj is None or not adj.strip() or PLACEHOLDER_STRICT.search(adj):
        errs.append("校准行缺「调整＝」（写证据方向与幅度，或「无调整」）")
    if pv is None:
        errs.append("校准行缺「p＝…」")
    else:
        mm = re.match(r"\s*([0-9](?:\.[0-9]+)?|\.[0-9]+)", pv)
        if not mm:
            errs.append("校准行「p」须为 0–1 数值")
        else:
            v = float(mm.group(1))
            if not (0 <= v <= 1):
                errs.append("校准行 p 超出 0–1")
            tm = PRES.search(blk.split("\n", 1)[0])
            if tm and abs(v - float(tm.group(1))) > 1e-9:
                errs.append("校准行 p=%s 与标题 p=%s 不一致" % (mm.group(1), tm.group(1)))
    return errs


def lint(path, gate="single", legacy=False):
    # legacy=True：跳过 2026-11-30 之后新增的流程卡口（偏向/层次/限），只查老三样。
    # 历史 pred 已封存、不回改；复跑旧批时用它，避免「按新规全灭」的假失败。
    req = {"life": REQ_LIFE, "birth": REQ_BIRTH}.get(gate, REQ_SINGLE)
    txt = open(path, encoding="utf-8").read()
    bs = blocks(txt)
    bad = []
    dw_on = bool(DW_GQ.search(txt) or DW_QS.search(txt))   # 有关窍/取舍行＝用了新三行格式 → 每案都要齐
    for n, blk in bs.items():
        miss = [(k, why) for k, pat, why in req if not re.search(pat, blk)]
        kb = check_kong(blk)
        se = check_shen(blk)
        ax = check_axes(blk) if gate == "life" else []
        ju = check_ju(blk) if gate in ("single", "life") else []
        sx = check_sex(blk) if gate == "birth" else []
        bi = [] if legacy else check_bias(blk)
        ly = [] if legacy else check_layer(blk)
        lm = [] if legacy else check_limit(blk)
        xg = [] if legacy else check_xiong(blk)
        pr = [] if legacy else check_pres(blk)
        du = [] if legacy else check_dual(blk)
        hh = [] if legacy else check_hh(blk)
        ck = [] if legacy else check_ck(blk)
        yj = [] if legacy else check_yj(blk)
        jg = [] if legacy else check_jg(blk)
        wg = [] if legacy else check_wg(blk)
        ky = [] if legacy else check_ky(blk)
        ln = [] if legacy else check_ln(blk)
        ss = [] if legacy else check_ss(blk)
        pc = [] if legacy else check_propcard(blk)
        st = [] if legacy else check_santai(blk)
        cd = [] if legacy else check_cand(blk)
        cb = [] if legacy else check_calib(blk)
        dw = check_dw(blk)
        if dw_on and not DW_DEF.search(blk):
            dw = dw + ["本文件已启用三行格式，本案却整段没写——不许挑着写"]
        if (miss or kb or se or ax or ju or sx or bi or ly or lm or xg or pr or du
                or hh or ck or yj or jg or wg or ky or ln or ss or pc or st or cd or cb or dw):
            bad.append((n, miss, kb, se, ax, ju, sx, bi, ly, lm, xg, pr, du, hh, ck, yj, jg, wg, ky, ln, ss, pc, st, cd, cb, dw))
    total = len(bs)
    print(f"{path} [{gate}]: {total - len(bad)}/{total} 案过检")
    for n, miss, kb, se, ax, ju, sx, bi, ly, lm, xg, pr, du, hh, ck, yj, jg, wg, ky, ln, ss, pc, st, cd, cb, dw in bad:
        if miss:
            print(f"  案{n} 缺：{'、'.join(m[0] for m in miss)}")
            for k, why in miss:
                print(f"        {k}：{why}")
        for z, xk in kb:
            print(f"  案{n} 旬空不符：写「{z}空」，本旬实空「{xk}」")
        for e in se:
            print(f"  案{n} 神煞：{e}")
        for e in ax:
            print(f"  案{n} 终身轴：{e}")
        for e in ju:
            print(f"  案{n} 局：{e}")
        for e in sx:
            print(f"  案{n} 男女：{e}")
        for e in bi:
            print(f"  案{n} 偏向：{e}")
        for e in ly:
            print(f"  案{n} 层次：{e}")
        for e in lm:
            print(f"  案{n} 限：{e}")
        for e in xg:
            print(f"  案{n} 凶结构：{e}")
        for e in pr:
            print(f"  案{n} 分辨率：{e}")
        for e in du:
            print(f"  案{n} 另一读：{e}")
        for e in hh:
            print(f"  案{n} 合冲：{e}")
        for e in ck:
            print(f"  案{n} 次客：{e}")
        for e in yj:
            print(f"  案{n} 易简：{e}")
        for e in jg:
            print(f"  案{n} 夹拱：{e}")
        for e in wg:
            print(f"  案{n} 五宫：{e}")
        for e in ky:
            print(f"  案{n} 课眼：{e}")
        for e in ln:
            print(f"  案{n} 罗网财：{e}")
        for e in ss:
            print(f"  案{n} 生死：{e}")
        for e in pc:
            print(f"  案{n} 命题卡：{e}")
        for e in st:
            print(f"  案{n} 三态：{e}")
        for e in cd:
            print(f"  案{n} 候选表：{e}")
        for e in cb:
            print(f"  案{n} 校准：{e}")
        for e in dw:
            print(f"  案{n} 总纲：{e}")
    return total - len(bad), total


if __name__ == "__main__":
    a = sys.argv[1:]
    gate = "single"
    if "--gate" in a:
        i = a.index("--gate")
        gate = a[i + 1]
        a = a[:i] + a[i + 2:]
    legacy = "--legacy" in a
    if legacy:
        a = [x for x in a if x != "--legacy"]
    for p in a or ["data/rej12_pred.md"]:
        lint(p, gate, legacy)
