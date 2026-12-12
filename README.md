# 大六壬断课（liuren-duanke）

一套可移植的六壬断课 skill：起盘脚本 + 分门判据 + 错因清单 + 盲测规程。
判据来自 3 870 条案卷（去重 1 160 课）与神言易 473 案的逐条校准，不是通论汇编。

## 一、安装

三种方式，任选一种。skill 是纯文件包，**无需编译、无第三方依赖**。

### 1. 从 GitHub clone（推荐，可随时更新）

```bash
git clone https://github.com/<你的用户名>/liuren-skill.git ~/.claude/skills/liuren-duanke
```

末尾 `liuren-duanke` 是落地目录名，与 `SKILL.md` 的 `name` 字段一致，别省。
换客户端改目标路径即可：`~/.codebuddy/skills/liuren-duanke`、`<项目>/.claude/skills/liuren-duanke`。

更新：`cd ~/.claude/skills/liuren-duanke && git pull`。

### 2. 从 zip 复制

```bash
unzip liuren-duanke-1.0.0.zip -d /tmp/
cp -r /tmp/liuren-duanke ~/.claude/skills/        # Claude Code（个人级）
cp -r /tmp/liuren-duanke ~/.codebuddy/skills/     # CodeBuddy
cp -r /tmp/liuren-duanke <项目>/.claude/skills/    # 项目级，随仓库走
```

### 3. 软链（开发时改一处、处处生效）

```bash
ln -s /path/to/liuren-skill ~/.claude/skills/liuren-duanke
```

其他兼容 Agent Skills 规范的客户端（Kimi Claw、OpenClaw 等），放进各自的 skills 目录即可；
路径不确定时，放进项目根目录的 `.claude/skills/` 最稳。

装好后目录应长这样：

```
liuren-duanke/
├── SKILL.md            ← 入口，客户端靠 frontmatter 的 name/description 识别
├── README.md
├── references/         ← 判据文档，按需读（31＝案例库用法、32＝sy 读法索引）
├── data/               ← 案例原文库：邵案 342 ＋ 神言易 601 ＋ 壬占汇选 821
└── scripts/            ← 起盘、核盘、课名、命、自查、案例检索
```

## 二、依赖

- Python 3.8+，**只用标准库**（json / re / os / sys / random）
- 不需要 pip install 任何东西，不需要联网

## 三、跑一遍（验证装好了）

```bash
cd liuren-duanke/scripts

# 1. 起盘：日柱 月将 时支 门，--jian 传月建
python3 form.py 乙亥 丑 辰 宅 --jian 丑 --ming 丑 --nian 巳

# 2. 核盘：日 将 时 + 原文三传
python3 pan_check.py --one 乙亥 丑 辰 丑戌未

# 3. 只算课名
python3 keming_name.py 乙亥 丑 辰
```

第 1 条应输出「三传：丑→戌→未　旬空：申酉」、十二将一行（含「贵人（子·临卯）」）、
每位类神与神煞表、以及《集应钤》查书页码。看到这些就说明包是完整的。

## 四、怎么用

直接说事即可，触发词：六壬、起课、排盘、断课、占病、占财、占婚、占宅、占行人、占失物、
占胎产、问前程、给一组「日柱＋月将＋时支」判事、给案例打分复盘。

标准流程写在 `SKILL.md` 第一节，四步不许换：**起盘 → 核盘（①½）→ 认门 → 三层扫 → 落五格**。

## 五、包里有什么

| 文件 | 内容 |
|---|---|
| `SKILL.md` | 入口：四步流程、五十七条铁律＋〇前总则六十七条、脚本命令、references 索引 |
| `references/01_盘面与查实.md` | 起手三层、空亡四面、象之两面五关、20 课体、数乘、应期五法、五格 |
| `references/02_门判据.md` | 分门速判（病／财／讼／行／宅／婚／胎产／来意／失／终身／试／官／比赛）＋总则 |
| `references/03_错因清单.md` | 判反过的每一条：错法 → 正解 → 出处 |
| `references/04_盲测规程.md` | 抽题去重、预测 → lint → 封存 → 开卷 → 评分 |
| `references/14_起手扫描卡.md` | 起手问句＋十二宫天将硬动作＋已实测的零信息判据 |
| `references/15_跨门判据索引.md` | 同一判据在各门的读法；第 38 条＝判据强度分级 A/B/C |
| `references/16_决策表.md` | **落笔前唯一要摊开的那张**：十五步必填字段（每步对应 lint 卡口）＋交卷八问 |
| `references/17_冲合总表.md` | 合五型／冲四处／组合八条／应期三法／未解四项 |
| `references/18_次客与易简.md` | 同课换锚点：次客换人（年命分列）、易简换发用点（类神或年命发初传） |
| `references/19_形态.md` | 按形不按质（152 案）；象形表未立，禁止硬断 |
| `references/20_宫位.md` | 五宫骨架（干／支／初／中／末）＋全库结构基线（2639 案） |
| `references/21_夹拱.md` | 九种夹＋拱；禁用 8 条；字段 `夹拱：` |
| `references/22_课眼.md` | 课眼四要件（结构／事／关键点／吉凶＋趋避）；四处主判据；活眼标本 |
| `references/23_财课罗网.md` | 财课三条件（罗网未破＋干休囚死＋末传归墓）＝全失，禁「能回一部分」；只判财不判人 |
| `references/24_生死题.md` | 先核方向（命题→两面→主客→课体成不成），再谈判死三门槛；12 案回测净 −1，只作纪律不作准确率工具 |
| `scripts/form.py` | 起盘主程序（三传、四课、天将、旬空、类神、神煞、禄马、年命、课名） |
| `scripts/shensha.py` | **神煞总表**（2026-11-29 新增）：日干／三合五路／月建／年支／旬／固定 六层起例，库内 547 条断言验过 93% |
| `scripts/engine.py` `blind.py` `nianming.py` | 排盘内核、天将贵人、年命 |
| `scripts/pan_check.py` | 核盘（材料常错，2.3% 的案子月将或时支标错） |
| `scripts/batch_form.py` | 按 keys.json 整批起盘（需案例集，见下） |
| `scripts/keming_name.py` `lint_pred.py` | 课名、预测自检 |
| `scripts/jyq_ke_index.json` | 《集应钤》720 课目录索引（起盘后自动查书页） |
| `scripts/case_search.py` | **案例检索**：按门／日柱／将时／课体／关键词查 1764 案原文（邵案 342／神言易 601／汇选 821）（`data/`） |
| `references/31_案例库.md` | 案例库用法与引用规矩：只作旁证、不压判据、引必原句带 id |
| `references/32_神言易读法索引.md` | sy 400 例读法索引：80 条按门＋11 条 C；认门后、落笔前查同门条；C 不进 p |

## 六、包里没有的（有意为之）

| 缺的 | 影响 | 补法 |
|---|---|---|
| 原始语料 `raw/`（docx／网页原件） | 不能回查原文排版与图片 | 不影响判课；需要时用 `LIUREN_CASES=/path/to/shenyan_cases.json` 指回原工作区 |
| 盲测管道 `blind/`（gate、seal、mk_pack、counterfactual、calib） | 不能做封存式盲测与 Brier 计分 | 断课不需要它；`04_盲测规程.md` 讲的是方法，工具另行准备 |

**案例检索库已随包分发**：`data/shao_342.json`（邵案 342，去重后）、`data/sy_601.json`（神言易 601）、`data/rzhx_821.json`（壬占汇选 821），
`scripts/case_search.py` 直接检索；`batch_form.py` 找不到 `shenyan_cases.json` 时自动回退到 `sy_601.json`。

这两块是原工作区的评测设施，与断课本身解耦；`SKILL.md` 正文里提到 `blind/`、`data/`、`raw/`
的地方都是**溯源记录**（某条判据出自哪一批、哪个脚本），不是运行依赖，读到时不必去找文件。

## 七、已知上限

- 排盘：初传 96.4%、三传 81.9%、天将 86.5%
- 天将存疑时按「四课不全」处理，不强行排——错一位，整层「是谁」就错
- 判据分 A/B/C 三级（15 第 38 条）：A≥15 案可压成败，B 5–14 案只作加减，C<5 案只作提醒
- 未标级别的旧条目，一律按 B 以下使用
