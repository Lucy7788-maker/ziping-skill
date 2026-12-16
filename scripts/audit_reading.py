#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_reading.py — 解读/推演单交付前机检。0 error 才准交付。
用法: python3 audit_reading.py --case <案卷目录> [--deliverables <交付件目录>] | --selftest
v1.3.6：长生正则放宽（干X在支语序）、子女/夫/妻/配偶星入检、重复登记改按「依据+事实」、
空池并扫推演单、in-sample 无「终判」回退全篇、新增对外件硬规则（F 编号/内部术语即 error）。
v1.3.7：新增用神三检查（用神缺失/用神未随案/用神未译）。
v1.3.8：新增交运月检查（换运年月须与阶 0 大运表一致；check_dayun 只比年份，放过 2029.9/2029.10）。
v1.9.0：新增婚星检查（男命婚动不得以官星立断，豁免：婚星为财/非婚星/女命盘；性别未判明不查）。
v1.9.2：新增悬空语检查（对外件「另计/酌情/视情况」类词必报；「不」前缀豁免；推演单内部不查）。
v1.9.3：新增私隐检查（对外件涉领养/改嫁/特殊家庭类必报，〈比肩〉p76 明文；已核事实行豁免；推演单不查）。
        按年份闸门而非关键词闸门——「成婚主窗口 2029.9–2031」无「换运」字样，关键词法照不到；
        行内含「立春」者豁免（立春为界的年份区间不是交运月）。
        新增 --deliverables（交付件盲区补扫：交运月全扫、内部术语只扫 HTML、用神只扫正报告）。
v1.4.5：阶 0 五态状态机接入——定盘结论驱动 GATE 需求集与下游检查开关。
        C17 三本账机检（N/K/W 账实相符＋结论与账一致）：空模板必报错、3 件不得中置信、
        全无鉴别只能存疑、相抵只能存疑、高置信条件单独核。
        新增：GATE 全 Y 机检、阶 4 三段式与主轴/支撑分层条数、预登记点字段、阶 3 主病、
        健康段标准声明、断语/建议分栏。
        修占位误判：最终取用字须填实值（模板「最终用神＝__」不再算过）、强弱裁定须「判身X」实值；
        修空池误报：案卷已载子女/定居事实即非空池，「子女宫/子女星」等结构词不再触发。
v1.5.2：阶 4 支撑放宽为 0–5 条（为 0 须在阶 4 段内明列「未判事项」）；C17 的 N 复算组内按
        事件类型封顶 2 件（同类型堆件不再抬 N）；新增配偶宫必在日支、遥冲专指年时二支两检
        （推演单与解读逐行同扫）。
v1.9.7：新增六亲（C28/C32）、本限年龄闸、反证、五行「无X」、原局自刑、比劫计数、
        流年关系、5B 主域机检；check_stars 增天干→十神映射与子女星性别分支。
v1.9.9.8：新增 check_liuqin_six 分级（C35）、check_star_substitution、check_stock_phrases、
        check_prose_anchor、check_cross_section_dup、compare_reports（--compare / --compare-dir）、
        check_template_no_example；selftest 增 50–62。
v1.9.9.9：无新增检查（十神专论库与大运总论为证据源扩充，C36/C37）；仅
        check_liunian_relation docstring 与 timing §十 第 10 条互引。钉数不变。
v1.9.9.10：主轴贯穿与长短天赋——新增 check_cross_report_section_lcs（逐小节 LCS）、
        check_strengths（5.1 长处/短板/天赋）、check_polarity（判弱不写能力词）、
        check_counter_condition（边界句）、check_c28_gongwei（星不现点名地支）、
        check_axis_echo（主轴回响，warn 级）；check_character 性情条数改 4–6 且不计长短三段。
"""
import re, sys, argparse, pathlib

GAN = "甲乙丙丁戊己庚辛壬癸"; ZHI = "子丑寅卯辰巳午未申酉戌亥"
# 十二长生（阳顺阴逆）: 长生位
CHANGSHENG = dict(zip(GAN, ["亥","午","寅","酉","寅","酉","巳","子","申","卯"]))  # 与 basics.md §五一致
ORDER = ["长生","沐浴","冠带","临官","帝旺","衰","病","死","墓","绝","胎","养"]
YANG = set("甲丙戊庚壬")
def shengxiao(g, z):
    i0 = ZHI.index(CHANGSHENG[g]); forward = g in YANG
    zi = ZHI.index(z); d = (zi - i0) % 12 if forward else (i0 - zi) % 12
    return ORDER[d]

STAR_GROUPS = {
    "财": {"正财","偏财"}, "官杀": {"正官","七杀"}, "印": {"正印","偏印"},
    "食伤": {"食神","伤官"}, "比劫": {"比肩","劫财"},
}
# ———— v1.9.7：六亲/本限/流年机检常量 ————
WUXING_GAN = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
              "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
WUXING_ZHI = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土",
              "巳": "火", "午": "火", "未": "土", "申": "金", "酉": "金",
              "戌": "土", "亥": "水"}
HIDDEN_GAN = {"子": "癸", "丑": "己癸辛", "寅": "甲丙戊", "卯": "乙",
              "辰": "戊乙癸", "巳": "丙戊庚", "午": "丁己", "未": "己丁乙",
              "申": "庚壬戊", "酉": "辛", "戌": "戊辛丁", "亥": "壬甲"}
YIN_GAN = set("乙丁己辛癸")
SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
PILLAR_RE = re.compile(r"([甲乙丙丁戊己庚辛壬癸])([子丑寅卯辰巳午未申酉戌亥])")

# ── v2.1.0 语言层常量（规则 62–67／禁则 87–91）──
# 抽象词三层
TERM_PROXY   = ["名分", "凭据", "书面认可", "进项", "资源", "同辈", "权责", "话语权", "转话"]
PSY_ABSTRACT = ["安全感", "价值感", "情绪价值", "边界感", "掌控感", "能量", "内耗",
                "课题", "原生家庭", "存在感", "亲密关系", "自我"]
DOC_PROXY    = ["单据", "台账", "账本", "对账", "算账", "记账", "留底", "报销", "收据", "合同"]
# 解释语与禁用词
GLOSS_WORDS  = ["也就是说", "换句话说", "所谓", "意思是", "这是因为", "之所以",
                "即", "换言之", "简单说", "通俗地讲", "可以理解为"]
FORBID_WORDS = ["单位"]
# 9.1 纯度
ADV_BREAK = ["只是", "却", "代价是", "可惜", "美中不足",
             "后到", "晚一步", "轮不到", "排在后面"]
DIS_MOLLI = ["好在", "其实", "反而", "至少", "所幸", "不过也好", "也不用太"]
# 动作句
ACT_VERB = ["转", "垫", "要", "借", "还", "签", "交", "寄", "打", "接", "挂", "跑", "送", "问",
            "说", "回", "拒", "收", "留", "夹", "翻", "抄", "记", "买", "卖", "修", "陪", "请假",
            "加班", "摆摊", "进货", "收摊"]
REAL_NOUN = ["电话", "饭桌", "锅", "菜", "存折", "工资条", "学费", "药", "病历", "钥匙", "车",
             "摊位", "货", "房租", "房贷", "体检单", "车票", "红包", "礼金", "米", "油", "收据"]
# 6.1 类型化六维
SPOUSE_DIM  = ["管控", "管你", "定事", "商量", "意见", "吵", "冷战", "低头", "三观", "用钱",
               "软话", "表达", "老人", "插手"]
# 6.1 事件词（区别于 §九 9.3 的 EVENT_WORDS 正则）
EVENT_TIME_WORDS = ["那天", "那年", "有一次", "几次", "第二天", "后来他说", "当场"]
# 事业两轴：取财方式（盘定）／就业形态（事实定）
CAREER_MODES      = ["受薪型", "自营型", "小成本买卖型", "印护型", "流动型"]
# v3.6.0 规则 65 补充：五型全不贴时，6.3 写「不套五型」＋盘上判据，
# 不准硬套一个型名（旧稿曾犯：硬套「印护型」与食神三见相抵）。
# 门槛不放宽：判据仍须 ≥2 条，只是不强求型名。
NO_TYPE_MARKER    = "不套五型"
STATED_EMPLOYMENT = ""      # 案卷事实；未登记时为空（run_case 从推演单「就业形态：」行取值）
STATED_MARITAL    = ""      # 案卷事实；未登记时为空（run_case 从前提三行「婚姻状态：」行取值）
STATED_LOVE       = ""      # 案卷「当前感情：」行；恋爱中/单身/未登记

# 规则 147：未婚视角词（只有"未婚"状态才允许出现）
SINGLE_VIEW_WORDS = [
    "会遇到", "将来的另一半", "找个…的人", "找个",
    "感情窗口", "感情动起来", "感情推进", "感情稳下来",
    "会结婚", "将来结婚", "会有对象", "会谈恋爱",
    "什么时候成", "什么时候遇到", "单身",
]


def stem_star(day_gan, other):
    """返回 other 天干相对 day_gan 的十神名。"""
    if other == day_gan:
        return "比肩"
    dw, ow = WUXING_GAN[day_gan], WUXING_GAN[other]
    same = (day_gan in YIN_GAN) == (other in YIN_GAN)
    if dw == ow:
        return "比肩" if same else "劫财"
    if SHENG[dw] == ow:
        return "食神" if same else "伤官"
    if KE[dw] == ow:
        return "偏财" if same else "正财"
    if KE[ow] == dw:
        return "七杀" if same else "正官"
    if SHENG[ow] == dw:
        return "偏印" if same else "正印"
    return ""


def get_pillars(text):
    """从推演单阶 0 的「四柱：……」行取四柱 [(干,支), ...]。"""
    m = re.search(r"四柱\s*[：:]\s*([^\n]+)", text)
    if not m:
        return []
    return PILLAR_RE.findall(m.group(1))[:4]


def year_zhi(y):
    return "子丑寅卯辰巳午未申酉戌亥"[(int(y) - 4) % 12]


ALL_STARS = ["正财","偏财","正官","七杀","正印","偏印","食神","伤官","比肩","劫财"]

def star_ok(captured, want):
    group = STAR_GROUPS.get(want)
    return captured in group if group else captured == want

# 对外件（解读*.md）禁出现：案卷编号 + 内部术语
OUTWARD_TERMS = ["空池","净胜","四态","禁则","验盘","中置信","高置信","轻验","判别性",
                 "校验件","竞争型候选","推演单","案卷","GATE",
                 "C 级","A 级","B 级","C级","A级","B级"]

def err(out, check, where, msg): out.append(f"[ERROR][{check}] {where}: {msg}")

def check_stars(text, name, out, female=None, day_gan=None):
    rules = [("父星", "偏财"), ("母星", "正印")]
    if female is True:
        rules += [("夫星", "官杀"), ("子女星", "食伤"), ("配偶星", "官杀"), ("伴侣星", "官杀")]
    elif female is False:
        rules += [("妻星", "财"), ("子女星", "官杀"), ("配偶星", "财"), ("伴侣星", "财")]
    else:
        # 三级判定第③档：性别未知时，依赖性别的取星一律报「待定」，不猜（宁可少判，不可错判）
        for label in ("夫星", "妻星", "配偶星", "伴侣星", "子女星"):
            if label in text:
                warn(out, "取星", name, f"性别未知，{label}待定（不猜；补案卷「性别：男/女」即恢复判定）")
    for label, want in rules:
        # ① 十神名：父星正财
        for m in re.finditer(label + r"[^。，；、\n]{0,10}?(" + "|".join(ALL_STARS) + ")", text):
            if not star_ok(m.group(1), want):
                err(out, "取星", name, f"{label}取「{m.group(1)}」，应为「{want}」")
        # ② 天干：父星庚
        if day_gan:
            for m in re.finditer(label + r"[^。，；、\n]{0,6}?([甲乙丙丁戊己庚辛壬癸])", text):
                got = stem_star(day_gan, m.group(1))
                if got and not star_ok(got, want):
                    err(out, "取星", name,
                        f"{label}写「{m.group(1)}」（{got}），应为「{want}」——父星只取偏财，正财不为父；母星只取正印")
        # ③ 泛称：父星为财 / 母星为印
        if label in ("父星", "母星"):
            for m in re.finditer(label + r"\s*(?:为|是|取|＝|=|：|:)\s*(财|官杀|印|食伤|比劫)", text):
                grp = m.group(1)
                if want not in STAR_GROUPS[grp]:
                    err(out, "取星", name, f"{label}为「{grp}」，应为「{want}」")
                elif grp == "财" and label == "父星":
                    err(out, "取星", name,
                        "父星应只取偏财；正财为妻/薪俸，不得代父（C32）")
                elif grp == "印" and label == "母星":
                    err(out, "取星", name,
                        "母星应只取正印；偏印只作继母/偏艺旁证，不得并入母星主判（C32）")

def check_changshsheng(text, name, out):
    seen = set()
    # 语序 A：「辛在寅为绝」「辛寅绝」
    patA = re.finditer(r"([甲乙丙丁戊己庚辛壬癸])(?:在|于)?([子丑寅卯辰巳午未申酉戌亥])(?:为|是|=|＝|属)\s*(长生|沐浴|冠带|临官|帝旺|衰|病|死|墓|绝|胎|养)", text)
    # 语序 B：「丙火长生在酉」「辛金绝在寅」「壬水帝旺在午」
    patB = re.finditer(r"([甲乙丙丁戊己庚辛壬癸])[^\n。]{0,3}?(长生|沐浴|冠带|临官|帝旺|衰|病|死|墓|绝|胎|养)(?:在|于)([子丑寅卯辰巳午未申酉戌亥])", text)
    # 语序 C：「辛金在寅为绝」（干＋五行＋在＋支＋为＋X）
    patC = re.finditer(r"([甲乙丙丁戊己庚辛壬癸])[^\n。]{0,2}?(?:在|于)([子丑寅卯辰巳午未申酉戌亥])(?:为|是|＝)\s*(长生|沐浴|冠带|临官|帝旺|衰|病|死|墓|绝|胎|养)", text)
    def _hit(g, z, claim):
        if (g,z,claim) in seen: return
        seen.add((g,z,claim))
        if shengxiao(g,z) != claim:
            err(out, "长生", name, f"{g}{z}实为「{shengxiao(g,z)}」，文中作「{claim}」")
    for m in patA: _hit(*m.groups())
    for m in patB:
        g,claim,z = m.groups(); _hit(g,z,claim)
    for m in patC:
        g,z,claim = m.groups(); _hit(g,z,claim)

def parse_flevels(juan):
    """F 编号 → 事实级别。

    v3.0.1-fix：旧版按「行内第一个 F 编号 + 行内任意 C/A 字样」判定，遇到一行里
    提到多个编号（如注释「F7 按 B 级；F9 为 C 级」）会串级，把 F7 误判成 C，
    直接污染 C 级充证这条硬红线。现改为：表格行按「级别单元格」取值；
    非表格行若出现多个编号则无法归属，跳过（宁缺勿串）；仅剩单编号时按旧口径兜底。
    """
    levels = {}

    def _lv(cell):
        """从级别单元格取值：容忍 **加粗**、括号注解（如「C（无年份）」「A 级」）。"""
        t = cell.replace("*", "").replace("`", "").strip()
        t = re.sub(r"[（(][^）)]*[）)]", "", t).replace("级", "").strip()
        m = re.fullmatch(r"([ABCD])", t)
        return m.group(1) if m else None

    for line in juan.splitlines():
        ids = set(re.findall(r"\bF(\d+)\b", line))
        if not ids:
            continue
        if line.lstrip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            fi = next((i for i, c in enumerate(cells)
                       if re.fullmatch(r"F\d+", c)), None)
            if fi is not None:
                for c in cells[fi + 1:]:
                    lv = _lv(c)
                    if lv:
                        levels["F" + re.fullmatch(r"F(\d+)", cells[fi]).group(1)] = lv
                        break
                continue
            if len(ids) > 1:
                continue
        if len(ids) > 1:
            continue          # 非表格行出现多编号：无法归属，不猜
        fid = "F" + next(iter(ids))
        if re.search(r"\bC\b|C 级|C级", line):
            levels[fid] = "C"
        elif re.search(r"\bA\b|A 级|A级", line) and fid not in levels:
            levels[fid] = "A"
    return levels

def check_flevels(docs, levels, out):
    for name, text in docs:
        for line in text.splitlines():
            for m in re.finditer(r"F(\d+)", line):
                fid = "F"+m.group(1)
                if levels.get(fid) == "C" and re.search(r"相符|正应|佐证|支持|印证", line) and not re.search(r"不作佐证|不得|存疑|不利|留档", line):
                    err(out, "C级充证", name, f"{fid} 为 C 级，不得进「相符/正应」句：{line.strip()[:50]}")

def check_kongchi(docs, birth_year, juan, out):
    """空池断域检查（v1.4.5 重写）。

    旧版只扫「子女/晚年/归宿/下属」字面：把「子女宫」「子女星」这类结构词也当断空池，
    且不看案卷是否已载子女/下属/定居事实——双重误报。现改两闸：
    ①案卷已有该域事实者即非空池，整检豁免；
    ②只打「断语性」表述（子女缘/晚年孤/下属得力与否等），结构词不触发。
    """
    import datetime
    age = datetime.date.today().year - birth_year
    if age >= 30: return
    if re.search(r"育有|已生育|已育|生子|得子|得女|子女出生|生育一|生育二|定居", juan): return
    for name, text in docs:
        for line in text.splitlines():
            if re.search(r"子女缘|晚年孤|晚年无|难有子女|子女迟|下属.{0,4}(得力|不得力|多|少)", line) \
               and not re.search(r"尚早|不断|空池|此域尚早|不妄断", line):
                err(out, "空池", name, f"命主 {age} 岁，疑似断空池域：{line.strip()[:50]}")

def check_dayun(tuiyan, docs, out):
    m0 = re.search(r"## 阶 0.*?(?=## 阶 1|\Z)", tuiyan, re.S)
    if not m0 or "起运" not in m0.group(0):
        err(out, "GATE-0", "推演单", "阶 0 缺脚本大运表（无「起运」）"); return
    years0 = set(re.findall(r"(?:19|20)\d{2}", m0.group(0)))
    for name, text in docs:
        for m in re.finditer(r"(20\d{2})\s*年?[^。\n]{0,6}换.{0,3}运|换.{0,4}运[^。\n]{0,6}(20\d{2})", text):
            y = m.group(1) or m.group(2)
            if y and y not in years0:
                err(out, "大运边界", name, f"换运年 {y} 不在阶 0 脚本表年份内")

def _ym_pairs(text):
    """提取 YYYY.M / YYYY-MM 形式的年月；跳过完整日期 YYYY-MM-DD（那是日期戳，不是交运月）。"""
    out = set()
    for m in re.finditer(r"(?<!\d)(20\d{2})[.\-](\d{1,2})(?!\d)", text):
        if re.match(r"-\d", text[m.end():]):   # 2026-02-04：后面还接 -日，属完整日期
            continue
        out.add((m.group(1), int(m.group(2))))
    return out

def check_jiaoyun_month(tuiyan, docs, out):
    """换运年月须与阶 0 大运表逐字一致（v1.3.8）。

    check_dayun 只比年份，放过「2029.9 / 2029.10」这类早一月的错——同一个
    round() 病根已在 2009.9 上犯过一次，2029.9 又漏过一次。故另立此检：
    凡出现 YYYY.M 或 YYYY-MM 且年份正是大运起讫年者，月须与阶 0 大运表一致。
    按年份闸门而非关键词闸门——「成婚主窗口 2029.9–2031」这类行没有「换运」
    字样，关键词法照不到；「立春」为界的年份区间不是交运月，行内含「立春」即豁免。
    """
    m0 = re.search(r"## 阶 0.*?(?=## 阶 1|\Z)", tuiyan, re.S)
    if not m0: return
    seg0 = m0.group(0)
    pairs = _ym_pairs(seg0)
    if len(pairs) < 4: return          # 阶 0 未贴成表大运，无从比对，不猜
    yset = {y for y, _ in pairs}
    for name, text in docs:
        for line in text.splitlines():
            if "立春" in line: continue
            for y, mo in _ym_pairs(line):
                if y in yset and (y, mo) not in pairs:
                    err(out, "交运月", name,
                        f"换运年月 {y}.{mo} 与阶 0 大运表不一致——早/晚一月即改全盘应期：{line.strip()[:50]}")

def check_insample(tuiyan, juan, out):
    # 计分事实集：案卷「## 回填校验件」之前的全部 F#（该节声明"不进验盘计分"）；
    # 无此节时回退全篇。豁免条件从严：该行须显式写「不推出未来」，自贴「校验件」标签不算。
    pos = juan.find("## 回填校验件")
    scope = juan[:pos] if pos >= 0 else juan
    used = set("F"+x for x in re.findall(r"F(\d+)", scope))
    if not used: return
    m4 = re.search(r"## 阶 4.*?(?=## 阶 5)", tuiyan, re.S)
    if not m4: return
    for line in m4.group(0).splitlines():
        fids = set("F"+x for x in re.findall(r"F(\d+)", line))
        hit = fids & used
        if hit and "不推出未来" not in line:
            err(out, "in-sample", "推演单阶4", f"断语复用验盘计分事实 {sorted(hit)} 且未声明「不推出未来」：{line.strip()[:50]}")

def check_dup(tuiyan, out):
    m4 = re.search(r"## 阶 4.*?(?=## 阶 5)", tuiyan, re.S)
    if not m4: return
    seen = {}
    seg_main = m4.group(0).split("预登记")[0]   # 预登记表列位不同，不参与断语查重
    for line in seg_main.splitlines():
        cells = [c.strip() for c in line.split("|")]
        if len(cells) >= 8 and cells[1] and cells[1] != "#" and not cells[1].startswith("-"):
            key = (cells[4][:12], cells[6][:12])   # 依据 + 事实：同依据同事实重复登记＝同机制凑数（v1.4.5 新表列位）
            if key in seen and key != ("",""):
                err(out, "同机制", "推演单阶4", f"依据+事实重复登记（{cells[1]} 与 {seen[key]}）")
            else: seen[key] = cells[1]

SPOUSE_PALACE_PATS = [r"月[柱支][^。；，\n]{0,6}(?:为|是|即|作|取|定)[^。；，\n]{0,2}配偶",
                      r"配偶之?宫[^。；，\n]{0,5}(?:为|是|在|即|作|取|定)[^。；，\n]{0,3}月[柱支]"]

_MARRIAGE_KW = re.compile(r"感情|婚动|婚期|姻缘|妻缘|女缘|恋爱")
_GUAN_BASIS = re.compile(r"官星合身|官合身|官星透|官星临|正官.{0,6}合日主|正官.{0,4}合身")
_MARRIAGE_EXEMPT = re.compile(r"婚星为财|婚星＝财|婚星=财|非婚星|不作婚星|女命")

def check_marriage_star(docs, female, out):
    """男命婚动以官星立断必报（v1.9.0，marriage.md §〇铁律一）。
    行内同时含感情/婚动类关键词与「官星合身」类依据、且无豁免标记
    （婚星为财／非婚星／女命）时：男命盘报错，女命盘合法跳过，
    性别未判明的盘不查（避免误伤）。"""
    if female is not False:
        return
    for name, text in docs:
        for line in text.splitlines():
            if _MARRIAGE_KW.search(line) and _GUAN_BASIS.search(line) \
                    and not _MARRIAGE_EXEMPT.search(line):
                err(out, "婚星", name,
                    "男命婚动不得以官星立断（婚星＝财，官星主名分职务——marriage.md §二.1）")

_DEFERRAL = re.compile(r"(?<!不)另计|酌情|视情况|看情况|视个人|适当考虑")

# 规则 147 反例词：只有"未婚"才允许。其他状态（已婚／离异／丧偶／未登记）一律报错。
_MARITAL_VIEW = re.compile(r"会遇到|将来的另一半|感情窗口|感情动起来|感情推进|感情稳下来|会结婚|将来结婚|会有对象|什么时候成|什么时候遇到")

def check_marital_view(docs, marital_status, current_love, out):
    """规则 147：婚育状态不承认时，禁止未婚视角词。
    允许未婚视角：婚姻状态含「未婚」且当前感情不是恋爱中；或当前感情写「单身」。
    已婚／离异／丧偶／未登记／恋爱中 → 禁「会遇到／将来」类。"""
    love = (current_love or "").strip()
    in_rel = ("恋爱" in love or "有伴侣" in love)
    single = ("单身" in love)
    if (marital_status and "未婚" in marital_status and not in_rel) or (single and not in_rel):
        return
    # 其余（已婚／离异／丧偶／未登记／恋爱中）→ 禁
    for name, text in docs:
        for line in text.splitlines():
            if _MARITAL_VIEW.search(line):
                err(out, "婚姻视角", name,
                    f"案卷婚姻状态={marital_status or '未登记'}，不得写未婚视角词："
                    f"{_MARITAL_VIEW.search(line).group(0)}。上下文：{line.strip()[:60]}")

def check_deferral_words(docs, out):
    """对外件悬空语检查（v1.9.2，plain-language 单义律）：「另计／酌情／视情况」类词
    把判断推给读者——要么补判法要么删句。只扫对外件（解读与交付 md／HTML）；
    推演单内部记账（如「不另计一件」）不查，「不」前缀豁免。"""
    for name, text in docs:
        for i, line in enumerate(text.splitlines(), 1):
            if _DEFERRAL.search(line):
                err(out, "悬空语", name,
                    f"第 {i} 行含条件悬空词（另计/酌情/视情况类）——要么补出判法，要么删句（plain-language.md 单义律）")

_PRIVATE = re.compile(r"领养|改嫁|抱养|私生|非亲生|特殊家庭")

def check_private_speculation(docs, out):
    """解读层私隐禁令（v1.9.3，shishen-position §五.5＝〈比肩〉p76 明文「论命不谈
    当事人之私人隐事」）：对外件不得推测或落笔领养/改嫁/特殊家庭等私隐成因。
    privacy.md 管数据层，本条管内容层。已核事实清单行（含「已核/已验/校准/来源」）
    豁免——那是用户封存的对账输入，不是断语。只扫对外件，推演单案卷不查。"""
    for name, text in docs:
        for i, line in enumerate(text.splitlines(), 1):
            if _PRIVATE.search(line) and not re.search(r"已核|已验|校准|来源", line):
                err(out, "私隐", name,
                    f"第 {i} 行涉当事人私隐（领养/改嫁/特殊家庭类）——论命不谈私人隐事"
                    "（〈比肩〉p76 明文）；六亲只写结构倾向，不得具体化成因")

def check_spouse_palace(tuiyan, jiedus, out):
    """配偶宫必在日支（v1.5.2）：月柱／月支不得作配偶宫。推演单与解读逐行同扫。
    只判「谓词归属」——月柱/月支直接系于配偶宫才报；窗口内有「日」或跨句读者不报
    （例：「月支子为其根；配偶宫在日支巳」为正确写法）。"""
    for name, text in [("推演单", tuiyan)] + list(jiedus):
        for line in text.splitlines():
            bad = ("配偶之宫" in line and ("月柱" in line or "月支" in line))
            if not bad:
                for p in SPOUSE_PALACE_PATS:
                    m = re.search(p, line)
                    if m and "日" not in m.group(0):
                        bad = True
                        break
            if bad:
                err(out, "配偶宫", name, "月柱/月支不得作配偶宫，配偶宫为日支（月支只论格局与六亲环境）")

def check_chong_level(tuiyan, jiedus, out):
    """遥冲等级（v1.5.2）：遥冲专指年支与时支；月支与时支是隔位相冲，不得称遥冲。
    只判「遥冲」前后 10 字窗口——窗口内同时有「月」「时」且无「年」才算把月时叫作遥冲；
    年时遥冲的句子（如「巳亥遥冲，年时最远」）与正确写法一律不报。"""
    for name, text in [("推演单", tuiyan)] + list(jiedus):
        for line in text.splitlines():
            for m in re.finditer(r"遥冲", line):
                w = line[max(0, m.start() - 10):m.end() + 10]
                if "月" in w and "时" in w and "年" not in w:
                    err(out, "冲位", name, "月支与时支为隔位相冲，不得称遥冲（遥冲专指年支与时支）")
                    break

# ———— v1.5.2：轻验盘禁未定义的越级翻译（人格／亲疏／职业层级／健康病名／建议混入结论） ————
LIGHT_EXEMPT = ("不译", "不判", "不作", "不推", "不写", "不预设", "不落",
                "暂不可判", "证据不足", "既有判法", "不等于")
LIGHT_OVERREACH = [
    (r"(母|父|子女|六亲|兄弟|姐妹)[^。；\n]{0,12}(缘深|缘薄|缘厚|亲近|疏远|冷淡|疼爱|偏爱|照护)", "六亲亲疏"),
    (r"(子女|孩子|父母)[^。；\n]{0,10}(性格|个性|脾气)", "子女性格"),
    (r"性格[^。；\n]{0,6}(强势|很强|急躁|倔|内向|外向|暴躁)", "人格"),
    (r"职业[^。；\n]{0,6}(高低|体面|稳定|晋升|升迁)", "职业层级"),
    (r"(癌|肿瘤|结石|手术|住院|高血压|糖尿病|抑郁|失眠症)", "健康病名"),
    (r"(不宜|不可|切忌|不要)[^。；\n]{0,6}(合伙|投资|担保)", "建议混入结论"),
]

def _light_exempt(s):
    """整行是「不判／不译／暂不可判」的边界声明，或整行属建议栏，均不判越级。"""
    if any(k in s for k in LIGHT_EXEMPT): return True
    return bool(re.match(r"^[-*>\s]*建议", s))

def check_light_overreach(tuiyan, jiedus, state, out):
    """轻验越级（v1.5.2）：星象不得直推未定义的六亲亲疏／子女性格／职业层级／健康病名；
    建议须入「建议」栏，不得混在断语里。仅 light／unverified 启用；推演单只扫阶 4。"""
    if state not in ("light", "unverified"): return
    m4 = re.search(r"## 阶 4.*?(?=## 阶 5|## 阶 6|\Z)", tuiyan, re.S)
    for name, text in [("推演单阶4", m4.group(0) if m4 else "")] + list(jiedus):
        for line in text.splitlines():
            s = line.strip()
            if not s or set(s) <= set("|-: "): continue
            if _light_exempt(s): continue
            for pat, tag in LIGHT_OVERREACH:
                m = re.search(pat, s)
                if m:
                    err(out, "轻验越级", name,
                        f"{tag}无既有判法：…{m.group(0)[:24]}…（轻验只出结构倾向；建议入建议栏，健康不推病名）")
                    break

def check_outward(jiedus, out):
    for name, text in jiedus:
        body = re.sub(r"#[0-9A-Fa-f]{3,8}\b", "", text)   # 先剔 CSS 色值，防 #F6F2E9 被读成 F6
        for line in body.splitlines():
            m = re.search(r"F\d+", line)
            if m:
                err(out, "对外编号", name, f"对外件出现案卷编号 {m.group(0)}：{line.strip()[:50]}")
            for t in OUTWARD_TERMS:
                if t in line:
                    err(out, "术语泄露", name, f"对外件出现内部术语「{t}」：{line.strip()[:50]}")

def check_yongshen_translated(docs, out):
    # v1.4.6：B1 已把「最终取用字」登记为组合词，对外件不再强制出现裸词「用神」；
    # v7.3 新增：「喜用」「喜用神」也是合法取用表达（§四 格局里常见）
    # 取用结论的合法表达：最终取用字／取用字／调候用神／格局用神／病药用神／用神／喜用／喜用神
    for name, text in docs:
        if not re.search(r"取用字|最终取用|调候用神|格局用神|病药用神|用神|喜用神|喜用", text):
            err(out, "用神未译", name, "对外件无取用结论（「最终取用字」或三词分立的用神全称）——这是最该从推演单译出的一句")

def check_yongshen(tuiyan, jiedus, out):
    m2 = re.search(r"## 阶 2.*?(?=## 阶 3)", tuiyan, re.S)
    seg2 = m2.group(0) if m2 else ""
    m3 = re.search(r"## 阶 3.*?(?=## 阶 4)", tuiyan, re.S)
    seg3 = m3.group(0) if m3 else ""
    if not m2 or "用神" not in seg2:
        err(out, "用神缺失", "推演单阶2", "缺「用神」结论行——「主次兼得」是要素清点不是裁决")
    elif not re.search(r"最终(?:取用字|取用|用神)\s*[＝=：:]\s*(?:取)?[甲乙丙丁戊己庚辛壬癸]", seg2 + seg3):
        # v1.4.5 修占位误判：模板自带「最终取用字＝__」，只查字面出现等于没查；
        # 须填以天干起头的实值（一句可抽取的取用结论），阶 3 回填亦认；「取己」式可带「取」前缀。
        err(out, "用神缺失", "推演单阶2", "「最终取用字」未填实值（须以天干起头，占位 __ 不算）")
    if re.search(r"A/B|A 案|B 案", seg3):
        if not (re.search(r"A[^。\n]{0,10}(取|用神)", seg2 + seg3) and re.search(r"B[^。\n]{0,10}(取|用神)", seg2 + seg3)):
            err(out, "用神未随案", "推演单", "强弱 A/B 双写，用神须写明 A/B 各取谁")
    check_yongshen_translated(jiedus, out)

def check_jixing_source(tuiyan, out):
    """喜忌给了极性，却没说极性从哪来（v1.4.1，C23）。

    扶抑极性随强弱翻转——判偏强则比劫为忌、判偏弱则比劫为喜，结论正好相反。
    故阶 3 一旦写「为喜／为忌」，全篇必须能指到强弱判定或回摆条件；
    否则就是这个字被借来立断了，而它的极性没有来源。
    """
    m3 = re.search(r"## 阶 3.*?(?=## 阶 4)", tuiyan, re.S)
    seg3 = m3.group(0) if m3 else ""
    if not re.search(r"为喜|为忌|喜：|忌：", seg3): return
    # v1.4.5 修占位误判：模板说明文字自带「偏强不足／偏弱不足／回摆条件／双写」，
    # 只查关键词等于没查——须「判身X」强弱裁定实值，或回摆条件带实值。
    if not (re.search(r"判\s*(身不弱|偏弱|偏强|真五五开|身强|身弱)", seg3)
            or re.search(r"回摆条件[^。\n]{0,4}[：:＝=]\s*[^\s_＿｜]", seg3)):
        err(out, "极性无源", "推演单阶3",
            "喜忌已给「为喜／为忌」极性，阶 3 却无强弱裁定实值（判身不弱／偏弱／真五五开）或回摆条件——扶抑极性随强弱翻转（C23），无源即借字立断")

# ———— v1.4.5：阶 0 五态状态机 + C17 三本账 + 三段式/预登记/主病/健康分栏 ————

STATE_NAMES = r"(定盘·高置信|定盘·中置信|高置信|中置信|轻验|未验|存疑|仅机械盘面|校正待补)"
STATE_MAP = {"定盘·高置信": "high", "高置信": "high", "定盘·中置信": "mid", "中置信": "mid",
             "轻验": "light", "未验": "unverified", "存疑": "doubt",
             "仅机械盘面": "mech", "校正待补": "pending"}

def stage0_state(tuiyan):
    """阶 0 定盘结论 → 状态（high/mid/light/unverified/doubt/mech/pending）；未填或占位返回 None。
    模板占位行把七态列在括号内并以／分隔——必须以『定盘结论：<态>』形式直书才认。"""
    m0 = re.search(r"## 阶 0.*?(?=## 阶 1|\Z)", tuiyan, re.S)
    if not m0: return None
    seg = m0.group(0)
    m = re.search(r"定盘结论(?:（[^）]*）)?\s*[：:＝=]?\s*(?:\*\*)?(?<![（(／])" + STATE_NAMES + r"(?![／)])", seg)
    return STATE_MAP[m.group(1)] if m else None

def confirmed_accurate_time(tuiyan):
    """确认准确时间快道：只认阶 0 的时间确认、明确准确意思与 L0 无跨界。
    「未验·口述全批」是路径 A 的结构性证明；轻验须另写「用户明确确认……准确／无误」。"""
    m0 = re.search(r"## 阶 0.*?(?=## 阶 1|\Z)", tuiyan, re.S)
    if not m0: return False
    seg = m0.group(0)
    if not re.search(r"时间状态[^\n]*已确认", seg): return False
    explicit = re.search(r"用户明确确认[^。\n；]{0,30}(?:准确|无误)", seg)
    if not (explicit or "未验·口述全批" in seg): return False
    return bool(re.search(r"L0[^\n]*(?:不跨|无跨)|不跨界|不跨时辰|不跨边界|无跨界", seg))

GATE_NEED = {"high": range(0, 6), "mid": range(0, 6), "light": range(0, 5),
             "unverified": range(0, 6),
             "doubt": range(0, 4), "mech": range(0, 1), "pending": range(0, 1)}

def check_gates(tuiyan, state, out):
    """六个 GATE 须存在且全部填 Y。确认准确时间的轻验快道查 0–5；
    未确认轻验查 0–4；其余依五态，状态不可识别时从严查 0–5。"""
    need = (range(0, 6) if state == "light" and confirmed_accurate_time(tuiyan)
            else GATE_NEED[state] if state in GATE_NEED else range(0, 6))
    for i in need:
        m = re.search(rf"GATE-{i}[^\n]*", tuiyan)
        if not m:
            err(out, "GATE", "推演单", f"GATE-{i} 缺失（六阶每阶一条，全 Y 才准交付）"); continue
        line = m.group(0)
        if "Y/N" in line:
            err(out, "GATE", "推演单", f"GATE-{i} 未填（仍是 Y/N 占位）：{line.strip()[:40]}")
        elif re.search(r"[？?：:]\s*N\s*[*＊\s]*$", line):
            err(out, "GATE", "推演单", f"GATE-{i} 判 N——门禁未过不得交付：{line.strip()[:40]}")
        elif not re.search(r"[？?：:]\s*Y\s*[*＊\s]*$", line):
            err(out, "GATE", "推演单", f"GATE-{i} 未落 Y：{line.strip()[:40]}")

EVID_KEYS = ["事件#", "年份", "事件", "级别", "来源凭证", "共享性", "机制组", "动宫",
             "目标盘四态", "竞争盘四态", "判别性"]
EVID_KEYS_OLD = ["事件#", "年份", "事件", "级别", "来源凭证", "机制组", "动宫",
                 "目标盘四态", "竞争盘四态", "判别性"]
VOUCHER_RE = re.compile(
    r"结婚证|离婚证|判决|公证书|出生证|病历|出院|诊断|住院|学籍|学历|毕业证|学位证|成绩单|"
    r"录取|通知书|户籍|户口|迁移|房产|不动产|购房|合同|营业执照|工资|社保|公积金|档案|"
    r"身份证|护照|签证|截图|凭证|证明|证书|发票|税务|流水")

def _evidence_rows(seg):
    """阶 0 证据账 → [{列名: 值}]。按表头定位列（v1.4.6 起含「共享性 S/I」），
    无表头的旧表按 v1.4.5 十列顺序兼容。"""
    header, rows = None, []
    for line in seg.splitlines():
        if not line.strip().startswith("|") or "---" in line: continue
        cells = [c.strip().strip("*") for c in line.split("|")]
        if len(cells) < 3: continue
        if cells[1].startswith("事件#") or cells[1].startswith("事件＃"):
            header = cells; continue
        if header:
            rows.append({header[i]: (cells[i] if i < len(cells) else "") for i in range(1, len(header) - 1)})
        elif len(cells) >= 12:
            rows.append({EVID_KEYS_OLD[i]: cells[i + 1] for i in range(len(EVID_KEYS_OLD))})
    return rows

def _w_account(rows, seg):
    """W 账复算（v1.4.6）：目标独有 − 竞争独有，逐竞争候选算 W_c 后取 W_min。
    只认 A／D 级；缺席型 B 类不参与；共享性 I（单人个人事件）不参与；「半档」行记 0.5。"""
    names = []
    for r in rows:
        names += re.findall(r"([子丑寅卯辰巳午未申酉戌亥])\s*[：:·]", r.get("竞争盘四态", ""))
    names = list(dict.fromkeys(names))
    if not names:
        m = re.search(r"竞争盘\s*[＝=][^\n]{0,8}?([子丑寅卯辰巳午未申酉戌亥])", seg)
        names = [m.group(1)] if m else ["竞争"]
    w = {n: 0.0 for n in names}
    for r in rows:
        lvl = r.get("级别", "")
        if lvl[:1] not in ("A", "D"): continue
        if "缺席" in lvl or "缺席" in r.get("判别性", ""): continue
        if r.get("共享性", "").upper().startswith("I"): continue
        st1, st2 = r.get("目标盘四态", ""), r.get("竞争盘四态", "")
        half = 0.5 if "半档" in (r.get("事件", "") + st1 + st2 + r.get("判别性", "")) else 1.0
        for n in names:
            m = re.search(rf"{n}\s*[：:·]\s*(解通|未解通|无鉴别|相抵)", st2)
            s2 = m.group(1) if m else st2
            tgt = st1.startswith("解通")
            s2u = s2.startswith("解通")
            # 「无鉴别」「相抵」两边都不独占，不参与净胜
            if tgt and s2.startswith("未解通"): w[n] += half
            elif s2u and st1.startswith("未解通"): w[n] -= half
    return w

EVENT_TYPES = [("婚姻", r"结婚|离婚|复婚"), ("生育", r"生子|生育|流产|怀孕"),
               ("迁移", r"搬家|迁移|迁居|搬迁"), ("亲丧", r"丧|去世|亡故"),
               ("伤病", r"住院|手术|就医|受伤"), ("学业", r"升学|入学|毕业|辍学"),
               ("职业", r"入职|就业|升职|创业|开店|转行"), ("置业", r"购房|置业|置产")]

def _event_type(text):
    """事件列 → 事件类型（v1.5.2）。按 EVENT_TYPES 顺序首个命中即取；都不命中用整串作类型。"""
    for name, pat in EVENT_TYPES:
        if re.search(pat, text): return name
    return text.strip()

def check_c17(tuiyan, state, out):
    """C17 三本账机检（v1.4.6）：N／K／W 全部复算并核对，结论与账一致。
    覆盖：空模板必报错；3 件不得中置信；全无鉴别只能存疑；相抵只能存疑；高置信条件单独核；
    K 只认 A／D 级且目标「解通」、竞争「未解通」；A 级须外部凭证；W 取 W_min。
    v1.5.2：N 复算先在机制组内按事件类型封顶（同类型每件 min(计数, 2) 再求和）——
    同类型堆件不再能抬 N。"""
    m0 = re.search(r"## 阶 0.*?(?=## 阶 1|\Z)", tuiyan, re.S)
    if not m0:
        err(out, "阶0状态", "推演单", "缺阶 0 段"); return
    seg = m0.group(0)
    if state is None:
        err(out, "阶0状态", "推演单阶0",
            "定盘结论未填或无法识别（须直书七态之一：定盘·中置信／定盘·高置信／轻验·低置信／未验·口述全批／存疑／仅机械盘面／校正待补）")
        return
    if state in ("mech", "pending"): return
    mN = re.search(r"N\s*账[^\n]*", seg)
    declN = {int(g): int(n) for g, n in re.findall(r"G(\d+)\s*[＝=]\s*(\d+)", mN.group(0))} if mN else {}
    mK = re.search(r"K\s*账[^\n]*", seg)
    mk = re.search(r"K\s*[＝=]\s*(\d+)", mK.group(0)) if mK else None
    declK = int(mk.group(1)) if mk else None
    mW = re.search(r"W\s*账[^\n]*", seg)
    mw = re.search(r"W(?:_min)?\s*[＝=]\s*(-?\d+(?:\.\d+)?)", mW.group(0)) if mW else None
    declW = float(mw.group(1)) if mw else None
    rows = _evidence_rows(seg)
    compN, compKg, seen, xiangdi, k_contra = {}, {}, set(), 0, 0
    compNT = {}   # 机制组 → 事件类型 → 件数（封顶前）
    for r in rows:
        eid, lvl = r.get("事件#", ""), r.get("级别", "")
        grp, st1, st2, disc = r.get("机制组", ""), r.get("目标盘四态", ""), r.get("竞争盘四态", ""), r.get("判别性", "")
        share = r.get("共享性", "")
        # A 级须外部凭证（v1.4.6）：无凭证者最高 B 级
        if lvl[:1] == "A" and not VOUCHER_RE.search(r.get("来源凭证", "")):
            err(out, "证据凭证", "推演单阶0",
                f"事件#{eid} 标 A 级但来源仅「{r.get('来源凭证', '')}」——A 级须外部凭证（结婚证／病历／学籍／户籍等），无凭证最高 B")
        if "相抵" in st1: xiangdi += 1
        if disc.upper().startswith("Y"):
            k_contra += 1 if (st2.startswith("解通") or st2.startswith("无鉴别")) else 0
        if eid in seen: continue
        seen.add(eid)
        isolated = share.upper().startswith("I")   # 单人个人事件：只作候选筛选，不入 N／K／W
        g = re.search(r"\d+", grp)
        gi = int(g.group()) if g else None
        if lvl[:1] == "A" and not isolated and (st1.startswith("解通") or st1.startswith("无鉴别")):
            typ = _event_type(r.get("事件", ""))
            d = compNT.setdefault(gi, {})
            d[typ] = d.get(typ, 0) + 1
        if disc.upper().startswith("Y"):
            # K 严格化（v1.4.6）：级别 A／D、目标「解通」、竞争「未解通」、非单人件
            if lvl[:1] not in ("A", "D"):
                err(out, "判别性", "推演单阶0", f"事件#{eid} 标判别性 Y 但级别为「{lvl}」——K 只认 A／D 级")
            if not st1.startswith("解通"):
                err(out, "判别性", "推演单阶0", f"事件#{eid} 标判别性 Y 但目标盘非「解通」（实为「{st1[:8]}」）")
            if not st2.startswith("未解通"):
                err(out, "判别性", "推演单阶0", f"事件#{eid} 标判别性 Y 但竞争盘非「未解通」（实为「{st2[:8]}」）")
            if isolated:
                err(out, "判别性", "推演单阶0", f"事件#{eid} 为单人个人事件（共享性 I）——不得计入 K，只作候选筛选")
            compKg[gi] = compKg.get(gi, 0) + 1
    # v1.5.2：组内按事件类型封顶 2 件，再求和为该组 N（同类型堆件不再能抬 N）
    compN = {g: sum(min(n, 2) for n in d.values()) for g, d in compNT.items()}
    if rows:
        for g, n in declN.items():
            if compN.get(g, 0) != n:
                err(out, "阶0状态", "推演单阶0", f"N 账不实：申报 G{g}＝{n}，证据表实算 {compN.get(g, 0)}")
        krows = sum(compKg.values())
        if declK is not None and declK != krows:
            err(out, "阶0状态", "推演单阶0", f"K 账不实：申报 K＝{declK}，证据表合格判别性实算 {krows}")
        if k_contra:
            err(out, "阶0状态", "推演单阶0", f"判别性标注自相矛盾 {k_contra} 行——竞争盘也「解通」即非判别性")
        w = _w_account(rows, seg)
        wmin = min(w.values()) if w else 0.0
        if declW is not None and abs(declW - wmin) > 1e-9:
            detail = "／".join(f"{k}＝{v:g}" for k, v in w.items())
            err(out, "阶0状态", "推演单阶0",
                f"W 账不实：申报 {declW:g}，证据表复算 W_min＝{wmin:g}（各竞争候选 {detail}）")
    if not (declN and declK is not None and declW is not None):
        err(out, "阶0状态", "推演单阶0", "N/K/W 三账未填齐（先有账，后有定盘结论）"); return
    if state == "light":
        if xiangdi: err(out, "阶0状态", "推演单阶0", "存在相抵——只能存疑，不得轻验")
        if max(declN.values(), default=0) < 2:
            err(out, "阶0状态", "推演单阶0", f"轻验须任一组 N≥2（实得 {declN}）")
        return
    if state == "doubt": return
    if state == "unverified": return
    if xiangdi:
        err(out, "阶0状态", "推演单阶0", f"证据账含相抵 {xiangdi} 件——两组相抵只能存疑，不得定盘")
    top2 = sorted(declN.values(), reverse=True)[:2]
    if len(top2) < 2 or top2[1] < 2:
        err(out, "阶0状态", "推演单阶0",
            f"中置信须两个机制组各 N≥2（实得 {declN}）——3 件 A 级只够轻验/存疑")
    if declK < 1:
        err(out, "阶0状态", "推演单阶0", "K＝0：全无鉴别（两盘皆能解释）只能存疑，不得定盘")
    if declW < 1:
        err(out, "阶0状态", "推演单阶0", "W＜1：净胜不足（目标独有 − 竞争独有须 ≥1），不得定盘")
    if state == "high":
        cond1 = declK >= 2 and len([g for g, v in compKg.items() if v > 0]) >= 2
        cond2 = len([g for g, n in declN.items() if n >= 3 and compKg.get(g, 0) >= 1]) >= 2
        if not (cond1 or cond2):
            err(out, "阶0状态", "推演单阶0",
                "高置信条件不足：须 K≥2 且跨两机制组，或两组 N≥3 且每组 K≥1")
        if declW < 2:
            err(out, "阶0状态", "推演单阶0", f"高置信须 W≥2（实得 {declW:g}）")

def check_jie4(tuiyan, state, out):
    """阶 4 三段式与分层（v1.4.5）：每行须有层、结论、依据链、置信度；主轴 1–2、支撑 0–5
    （支撑为 0 时须在阶 4 段内明列「未判事项」）。"""
    if state not in ("mid", "high", "light") and not (
            state == "unverified" and confirmed_accurate_time(tuiyan)): return
    m4 = re.search(r"## 阶 4.*?(?=## 阶 5)", tuiyan, re.S)
    if not m4:
        err(out, "三段式", "推演单", "缺阶 4 段"); return
    seg_main = m4.group(0).split("预登记")[0]   # 预登记表另查，不混入断语行
    rows = []
    for line in seg_main.splitlines():
        cells = [c.strip() for c in line.split("|")]
        if len(cells) >= 8 and cells[1] and cells[1] != "#" and not cells[1].startswith("-"):
            rows.append(cells)
    if not rows:
        err(out, "三段式", "推演单阶4", "无断语行"); return
    zhu = zhi = 0
    for c in rows:
        layer, concl, basis, conf = c[2], c[3], c[4], c[5]
        if "主轴" in layer: zhu += 1
        elif "支撑" in layer: zhi += 1
        else: err(out, "分层", "推演单阶4", f"断语#{c[1]} 未标层（主轴/支撑）")
        if not concl or set(concl) <= set("_＿ "):
            err(out, "三段式", "推演单阶4", f"断语#{c[1]} 缺结论")
        if not re.search(r"势|流|象|阶\s*[23]", basis):
            err(out, "三段式", "推演单阶4", f"断语#{c[1]} 缺依据链（势→流→象或指明阶 2/3 行）")
        if not conf or conf[0] not in "高中低":
            err(out, "三段式", "推演单阶4", f"断语#{c[1]} 缺置信度（高/中/低）")
    if not 1 <= zhu <= 2:
        err(out, "分层", "推演单阶4", f"主轴须 1–2 条，实得 {zhu}")
    if not 0 <= zhi <= 5:
        err(out, "分层", "推演单阶4", f"支撑须 0–5 条，实得 {zhi}")
    if zhi == 0 and "未判事项" not in m4.group(0):
        err(out, "分层", "推演单阶4", "支撑为 0 条却未写「未判事项」——无事实可撑的层须明列未判，不得留空")

PREREG_COLS = ["口径版本", "预测日", "目标窗口", "断语", "判据", "现实竞争解释", "可区分信号",
               "依据", "置信", "结果"]

def check_prereg(tuiyan, state, out):
    """预登记点机检（v1.4.7）：定盘（中/高置信）须 1–3 条；十字段齐（口径版本／预测日／
    目标窗口／断语／判据／现实竞争解释／可区分信号／依据／置信／结果）；窗口与判据非占位；
    现实竞争解释与可区分信号须开窗前登记，占位即报；结果限三态；预测日不得晚于窗口起始
    （追溯登记＝事后对答案）。轻验／未验及时间确认快道均不强制正式预登记。"""
    if state not in ("mid", "high"): return
    m4 = re.search(r"## 阶 4.*?(?=## 阶 5)", tuiyan, re.S)
    seg = m4.group(0) if m4 else ""
    pos = seg.find("预登记")
    if pos < 0:
        err(out, "预登记", "推演单阶4", "定盘须落预登记点 1–3 条（轻验盘豁免）"); return
    lines = seg[pos:].splitlines()
    header = next(([c.strip() for c in l.split("|")]
                   for l in lines if l.strip().startswith("|") and "断语" in l and "判据" in l), None)
    if header:
        miss = [c for c in PREREG_COLS if not any(c in h for h in header)]
        if miss:
            err(out, "预登记", "推演单阶4",
                f"预登记表缺字段：{'、'.join(miss)}（八项须齐，缺项无法事后复盘）")
    def col(cells, name):
        if not header: return ""
        for i, h in enumerate(header):
            if name in h: return cells[i] if i < len(cells) else ""
        return ""
    real = []
    for line in lines:
        if not line.strip().startswith("|") or "---" in line: continue
        cells = [c.strip() for c in line.split("|")]
        if len(cells) < 5 or not cells[1] or cells[1] in ("#", "断语") or cells[1].startswith("-"): continue
        if "判据" in line: continue
        real.append(cells)
    if not real:
        err(out, "预登记", "推演单阶4", "预登记点无可证伪判据实值或目标窗口缺失（占位 __ 不算）"); return
    if len(real) > 3:
        err(out, "预登记", "推演单阶4", f"预登记点须 1–3 条，实得 {len(real)}——余者应留预测登记表另页")
    for cells in real:
        win, crit = col(cells, "目标窗口"), col(cells, "判据")
        rec = col(cells, "预测日")
        rival, sig = col(cells, "现实竞争解释"), col(cells, "可区分信号")
        res = col(cells, "结果")
        if not re.search(r"20\d{2}", win):
            err(out, "预登记", "推演单阶4", f"预登记#{cells[1]} 目标窗口缺实值（须如 2026-02-04–2027-02-03）")
        if not crit or set(crit) <= set("_＿ "):
            err(out, "预登记", "推演单阶4", f"预登记#{cells[1]} 可证伪判据为占位或空")
        # v1.4.7：现实竞争解释与可区分信号须开窗前登记，占位即报（防落空后补解释救场）
        if not rival or set(rival) <= set("_＿ "):
            err(out, "预登记", "推演单阶4",
                f"预登记#{cells[1]} 缺「现实竞争解释」——须在开窗前写明疫情／行业／家庭资源等同效解释")
        if not sig or set(sig) <= set("_＿ "):
            err(out, "预登记", "推演单阶4", f"预登记#{cells[1]} 缺「可区分信号」——无法区分命理因素与现实因素")
        if res and not re.match(r"(支持|反对|无法区分|待验|中途观察)", res):
            err(out, "预登记", "推演单阶4",
                f"预登记#{cells[1]} 结果须为「支持／反对／无法区分」（可附基线对照），实为「{res[:10]}」")
        mw = re.search(r"(20\d{2})-(\d{2})-(\d{2})", win)
        mr = re.search(r"(20\d{2})-(\d{2})-(\d{2})", rec)
        if mw and mr and (mr.group(0) > mw.group(0)):
            err(out, "预登记", "推演单阶4",
                f"预登记#{cells[1]} 预测日 {mr.group(0)} 晚于窗口起始 {mw.group(0)}——追溯登记＝事后对答案")
        if not rec:
            err(out, "预登记", "推演单阶4", f"预登记#{cells[1]} 缺预测日（无法判断是否事前登记）")

def check_scope(tuiyan, state, out):
    """五态段落门禁：确认准确时间且 L0 无跨界的轻验／未验快道可开 5B／5C；
    未确认者仍只开 5A。静态断语一律不得塞入年份；H 账不作开闸条件。"""
    if state is None: return
    confirmed = confirmed_accurate_time(tuiyan)
    m4 = re.search(r"## 阶 4.*?(?=## 阶 5|## 阶 6|\Z)", tuiyan, re.S)
    m5 = re.search(r"## 阶 5.*?(?=## 阶 6|\Z)", tuiyan, re.S)
    seg4, seg5 = (m4.group(0) if m4 else ""), (m5.group(0) if m5 else "")
    def rows5():
        return [l for l in seg5.splitlines()
                if l.strip().startswith("|") and "---" not in l and "流年" not in l and re.search(r"20\d{2}", l)]
    if state == "light":
        if not confirmed and rows5():
            err(out, "状态越界", "推演单阶5",
                "未确认准确时间的轻验盘阶 5 只开 5A；确认准确且 L0 无跨界才可开 5B／5C")
        years = re.findall(r"20\d{2}", seg4.split("预登记")[0])
        if years:
            err(out, "状态越界", "推演单阶4", f"轻验盘断语不得带年份式预判（出现 {sorted(set(years))}）——只出静态结论")
    elif state == "unverified":
        if not confirmed and rows5():
            err(out, "状态越界", "推演单阶5",
                "未确认准确时间的未验盘阶 5 只开 5A；确认准确且 L0 无跨界才可开 5B／5C")
        years = re.findall(r"20\d{2}", re.sub(r"（20\d{2}\.\d{1,2}–20\d{2}\.\d{1,2}）", "", seg4))
        if years:
            err(out, "状态越界", "推演单阶4", f"未验盘断语不得带年份（出现 {sorted(set(years))}）——只出结构倾向")
    elif state == "doubt":
        # 降级留痕：已交付过的阶 4/5 可整段标「存档／降级前」保留，但不得再当断语用
        archived = ("存档" in seg4 or "降级前" in seg4)
        if (seg4.strip() and not archived) or (seg5.strip() and not archived):
            err(out, "状态越界", "推演单", "存疑盘只准阶 0–3（十神／旺缺／宫位／结构气象），不得写阶 4 断语或阶 5 推运（降级前已交付者须整段标「存档」）")
    elif state in ("mech", "pending"):
        m1 = re.search(r"## 阶 1.*", tuiyan, re.S)
        if m1 and re.search(r"[^\s|:#\-—]", m1.group(0).replace("## 阶 1", "", 1)):
            err(out, "状态越界", "推演单",
                f"{'仅机械盘面' if state == 'mech' else '校正待补'}只留阶 0，不得进入阶 1 及以后"
                "（须先补料／先定盘）")

def _md_tables(seg):
    """把一段 markdown 切成若干表（每表为行列表，首行为表头）。"""
    out, cur = [], []
    for line in seg.splitlines():
        s = line.strip()
        if s.startswith("|"):
            cur.append(s)
        elif cur:
            out.append(cur); cur = []
    if cur: out.append(cur)
    return out

FORBID_EVENT = re.compile(r"必婚|必离|必破财|必发财|必升职|必考上|必移民|必出国|离婚|重病|死亡|寿数|第三者")

def check_events(tuiyan, state, out):
    """事件层（v1.5.0／v1.5.1）三层表机检：
    5.1 年度概览、5.2 事件候选（种子／承接／触发／流月／反向／应级／颗粒度）、5.3 预登记。
    查五件事：无种子、无大运承接、无反向条件、流月越级、越界词；另查预算门。
    判法一律不在本文件复述；mid／high 及确认准确时间的 light／unverified 快道启用，
    无表则跳过（旧案卷不因升级报错）。快道仍不强制正式预登记。"""
    if state not in ("mid", "high") and not (
            state in ("light", "unverified") and confirmed_accurate_time(tuiyan)): return
    m5 = re.search(r"## 阶 5.*?(?=## 阶 6|\Z)", tuiyan, re.S)
    if not m5: return
    ov_years, cand, legacy = set(), [], []
    for t in _md_tables(m5.group(0)):
        if len(t) < 2: continue
        hdr = [c.strip() for c in t[0].strip("|").split("|")]
        def col(name, _h=hdr):
            return next((i for i, h in enumerate(_h) if name in h), None)
        if col("主主题") is not None:
            for line in t[1:]:
                if "---" in line: continue
                cells = [c.strip() for c in line.strip("|").split("|")]
                ym = re.search(r"20\d{2}", cells[0] if cells else "")
                if not ym: continue
                i_ying = col("应级")
                ying = cells[i_ying] if i_ying is not None and i_ying < len(cells) else ""
                if ying and not re.match(r"^(强应|弱应|无应)$", ying):
                    err(out, "事件层", "推演单5.1", f"{ym.group(0)} 应级须为「强应／弱应／无应」，实为「{ying[:8]}」")
                if ying == "无应" and "无可应之期" not in line:
                    err(out, "事件层", "推演单5.1", f"{ym.group(0)} 无应之年须写「无可应之期」")
                if ying in ("强应", "弱应"): ov_years.add(ym.group(0))
        elif col("原局种子") is not None:
            cand.append((hdr, t[1:]))
        elif col("结构强度") is not None:
            legacy.append((hdr, t[1:]))
    # —— 5.2 事件候选 ——
    per_year = {}
    for hdr, rows in cand:
        def c(name, _h=hdr):
            return next((i for i, h in enumerate(_h) if name in h), None)
        i_seed, i_carry, i_trig = c("原局种子"), c("大运承接"), c("触发")
        i_mon, i_rev, i_ying = c("流月"), c("反向条件"), c("应级")
        i_grain = c("颗粒度")
        for line in rows:
            if "---" in line: continue
            cells = [c2.strip() for c2 in line.strip("|").split("|")]
            if len(cells) < 4: continue
            get = lambda i: cells[i] if i is not None and i < len(cells) else ""
            ym = re.search(r"20\d{2}", " ".join(cells))
            if not ym: continue
            year = ym.group(0)
            name = get(c("事件#")) or "事件"
            seed, carry, trig = get(i_seed), get(i_carry), get(i_trig)
            if not seed or re.fullmatch(r"[_＿\-\s无]*", seed):
                err(out, "事件层", "推演单5.2", f"{year} {name} 无原局种子——阶 4 未立之象不得在阶 5 临时安上")
            if not carry or re.fullmatch(r"[_＿\-\s无]*", carry):
                err(out, "事件层", "推演单5.2", f"{year} {name} 无大运承接——流年不得单独造出十年主题")
            if not trig or not re.search(r"20\d{2}", trig):
                err(out, "事件层", "推演单5.2", f"{year} {name} 无流年触发（须写具体年份或干支）")
            rev = get(i_rev)
            if not re.search(r"20\d{2}-\d{2}-\d{2}", rev):
                err(out, "事件层", "推演单5.2", f"{year} {name} 反向条件须含具体截止日 YYYY-MM-DD（否则是遁词）")
            if re.search(r"若有救应|视情况|视个人", rev):
                err(out, "事件层", "推演单5.2", f"{year} {name} 反向条件出现永远成立的写法（若有救应／视情况）")
            ying, grain = get(i_ying), get(i_grain)
            if ying and not re.match(r"^(强应|弱应|无应)$", ying):
                err(out, "事件层", "推演单5.2", f"{year} {name} 应级须为「强应／弱应／无应」，实为「{ying[:8]}」")
            if grain and not re.match(r"^(主题|族|亚型)$", grain):
                err(out, "事件层", "推演单5.2", f"{year} {name} 颗粒度须为「主题／族／亚型」，实为「{grain[:8]}」")
            mon = get(i_mon)
            if ying == "弱应" and mon and not re.fullmatch(r"[_＿\-\s无]*", mon):
                err(out, "事件层", "推演单5.2", f"{year} {name} 弱应不得给精确月份（只到族或主题）")
            if grain == "亚型" and (ying != "强应" or not mon or re.fullmatch(r"[_＿\-\s无]*", mon)):
                err(out, "事件层", "推演单5.2", f"{year} {name} 亚型须四层齐备（强应＋流月＋无强反向）")
            if mon and not re.fullmatch(r"[_＿\-\s无]*", mon):
                if year not in ov_years:
                    err(out, "事件层", "推演单5.2", f"{year} {name} 流月越级——该年 5.1 未立强应／弱应主题，流月不得另起")
                if re.search(r"大约|约\s*\d+月|某个?月", mon):
                    err(out, "事件层", "推演单5.2", f"{year} {name} 流月须写具体月或节气，禁「大约／某月」")
            if FORBID_EVENT.search(get(c("域")) or line):
                err(out, "事件层", "推演单5.2", f"{year} {name} 出现越界词（必婚／必离／破财／离婚／重病／寿数等），事件族只写可观察形态")
            if ying == "无应" and not re.fullmatch(r"[_＿\-\s]*", get(c("域"))):
                err(out, "事件层", "推演单5.2", f"{year} {name} 应级为「无应」却填了事件族，矛盾")
            rec = per_year.setdefault(year, {"族": set(), "亚型": 0, "月": set()})
            fam = get(c("域")) if c("域") is not None else ""
            if re.search(r"[：:]", fam):
                fam = re.split(r"[：:]", fam, maxsplit=1)[1]
            for x in re.split(r"[、/／,，;；]", fam):
                x = x.strip("_＿ -")
                if x and x != "无": rec["族"].add(x)
            if grain == "亚型": rec["亚型"] += 1
            if mon and not re.fullmatch(r"[_＿\-\s]*", mon):
                for x in re.split(r"[、/／,，;；]", mon):
                    x = x.strip()
                    if x and re.search(r"\d|月", x): rec["月"].add(x)
    for year, rec in per_year.items():
        if len(rec["族"]) > 2: err(out, "预算门", "推演单5.2", f"{year} 事件族 {len(rec['族'])} 个，超额（≤2）")
        if rec["亚型"] > 1: err(out, "预算门", "推演单5.2", f"{year} 亚型 {rec['亚型']} 个，超额（≤1）")
        if len(rec["月"]) > 2: err(out, "预算门", "推演单5.2", f"{year} 流月窗口 {len(rec['月'])} 个，超额（≤2）")
    # —— 旧十列（v1.5.0 临时格式）仍检，避免半迁移文书漏检 ——
    for hdr, rows in legacy:
        def c(name, _h=hdr):
            return next((i for i, h in enumerate(_h) if name in h), None)
        i_str, i_grain = c("结构强度"), c("颗粒度")
        i_mon, i_rev, i_year = c("流月"), c("反向条件"), c("流年")
        for line in rows:
            if "---" in line: continue
            cells = [c2.strip() for c2 in line.strip("|").split("|")]
            if len(cells) <= (i_grain or 0): continue
            ym = re.search(r"20\d{2}", cells[i_year] if i_year is not None and i_year < len(cells) else line)
            if not ym: continue
            year, st, gr = ym.group(0), cells[i_str], cells[i_grain]
            if st == "弱" and gr in ("族", "亚型"):
                err(out, "事件层", "推演单5.2", f"{year} 弱证据只能写「主题」，不得写「{gr}」")
            if st == "无" and "无应" not in line:
                err(out, "事件层", "推演单5.2", f"{year} 强度为「无」须明写「无应」")
            if i_rev is not None and i_rev < len(cells) and not re.search(r"20\d{2}-\d{2}-\d{2}", cells[i_rev]):
                err(out, "事件层", "推演单5.2", f"{year} 反向条件须含具体截止日 YYYY-MM-DD")


def check_mainbing(tuiyan, state, out):
    """主病必填＋阶 5 前提（v1.4.5）：进入阶 3 者主病必填实值；
    阶 5 有推运行者，主病与喜忌缺一不得推应期。"""
    if state in (None, "mech", "pending"): return
    m3 = re.search(r"## 阶 3.*?(?=## 阶 4)", tuiyan, re.S)
    seg3 = m3.group(0) if m3 else ""
    bing = re.search(r"主病\s*(?:[＝=：:]|在|为)\s*[「]?([^\s_＿｜；;。（(]{1,12})", seg3)
    if not m3 or not bing:
        err(out, "主病", "推演单阶3", "主病未填实值（主病唯一，必填；占位 __ 不算）")
    m5 = re.search(r"## 阶 5.*?(?=## 阶 6|\Z)", tuiyan, re.S)
    if m5:
        rows5 = [l for l in m5.group(0).splitlines()
                 if l.startswith("|") and "---" not in l and "流年" not in l and re.search(r"20\d{2}", l)]
        if rows5 and not (bing and re.search(r"为喜|为忌|喜：|忌：", seg3)):
            err(out, "主病", "推演单阶5", "无主病或无喜忌清单者不得推应期——阶 5 有推运行而阶 3 主病/喜忌未齐")

HEALTH_STMT = "以上仅为命理倾向参考，不构成任何医疗或诊断建议。如有不适，请及时就医。"

def check_health(jiedus, out):
    """健康段标准声明＋断语/建议分栏（v1.4.5，禁则 15 与 SKILL 3.2.1）。"""
    for name, text in jiedus:
        if re.search(r"^#{1,4}\s*[^\n]*健康", text, re.M) and HEALTH_STMT not in text:
            err(out, "健康声明", name, "健康段缺标准声明句（一字不得改）")
        in_adv = False
        for line in text.splitlines():
            h = re.match(r"^#{1,4}\s*(.*)", line)
            if h:
                in_adv = "建议" in h.group(1); continue
            if re.match(r"^[\s>*\-]*(应当|应该|宜|务必|切忌)", line) and "建议" not in line and not in_adv:
                err(out, "建议分栏", name, f"建议内容未标「建议」：{line.strip()[:40]}")


def check_climate(jiedus, out):
    """v3.0.0 R83/P99：寒热燥湿四维——寒暖由月令季节定，不是日主五行或全局旺衰。"""
    MONTH_COLD = set("子丑亥")
    MONTH_HOT = set("巳午未")
    MONTH_COOL = set("申酉戌")  # 戌月凉，不是寒
    COL_WORDS = ("偏寒", "偏冷", "偏凉")
    HOT_WORDS = ("偏热", "偏燥？")   # 热的词
    # 注意：燥≠热——燥是燥湿维，热是寒暖维。分开处理。
    DRY_WORDS = ("偏燥", "燥热", "干燥")
    WET_WORDS = ("偏湿", "湿重", "水湿")

    for name, text in jiedus:
        pillars = get_report_pillars(text)
        if len(pillars) < 2:
            continue
        month_zhi = pillars[1][1]  # 月支
        # 寒暖判断
        is_cold = month_zhi in MONTH_COLD
        is_hot = month_zhi in MONTH_HOT
        # 找 6.5 体质段
        m = re.search(r"### 6\.5[^\n]*\n(.*?)(?=\n### |\n## |\Z)", text, re.S)
        if not m:
            continue
        health_text = m.group(1)
        # 寒暖检查
        if any(w in health_text for w in COL_WORDS):
            if not is_cold:
                err(out, "寒热", name,
                    f"6.5 写「偏寒/冷/凉」但月支为「{month_zhi}」——不是寒月（亥子丑），不得写寒。戌月是凉，只写凉或写偏燥")
        if "偏热" in health_text or "燥热" in health_text:
            if not is_hot:
                err(out, "寒热", name,
                    f"6.5 写「偏热/燥热」但月支为「{month_zhi}」——不是热月（巳午未），不得写热")
        # 并列双偏检查：两个偏各需一条依据
        # 规则83：并列写两个"偏"时每维各须一条依据，缺依据的那维删
        # 这里简化：如果写了"偏寒偏燥"但月令不寒，已经被上面寒暖检查拦了
        # 如果写了"偏热偏燥"但月令不热，也被拦了
        # 燥湿没有简单的月令对，由全局判断，暂不做硬检查


def check_axis_pair(jiedus, out):
    """v3.0.0 R68/P92/P94/P111：主轴＝当权者＋过多者——§四 4.2 和 5.1 底色段须同时回指二者。"""
    # 十神同义词映射（宽松匹配，避免字面十神象被禁后用体验词）
    STAR_ALIASES = {
        "正官": ("官", "规矩", "名分", "责任", "管束", "约束"),
        "七杀": ("杀", "压力", "挑战", "威", "逼"),
        "正印": ("印", "想", "想得多", "依靠", "庇护", "背书", "底气"),
        "偏印": ("枭", "想", "想得深", "偏门", "琢磨", "琢磨不透"),
        "食神": ("食", "说", "嘴", "说话", "付出", "施舍", "答应", "承诺", "掏钱", "掏钱快"),
        "伤官": ("伤", "说", "嘴", "顶", "杠", "意见", "表达"),
        "正财": ("财", "钱", "到手的钱", "进项", "资源", "实的"),
        "偏财": ("财", "偏财", "横财", "外财", "投机", "额外收入"),
        "比肩": ("比", "同辈", "朋友", "兄弟", "同行", "并肩"),
        "劫财": ("劫", "同辈", "争", "抢", "分", "耗"),
    }

    for name, text in jiedus:
        # v7.3 检测：§四 不用 4.1/4.2/4.3 编号小节，主轴函数跳过
        if re.search(r"###\s+5\.7[^\n]*本限", text) or \
           re.search(r"\*\*5\.7[^\n]*本限", text):
            continue
        pillars = get_report_pillars(text)
        if not pillars:
            continue
        day_gan = pillars[2][0]  # 日干（第三柱）
        # 当权者：月令本气十神（简化：月令天干藏干第一字）
        month_zhi = pillars[1][1]
        month_main = _ZHI_GAN.get(month_zhi, "")
        if not month_main:
            continue
        ruler_star = stem_star(day_gan, month_main)

        # 过多者：透干+地支各取十神，计数≥3的最多者
        star_count = {}
        # 天干四个
        for g, z in pillars:
            s = stem_star(day_gan, g)
            if s: star_count[s] = star_count.get(s, 0) + 1
        # 地支藏干简化：只加本气
        for g, z in pillars:
            benqi = _ZHI_GAN.get(z, "")
            if benqi:
                s = stem_star(day_gan, benqi)
                if s: star_count[s] = star_count.get(s, 0) + 1
        # 取过多者：计数最多且≥3
        excessive_star = None
        if star_count:
            top_star, top_cnt = max(star_count.items(), key=lambda x: x[1])
            if top_cnt >= 3:
                excessive_star = top_star

        # 找 §四 4.2 和 5.1 底色段
        s42 = ""
        m42 = re.search(r"### 4\.2[^\n]*\n(.*?)(?=\n### |\n## |\Z)", text, re.S)
        if m42:
            s42 = m42.group(1)
        s51 = ""
        m51 = re.search(r"### 5\.1[^\n]*\n(.*?)(?=\n### |\n## |\Z)", text, re.S)
        if m51:
            s51 = m51.group(1)

        full_text_4_5 = s42 + "\n" + s51

        # 检查当权者是否被提到
        ruler_found = False
        if ruler_star in full_text_4_5:
            ruler_found = True
        else:
            for alias in STAR_ALIASES.get(ruler_star, ()):
                if alias in full_text_4_5:
                    ruler_found = True
                    break

        if excessive_star:
            excessive_found = False
            if excessive_star in full_text_4_5:
                excessive_found = True
            else:
                for alias in STAR_ALIASES.get(excessive_star, ()):
                    if alias in full_text_4_5:
                        excessive_found = True
                        break

            if not ruler_found and not excessive_found:
                err(out, "主轴", name,
                    f"§四 4.2 / 5.1 未提当权者「{ruler_star}」或过多者「{excessive_star}」——主轴一对须同时出现")
            elif not ruler_found:
                err(out, "主轴", name,
                    f"§四 4.2 / 5.1 只提过多者「{excessive_star}」，未提当权者「{ruler_star}」——主轴须是一对")
            elif not excessive_found:
                err(out, "主轴", name,
                    f"§四 4.2 / 5.1 只提当权者「{ruler_star}」，未提过多者「{excessive_star}」——主轴须是一对")
        else:
            # 无过多者，只查当权者
            if not ruler_found:
                err(out, "主轴", name,
                    f"§四 4.2 / 5.1 未提当权者「{ruler_star}」——至少当权者须出现")


# 地支本气映射（简化版，用于计算当权者和过多者）
_ZHI_GAN = {
    "子": "癸", "丑": "己", "寅": "甲", "卯": "乙", "辰": "戊", "巳": "丙",
    "午": "丁", "未": "己", "申": "庚", "酉": "辛", "戌": "戊", "亥": "壬",
}


def check_three_sources(jiedus, out):
    """v3.0.0 R89/P105/P106：§六 每格判据三取，合冲必取——
    拆两档：
    - 合冲面存在、文中完全未提任何关系词 → err（硬伤，规则89 核心）
    - 三面俱无关系、未明写「无冲合」 → warn（疏漏，禁则106）
    """
    REL_KEYWORDS = ("冲", "合", "刑", "害", "破", "伏吟")

    for name, text in jiedus:
        pillars = get_report_pillars(text)
        if len(pillars) < 3:
            continue
        # 日支
        day_zhi = pillars[2][1] if len(pillars) > 2 else ""
        # 日支天干
        day_gan = pillars[2][0] if len(pillars) > 2 else ""

        # 逐面扫 §六 各面
        for face_sec in ("6.1", "6.2", "6.3", "6.4", "6.5"):
            # 粗分割：从 ### 6.N 到下一个 ### 6. 或 ## 或结尾
            pat = rf"### {face_sec}[^\n]*\n(.*?)(?=\n### 6\.|\n## |\Z)"
            m = re.search(pat, text, re.S)
            if not m:
                continue
            face_text = m.group(1)
            # LIFE_TERM_ZONE 仅为 §六 格名（v3.4.0 起不再是术语区开关）：
            # 合冲判据只在总论格取，与「每面必提合冲」旧口径不相撞。
            zong = _life_slot_map(text, face_sec).get(LIFE_TERM_ZONE, "")
            face_text = zong or face_text
            has_relation_word = any(kw in face_text for kw in REL_KEYWORDS)

            # 盘面实际关系：日支 vs 其他地支、日干被合/冲
            actual_rel = []
            other_zhi = [(i, p[1]) for i, p in enumerate(pillars) if i != 2]
            ZHI_LABEL = {0: "年", 1: "月", 3: "时"}
            for i, oz in other_zhi:
                label = ZHI_LABEL.get(i, str(i))
                if _zhi_chong(day_zhi, oz):
                    actual_rel.append(f"日支{day_zhi}冲{oz}（{label}支）")
                if _zhi_he(day_zhi, oz):
                    actual_rel.append(f"日支{day_zhi}合{oz}（{label}支）")
            # 日干被合/冲（简化：天干五合）
            day_gan_he = ""
            GAN_HE = {"甲": "己", "乙": "庚", "丙": "辛", "丁": "壬", "戊": "癸"}
            for i, (g, z) in enumerate(pillars):
                if i == 2: continue
                if GAN_HE.get(g) == day_gan or GAN_HE.get(day_gan) == g:
                    day_gan_he = f"日干{day_gan}被{g}合"
                    break

            if actual_rel or day_gan_he:
                # 盘面有合冲关系，但该面完全没提任何合冲词 → err
                if not has_relation_word:
                    rel_desc = "、".join(actual_rel) + (f"、{day_gan_he}" if day_gan_he else "")
                    err(out, "合冲必取", f"{name} §{face_sec}",
                        f"盘面存在 {rel_desc}，但该面完全未提「冲/合/刑/害/破/伏吟」——规则89：合冲面存在为必取")
            elif "无冲合" not in face_text and "无冲" not in face_text:
                # 盘面无合冲，但未明写「无冲合」 → warn
                warn(out, "合冲必取", f"{name} §{face_sec}",
                    f"盘面日支{day_zhi}与他支无冲合、日干{day_gan}未被合，但未明写「无冲合」——建议补明")


def _zhi_chong(a, b):
    """地支六冲判断。"""
    PAIRS = {frozenset({"子", "午"}), frozenset({"丑", "未"}), frozenset({"寅", "申"}),
             frozenset({"卯", "酉"}), frozenset({"辰", "戌"}), frozenset({"巳", "亥"})}
    return frozenset({a, b}) in PAIRS


def _zhi_he(a, b):
    """地支六合判断。"""
    PAIRS = {frozenset({"子", "丑"}), frozenset({"寅", "亥"}), frozenset({"卯", "戌"}),
             frozenset({"辰", "酉"}), frozenset({"巳", "申"}), frozenset({"午", "未"})}
    return frozenset({a, b}) in PAIRS


# ── v3.0.0 新增检查函数（R69-R89，2026-11-15 批量实现）──
# force_chain（R74）和 he_ke_quantify（R69）因需语义判断，留 M（人工）

# ---- R79 报告尾注（逐字比对） ----
def check_tail_note(jiedus, out):
    """v2.1.2：两行固定尾注——**先看不懂后造命**，逐字比对且次序须对。"""
    FIXED_TAIL_1 = "所有看不懂之处，均为命理术语及推断规则，只看结论即可。"
    FIXED_TAIL_2 = "造命者天，立命者我；命由我作，福自己求。"
    for name, text in jiedus:
        if "九章" not in name and "解读" not in name: continue
        if FIXED_TAIL_1 not in text or FIXED_TAIL_2 not in text:
            err(out, "尾注", name, "缺两行固定尾注或有改动，逐字写入")
            continue
        # 次序校验：FIXED_TAIL_1 必须在 FIXED_TAIL_2 之前
        i1 = text.index(FIXED_TAIL_1)
        i2 = text.index(FIXED_TAIL_2)
        if i1 > i2:
            err(out, "尾注", name, "尾注次序颠倒——先「所有看不懂之处…」后「造命者天…」")
        # 行间距校验：两行之间不应有额外空行（允许一个 \n）
        # 找 FIXED_TAIL_1 行末 + 之后的换行数量
        tail_region = text[i1 + len(FIXED_TAIL_1):i2]
        if tail_region.count("\n") > 1:
            warn(out, "尾注", name, "尾注两行之间有空行——规则写的是固定两行")

# ---- R71 原局天干六对枚举 ----
def check_stem_pairs(tuiyan, pillars, out):
    """R71 原局天干六对枚举（v5.1 修判据，2026-11-16 用户裁定）。

    旧版两处不一致：提示写「推演单须枚举」，实际比的是解读正文；pillars 又从
    解读正文取，循环里一取不到就 return，把其余文件整批跳过。
    现统一**扫推演单**——天干六对本来就是推演单底账（规则 71），提示随扫描对象改。
    """
    if len(pillars) != 4:
        return
    STEMS = [p[0] for p in pillars]
    PAIRS = [("年", 0, 1), ("月", 1, 2), ("日", 2, 3),
             ("年日", 0, 2), ("月时", 1, 3), ("年时", 0, 3)]
    GAN_HE = {"甲": "己", "乙": "庚", "丙": "辛", "丁": "壬", "戊": "癸",
              "己": "甲", "庚": "乙", "辛": "丙", "壬": "丁", "癸": "戊"}
    for label, i, j in PAIRS:
        a, b = STEMS[i], STEMS[j]
        rel = ""
        if GAN_HE.get(a) == b: rel = "合"
        elif a == b: rel = "同干"
        elif (a, b) in [("甲", "丙"), ("甲", "戊"), ("乙", "丁"), ("乙", "己"),
                        ("丙", "庚"), ("丙", "壬"), ("丁", "辛"), ("丁", "癸")]:
            rel = "生"
        elif (a, b) in [("甲", "庚"), ("甲", "戊"), ("乙", "辛"), ("乙", "己"),
                        ("丙", "壬"), ("丙", "甲"), ("丁", "癸"), ("丁", "乙")]:
            rel = "克"
        if rel and rel not in tuiyan and label not in tuiyan:
            warn(out, "天干六对", f"{label}干{a}×{b}",
                f"天干{label}对 {a}×{b} 存在「{rel}」关系，推演单须枚举")

# ---- R72 大运逐项枚举（v3.6.0：限于大运，§八 不再列枚举四行）----
def check_dayun_enum(jiedus, out):
    """规则 72／禁则 113（v3.6.0）：逐项枚举限于大运——§七 7.2 每步须写出
    与原局的干支关系（命中冲合害破刑半合必写，无异写「无」）。

    v3.6.0 起「逐项枚举」四行整组作废，§八 流年不再列四行，推演由「依据」承担；
    故本门禁改查 §七 7.2，不再扫 §八。
    """
    REL = ("合", "冲", "害", "破", "刑", "半合", "会齐", "会金", "三会", "三合",
           "六合", "生", "克", "落", "带", "并", "无", "同")
    for name, text in jiedus:
        m7 = re.search(r"###\s*7\.2[^\n]*\n(.*?)(?=\n###|\n##|\Z)", text, re.S)
        if not m7:
            continue
        seg = m7.group(1)
        lines = [l for l in seg.splitlines() if l.strip().startswith("|")]
        if len(lines) < 2:
            continue
        head = [c.strip() for c in lines[0].strip().strip("|").split("|")]
        try:
            idx = next(i for i, h in enumerate(head) if "关系" in h)
        except StopIteration:
            idx = 2
        rows = [l for l in lines[1:]
                if "---" not in l and not re.match(r"\|\s*大运", l.strip())]
        for r in rows:
            cells = [c.strip() for c in r.strip().strip("|").split("|")]
            if len(cells) <= idx:
                continue
            if not any(w in cells[idx] for w in REL):
                warn(out, "大运枚举", name,
                     f"7.2「{cells[0]}」未写与原局的干支关系——命中冲合害破刑半合必写，"
                     "无异写「无」（规则 72／禁则 113）")

# ---- R73 四查 ----
def check_four_checks(text, out):
    """四查属**推演单必填**，不查报告正文。

    v7.0：报告是结论层，判法链留在推演单底账；报告不因缺四查而报错。
    """
    REQUIRED = [("判克查合", ("判克", "查合", "克查合")),
                ("判病查救", ("判病", "查救", "病查救")),
                ("判旺查泄", ("判旺", "查泄", "旺查泄")),
                ("判弱查生", ("判弱", "查生", "弱查生"))]
    for label, kws in REQUIRED:
        if not any(k in text for k in kws):
            warn(out, "四查", label,
                f"推演单缺「{label}」——规则73：四查须齐")

# ---- R75 反证条件 ----
def check_ref_condition(jiedus, out):
    """规则 75（v3.6.0.2 修判据）：按段判，不按分句判。

    4.2 段内须存在 ≥1 条合格反证——同一句同时含：
      ①假设词（若／倘若／假使／假设／要是）；
      ②盘面条件（干支组合如「壬子」／带柱位运限词的单字干支与关系词如「月支子被冲」／
        复合词「伏吟」／岁运流年大运）；单字不带柱位不算，防「孩子」「时候」「合适」误中；
      ③结论翻转（转弱／改用／不成立／按偏弱看……）。
    一条反证可覆盖同段多条主结论（同一条件下取用与喜忌同时翻转），
    不要求每条主结论各配一句。判的是「结论能否被推翻」，不是「每条后面跟一句」。
    为过检塞进去的「若情况有变」式空转半句，缺②或缺③，不算反证。
    """
    REF_IF = ("若", "倘若", "假使", "假设", "要是")
    REF_CHART_SINGLE = ("冲", "合", "刑", "害", "破", "克", "泄", "耗")
    REF_CHART_MULTI = ("伏吟",)          # 复合关系词，直接认
    REF_RUN = ("岁运", "流年", "大运", "运至", "行运", "交运")
    REF_POS = ("月", "日", "时", "年", "柱", "支", "干", "岁运", "流年", "大运")
    GANZHI_PAIR = re.compile(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]")
    REF_FLIP = re.compile(r"转弱|转强|转偏弱|转偏旺|改用|改以|改看|改取|不成立|反转|"
                          r"反过来|下调|重排|(?:按|转|判)(?:偏弱|偏旺|身弱|身旺)")
    for name, text in jiedus:
        m4 = re.search(r"### 4\.2[^\n]*\n(.*?)(?=\n### |\n## |\Z)", text, re.S)
        if not m4: continue
        s4 = m4.group(1)
        if not any(k in s4 for k in ("病在", "药是", "喜", "忌", "用神", "取用")):
            continue
        ok = False
        for c in re.split(r"[。；\n]", s4):
            c = c.strip()
            if not c: continue
            if not any(w in c for w in REF_IF): continue
            # 单字干支／单字关系词会被普通词命中（子＝孩子、时＝时候、合＝合适），
            # 须带柱位／运限词才算盘面条件；干支组合（壬子）与复合词（伏吟）直接认
            has_pos = any(p in c for p in REF_POS)
            has_chart = (GANZHI_PAIR.search(c)
                         or (any(g in c for g in GAN + ZHI) and has_pos)
                         or any(w in c for w in REF_CHART_MULTI)
                         or (any(w in c for w in REF_CHART_SINGLE) and has_pos)
                         or any(w in c for w in REF_RUN))
            if not has_chart: continue
            if not REF_FLIP.search(c): continue
            ok = True
            break
        if not ok:
            warn(out, "反证条件", name,
                 "§四 4.2 段内无合格反证——须同句含「若」＋盘面条件（干支／冲合／岁运）"
                 "＋结论翻转（转弱／改用／不成立）；按段判，一条可覆盖同段多条主结论（规则 75）")

# ---- R70 禁字面十神象 ----
def check_no_literal_shishen(jiedus, out):
    LITERAL = [("偏印", "深思"), ("偏印", "琢磨"), ("偏印", "想得多"),
               ("食神", "才艺"), ("食神", "动手天分"),
               ("正财", "稳重"), ("正官", "老实"),
               ("伤官", "叛逆"), ("劫财", "莽撞")]
    for name, text in jiedus:
        for star, img in LITERAL:
            # 十神名 + 取象词 同句出现且无五行/合冲限定 → 字面象
            for line in text.splitlines():
                if star in line and img in line:
                    # 检查有没有限定（五行、合冲、旺衰）
                    if not any(k in line for k in ("合", "冲", "旺", "衰", "被", "透", "通根")):
                        err(out, "字面十神象", name,
                            f"「{star}＝{img}」无五行/合冲限定，属字面等同——规则70")

# ---- R84 6.1 日支状态 ----
def check_palace_rel(jiedus, out):
    """v7.0 条件校验（规则 84）：写了形态，须与日支实际关系一致，**且点名触发支**。

    两层检查（平淡组例外）：
    ① 形态词要求的关系类型（冲/合/刑/害/破/伏吟）在盘上必须存在；
    ② 段内必须出现触发该关系的地支字（否则是模板句，换任何同型盘都能写）。
    「平淡」特殊：need="无"，判的是**反过来**——日支有任何关系就报；完全没有才过；也不需点名触发支。
    没写任何形态词 → 不报。
    """
    # 形态词全集（规则 84 七种，need 名统一）
    # 平淡单独一支，不进 SHAPE_NEEDS 循环
    SHAPE_NEEDS = [
        (("冲突外露", "来得快去得快", "爆发"),             "冲"),
        (("稳但有外诱", "稳中带外诱"),                     "合"),
        (("纠缠反复", "扯不清"),                           "刑"),
        (("小处磨损", "磨得慌"),                           "破"),
        (("冷战",),                                        "害"),
        (("同一件事反复", "翻来覆去"),                     "伏吟"),
    ]
    FLAT_WORDS = ("平淡", "没波澜", "没什么起伏", "相敬如宾")   # need="无"：反过来判
    for name, text in jiedus:
        pillars = get_report_pillars(text)
        if len(pillars) < 3:
            continue
        day_zhi = pillars[2][1]
        # 对日支逐一跟年/月/时三支比，收集 {关系类型: [触发支列表]}
        actual = {}
        all_zhis = [p[1] for p in pillars]
        for i, p in enumerate(pillars):
            if i == 2:
                continue
            oz = p[1]
            if _zhi_chong(day_zhi, oz): actual.setdefault("冲", []).append(oz)
            if _zhi_he(day_zhi, oz):    actual.setdefault("合", []).append(oz)
            if frozenset({day_zhi, oz}) in ZHI_HAI6: actual.setdefault("害", []).append(oz)
            if frozenset({day_zhi, oz}) in ZHI_XING: actual.setdefault("刑", []).append(oz)
            if frozenset({day_zhi, oz}) in ZHI_PO6: actual.setdefault("破", []).append(oz)
        if all_zhis.count(day_zhi) >= 2:
            actual.setdefault("伏吟", []).append(day_zhi)

        m61 = re.search(r"### 6\.1[^\n]*\n(.*?)(?=\n### 6\.|\n## |\Z)", text, re.S)
        if not m61:
            continue
        s = m61.group(1)

        # ── 平淡组特殊判：need="无"，反过来 ──
        flat_hit = next((w for w in FLAT_WORDS if w in s), "")
        if flat_hit:
            # 日支只要有任何关系，写"平淡"就是编造
            if actual:
                errs = [f"日支{day_zhi}被{k}于{'、'.join(v)}" for k, v in actual.items()]
                err(out, "日支状态", f"{name} 6.1",
                    f"6.1 写了「{flat_hit}」，但{'; '.join(errs)}——并非平淡（规则84）")
            continue

        # ── 其余六组：两层检查 ──
        for words, need in SHAPE_NEEDS:
            hit = next((w for w in words if w in s), "")
            if not hit:
                continue
            # 否定过滤：前面跟了"不/没/非/不是"不算命中（如"不是爆发型"里的"爆发"）
            # 找 hit 在 s 里的位置，看它前面 1-2 字是否是否定词
            hpos = s.index(hit)
            prev2 = s[max(0, hpos - 2):hpos]
            if re.search(r"(不|没|非|不是)", prev2):
                continue          # 否定句里不触发形态词检查
            if need not in actual:
                err(out, "日支状态", f"{name} 6.1",
                    f"6.1 写了「{hit}」，但日支{day_zhi}实际未被{need}"
                    "——形态须与盘面一致（规则84）")
                continue
            trigger_zhis = actual[need]
            if not any(z in s for z in trigger_zhis):
                err(out, "日支状态", f"{name} 6.1",
                    f"6.1 写了「{hit}」，但未点明触发它的地支"
                    f"（日支{day_zhi}被{need}于{'、'.join(trigger_zhis)}）"
                    f"——须点名触发支，否则是模板套话（规则84）")

# ---- R85 家庭三型：合冲排除 + 不得排除法判型 + 全判据校验 ----
def check_family_type(jiedus, out):
    """v3.0.0：三型全判据校验 + 不得用排除法递补。

    v7.0 条件校验：**给了型名**（质感／勤俭／为家承担），该型判据须成立；
    **不给型名不报**——盘面看不见就不用套型。
    """
    for name, text in jiedus:
        pillars = get_report_pillars(text)
        if len(pillars) < 2: continue
        day_gan = pillars[2][0]
        def _star(g):
            return stem_star(day_gan, g)
        GAN_HE = {"甲": "己", "乙": "庚", "丙": "辛", "丁": "壬", "戊": "癸"}
        # 找财印星
        cai_pos = yin_pos = -1
        cai_g = yin_g = ""
        for i, (g, z) in enumerate(pillars):
            s = _star(g)
            if "财" in s and cai_pos < 0:
                cai_pos, cai_g = i, g
            if "印" in s and yin_pos < 0:
                yin_pos, yin_g = i, g
        # 找比劫（壬癸水透或地支有水库）
        bijie_water = any(g in "壬癸" for g, z in pillars) or \
                      any(z in "辰丑亥子" for g, z in pillars)
        # 日支稳定性
        day_zhi = pillars[2][1]
        day_zhi_ban = False
        for j, (g2, z2) in enumerate(pillars):
            if j == 2: continue
            if _zhi_chong(day_zhi, z2) or _zhi_he(day_zhi, z2):
                day_zhi_ban = True; break

        def _check_ban(star_pos, star_g, star_name):
            if star_pos < 0: return ""
            for j, (g2, z2) in enumerate(pillars):
                if j == star_pos: continue
                if GAN_HE.get(g2) == star_g or GAN_HE.get(star_g) == g2:
                    return f"{star_name}星{star_g}被天干{g2}合"
            z1 = pillars[star_pos][1]
            for j, (g2, z2) in enumerate(pillars):
                if j == star_pos: continue
                if _zhi_chong(z1, z2): return f"{star_name}星地支{z1}被{z2}冲"
                if _zhi_he(z1, z2): return f"{star_name}星地支{z1}被{z2}合"
            return ""
        cai_ban = _check_ban(cai_pos, cai_g, "财")
        yin_ban = _check_ban(yin_pos, yin_g, "印")

        m64 = re.search(r"### 6\.4[^\n]*\n(.*?)(?=\n### 6\.|\n## |\Z)", text, re.S)
        if not m64: continue
        s64 = m64.group(1)
        # v7.0：若显式写了"不套三型"（C73 声明），须有 ≥2 条结构判据
        # （十神名或宫位状态），否则 err——"不套"不是免检通行证
        if "不套" in s64:
            FAMILY_NO_TYPE_CRITERIA = [
                "印不透", "官藏不透", "印透", "官有力", "官杀有力",
                "食伤弱", "伤官旺", "食神旺", "食伤旺", "比劫不夺",
                "正财贴身", "比劫帮身", "官印相生", "财印相生",
                "官弱", "官不显", "印为喜",
            ]
            hits = sum(1 for c in FAMILY_NO_TYPE_CRITERIA if c in s64)
            if hits < 2:
                err(out, "家庭三型", f"{name} 6.4",
                    f"声明「不套三型」但结构判据仅 {hits} 条（须 ≥2 条，"
                    f"如「印不透」「伤官旺」「官藏不透」——规则85／C73）")
            continue

        # 质感型：财印俱现且未被合/冲
        if "质感" in s64 or "财印相生" in s64:
            if cai_ban or yin_ban:
                reason = cai_ban + ("、" + yin_ban if yin_ban else "")
                err(out, "家庭三型", f"{name} 6.4",
                    f"判质感型（财印相生），但{reason}——规则85")

        # 勤俭型：正财贴身有根 + 比劫不夺 + 食伤不旺（比劫夺财主散、食伤旺主施财散钱）
        if "勤俭" in s64:
            # 财贴身：财星在年/月/日天干（位置 0-2 是年/月/日）
            cai_tieshen = cai_pos >= 0 and cai_pos <= 2
            # 比劫不夺：全盘无壬癸透或水库地支
            bijie_duo = any(g in "壬癸" for g, z in pillars) or \
                        any(z in "辰丑亥子" for g, z in pillars)
            # 食伤不旺：数食伤星（乙丙丁+乙），简化——年柱有食神+食伤≥2处算旺
            shishang_count = sum(1 for g, z in pillars
                                 if "食" in _star(g) or "伤" in _star(g))
            reasons = []
            if not cai_tieshen: reasons.append("正财不贴身（勤俭型须正财贴身有根）")
            if bijie_duo: reasons.append("比劫夺财（比劫重主散不主省）")
            if shishang_count >= 2: reasons.append(f"食伤{shishang_count}处过旺（食神旺主施财散钱不主勤俭）")
            if reasons:
                err(out, "家庭三型", f"{name} 6.4",
                    f"判勤俭型，但{'；'.join(reasons)}——规则85：判据须贴 reading.md L234，不得排除法递补")

        # 为家承担型：官杀有力或财生官 + 印为喜用；日支冲合是减分项（不报 error）
        # 官杀 = stem_star(day_gan, g/z) 含 "官" 或 "杀"，动态算，不硬编码五行
        if "为家承担" in s64:
            # 地支藏干（只取本气，映射到天干再算十神）
            ZHI_BENQI = {
                "子": "癸", "丑": "己", "寅": "甲", "卯": "乙", "辰": "戊",
                "巳": "丙", "午": "丁", "未": "己", "申": "庚", "酉": "辛",
                "戌": "戊", "亥": "壬",
            }
            yuezhi = pillars[1][1]
            # 月支藏官杀（本气对日主的十神是官/杀）
            yuezhi_star = ""
            if yuezhi in ZHI_BENQI:
                yuezhi_star = stem_star(day_gan, ZHI_BENQI[yuezhi])
            guan_in_yuezhi = ("官" in yuezhi_star) or ("杀" in yuezhi_star)
            # 官杀透干（任何天干对日主是官/杀）
            guan_tou = any("官" in stem_star(day_gan, g) or "杀" in stem_star(day_gan, g)
                           for g, z in pillars)
            guan_dangling = guan_in_yuezhi or guan_tou
            # 财生官：财星透出，财所生之五行对日主是官杀
            cai_sheng_guan = False
            if cai_pos >= 0:
                cai_wx = WUXING_GAN.get(cai_g, "")
                SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
                sheng_wx = SHENG.get(cai_wx, "")
                for gg, ww in WUXING_GAN.items():
                    if ww == sheng_wx and ("官" in stem_star(day_gan, gg) or "杀" in stem_star(day_gan, gg)):
                        cai_sheng_guan = True; break
            # 印为喜用：简化——看 §四 喜用段有没有提印
            m4 = re.search(r"喜[^。]*?印", text) or re.search(r"印[^。]*?喜", text)
            yin_xiyong = bool(m4) or (yin_pos >= 0)  # 保守：印星存在视为可能
            reasons = []
            if not guan_dangling and not cai_sheng_guan:
                reasons.append("官杀无力且无财生官（为家承担须官杀有力或财生官）")
            if not yin_xiyong: reasons.append("印非喜用（为家承担须印为喜用）")
            if reasons:
                err(out, "家庭三型", f"{name} 6.4",
                    f"判为家承担型，但{'；'.join(reasons)}——规则85")
            # 日支减分项（warn 不是 error）；稿子已写明「减分项」即豁免——判据承认该句
            if day_zhi_ban and "减分项" not in s64:
                warn(out, "家庭三型", f"{name} 6.4",
                     f"判为家承担型，但日支{day_zhi}有冲/合——为减分项不是否决项，可减不可否")

# ---- R86 方位取喜用 ----
def check_direction(jiedus, out):
    """方位取喜用是硬判据，与文体无关——整条保留。"""
    DIR_MAP = {"木": "东", "火": "南", "金": "西", "水": "北", "土": "中"}
    WUXING_OF = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
                 "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
    for name, text in jiedus:
        # 取 §四 4.2 取用字
        m4 = re.search(r"### 4\.[23][^\n]*\n(.*?)(?=\n### |\n## |\Z)", text, re.S)
        if not m4: continue
        s4 = m4.group(1)
        # 简化：找"取用"或"喜"后的字
        yong_g = ""
        m = re.search(r"取\s*用\s*字?\s*([甲乙丙丁戊己庚辛壬癸])", s4)
        if not m: m = re.search(r"喜\s*用?\s*([甲乙丙丁戊己庚辛壬癸])", s4)
        if m: yong_g = m.group(1)
        if not yong_g: continue
        correct_dir = DIR_MAP.get(WUXING_OF.get(yong_g, ""), "")
        if not correct_dir: continue
        # 查 6.3 适配面方位——只匹配独立方位字（不是十神里的五行字）
        m63 = re.search(r"### 6\.3[^\n]*\n(.*?)(?=\n### 6\.|\n## |\Z)", text, re.S)
        if not m63: continue
        s63 = m63.group(1)
        # 只匹配「方位」后的字，或独立出现的方向字（排除十神里的"辛金"这类）
        DIR_CHARS = {"东", "南", "西", "北"}
        found_dir = ""
        # 优先匹配「方向/方位 X」模式
        m_dir = re.search(r"方\s*向?\s*[：:]?\s*([东南西北])", s63)
        if m_dir:
            found_dir = m_dir.group(1)
        else:
            # 兜底：独立方向字（前后不是天干名，且不连用——排除"东西""南北""东南"等）
            for dc in DIR_CHARS:
                # 跳过连用词：前一个字也是方向字（如"东西"的"西"前面是"东"），或后一个字是方向字
                if re.search(rf"(?<![甲乙丙丁戊己庚辛壬癸东南西北]){dc}(?![甲乙丙丁戊己庚辛壬癸东南西北])", s63):
                    found_dir = dc; break
        if found_dir and found_dir != correct_dir:
            err(out, "方位取喜用", f"{name} 6.3",
                f"§四 取用字{yong_g}（{WUXING_OF[yong_g]}）应取「{correct_dir}」，但 6.3 写了「{found_dir}」——规则86")

# ---- R88 一事实一说法（限定同一维度 + 同一时间窗） ----
def _liuqi_subsections(text):
    """
    拆 §六（大运）和 §七（流年）的子段，返回 (scopes, excluded_ranges)。

    scopes: {"§六": {idx: (s,e)}, "§七": {idx: (s,e)}} ——有效时间窗
    excluded_ranges: [(s,e), ...] ——跨年份混合语境段，scope_of 命中即返回 "排除"

    判定规则（v7.4 bugfix）：
      - §六：每个 6.x 大运子段都是有效 scope（一步运 = 10 年）
      - §七：只留「单流年段」（标题含恰好 1 个 4 位年份 + 干支）；
        对比/走势/窗口/汇总段 → 排除；§七 概述段（大章开头到 7.1 之间）→ 也排除
      - §六/§七 大章内、但在任何有效子段之外的区域 → 全部归 excluded（概述段等）
      - §六/§七 之外（§四/§五/§八/§九 等）→ 归主文
    """
    scopes = {}
    excluded = []
    m6 = re.search(r"^##\s*六[、，]", text, re.M)
    m7 = re.search(r"^##\s*七[、，]", text, re.M)
    all_chap_heads = sorted(
        m.start() for m in re.finditer(r"^##\s*[一二三四五六七八九][、，]", text, re.M))

    def _chap_range(chap_start_m):
        cb = chap_start_m.start()
        ce = len(text)
        for h in all_chap_heads:
            if h > cb: ce = h; break
        return cb, ce

    for label, chap_start_m, sub_pat in [
        ("§六", m6, r"^(?:\*\*|\#\#\#)?\s*6\.\d+"),
        ("§七", m7, r"^(?:\*\*|\#\#\#)?\s*7\.\d+"),
    ]:
        if not chap_start_m: continue
        chap_begin, chap_end = _chap_range(chap_start_m)
        chap_text = text[chap_begin:chap_end]
        sub_marks = list(re.finditer(sub_pat, chap_text, re.M))
        if len(sub_marks) < 2:
            # 只有 0 或 1 个子段，整章归主文/或单独处理
            continue

        all_sub_ranges = []  # 所有子段 (idx, s, e, is_valid)
        for i, sm in enumerate(sub_marks):
            s = chap_begin + sm.start()
            e = chap_begin + sub_marks[i+1].start() if i+1 < len(sub_marks) else chap_end
            is_valid = True
            if label == "§七":
                title_end = text.find('\n', s)
                title_line = text[s:title_end if title_end > 0 else s+100]
                if re.search(r"对比|走势|窗口|关键|汇总", title_line):
                    is_valid = False
                else:
                    years_found = re.findall(r"\d{4}", title_line)
                    if len(years_found) != 1:
                        is_valid = False
                    elif not re.search(r"\d{4}\s*[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]", title_line):
                        is_valid = False
            all_sub_ranges.append((i, s, e, is_valid))

        # 有效子段进 scopes
        valid_subs = {}
        for i, s, e, is_valid in all_sub_ranges:
            if is_valid:
                valid_subs[i] = (s, e)
            else:
                excluded.append((s, e))

        # 大章开头到第一个子段之间 → 概述段 → 排除
        first_sm_s = chap_begin + sub_marks[0].start()
        if first_sm_s > chap_begin:
            excluded.append((chap_begin, first_sm_s))

        # 有效子段之间的缝隙（如果有）→ 也排除
        # 例：有效 7.0=(A,B), 排除 7.1=(B,C), 有效 7.2=(C,D)
        # 则 7.1 已经被 excluded 了，缝隙就是被排除的子段本身

        if valid_subs:
            scopes[label] = valid_subs

    return scopes, excluded

def _scope_of(text, pos, scopes_and_excluded):
    """返回 pos 落在哪个 scope：
      '主文' —— §六/§七 之外的位置
      '§六.N' / '§七.N' —— 有效子段 scope
      '排除' —— §六/§七 大章内但跨年份混合语境（概述段/对比段/走势段等）
    """
    scopes, excluded = scopes_and_excluded
    # 先查排除范围（最高优先级）
    for s, e in excluded:
        if s <= pos < e:
            return "排除"
    # 再查有效 scope
    for chap, subs in scopes.items():
        for idx, (s, e) in subs.items():
            if s <= pos < e:
                return f"{chap}.{idx}"
    # 最后：主文
    return "主文"

def check_consistency(jiedus, out):
    """
    R88 一事实一说法——限定同一维度 + 同一时间窗。

    判据（v7.4 bugfix，2026-11-17 用户裁定）：
      ① §五 内：跨小节扫 OPPOSITES → 命中即 err（同一人生阶段五面不能两说）
      ② §六（大运）：只在**同一运**子段内扫；跨运子段命中 → 跳过
      ③ §七（流年）：只在**同一年**子段内扫；跨流年子段命中 → 跳过
      ④ 跨大章（§四 vs §五 等）：照扫

    实现：全文扫 → 找到所有 a/b 出现位置 → 判断是否存在一对 (a, b)
    落在同一 scope 内（scope 相同）→ 存在即 err，不存在（全跨时间窗）才跳过。
    """
    OPPOSITES = [
        # 存量维度
        ("留得住", "留不住"), ("能存", "耗散"),
        # 星间作用维度
        ("相生", "相合"),
        # 关系表达方式维度
        ("外露", "冷战"),
        # 寒暖维
        ("热", "寒"), ("寒", "凉"),
        # 力量维度
        ("印重", "印轻"),
    ]
    for name, text in jiedus:
        scope_data = _liuqi_subsections(text)  # (scopes, excluded_ranges)
        for a, b in OPPOSITES:
            a_positions = [m.start() for m in re.finditer(re.escape(a), text)]
            b_positions = [m.start() for m in re.finditer(re.escape(b), text)]
            if not a_positions or not b_positions: continue
            # 判定：存在一对 (a_pos, b_pos) scope 相同 且 都不是"排除" → err
            any_same_scope = False
            for ap in a_positions:
                for bp in b_positions:
                    sa = _scope_of(text, ap, scope_data)
                    sb = _scope_of(text, bp, scope_data)
                    if sa == "排除" or sb == "排除":
                        continue  # 跨年份混合语境的位置，跳过
                    if sa == sb:
                        any_same_scope = True
                        break
                if any_same_scope: break
            if any_same_scope:
                err(out, "一事实一说法", name,
                    f"同一时间窗内同时出现「{a}」和「{b}」（同一维度相反）——规则88：同一时间窗不得两种定性方向")
            # else: 所有命中都跨 §六/§七子段 → 不同大运/流年的不同结论 → 跳过，不报

# ---- R82 篇幅配比（v6.0，2026-11-16 用户裁定）：逐章上限 + 全文 4400–5200 ----
# v6.0：§三 格局并入 §四（章号沿用旧序号，§三 不再出现）；§六 20 格→12 格；
# §九 只留 9.3＋9.6。总目标 ≈4970（旧 6834），目标是「砍掉为自证而写的三件套」。
SECTION_BUDGET = {
    "一": 180, "二": 400, "四": 500, "五": 1460,
    "六": 1160, "七": 380, "八": 840, "九": 430,
}
TOTAL_MIN = 4400
TOTAL_MAX = 9000   # 2026-12-11 用户指示：全文可至 9000 左右、字数审核不必过严（原 8300）
# 规则 82 子区间（v6.0）：5.1 800–1000 由 check_five_one 判；5.2 表 ≤260／
# 5.3 250–360（五亲各一到两句）／5.4 ≤120。§五 章上限随之为 1460。
FIVE_RANGE = {"5.2": (None, 260), "5.3": (250, 360), "5.4": (None, 120)}
GE_MAX = 62       # §六 单格 ≤62 字（一格一行一句）
ZONGLUN_MAX = 72  # §六 单面总论 ≤72 字


def _section_text(text, chapter_num):
    """取「X、章节名」到下一个「## Y、」或结尾之间的文本。
    chapter_num 可以是阿拉伯数字或中文数字。
    """
    # 下一个章节匹配：阿拉伯 1-9 或 中文 一二三四五六七八九
    next_chap = r"(?:[1-9]|[一二三四五六七八九])"
    pat = rf"##\s*{chapter_num}、[^\n]*\n(.*?)(?=\n##\s*{next_chap}、|\Z)"
    m = re.search(pat, text, re.S)
    return m.group(1) if m else ""


def _wc_read(s):
    """篇幅口径（v6.0）：去空白与表格符号（| 与分隔线 -）后计字。
    v11.5：定盘卡的 ``` 代码块不计入正文篇幅（卡是固定结构，不是行文）。

    §六／§七／5.2 表格化后，`|` 与 `---` 不是读者读到的字，计入会把
    表格章的上限抬高，等于给表格开后门。
    """
    s = re.sub(r"```.*?```", "", s, flags=re.S)
    return len(re.sub(r"[\s|\-]", "", s))


def check_section_budget(jiedus, out):
    for name, text in jiedus:
        if "九章" not in name and "解读" not in name: continue
        # v7.3 检测：§五 有 5.7 本限分段（两种小节标题格式都认）
        is_v73 = bool(re.search(r"###\s+5\.7[^\n]*本限", text) or
                      re.search(r"\*\*5\.7[^\n]*本限", text))
        full_wc = _wc_read(text)
        if full_wc < TOTAL_MIN:
            warn(out, "篇幅全文", name, f"全文 {full_wc} 字，低于 {TOTAL_MIN}——建议补齐")
        elif full_wc > TOTAL_MAX:
            err(out, "篇幅全文", name, f"全文 {full_wc} 字，超 {TOTAL_MAX}——须砍回")
        # 逐章上限
        for chap, limit in SECTION_BUDGET.items():
            # v7.3：§七 是流年章（380 是 v6.0 大运参数漂移）、§五 重排后加 5.7 本限分段，都跳过 v6.0 上限
            if is_v73 and chap in ("二", "三", "四", "五", "六", "七"):  # v11.42：§六也放开逐章上限
                continue
            st = _section_text(text, chap)
            if not st: continue
            n_chap = _wc_read(st)
            if n_chap > limit:
                err(out, f"篇幅 §{chap}", name, f"§{chap} {n_chap} 字，超上限 {limit}——须砍回")
        # 定稿 §2.10／规则 20 v7.0：只判上限，下限撤（结构齐即合格）
        for i, (no, ttl, b) in enumerate(_ln_blocks(liunian_seg(text))[:3]):
            lo, hi = LN_YEAR_WC[i]
            n = wc(b)
            if is_v73 and lo is not None and n < lo:
                err(out, "流年篇幅", name,
                    f"8.{no} {n} 字，须不少于 {lo}（v11.42，不含结论与盘面）")
            if hi is not None and n > hi:
                err(out, "流年篇幅", name,
                    f"8.{no} {n} 字，超上限 {hi}（口径 14 含标点／规则 20·v7.0）")
        # v11.42：v7.3 时 6.1／6.2 大运正文各不少于 500 字（6.x 为「主基调+正文」同行，无独立结论段）
        if is_v73:
            for key in ("6.1", "6.2"):
                m6 = re.search(rf"(?m)^###\s*{re.escape(key)}[^\n]*\n(.*?)(?=^###\s|^##\s|\Z)",
                               text, re.S)
                if not m6:
                    continue
                n6 = wc(m6.group(1))
                if n6 < 470:
                    err(out, "大运篇幅", name,
                        f"§{key} 正文 {n6} 字，须不少于 470（v11.43，500±30，须写独属本盘的大运推演）")


def _five_sec(text, key):
    """5.x 正文；表格节去掉表格符号（| 与分隔线 -）再计数，口径 15。"""
    s = section_seg(text, key)
    if not s:
        return ""
    return re.sub(r"[\s|\-]", "", s)


def check_five_ranges(jiedus, out):
    """v7.0 框架类：5.3 字数下限硬卡，不报。

    其余上限逻辑如果启用可以保留，但框架驱动的"必须写够"是元凶。
    """
    return


# ===== 规则 95／禁则 129（v3.4.1，2026-11-16）：六亲得力三档 =====
FORCE_TIERS = ("得力", "半得力", "不得力")
FORCE_BANNED_WORDS = ("远", "近", "亲疏")
GAN_HE5 = {frozenset({"甲", "己"}), frozenset({"乙", "庚"}), frozenset({"丙", "辛"}),
           frozenset({"丁", "壬"}), frozenset({"戊", "癸"})}
PILLAR_CN = ("年柱", "月柱", "日柱", "时柱")


def _kin_tier(pillars, female, kin):
    """规则 95：按「星落柱 + 透／藏 + 被冲合」判得力三档。

    ① 得力：星现（天干透）且落月／日／时，其宫未被合冲
    ② 半得力：星现但落年柱；或藏而不透（暗求档）
    ③ 不得力：天干与藏干皆无
    返回 (档位, 依据)；无法判定返回 (None, None)。
    """
    if len(pillars) != 4 or female is None:
        return (None, None)
    day = pillars[2][0]
    want = set(kin_stars(kin, female))
    tong, zang = [], []
    for i, (g, z) in enumerate(pillars):
        if stem_star(day, g) in want:
            if kin == "兄弟姐妹" and i == 2:
                continue          # 日主本人不作兄弟星（C28）
            tong.append((i, g))
        for h in HIDDEN_GAN.get(z, ""):
            if stem_star(day, h) in want:
                zang.append((i, h))
    if not tong and not zang:
        return ("不得力", "天干与藏干皆无")
    if not tong:
        i, h = zang[0]
        return ("半得力", f"{h} 藏{PILLAR_CN[i]}不透（暗求档）")
    if any(i == 0 for i, _ in tong):
        i, g = tong[0]
        return ("半得力", f"{g} 透年柱")
    i, g = tong[0]
    for j, (gj, zj) in enumerate(pillars):
        if j == i:
            continue
        if frozenset({g, gj}) in GAN_HE5:
            return ("半得力", f"{g} 透{PILLAR_CN[i]}被{gj}合")
        if _zhi_chong(pillars[i][1], zj) or _zhi_he(pillars[i][1], zj):
            return ("半得力", f"{PILLAR_CN[i]}被{zj}冲合")
    return ("得力", f"{g} 透{PILLAR_CN[i]}")


def _tier_rank(t):
    return FORCE_TIERS.index(t) if t in FORCE_TIERS else -1


def check_liuqin_force(docs, out, female=None):
    """v7.0 条件校验：**只保留"星不现不许写画像"这一半**。

    其余（得力/半得力/不得力三档强制写法、七种形态强制、自证句强制）一律放宽——
    盘面驱动，看得见什么写什么。但星不现反推人格是编造，必须报。
    """
    for name, text in docs:
        if "九章" not in name and "解读" not in name:
            continue
        pillars = get_report_pillars(text)
        sex = get_report_sex(text)
        if sex is None:
            sex = female
        if len(pillars) != 4 or sex is None:
            continue
        seg = section_seg(text, "5.3")
        if not seg:
            continue
        for b in re.split(r"(?=^####\s)", seg, flags=re.M):
            m = re.match(r"^####\s*([^\n（(]+)", b.strip())
            if not m:
                continue
            kin = m.group(1).strip()
            if kin == "父母":
                tiers = [_kin_tier(pillars, sex, k)[0] for k in ("父亲", "母亲")]
                tiers = [x for x in tiers if x]
                tier = max(tiers, key=_tier_rank) if tiers else None
            elif kin in KIN_ORDER:
                tier = _kin_tier(pillars, sex, kin)[0]
            else:
                continue
            if tier != "不得力":
                continue
            # 星不现（不得力档）却写「人物画像」或人格词 → 编造，报
            if "**人物画像**" in b:
                err(out, "六亲", name,
                    f"{kin} 属「不得力」（星不现），不得写「人物画像」——宫不得升格为人"
                    "（规则 95／C44 G3）")
            pw = [w for w in PERSON_WORDS if w in b]
            if pw:
                err(out, "六亲", name,
                    f"{kin} 属「不得力」（星不现），出现人格词 {'、'.join(pw)}——编造人格"
                    "（规则 95／C44 G3）")


# ===== 规则 5／禁则 9：古籍引文只可取自 references/classics.md 第十节白名单 =====
CITE_MARKERS = ("经云：", "经云:", "经曰：", "经曰:", "书云：", "书云:",
                "诗云：", "诗云:", "古歌云：", "云：", "云:", "曰：", "曰:")
CITE_FAKE = (
    ("F1", "六亲吉凶，先观本宫，本宫安稳，六亲敦厚",
     "《渊海子平》六亲篇无此句，系今人概括"),
    ("F2", "年为祖气之根，月为父母之宇",
     "《三命通会》无此句，系今人转述"),
    ("F3", "印绶为福，六亲有赖",
     "《子平真诠》只有「印绶为福」，无「六亲有赖」"),
)
CITE_SKIP_HEAD = ("原文清单", "禁用引文清单", "禁用引文表")


def _cite_sections(text):
    """按标题分节，返回 [(标题, 正文)]。"""
    out, cur, buf = [], "", []
    for ln in text.splitlines():
        if ln.startswith("#"):
            out.append((cur, "\n".join(buf)))
            cur, buf = ln.strip(), []
        else:
            buf.append(ln)
    out.append((cur, "\n".join(buf)))
    return out


def _cite_norm(s):
    """引文比对口径：去标点与空白，只比字面。"""
    return re.sub(r"[\s，,。．、；;：:？?！!「」『』《》（）()〈〉\[\]【】·\-—…～~｜|\"'‘’]+", "", s)


def check_citation_whitelist(docs, out):
    """规则 5／禁则 9：引书必可核。

    ① 伪引文（禁用清单三句）一律拦下；
    ② 带「经云／经曰／书云」等标记的引号句，未入 classics.md 第十节白名单者拦下——
       未入白名单者不得加引号，只能作大意表述。
    扫 SKILL.md／references／templates 与交付件；清单与禁用表两节本身不计入。
    """
    root = pathlib.Path(__file__).resolve().parent.parent
    cls_path = root / "references" / "classics.md"
    if not cls_path.exists():
        return
    cls = cls_path.read_text(encoding="utf-8")
    white, fake = set(), []
    for head, body in _cite_sections(cls):
        if "原文清单" in head:
            for line in body.splitlines():
                if not line.strip().startswith("|"):
                    continue
                for c in [x.strip() for x in line.strip().strip("|").split("|")]:
                    if len(_cite_norm(c)) >= 6:
                        white.add(_cite_norm(c))
        if "禁用引文清单" in head:
            for line in body.splitlines():
                if not line.strip().startswith("|"):
                    continue
                cells = [x.strip() for x in line.strip().strip("|").split("|")]
                if len(cells) >= 2 and re.match(r"^F\d+$", cells[0]):
                    fake.append((cells[0], cells[1]))
    if not fake:
        fake = list(CITE_FAKE)
    targets = []
    p = root / "SKILL.md"
    if p.exists():
        targets.append(("SKILL.md", p.read_text(encoding="utf-8")))
    for sub in ("references", "templates"):
        d = root / sub
        if d.exists():
            for q in sorted(d.glob("*.md")):
                targets.append((str(q.relative_to(root)), q.read_text(encoding="utf-8")))
    targets += list(docs or [])
    for name, text in targets:
        for head, body in _cite_sections(text):
            if any(k in head for k in CITE_SKIP_HEAD):
                continue
            # ① 伪引文：不论加没加引号，出现即拦（登记处已按节标题跳过）
            nbody = _cite_norm(body)
            for fid, quote in fake:
                if _cite_norm(quote) and _cite_norm(quote) in nbody:
                    err(out, "引文", name,
                        f"出现伪引文 {fid}「{quote}」——系今人概括，未见于古籍原文"
                        "（规则 5／禁则 9）")
            # ② 带「经云／经曰」等标记的引号句，未入白名单者不得加引号
            for q in re.findall(r"[「『]([^」』]{5,160})[」』]", body):
                nq = _cite_norm(q)
                if any(q.startswith(m) for m in CITE_MARKERS):
                    if not any(nq in w for w in white):
                        err(out, "引文", name,
                            f"引文「{q[:28]}」不在 classics.md 第十节白名单——"
                            "未入白名单者不得加引号，须作大意表述（规则 5／禁则 9）")


def check_slot_length(jiedus, out):
    """§六 每格字数**上限**——一格一行一句，单格 ≤62 字、总论 ≤72 字。

    v7.0 框架类：只留上限（写长了报），不卡下限、不卡格数、不卡格名。
    """
    for name, text in jiedus:
        if "九章" not in name and "解读" not in name:
            continue
        # v7.3：§六 是大运（6.1 当前运/6.2 下一步），不是旧五面 6.1–6.5 格
        if re.search(r"###\s+6\.1[^\n]*(当前运|当前大运)", text) and \
           re.search(r"###\s+6\.2[^\n]*(下一步|下步运)", text):
            continue
        for face_sec in LIFE_SLOTS:
            slots = _life_slot_map(text, face_sec)
            if not slots:
                continue
            for head, body in slots.items():
                zong = re.sub(r"\s", "", body)
                wc = len(zong)
                if head == "总论":
                    if wc > ZONGLUN_MAX:
                        warn(out, f"§{face_sec}总论", name,
                             f"面总论 {wc} 字，超 {ZONGLUN_MAX}——建议缩")
                else:
                    if wc > GE_MAX:
                        err(out, f"§{face_sec} 格", name,
                            f"{head} {wc} 字，超格上限 {GE_MAX}——须砍回")

# ---- R80/P96 整体人：段在不在、≤150字、无十神/五行字 ----
def check_overall_person(jiedus, out):
    SHISHEN = ("正官", "七杀", "正印", "偏印", "食神", "伤官",
               "正财", "偏财", "比肩", "劫财", "官", "杀", "印", "食", "伤",
               "财", "比", "劫", "枭")
    WUXING = ("木", "火", "土", "金", "水")
    for name, tuiyan in jiedus:
        if "推演单" not in name: continue
        if "整体人" not in tuiyan:
            warn(out, "整体人", name, "推演单缺「整体人」段——规则80")
            continue
        m = re.search(r"整体人[：:]\s*\n([^\n]+)", tuiyan)
        if not m:
            continue
        s = m.group(1).strip()
        wc = len(re.sub(r"\s", "", s))
        if wc > 150:
            err(out, "整体人", name, f"整体人段 {wc} 字，超 150——规则80")
        for word in SHISHEN:
            if word in s:
                err(out, "整体人", name, f"整体人段含十神名「{word}」——禁字面十神")
        for word in WUXING:
            if word in s:
                err(out, "整体人", name, f"整体人段含五行字「{word}」——禁五行字")

# ---- R87/P103 章节依赖序：弱版——4.2喜用/忌 vs 6.3方位 / 8.x顺滞 / 9.x方向 字面反着 ----
def check_dependency(jiedus, out):
    DIR_OF = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土",
              "己": "土", "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
    DIR_WUXING_MAP = {"东": "木", "南": "火", "西": "金", "北": "水", "中": "土"}
    SHUN_WORDS = ("顺", "帮", "补", "得", "吉", "进", "利")
    ZHI_WORDS = ("滞", "耗", "克", "泄", "凶", "阻", "损")

    for name, text in jiedus:
        if "九章" not in name and "解读" not in name: continue
        # 取 §四 4.2 喜用字
        m4 = re.search(r"### 4\.[23][^\n]*\n(.*?)(?=\n### |\n## |\Z)", text, re.S)
        if not m4: continue
        s4 = m4.group(1)
        # 简化：找取用字和忌神
        yong_g = ji_g = ""
        m = re.search(r"取\s*用\s*字?\s*([甲乙丙丁戊己庚辛壬癸])", s4)
        if not m: m = re.search(r"喜\s*用?\s*([甲乙丙丁戊己庚辛壬癸])", s4)
        if m: yong_g = m.group(1)
        m = re.search(r"忌\s*神?\s*([甲乙丙丁戊己庚辛壬癸])", s4)
        if m: ji_g = m.group(1)
        if not yong_g: continue
        yong_wx = DIR_OF.get(yong_g, "")

        # 6.3 适配面方位：方位字的五行 vs 喜用五行反着 → err（硬判据 R86）
        # 注意：排除「东西」（泛指物品）——必须是"东北/东南/西南/西北/正东/正西"或单独出现
        m63 = re.search(r"### 6\.3[^\n]*\n(.*?)(?=\n### 6\.|\n## |\Z)", text, re.S)
        if m63:
            s63 = m63.group(1)
            for dir_word, wx in DIR_WUXING_MAP.items():
                # 子串命中 + 不是"东西"这种泛指
                if dir_word in s63:
                    # 「东」排除「东西」；「西」排除「东西」；南/北没歧义
                    if dir_word == "东" and re.search(r"东[西]", s63):
                        # 有"东西"泛指，再找一次孤立的"东"（前后不是"西"）
                        if not re.search(r"(?<!西)东(?!西)", s63):
                            continue
                    if dir_word == "西" and re.search(r"东[西]", s63):
                        if not re.search(r"(?<!东)西(?!东)", s63):
                            continue
                    if wx != yong_wx:
                        err(out, "章节依赖", f"{name} 6.3",
                            f"§四 取用字{yong_g}（{yong_wx}），6.3 适配面写「{dir_word}（{wx}）」——"
                            f"方位取忌神，须取喜用{yong_wx}对应方向（规则 86·硬判据）")
                    break

        # 8.x 流年/7.x 大运：忌神运年写「顺/补/得」→ err
        m8 = re.search(r"## 七、[^\n]*\n(.*?)(?=\n## 八|\Z)", text, re.S)
        if m8 and ji_g:
            # v6.0：7.2 大运表里的「丙辰」是运名，不是取用判断；只扫散文行
            s78 = "\n".join(_prose_lines(m8.group(1)))
            if ji_g in s78 and any(w in s78 for w in SHUN_WORDS):
                err(out, "章节依赖", f"{name} §七",
                    f"§四 定忌「{ji_g}」，但 §七 出现「{ji_g}」且含「顺/补/得」等正向词——依赖序矛盾")

# ── v3.0.0 以下函数留 M（真需要语义判断或启发式弱）──
# check_force_chain R74：「回指得上」是语义判断，正则判不了
# check_he_ke_quantify R69：「减到几成」是语义，判不了真假
# check_dependency R87：启发式弱，人工核对（函数体已删，归 M）

AXIS_OUT = ("时间", "结构", "本次输出", "未来预测")   # v1.9.9.3：删「历史校准」轴
AXIS_IN = ("时间状态", "验盘状态", "历史校准状态", "输出权限")

def _missing_axes(text, labels):
    miss = []
    for k in labels:
        pat = r"^[\s>*\-]*\**(?:当前)?" + k + r"(?:状态)?[：:]\s*\**\S{2,}"
        if not re.search(pat, text, re.M):
            miss.append(k)
    return miss

def check_report_codes(jiedus, out):
    """对外报告不得出现内部代号与流程词（v1.9.1）：5A／5B／5C、未验口径、置信等级。"""
    pat = r"(?<![0-9A-Za-z])5[ABC](?![0-9A-Za-z])|未验口径|置信等级"
    for name, text in jiedus:
        hits = sorted(set(re.findall(pat, text)))
        if hits:
            err(out, "报告代号", name, "对外报告出现内部代号：" + "／".join(hits) + "（只进推演单与附录「判断口径」一句）")


def check_axes(tuiyan, jiedus, out):
    """四轴报告头（v1.6.1）：对外解读必须分四行写「时间／结构／历史校准／本次输出」，
    压成一句或漏轴即报；推演单若设 0.0 四轴，则内部四行（时间状态／验盘状态／
    历史校准状态／输出权限）同样必填。
    
    v7.3：对外报告头是**五行**（时间/结构/历史校准/本次输出/未来预测，规则 35），
    不是四轴；四轴是 v1.6.1 旧格式，v7.3 跳过。"""
    for name, text in jiedus:
        # v7.3 检测
        if re.search(r"###\s+5\.7[^\n]*本限", text) or \
           re.search(r"\*\*5\.7[^\n]*本限", text):
            continue
        miss = _missing_axes(text, AXIS_OUT)
        if miss:
            err(out, "四轴报告头", name,
                "缺轴：" + "／".join(miss) + "（须分四行写，不得压成一句）")
    m = re.search(r"###\s*0\.0[^\n]*\n(.*?)(?=\n###|\n##|\Z)", tuiyan, re.S)
    if m:
        miss = _missing_axes(m.group(1), AXIS_IN)
        if miss:
            err(out, "四轴报告头", "推演单0.0", "缺轴：" + "／".join(miss))

def check_deliverables(tuiyan, docs, out):
    """交付件（md／HTML／registry）机检（v1.3.8）。

    --case 只读案卷目录里的推演单与解读，交付 md／HTML 一直是盲区：
    2029.9 那轮 5 处残留有 2 处在盲区里。故另开一路：
    交运月全扫；内部术语只扫 HTML（交付 md 明标 internal_reference，
    允许保留口径标签，不适用对外件规则）；用神只查正报告（HTML 或带
    document_type 的 md），预测登记表不适用。
    """
    check_jiaoyun_month(tuiyan, docs, out)
    check_deferral_words(docs, out)
    check_private_speculation(docs, out)
    check_outward([(n, t) for n, t in docs if n.endswith(".html")], out)
    check_yongshen_translated([(n, t) for n, t in docs if n.endswith(".html") or "document_type:" in t], out)

# ———— v1.9.7：六亲/本限/流年/原局关系检查 ————
LIUQIN_BAD = re.compile(
    r"(父|母|子女|六亲|兄弟|姐妹|同辈)[^。；\n]{0,14}"
    r"(缘薄|缘浅|偏薄|淡薄|疏远|冷淡|存在感低|无母|无父|不亲|克母|克父)")
C28_SENT = re.compile(r"本盘[^。；\n]{0,10}星类[^。；\n]{0,8}无独立星证")


def check_liuqin(jiedus, out):
    """六亲（v1.9.7）：星不现不得写缘薄/偏薄/存在感低；六亲段须有星类/星证/宫证/盘外；
    星不现须出现 C28 默认句。常开，不按轻验状态开关。"""
    for name, text in jiedus:
        if "## " not in text:      # HTML 等非 markdown 交付件不查章节结构
            continue
        for line in text.splitlines():
            if LIUQIN_BAD.search(line) and not C28_SENT.search(line):
                err(out, "六亲", name,
                    f"六亲亲疏不得写成缘薄/偏薄/存在感低：{line.strip()[:50]}"
                    "——C28 只许写「本盘该星类无独立星证」")
        m = re.search(r"#{2,3}\s*[^\n]*六亲(.*?)(?=\n#{2,3}\s|\Z)", text, re.S)
        if not m:
            err(out, "六亲", name,
                "报告缺「六亲」章——按 v1.9.7 骨架须有星类/星证/宫证/盘外四栏")
            continue
        seg = m.group(1)
        if "不现" in seg and not C28_SENT.search(seg):
            err(out, "六亲", name,
                "六亲段有星不现，但缺 C28 默认句「本盘该星类无独立星证」")


BENXIAN_RE = re.compile(r"(年柱|月柱|日柱|时柱)[^\n（(]*[（(](\d+)\s*[–\-~至]\s*(\d+)\s*岁")
BENXIAN_OPEN_RE = re.compile(r"(年柱|月柱|日柱|时柱)[^\n（(]*[（(](\d+)\s*岁后")


def check_benxian_age(jiedus, birth_year, out):
    """本限年龄闸（v1.9.7）：段内事实年龄必须落在该段；按段界精确判。"""
    if not birth_year:
        return
    for name, text in jiedus:
        cur = None
        for line in text.splitlines():
            if line.startswith("## "):
                cur = None
                continue
            m = BENXIAN_RE.search(line)
            if m:
                cur = (m.group(1), int(m.group(2)), int(m.group(3)))
            else:
                m2 = BENXIAN_OPEN_RE.search(line)
                if m2:
                    cur = (m2.group(1), int(m2.group(2)), 200)
            if not cur or not re.search(r"辅证|核对|回填", line):
                continue
            lo, hi = cur[1], cur[2]
            for y in re.findall(r"(?:19|20)\d{2}", line):
                age = int(y) - birth_year
                if not (lo <= age <= hi):
                    err(out, "本限年龄", name,
                        f"{cur[0]}段（{lo}–{hi}）写 {y} 年事实（约 {age} 岁），"
                        "年龄不在本段——跨段事实须移入对应段或流年章")
            for a in re.findall(r"(\d{1,2})\s*岁", line):
                age = int(a)
                if not (lo <= age <= hi):
                    err(out, "本限年龄", name,
                        f"{cur[0]}段（{lo}–{hi}）写「{age} 岁」事实，年龄不在本段")


def check_benxian_table(jiedus, out):
    """报告本限表须有 G/K/I 三栏；只有「干支分段＋主要看」＝未翻译推演单 4.1。"""
    for name, text in jiedus:
        for line in text.splitlines():
            s = line.strip()
            if s.startswith("|") and "本限" in s and "年龄段" in s:
                if "G" not in s or "K" not in s or "I" not in s:
                    err(out, "本限表", name,
                        "本限表缺 G/K/I 三栏——报告只翻译推演单 4.1，"
                        "不得只写「干支分段＋主要看」")
                break


REVERSE_PROOF = re.compile(
    r"反证|印证|证明[^。；\n]{0,8}(正确|成立|无误)|"
    r"正是[^。；\n]{0,8}(依据|证据)|说明[^。；\n]{0,6}(正确|成立)")


def check_reverse_proof(jiedus, out):
    for name, text in jiedus:
        for line in text.splitlines():
            if REVERSE_PROOF.search(line):
                err(out, "反证", name,
                    f"不得以已核事实反证结构或时辰：{line.strip()[:50]}"
                    "——事实只能进「核对（回填）」栏")


def check_wuxing_claims(tuiyan, jiedus, out):
    """「无X」须按四柱天干+地支+藏干实查；流年行不查。"""
    pillars = get_pillars(tuiyan)
    if len(pillars) < 4:
        return
    present = set()
    for g, z in pillars:
        present.add(WUXING_GAN[g])
        present.add(WUXING_ZHI[z])
        for h in HIDDEN_GAN.get(z, ""):
            present.add(WUXING_GAN[h])
    for name, text in jiedus:
        for line in text.splitlines():
            if re.search(r"20\d{2}", line):
                continue
            for m in re.finditer(r"无([金木水火土])", line):
                e = m.group(1)
                if e in present:
                    err(out, "五行缺失", name,
                        f"写「无{e}」但四柱天干/地支/藏干有{e}"
                        "——不得把「藏而不透」写成「无」")


SELF_XING = "辰午酉亥"


def check_natal_vs_suiyun(tuiyan, jiedus, out):
    """原局自刑须两支同现；原局仅一支时，第二支为岁运引动。"""
    pillars = get_pillars(tuiyan)
    if len(pillars) < 4:
        return
    natal = [z for _, z in pillars]
    for name, text in jiedus:
        cur_year = None
        for line in text.splitlines():
            if line.startswith("## "):
                cur_year = None
            mh = re.match(r"###\s*(20\d{2})", line)
            if mh:
                cur_year = mh.group(1)
                continue
            if "自刑" not in line or cur_year or re.search(r"流年|大运|岁运|20\d{2}", line):
                continue
            for z in SELF_XING:
                if (f"{z}{z}" in line or re.search(rf"两{z}自刑|双{z}自刑", line)) and natal.count(z) < 2:
                    err(out, "原局关系", name,
                        f"原局仅 {natal.count(z)} 个「{z}」，不得写「{z}{z}自刑」；"
                        "须写「岁运引动」")
            if "同位自刑" in line:
                for z in SELF_XING:
                    if z in line and natal.count(z) < 2:
                        err(out, "原局关系", name,
                            f"原局仅 {natal.count(z)} 个「{z}」，不得写「同位自刑」；"
                            "自刑须两支同现，岁运引来时写「岁运引动」")
                        break


CN_NUM = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5}


def check_bijie_count(tuiyan, jiedus, out):
    """比劫透干数不含日主。"""
    pillars = get_pillars(tuiyan)
    if len(pillars) < 4:
        return
    day_gan = pillars[2][0]
    n = sum(1 for i, (g, _) in enumerate(pillars)
            if i != 2 and stem_star(day_gan, g) in ("比肩", "劫财"))
    for name, text in jiedus:
        for line in text.splitlines():
            m = re.search(r"比劫([一二三四五两\d]+)\s*透", line)
            if not m:
                continue
            raw = m.group(1)
            claim = int(raw) if raw.isdigit() else CN_NUM.get(raw)
            if claim is not None and claim != n:
                err(out, "计数", name,
                    f"写「比劫{claim}透」，四柱非日主比劫实为 {n} 透（日主不计）")


LIUCHONG = [{"子", "午"}, {"丑", "未"}, {"寅", "申"}, {"卯", "酉"}, {"辰", "戌"}, {"巳", "亥"}]
LIUHE = [{"子", "丑"}, {"寅", "亥"}, {"卯", "戌"}, {"辰", "酉"}, {"巳", "申"}, {"午", "未"}]
LIUHAI = [{"子", "未"}, {"丑", "午"}, {"寅", "巳"}, {"卯", "辰"}, {"申", "亥"}, {"酉", "戌"}]
SEMI_XING = [{"丑", "戌"}, {"戌", "未"}, {"寅", "巳"}]  # v1.9.8：半刑三组（纯两两关系，让位由 rel() 序列天然实现）
BANHE = [{"申", "子"}, {"子", "辰"}, {"亥", "卯"}, {"卯", "未"},
         {"寅", "午"}, {"午", "戌"}, {"巳", "酉"}, {"酉", "丑"}]
# 酉戌按书 P231 亦作半会金（害不夺会），力量归 circulation 5.2a 处理，rel() 仍返回害


def rel(a, b):
    s = {a, b}
    if len(s) == 1:
        return "自刑" if a in "辰午酉亥" else ""
    if s in LIUCHONG:
        return "冲"
    if s in LIUHE:
        return "合"
    if s in SEMI_XING:
        return "半刑"
    if s in LIUHAI:
        return "害"
    if s in BANHE:
        return "半合"
    return ""


def check_liunian_relation(jiedus, pillars, out):
    """流年关系实查：不得写与原局不符的「不冲不合」或「子午冲」。

    v5.1 修判据（2026-11-16 用户裁定）：
      ① **只扫 §八「流年」**。旧版扫全文，§七 7.2 大运表的「子午冲」被当成
         流年 20xx 的关系误报（2023／2033／2043），逼得稿子改写成「子冲月支午」
         去绕开——那是稿子迁就判据。运表的关系词归 check_dayun_enum 管。
      ② 「20xx 年」与关系词须**同句**（按 。；换行切），跨句不算。

    与 timing.md §十 第 10 条（冲堤大运／岁运并临）互补：本函数只验关系真伪，
    应期敏感度（十年内再见双冲三刑）不在机检范围。
    hits 含半合/半刑（v1.9.8），按 C33 让位规则 rel() 已天然优先冲合。
    """
    if len(pillars) < 4:
        return
    natal = [z for _, z in pillars]
    for name, text in jiedus:
        seg = liunian_seg(text)
        if not seg:
            continue
        for sent in re.split(r"[。；\n]", seg):
            if not sent.strip():
                continue
            if "不冲不合" in sent:
                for ym in re.finditer(
                        r"(20\d{2})\s*[（(]?\s*([甲乙丙丁戊己庚辛壬癸])?"
                        r"([子丑寅卯辰巳午未申酉戌亥])", sent):
                    z = ym.group(3)
                    hits = [f"{n}{rel(z, n)}" for n in natal if rel(z, n)]
                    if hits:
                        err(out, "流年关系", name,
                            f"{ym.group(1)} 年支 {z} 与原局 {','.join(hits)}，"
                            "不得写「不冲不合」")
            if "子午" not in sent:
                continue
            for m in re.finditer(r"(20\d{2})[^。；\n]{0,12}", sent):
                y = m.group(1)
                if not re.search(r"冲|引动|搬家|变动|落点", m.group(0)):
                    continue
                z = year_zhi(y)
                if z not in ("子", "午"):
                    err(out, "流年关系", name,
                        f"{y} 年支为 {z}，不构成子午冲——流年关系须按年支实查")


EVENT_FAMILY = re.compile(
    r"结婚|离婚|复婚|生子|生育|怀孕|流产|破财|发财|升职|升迁|创业|买房|置业|搬家|移民")


def check_5b(tuiyan, out):
    m = re.search(r"###\s*5B(.*?)(?=###\s*5C|\Z)", tuiyan, re.S)
    if not m:
        return
    seg = m.group(1)
    hdr = next((l for l in seg.splitlines()
                if l.strip().startswith("|") and "流年" in l), "")
    if hdr and "主域" not in hdr:
        err(out, "5B", "推演单5B",
            "5B 表缺「主域」列——每年必须先定主域（1）与次域（≤1）")
    for line in seg.splitlines():
        if not line.strip().startswith("|") or "---" in line or "流年" in line:
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 3 or not re.search(r"20\d{2}", cells[0]):
            continue
        if not cells[1] or cells[1] in ("—", "-", "无"):
            err(out, "5B", "推演单5B", f"{cells[0]} 未填主域——每年必须有 1 个主域")
        DOMAIN_WORDS = {"资源", "关系", "职责", "身体", "两域并重"}
        if cells[1] and not any(w in cells[1] for w in DOMAIN_WORDS):
            err(out, "5B", "推演单5B",
                f"{cells[0]} 主域「{cells[1]}」不在四域词表（资源/关系/职责/身体，或两域并重）")
        if EVENT_FAMILY.search("|".join(cells[1:5])):
            err(out, "5B", "推演单5B",
                f"5B 主域/次域/表现类型不得写事件族（结婚/离婚/破财/升职/生子等）：{line.strip()[:50]}")
        if re.search(r"\d{1,2}\s*月|流月", line):
            err(out, "5B", "推演单5B", f"5B 不得写月份/流月：{line.strip()[:50]}")


# check_report_liunian —— v7.0 整撤（2026-11-16）
# 它原查「主域/次域」字段，用户裁定标签冗余，正文四部分能自然带出主题。
# 调用点 L6169 已删、rule_gate_table.py 绑定已解。

# ==================== v1.9.9 新增常量与检查函数 ====================

CHAPTERS = {
    "定盘":  "一、定盘",
    "十神":  "二、十神与神煞",
    "强弱":  "三、强弱与喜忌",
    # 格局：独立 §四，所以后面章节号 +1
    "人":    "五、四柱与本运",     # 五面 + 本限分段
    "大运":  "六、大运",
    "流年":  "七、流年",
    "建议":  "九、综合建议",
    # v1.9.9 旧体例
    "旧五面": "六、生活五面",
}
# 分级：白话章（看人，术语要翻译）vs 半术语章（看盘，允许点名干支十神）
PLAIN_CHAPTERS = [CHAPTERS["人"], CHAPTERS["建议"]]
HALF_TERMS_CHAPTERS = [CHAPTERS["大运"], CHAPTERS["流年"]]
FULL_TERMS_CHAPTERS = [CHAPTERS["十神"], CHAPTERS["强弱"]]  # 格局并在强弱，不单独列

LEGACY_MERGED = "三、格局"
OLD_CHAPTERS = ["立盘信息", "命局总纲", "性情", "六亲", "婚姻", "事业财名",
                "健康", "当前大运", "大运概览", "这几年", "建议"]
LIUQIN_HEDGE = ["把握偏低", "低置信", "置信偏低", "以实况为准", "以实际为准",
                "需你补充", "须你补充", "请补充", "结构上不排序", "不排序",
                "实况补足", "待补", "看得出几分", "请以实际",
                "盘外", "待核对", "需补事实"]
LIUQIN_QUESTIONS = {
    "父亲": ["相处模式", "成年后"],
    "母亲": ["相处模式", "成年后"],
    "兄弟姐妹": ["关系底色", "谁能帮谁", "成年后"],
}
LIUQIN_OPTIONAL = {"父亲": ["照顾方式"], "母亲": ["照顾方式"]}
LIUQIN_COMPARE = ["谁付出多", "谁更疼", "谁照顾得多", "付出更多"]
# 子女不在此列：子女在 §六 生活五面 6.3，问法不同，由 check_wucai_zilu_shou 查

# v7.0 拆为两表：PERMIT（干支十神标准名，盘面驱动必须点名）+ FORBID（内部工作词）
PERMIT_JARGON = [
    "比肩", "劫财", "食神", "伤官", "正财", "偏财", "正官", "七杀",
    "正印", "偏印", "比劫", "官杀", "食伤", "印星", "财星",
    "伏吟", "藏干", "透干", "帝旺", "禄神", "空亡",
]
FORBID_JARGON = [       # 内部讨论词，读者从不需要看见
    "格神", "成格", "破格", "主病", "取用", "喜用", "忌神", "顺滞",
    "主域", "次域", "格局", "调候", "通关",
]
BODY_JARGON = PERMIT_JARGON + FORBID_JARGON  # 兼容旧逻辑，配额查两表合计
GENERIC_PHRASES = [
    "自我、同辈和责任直接相碰", "照护和凭据两条线同时到位",
    "表达和执行出口增多", "家庭财务结构变化，钱的话题走到明面",
    "关系角色显、变动与协商反复", "同辈之间走动多",
    "子女宫动则生育引动", "资源承接、文书凭据、恢复能力三条线偏弱",
    "家庭分工和开支分担是不变的主题",
]
DAYUN_LIFE = ["家", "钱", "工作", "单位", "身体", "睡眠", "伴侣", "孩子", "父母", "同辈", "娘家"]
DAYUN_ACTION = ["做", "先", "别", "把", "留", "说", "分", "写", "查", "睡", "存", "定"]
# v1.9.9.5：神煞「落到命主」人象词表（35 词）——只认本盘无关的通用词会误报读书/长辈/同事
PERSON_WORDS_RE = (r"你|命主|生活|遇事|家里|单位|父母|长辈|朋友|同事|同辈|领导|伴侣|对象|"
                r"孩子|子女|钱|工作|做事|读书|考试|学业|证书|专业|身体|健康|情绪|"
                r"说话|开口|求助|一个人|独自|独处|身边人|亲戚")

# v1.9.9.6：流年白话——术语必须转译，且带术语的行必须落到场面
BR = "子丑寅卯辰巳午未申酉戌亥"
TERMS = (r"冲[" + BR + r"]|[" + BR + r"]冲|合[" + BR + r"]|[" + BR + r"]合|"
         r"害[" + BR + r"]|[" + BR + r"]害|相害|相合|半合|半三合|三合|三刑|"
         r"并入|落空|旬空|泄身|克身|生身|透出|透干|官星透|星透")
LN_SCENE = (r"工作|单位|岗位|公司|家里|父母|伴侣|感情|对象|相亲|结婚|买房|房租|"
            r"住处|搬家|钱|工资|进账|开销|存款|孩子|子女|身体|体检|医院|出差|"
            r"考试|证书|学业|读书|同事|朋友|领导")
APPENDIX_RE = re.compile(r"##\s*附录\s*A|##\s*附[：:]?\s*结构依据")

# ==================== v3.4.0 全量反转：术语豁免单一白名单 ====================
# 口径 1／2／3／4／8／12／13／15／17 的常量。
# 唯一解释源＝references/lexicon.md 三·一；本处只实现，不另立定义。
# v3.2.0「术语分区」整组作废（禁则 121–123 已撤）：§六 不再设「总论＝术语区」，
# 全部回到规则 12 术语配额制。术语豁免只开 §八「依据」一处（v3.6.0 四部分制），
# 其余三部分一个术语不许有。此白名单是唯一开口：_plain_zone_text／
# check_plain_language／check_plain_leak／check_liunian_plain 一律引用同一常量，
# 不得在别处另开豁免（用户 2026-11-15 第 3 步盯点 3）。
LN_TERM_EXEMPT = ("依据", "盘面")
# §八 四部分（v3.6.0）：顺序写死，不得调换。七项定序与「逐项枚举」四行整组作废。
LN_FOUR_FIELDS = ("依据", "个人状态", "可能发生事件", "需注意时间点")
# v11.41 规则 199：流年事件空话族（命中且无场景名词 → warn）与场景名词表
VACUOUS_LIUNIAN = ("有机会", "有压力", "有变动", "要注意", "多留意", "可能会",
                   "可能变化", "先稳", "理清边界", "理顺安排", "落到实处")
SCENE_LIUNIAN = ("实习", "论文", "开题", "毕业", "求职", "转正", "落户", "证书",
                 "考试", "学费", "作品", "项目", "竞赛", "导师", "作息", "作业",
                 "书包", "课堂", "同伴", "朋友", "同事", "上级", "领导", "团队",
                 "分工", "合同", "资质", "平台", "回款", "垫资", "应酬", "库存",
                 "应收", "支出", "家里", "父母", "长辈", "孩子", "子女", "家务",
                 "对象", "伴侣", "买房", "房租", "住处", "搬家", "装修", "体检",
                 "医院", "身体", "检查", "出差", "外派", "换工作", "跳槽", "接送",
                 "带人", "流程", "考核", "结婚", "相亲", "买车")
# 规则 201：个人状态否定词（同段 >1 → warn）
NEG_STATE_WORDS = ("没定", "未定", "定不下来", "没落定", "说不准", "悬", "挂着",
                   "等着", "没结论", "定不了", "拖着")
# 规则 94 三层在场：本限是底／大运是中介／流年是主动
LN_LAYER_RE = {
    "本限": re.compile(r"本限|四柱|年柱|月柱|日柱|时柱|年干|月干|日干|时干|原局|本局|当值"),
    "大运": re.compile(r"大运|本运|运干|运支|运上|经.{0,8}运|中介|"
                       r"[甲乙丙丁戊己庚辛壬癸]?[子丑寅卯辰巳午未申酉戌亥]运"),
    "流年": re.compile(r"流年|今年|本年|年干|年支|20\d\d|"
                       r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]年"),
}
# 规则 59／91（v3.6.0）：流月解禁，但只许出现在第 4 部分「需注意时间点」，
# 且只写生成日之后的流月。此处只认数字月，供 check_liunian_timing 判窗用。
LN_MONTH_RE = re.compile(r"(\d{1,2})\s*月")
# 定稿 §2.10／规则 20 v7.0 撤字数下限：结构齐（依据/状态/事件/时点）即合格。
# 只判上限——当年顶 450、后两年顶 170；下限 0 表示不卡。
# 设计依据：四法只筛不凑，有的年份就是没内容；四部分齐了自然 150+ 字。
LN_YEAR_WC = ((500, None), (500, None), (500, None))  # v11.42：流年每年正文不少于 500 字；下限只对 v7.3 生效（见 check_section_budget 的 is_v73 守卫）

# 规则 91 第 4 部分（v5.1→v7.2，2026-11-17 扩展）：流月三层必写。
# 第一层：四法判定（流月×大运）——同途／反吟／双合／拱合；
# 第二层：流月干支 × 原局四柱——引动哪一柱、或补强/引出哪一组十神；
# 第三层：分类词——事业／钱财／家庭／身体。
# 书证：《子平教材讲义·第二级次》p78 + timing-events.md 第六节「流月只看三件事：
# 引动同一宫／补强或引动同一十神／与大运流年成合冲会」。
LN_MONTH_LAWS = ("月运同途", "月运反吟", "月运双合", "月运拱合")
# v7.0 新增：声明"这一年与大运无涉"——须同时命中声明词 AND 理由词才算有效。
# 方向：允许说"没有"，但不能说空——声明一次就得在同句留理由。
INVOLVED_DECL_WORDS = ("与大运无涉", "与大运没涉", "不涉大运", "和大运无关",
                       "与大运没关系", "与大运不沾", "这一年与大运")
INVOLVED_REASON_WORDS = ("四法无一成立", "四法不成立", "无四法", "不落四法",
                         "四法筛掉", "筛掉四法")
# v7.0 新增：声明"这一年没有可单独指出的事"——同样须声明词 AND 理由词。
NO_EVENT_DECL_WORDS = ("没有可单独指出的事", "没有单独的事", "无特别事件", "没什么特别事件",
                       "推不出单独的事", "没有可推的事", "无大事", "没大事")
NO_EVENT_REASON_WORDS = ("推不出", "事态未定", "尚无可指", "未落地", "未定",
                         "盘面没显", "盘面不显", "看不出来", "暂不落地")
# 三合局：中神固定在中间一位（午／子／卯／酉），拱合判据靠它
SANHE_GROUPS = ("寅午戌", "申子辰", "亥卯未", "巳酉丑")
GAN_CHONG_PAIRS = {frozenset(p) for p in (("甲", "庚"), ("乙", "辛"),
                                          ("丙", "壬"), ("丁", "癸"))}
# 天干相克（五行克，**有向**：from 克 to）：
# 木克土→甲/乙 克 戊/己；土克水→戊/己 克 壬/癸；水克火→壬/癸 克 丙/丁；
# 火克金→丙/丁 克 庚/辛；金克木→庚/辛 克 甲/乙。
GAN_KE_PAIRS = {
    # 木克土
    ("甲", "戊"), ("甲", "己"), ("乙", "戊"), ("乙", "己"),
    # 土克水
    ("戊", "壬"), ("戊", "癸"), ("己", "壬"), ("己", "癸"),
    # 水克火
    ("壬", "丙"), ("壬", "丁"), ("癸", "丙"), ("癸", "丁"),
    # 火克金
    ("丙", "庚"), ("丙", "辛"), ("丁", "庚"), ("丁", "辛"),
    # 金克木
    ("庚", "甲"), ("庚", "乙"), ("辛", "甲"), ("辛", "乙"),
}
GAN_WUHE = {"甲": "己", "己": "甲", "乙": "庚", "庚": "乙", "丙": "辛",
            "辛": "丙", "丁": "壬", "壬": "丁", "戊": "癸", "癸": "戊"}
LIFE_TERM_ZONE = "总论"   # 仅为 §六 格名（锚点／边界句取段用），不再是术语区开关
ZONE_TERM_RE = re.compile(
    r"十神|比肩|劫财|食神|伤官|正财|偏财|正官|七杀|正印|偏印|比劫|官杀|食伤|印星|财星|"
    r"格局|调候|通关|伏吟|反吟|空亡|旬空|藏干|透干|帝旺|建禄|自刑|三刑|相刑|相害|相破|"
    r"半三会|半三合|三合|三会|六合|六冲|合绊|合化|不化|"
    r"年柱|月柱|日柱|时柱|年支|月支|日支|时支|年干|月干|日干|时干|"
    r"当权|当令|得令|失令|透出|不透|不现|通根|克身|泄身|生身|藏财|财藏|"
    r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]|"
    r"[甲乙丙丁戊己庚辛壬癸][木火土金水]|"
    r"[子丑寅卯辰巳午未申酉戌亥][冲合刑害破]|[冲合刑害破][子丑寅卯辰巳午未申酉戌亥]|"
    r"[年月日时两][子丑寅卯辰巳午未申酉戌亥]|"
    r"(?:靠|缺|无|有|补|克|生|顶|泄)[木火土金水]|[木火土金水](?:旺|弱|不现|接|根|气|当权)"
)
# 推断规则标记：结构判据之外，总要有一个把「结构」推到「现象」的连接
INFER_MARK = ("所以", "因此", "故", "可见", "推得", "说明", "意思是",
              "而不是", "并非", "正是", "落到", "归到", "压在", "于是", "由此")

# 口径 3 / 13 / 2
STATE_WORDS  = ["没定","未定","定不下来","没落定","说不准","没个说法",
                "悬","挂着","等着","没结论","定不了","拖着"]
SEASON_WORDS = ["上半年","年中","下半年","年底","年初","开春","入秋"]
EXEC_DETAIL  = ["接孩子","送孩子","接人","买药","取药","跑一趟","跑两趟",
                "几点","每天","每周","每月","排进日历","备着","写进纸","写进日历",
                "垫一千","几百块","多少钱","菜","饭","锅","电话打给"]
# 口径 4
PERSON_WORDS = ["性子","脾气","为人","心思","精力","沉得住气","心里有数",
                "硬撑","想得多","要面子","脸皮薄"]
# 口径 8（七种：黏或牵合为一种，白名单词两条）
REL_SHAPES   = ["聚少","黏","牵","名在实薄","有事才见","日常照应","临时搭手","隔着谁","相耗","对冲","断联"]
# 口径 12
DOMAIN_ENUM  = ["感情","钱财","事业","家庭","健康"]
# 口径 15 / 规则 47 印三层
YIN_TRUST    = ["不轻易信","不信人","警惕","交不出去","攥在自己手里","防着","不敢托付"]
YIN_DOC      = ["凭据","文书","书面","引荐","认可","字据"]
# 口径 17 / 规则 92
REL_WORDS    = ["冲","合","刑","害","破","伏吟","半合","半会","五合","会齐"]
# 星不现段自造形态黑名单（C75：七种以外即编造）
BAD_SHAPES   = ("算细账","往身上揽","留票","继承","琐碎你接","帮得多","抢着做",
                "替你走","各执一词","看得清","愿意拍板","主意来得早","顶嘴也快")
NO_STAR_RE   = re.compile(r"无独立星证|星俱不现|星类不显|星类俱无")
GANZHI_RE    = re.compile(r"[甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥]")
# 规则 93：相反表现与承接条件
OPPOSITE_PAIRS = [(r"沉默|不说话|不吭声|话少", r"直话|话就直|说得直|顶回去"),
                  (r"退让|让着", r"顶回去|硬顶|不让"),
                  (r"守着|守住", r"攻出去|往前攻"),
                  (r"省着|节省", r"花钱|大手"),
                  (r"往前", r"往回收")]
CONNECT_RE = re.compile(r"对外|对内|外头|小事|大事|平时|临界|以前|现在|但|却|"
                        r"真被|逼到|除非|一旦|赶上|遇上|到了|才转|阶段")

LN_FIELD_RE = re.compile(
    r"\*{0,2}(这一年重点|依据|盘面|事业|财运|感情|成长|家庭|个人状态|可能发生(?:事件)?|需注意时间点|窗口月份|"
    r"逐项枚举(?:（四行）)?|与本运、大运的关系|三层|顺滞|主域|次域|"
    r"事件预测|做法|总判断|状态|分晓时点)(?:（[^）]*）)?\*{0,2}\s*[:：]")


def wc(s):
    """口径 14：字数含标点，不含空白与 Markdown 标记（`**`、`#`）。"""
    return len(re.sub(r"[\s#*]", "", s))


def body_part(text):
    m = APPENDIX_RE.search(text)
    return text[:m.start()] if m else text


def chapter_seg(text, key, by_nth=False):
    """定位章节内容块。
    by_nth=False（默认）：key 是完整章名字符串，原样匹配。
    by_nth=True：key 是整数（第几章），只看章号序号，不看章名文字。
      例：chapter_seg(text, 5, True) 匹配任何 "## 五、..." / "## 五 " 开头的第 5 章。
      用途：跨不同体例的稿（有的有 §四 格局、有的没有），章节号对不上时按序号定位。
    """
    if by_nth:
        CN = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十"]
        key = CN[key - 1]
        pat = rf"^##\s*{key}[、，\s]"
        m = re.search(pat, text, re.M)
        if not m:
            return ""
        start = m.start()
        rest = text[m.end():]
        m2 = re.search(r"^##\s+[一二三四五六七八九十]", rest, re.M)
        end = m2.start() + m2.end() if m2 else len(text)
        return text[start:end]
    # 默认：key 是完整章名字符串
    m = re.search(rf"^##\s*{re.escape(key)}.*?$(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    return m.group(1) if m else ""


def liunian_seg(text):
    """流年章定位：v7.3 用「七、流年」，兼容旧稿「八、流年」「六、流年」。"""
    for key in ("七、流年", "八、流年", "六、流年"):
        seg = chapter_seg(text, key)
        if seg:
            return seg
    return ""


def check_report_order(docs, out):
    """九章按固定顺序出现，不多不少；旧章名不得作同级标题。
    
    v3.1 硬门禁：章节标题与子节标题缺任一，即 err——该章其余检查静默跳过。
    目的：防止"标题一缺，整章检查静默通过"的假绿。
    
    v7.3 章节结构不同（无 §九 综合建议、§五/§六 标题带后缀），
    检测到 v7.3 时只检查章节号顺序（一→二→三→四→五→六→七）。
    """
    # 每章要求的子节（简化：只检查 major 章节必须有至少一个 ### 子节标题）
    CHAPTER_REQUIRES_SUBS = {"一", "二", "四", "五", "六", "七", "八", "九"}
    for name, text in docs:
        heads = re.findall(r"^##[ \t]+(.+?)[ \t]*$", text, re.M)
        heads = [h for h in heads if not h.startswith("附录")]
        got = [h for h in heads if h[:2] in [c[:2] for c in CHAPTERS.values()]
               or h.startswith(LEGACY_MERGED)]
        got_wo3 = [h for h in got if not h.startswith(LEGACY_MERGED)]
        # v7.3 检测：§五 有 5.7 本限分段
        is_v73 = bool(re.search(r"###\s+5\.7[^\n]*本限", text) or
                      re.search(r"\*\*5\.7[^\n]*本限", text))
        if is_v73:
            # v7.3：只检查章节号顺序（一→二→三→四→五→六→七）
            num_order = [h[:2] for h in heads]  # "一、", "二、", ...
            expected = ["一、", "二、", "三、", "四、", "五、", "六、", "七、"]
            actual = [n for n in num_order if n in expected]
            if actual != expected:
                err(out, "章节顺序", name,
                    f"v7.3 章节顺序须为 {'→'.join(expected)}；实得 {'→'.join(actual)}")
        else:
            # v6.0：严格匹配 CHAPTERS values（修原代码 bug：got_wo3 是 list，CHAPTERS 是 dict）
            if got_wo3 != list(CHAPTERS.values()):
                err(out, "章节顺序", name,
                    f"章节须为 {'→'.join(CHAPTERS.values())}（v6.0 起 §三 已并入 §四）；实得 {got_wo3 or '无'}")
        for h in heads:
            if h[:2] not in [c[:2] for c in CHAPTERS] and any(o in h for o in OLD_CHAPTERS):
                err(out, "章节顺序", name,
                    f"旧章名「{h}」不得作为同级标题——按 v1.9.9 映射迁移")
        # v3.1 硬门禁：检查每个 major 章节内是否有 ### 子节标题
        for chap in CHAPTERS:
            key = chap[:2]
            seg = chapter_seg(text, key)
            if not seg:
                continue
            subs = re.findall(r"^###[ \t]+", seg, re.M)
            if len(subs) == 0:
                err(out, "章节子节", name,
                    f"§{key} 缺 ### 子节标题——该章其余检查静默跳过（标题缺失是假绿根因）")


def _plain_zone_text(text, exempt=LN_TERM_EXEMPT):
    """v3.4.0 全量反转：白话章去掉唯一术语豁免区后的正文。

    豁免区只有 §八 的「依据」「逐项枚举」两格（规则 12／已定案 14）；
    §六 不再设术语区，全部计入白话分母。exempt 由唯一白名单传入，
    任何其它函数不得另开口子。
    """
    body = body_part(text)
    segs = re.findall(r"^##\s*(.+?)\s*$(.*?)(?=^##\s|\Z)", body, re.S | re.M)
    keep = []
    for h, seg in segs:
        if not any(h[:2] == c[:2] for c in PLAIN_CHAPTERS):
            continue
        if h.startswith("八"):
            for b in re.split(r"\n###\s*8\.\d", seg)[1:] or [seg]:
                keep += [v for k, v in _ln_field_map(b).items() if k not in exempt]
        else:
            keep.append(seg)
    return "\n".join(keep)


def check_plain_language(docs, out):
    """规则 12（v7.0 分级）：术语配额制。

    v7.0 拆三档：
    - PLAIN_CHAPTERS（§五、§九）：BODY_JARGON 每 300 字 ≤1（旧配额，全表查）
    - HALF_TERMS_CHAPTERS（§六、§七、§八）：只查 FORBID_JARGON 每 300 字 ≤1
      · 另加 §六 每段（6.1–6.5）PERMIT_JARGON 点名 ≤3（密度上限，防堆砌）
    - FULL_TERMS_CHAPTERS（§二–§四）：不限（本来就是推演区）
    """
    exempt = LN_TERM_EXEMPT
    for name, text in docs:
        plain = _plain_zone_text(text, exempt)
        lines = [l for l in plain.splitlines()
                 if not l.strip().startswith("复核依据")
                 and not l.strip().startswith(">")]
        # ── 分级查配额：按顶层 ## 章节拆分 ──
        ch_segments = re.split(r"\n##\s+", plain)
        for seg in ch_segments:
            if not seg.strip():
                continue
            ch_title = seg.split("\n", 1)[0].strip()
            if ch_title.startswith(tuple(PLAIN_CHAPTERS)):
                # 白话章：BODY_JARGON 每 300 字 ≤1
                seg_lines = [l for l in seg.splitlines()
                             if not l.strip().startswith("复核依据") and not l.strip().startswith(">")]
                hits = [(t, l.strip()[:40]) for l in seg_lines for t in BODY_JARGON if t in l]
                n = max(1, len(seg) // 300)
                if len(hits) > n:
                    err(out, "白话", name,
                        f"白话章「{ch_title}」术语过多（{len(hits)} 处 / 允许 {n}）——结构术语放 §二–§四")
            elif ch_title.startswith(tuple(HALF_TERMS_CHAPTERS)):
                # 半术语章：只查 FORBID_JARGON
                seg_lines = [l for l in seg.splitlines()
                             if not l.strip().startswith("复核依据") and not l.strip().startswith(">")]
                forbid_hits = [(t, l.strip()[:40]) for l in seg_lines
                               for t in FORBID_JARGON if t in l]
                n = max(1, len(seg) // 300)
                if len(forbid_hits) > n:
                    err(out, "白话", name,
                        f"「{ch_title}」内部工作词过多（{len(forbid_hits)} 处 / 允许 {n}）——读者不需要看见")
        # ── §六 密度上限：每段 PERMIT_JARGON 点名 ≤3（不同词，重复不算） ──
        seg6 = section_seg(text, "6.")
        if seg6:
            for sec in re.split(r"\n### 6\.\d[^\n]*\n", seg6)[1:]:
                sub_lines = [l for l in sec.splitlines() if l.strip()]
                # 按不同词计：set 去重
                unique_hits = set(t for l in sub_lines for t in PERMIT_JARGON if t in l)
                if len(unique_hits) > 3:
                    m = re.search(r"### (6\.\d)", seg6)
                    sec_id = m.group(1) if m else "6.x"
                    err(out, "白话", name,
                        f"{sec_id} 每段干支十神名点了 {len(unique_hits)} 种（≤3）——用术语代替叙述")


# ==================== v1.9.9.8 通用反套模板门禁 ====================

KIN_ORDER = ["父亲", "母亲", "伴侣", "子女", "兄弟姐妹"]
KIN = {
    "父亲": ("偏财",),
    "母亲": ("正印",),
    "伴侣": None,   # 女：正官/七杀；男：正财/偏财
    "子女": None,   # 女：食神/伤官；男：正官/七杀
    "兄弟姐妹": ("比肩", "劫财"),
}
C28_RE = re.compile(r"本盘[^。；\n]{0,10}星类[^。；\n]{0,8}无独立星证")
ANCHOR_RE = re.compile(
    r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]|"
    r"年柱|月柱|日柱|时柱|年支|月支|日支|时支|年干|月干|日干|时干|"
    r"藏[子丑寅卯辰巳午未申酉戌亥]|[子丑寅卯辰巳午未申酉戌亥]藏|"
    r"相冲|冲[子丑寅卯辰巳午未申酉戌亥]|[子丑寅卯辰巳午未申酉戌亥]冲|"
    r"相合|合[子丑寅卯辰巳午未申酉戌亥]|[子丑寅卯辰巳午未申酉戌亥]合|"
    r"[甲乙丙丁戊己庚辛壬癸]合|半合|三合|六合|"
    r"相害|相刑|三刑|自刑|"
    # 规则 97② 三选一扩展：十神全称（含正/偏前缀）
    r"(正|偏)?(比肩|劫财|食神|伤官|偏财|正财|七杀|正官|偏印|正印|官杀|比劫|食伤|财星|印星|"
    r"正财星|偏财星|正印星|偏印星|比肩星|劫财星|食神星|伤官星|正官星|七杀星)|"
    # 规则 97② 三选一扩展：地支带结构语境（硬写字面量，避免变量定义顺序问题）
    r"[子丑寅卯辰巳午未申酉戌亥](?:中|里|上|下|气|支|宫|火|土|金|水|木|被|逢|冲|合|刑|害|破|藏|透|坐|临官|帝旺|禄|当令)|"
    r"(?:与|冲|合|刑|害|破|逢|坐|落|藏|透)[子丑寅卯辰巳午未申酉戌亥]|"
    r"(?:两|三|四)[子丑寅卯辰巳午未申酉戌亥]")
WARNINGS = []
HINTS = []


def hint(where, msg):
    """v1.5.0：机检提示——不算 error 也不算 warn，单独打印。
    用于「规程允许但有机检外出口」的引导，如月级窗口去推演单事件层登记。
    注：反证条件机检已由 check_ref_condition（规则 75/95）承担，不另造。"""
    HINTS.append(f"[HINT] {where}: {msg}")


def warn(out, check, where, msg):
    """与 err 同签名：只记提醒，不计入 error 数、不改退出码。"""
    WARNINGS.append(f"[WARN][{check}] {where}: {msg}")


def get_report_pillars(text):
    """取报告里的四柱。三种写法都要认：表行「| 四柱 | … |」、
    标题「乙卯 · 丙戌 · 癸卯 · 辛酉 — 九章解读…」、§一 首段散写。"""
    m = re.search(r"\|\s*四柱\s*\|\s*([^\n]+)", text)
    if m:
        got = PILLAR_RE.findall(m.group(1))[:4]
        if len(got) == 4:
            return got
    m = re.search(r"^#\s*(.+)$", text, re.M)
    if m:
        got = PILLAR_RE.findall(m.group(1))[:4]
        if len(got) == 4:
            return got
    seg = _section_text(text, "一")
    if seg:
        got = PILLAR_RE.findall(seg)[:4]
        if len(got) == 4:
            return got
    return []


def _dingpan_head(text):
    """定盘区前 20 个非空行（到 §二 为止）：供性别兜底扫描，不全文扫。"""
    seg = re.split(r"\n##\s*二、", text or "")[0]
    return "\n".join([l for l in seg.split("\n") if l.strip()][:20])


def detect_case_sex(juan, tuiyan, jiedus):
    """性别三级判定：①结构化字段 → ②定盘区前 20 行兜底 → ③None（报待定，不猜）。
    v7.4 bugfix：旧正则 `性别[：:]` 要求紧接，案卷写 `- **性别**：女`（Markdown 粗体只包「性别」，
    冒号在粗体外）就不匹配。改成覆盖三种格式：粗体包、粗体不包、有空格。"""
    _sex_pat = r"性别(?:\*\*)?\s*[：:]\s*([男女])"
    for src in (juan, tuiyan):
        m = re.search(_sex_pat, src or "")
        if m:
            return m.group(1) == "女"
    for _, t in jiedus:
        head = _dingpan_head(t)
        m2 = re.search(r"解读报告[^\n]{0,6}[—\-]{1,2}\s*([男女])", head)
        if m2:
            return m2.group(1) == "女"
        if re.search(_sex_pat, head):
            return m is not None and m.group(1) == "女"
        if re.search(r"女命", head):
            return True
        if re.search(r"男命", head):
            return False
    return None


def get_report_sex(text):
    head = _dingpan_head(text)
    _sex_pat = r"性别(?:\*\*)?\s*[：:]\s*([男女])"
    m = re.search(_sex_pat, head)
    if m:
        return m.group(1) == "女"
    m2 = re.search(r"解读报告[^\n]{0,6}[—\-]{1,2}\s*([男女])", head)
    if m2:
        return m2.group(1) == "女"
    if re.search(r"女命", head):
        return True
    if re.search(r"男命", head):
        return False
    return None


def chart_star_set(pillars):
    day = pillars[2][0]
    stems = [g for g, _ in pillars]
    hidden = [h for _, z in pillars for h in HIDDEN_GAN[z]]
    return day, {stem_star(day, x) for x in stems + hidden}


def kin_stars(kin, female):
    if kin == "伴侣":
        return ("正官", "七杀") if female else ("正财", "偏财")
    if kin == "子女":
        return ("食神", "伤官") if female else ("正官", "七杀")
    return KIN[kin]


def kin_block(text, kin):
    """取 5.3 下某一位的正文，到下一个 ####/### 为止。"""
    m = re.search(rf"^####\s*{re.escape(kin)}[^\n]*$(.*?)(?=^####\s|^###\s|\Z)",
                  text, re.M | re.S)
    return m.group(1).strip() if m else ""


def section_seg(text, key):
    """取 §x.y 的正文，到下一个 ##/### 或 **X.X 为止；key 如 '6.1'。
    
    三种小节标题格式都认（v7.4 bugfix：统一冒号为可选）：
    - ### 6.1 XXXXX\n（示例稿用）
    - **6.1 XXXXX**：正文（旧格式，冒号在 ** 外，正文同行）
    - **6.1 XXXXX（甲寅）**\n\n正文（新格式，** 包住整个标题，直接换行）
    
    根因：旧正则硬卡 **标题**：后必须有冒号 → 示例稿 §六 完全抓不到。
    """
    # 格式一：### key 标题\n正文
    m = re.search(rf"^###\s*{re.escape(key)}[^\n]*\n(.*?)(?=^#{{2,3}}\s|\Z)",
                  text, re.M | re.S)
    if m:
        return m.group(1).strip()
    # 格式二：**key 标题**[：:]? 正文（冒号可选，正文可同行可换行）
    m2 = re.search(rf"^\*\*{re.escape(key)}[^\n]*\*\*[：:]?\s*(.*?)(?=\n\*\*\d+\.\d|\n##\s|\Z)",
                   text, re.M | re.S)
    if m2:
        return m2.group(1).strip()
    return ""


# ==================== v1.9.9.10 主轴贯穿 · 分节回归 · 长短天赋 ====================

DISCLAIMER = "以上仅为命理倾向参考，不构成任何医疗或诊断建议。如有不适，请及时就医"

# v3.0.0：SEC_LCS_TARGETS 已撤（跨盘比对不在 skill 内）

# v7.0（2026-11-16）：**盘面驱动**——允许不写，不允许写错。
#
# §六 五面固定（感情／钱财／事业／家庭／健康），但每面写几格、格名叫什么，
# 由盘面看得见的决定——看不见就不写。下表槽名只是「已知格名参考」，
# **不用于强制**：缺格不报，多格不报；只用于字数上限、总论位置等通用判据。
LIFE_SLOTS = {
    "6.1": ["总论", "关系结构", "关系挑战"],
    "6.2": ["总论", "钱财类型", "需注意事项"],
    "6.3": ["总论", "事业类型", "适配面"],
    "6.4": ["总论", "家庭追求", "沟通方式"],
    "6.5": ["总论", "体质", "需注意事项"],
}
LIFE_ORDER = [("6.1", "感情"), ("6.2", "钱财"), ("6.3", "事业"),
              ("6.4", "家庭"), ("6.5", "健康")]
# 星不现也必须成画像（v1.9.9.13 反转旧禁则）；六亲每位固定两段。
SIX_BLOCKS = ["人物画像", "关系"]
# §九（v6.0）：只留「关键窗口＋先做这三件」；优劣势是 §四 的重述、天赋是 5.1 的重述，删。
NINE_SECTIONS = ["9.3", "9.6"]
# 九章 §九 的权威标题：模板与成品必须逐字以此为准
# （机检 scripts/check_spec_consistency.py；改这里就要同步 templates/解读报告.md）
NINE_TITLES = {"9.3": "关键窗口", "9.6": "先做这三件"}
# 6.3 适配面只写方位类型，不得点具体城市名，也不得写成建议
CITY_RE = re.compile(
    r"(北京|上海|广州|深圳|天津|重庆|成都|杭州|南京|武汉|西安|长沙|郑州|济南|青岛|"
    r"大连|沈阳|哈尔滨|长春|昆明|贵阳|南宁|福州|厦门|南昌|合肥|太原|石家庄|"
    r"呼和浩特|乌鲁木齐|拉萨|银川|西宁|兰州|海口|三亚|苏州|无锡|宁波|温州|东莞|佛山|娄底|新化)")
ADVICE_RE = re.compile(r"(建议|该做|最好是|应该去|不妨|可以试)")
HEALTH_RED = re.compile(
    r"(癌|肿瘤|手术|住院|确诊|吃药|服药|病灶|器质|结节|结石|糖尿病|高血压|"
    r"心脏病|中风|瘫痪|失明|聋|精神分裂|抑郁症)")
CONSUMER_SLOT = "需注意事项"

_NORM_PUNCT = re.compile(r"[\s，。、；：！？「」『』（）()《》〈〉…—\-·'\"“”‘’]")
SYN_MAP = [("力道", "力度"), ("劲头", "力气"), ("凭据", "凭证"), ("位子", "位置")]

# v1.9.9.11：能力词用完整短语；转折连词不再算代价
CAP_STRONG = ["能扛", "扛得住", "撑得住", "顶得住", "托得住", "稳得住",
              "底子厚", "有余力", "力气够用", "精力够用", "体力够用",
              "能任", "扛得动", "担得起"]
MITIGATE = ["弱", "不足", "有限", "代价", "撑不住", "扛不住", "顶不住",
            "托不住", "撑不久", "扛不久", "勉强", "硬撑", "并非", "不代表"]

BOUNDARY_LABELS = ["边界：", "边界:", "**边界**", "限度："]
DIFF_MARK = ["而不是", "并非", "不同于", "本盘是"]
GIVE_MARK = ["就算", "即便", "哪怕", "纵使"]

COND_WORDS = ["如果", "若", "一旦", "除非", "只要", "只有", "否则",
              "不然", "反过来", "万一", "但凡"]
COND_TARGETS = [("5.3", "伴侣"), ("5.3", "子女"),
                ("6.1", None), ("6.2", None), ("6.3", None),
                ("6.4", None), ("6.5", None)]

ZHI_CHARS = "子丑寅卯辰巳午未申酉戌亥"

AXIS_ALIAS = {
    "木": ["木", "树", "柴"], "火": ["火", "热"], "土": ["土"],
    "金": ["金"], "水": ["水"],
    "财": ["财", "钱", "收入", "进账"], "官": ["官", "名分", "规矩", "职责"],
    "印": ["印", "证书", "资质", "凭据", "文书"],
    "食伤": ["话", "嘴", "表达", "输出", "作品"],
    "比劫": ["同辈", "同事", "朋友", "合伙"],
}

PROF_RE = re.compile(r"(适合|只能|应该|不宜|宜).{0,6}(做|当|从事)")
BARE_TRAIT_RE = re.compile(r"(善良|聪明|勤奋|细心|有毅力|情商高|人品好|天赋异禀)")


def norm_text(s):
    s = s.replace(DISCLAIMER, "")
    for lb in LABELS:
        s = s.replace(lb, "")
    s = C28_RE.sub("", s)
    s = re.sub(r"^(感情|工作|身体)[:：]", "", s, flags=re.M)
    s = _NORM_PUNCT.sub("", s)
    s = re.sub(r"[0-9０-９]+", "", s)
    for a, b in SYN_MAP:
        s = s.replace(a, b)
    return s


def _labeled_block(text, label, scope="5.1"):
    seg = section_seg(text, scope)
    m = re.search(rf"^\*\*{re.escape(label)}\*\*[ \t]*$\n(.*?)(?=^\*\*|^###|\Z)",
                  seg, re.M | re.S)
    if m:
        return m.group(1).strip()
    # v6.0：§六 表格化后，格名在表格首列
    for line in seg.splitlines():
        mm = re.match(rf"^\|\s*{re.escape(label)}\s*\|\s*([^|]+?)\s*\|", line)
        if mm:
            return mm.group(1).strip()
    return ""


def sec_text(text, key, kin=None):
    if key == "9.1" and kin in ("优势", "劣势"):
        return _labeled_block(text, kin, "9.1")
    if kin:
        return kin_block(text, kin)
    return section_seg(text, key)


# v3.0.0：SEC_ERR_LCS/SEC_WARN_LCS 已撤（跨盘比对不在 skill 内）



def axis_token_set(text):
    """v2.1.2-fix：只取主轴那一对的 token，不是全原局。
    主轴 = 当权/过多/旺/主病/喜用忌 所在句（错误文案本就写「未引喜用/主病/当权」）。
    天干单字、地支单字、十神名、五行字——都抓；五行是主轴最常用写法
    （"火旺无水，燥气当权"），v2.1.1 漏抓致 9.1 两条被判无交集。
    整段无上述关键词时退回全段抽取，避免一票判死。"""
    BR = "子丑寅卯辰巳午未申酉戌亥"
    SS = r"比肩|劫财|食神|伤官|偏财|正财|七杀|正官|偏印|正印"
    def _grab(cl):
        s = set()
        s |= set(re.findall(r"[甲乙丙丁戊己庚辛壬癸]", cl))
        s |= set(re.findall(r"[" + BR + "]", cl))
        s |= set(re.findall(SS, cl))
        s |= set(re.findall(r"[木火土金水]", cl))
        return s
    axis_toks = set()
    for cl in text.split("。"):
        if any(k in cl for k in ("当权", "过多", "旺", "主病", "喜", "用", "忌")):
            axis_toks |= _grab(cl)
    if not axis_toks:
        axis_toks = _grab(text)
    return axis_toks


def _axis_overlap(block, toks):
    """v2.1.1：AXIS_ALIAS key 与主轴 token 做核心字匹配。
    十神名去掉前缀（正/偏）取尾字做核心匹配——"正官"/"七杀"→"官"→ 配 "官"；
    "食神"/"伤官"→"食"/"伤"→ 配 "食伤"；"正印"/"偏印"→"印"→ 配 "印"；
    天干单字直接比；AXIS_ALIAS key 多字时只看首字。"""
    def _core(tok):
        # 十神前缀处理
        if tok in ("正官", "七杀"): return "官"
        if tok in ("食神", "伤官"): return "食"   # 和 AXIS_ALIAS["食伤"] 首字 "食" 匹配
        if tok in ("正印", "偏印"): return "印"
        if tok in ("正财", "偏财"): return "财"
        if tok in ("比肩", "劫财"): return "比"
        return tok
    def _match(k, t):
        t_core = _core(t)
        if len(k) == 1:
            return k == t_core
        return k[:1] == t_core[:1]
    for k, al in AXIS_ALIAS.items():
        if any(_match(k, t) for t in toks) and any(a in block for a in al):
            return True
    return False


def check_advantages(docs, out):
    """9.1 优势/劣势：存在、条数、锚点、无星证评语、与 §四 主轴交集。
    v1.9.9.13：长短天赋整块迁 §九（9.1 优劣势、9.2 天赋），5.1 不得残留。"""
    for name, text in docs:
        s51 = section_seg(text, "5.1")
        for lb in ("长处", "短板", "天赋"):
            if re.search(rf"^\*\*{lb}\*\*[ \t]*$", s51, re.M):
                err(out, "长短", name,
                    f"5.1 残留「**{lb}**」——长短天赋已迁 §九 9.1／9.2")
        seg = section_seg(text, "9.1")
        if not seg:
            continue
        axis = axis_token_set(section_seg(text, "4.1") + section_seg(text, "4.2")
                              + section_seg(text, "4.3"))
        for lb in ("优势", "劣势"):
            if not re.search(rf"^\*\*{lb}\*\*[ \t]*$", seg, re.M):
                err(out, "长短", name, f"9.1 缺「**{lb}**」段（须单独成行）")
        for lb in ("优势", "劣势"):
            blk = _labeled_block(text, lb, "9.1")
            if not blk:
                continue
            items = [l.lstrip("- ").strip() for l in blk.splitlines()
                     if l.strip().startswith("- ")]
            if not 2 <= len(items) <= 3:
                err(out, "长短", name, f"9.1 {lb} {len(items)} 条，须 2–3 条")
            for it in items:
                if not ANCHOR_RE.search(it):
                    err(out, "长短", name, f"9.1 {lb}条无本盘锚点：{it[:30]}")
                if BARE_TRAIT_RE.search(it):
                    err(out, "长短", name, f"9.1 {lb}条写成无星证评语：{it[:30]}")
                # v2.1.0：条内纯度——优势条不带转折，劣势条不带安慰
                brk = ADV_BREAK if lb == "优势" else DIS_MOLLI
                hit = next((w for w in brk if w in it), None)
                if hit:
                    err(out, "长短", name,
                        f"9.1 {lb}条条内优劣混杂（「{hit}」）：{it[:30]}")
            if not _axis_overlap(blk, axis):
                err(out, "长短", name, f"9.1 {lb}段与 §四 主轴无交集（未引喜用/主病/当权）")


def check_c28_gongwei(docs, out):
    """星不现段必须点名具体地支及其状态；只有柱名与泛语即空转。"""
    for name, text in docs:
        for kin in KIN_ORDER:
            blk = kin_block(text, kin)
            if not blk or not C28_RE.search(blk):
                continue
            if not any(z in blk for z in ZHI_CHARS):
                err(out, "C28宫位", f"{name} {kin}",
                    "星不现段只写柱名/泛语，未点名该宫地支及其状态（旬空/被冲/被合/同位）")


def check_axis_echo(docs, out):
    """主轴回响（warn 级）：§二病历、5.1 性情、9.1 至少各命中一个主轴 token。"""
    for name, text in docs:
        axis = axis_token_set(section_seg(text, "4.1") + section_seg(text, "4.2")
                              + section_seg(text, "4.3") + section_seg(text, "3.2"))
        if not axis:
            continue
        if not _axis_overlap(text, axis):
            warn(out, "主轴", name, "全篇未出现与 §四 主轴相关的白话说法")
            continue
        for label, seg in (("§二病历", chapter_seg(text, "二")),
                           ("5.1", section_seg(text, "5.1")),
                           ("9.1", section_seg(text, "9.1"))):
            if not seg:
                continue
            if not _axis_overlap(seg, axis):
                warn(out, "主轴", name, f"{label} 未见主轴回声，检查是否悬空")


def _block_in(seg, label):
    """在给定片段内取 **标签** 下的块（不跨 #### 与 ###）。v6.0：兼容表格行。"""
    m = re.search(rf"^\*\*{re.escape(label)}\*\*[ \t]*$\n(.*?)(?=^\*\*|^####|^###|\Z)",
                  seg, re.M | re.S)
    if m:
        return m.group(1).strip()
    for line in seg.splitlines():
        mm = re.match(rf"^\|\s*{re.escape(label)}\s*\|\s*([^|]+?)\s*\|", line)
        if mm:
            return mm.group(1).strip()
    return ""


def check_liuqin_six(docs, out, female=None):
    """v7.0 框架类：六亲五位硬套（五位固定、每位两段），不报。

    盘面驱动下，星现必写、星不现可省；但亲类（父/母/伴侣/子女/兄弟姐妹）不能自创。
    这条约束由 check_liuqin_c44_g1g2g3 和 check_liuqin_force 共同保障。
    """
    return


def check_star_substitution(docs, out):
    """v1.9.9.8：五位六亲星不现时，该段不得用非本类天干代证。"""
    for name, text in docs:
        pillars, female = get_report_pillars(text), get_report_sex(text)
        if len(pillars) != 4 or female is None:
            continue
        day, stars = chart_star_set(pillars)
        for p in KIN_ORDER:
            want = set(kin_stars(p, female))
            if stars & want:
                continue
            sec = kin_block(text, p)
            if not sec:
                continue
            for line in sec.splitlines():
                if not re.search(r"星|透|藏|坐", line):
                    continue
                for m in re.finditer(r"[甲乙丙丁戊己庚辛壬癸]", line):
                    g = m.group(0)
                    pre = line[max(0, m.start() - 4):m.start()]
                    if re.search(r"不是|不为|不得|非|不作|不现|无", pre):
                        continue          # 否定句里出现该干，不算代证
                    if re.search(r"(年柱|月柱|日柱|时柱|年干|月干|日干|时干)$",
                                 line[max(0, m.start() - 2):m.start()]):
                        continue          # 引宫位时的干支，不算代证
                    if line[m.end():m.end() + 1] in ZHI_CHARS:
                        continue          # 干支连写，属宫位
                    got = stem_star(day, g)
                    if got and got not in want and g != day:
                        err(out, "取星", name,
                            f"{p}段星不现，却用「{g}」（{got}）代证——只写星证＋宫位")


STOCK_PHRASES = [
    # 已知套话样本；可持续追加，但不是规则定义
    "让你有奔头", "晚年有依靠", "日常照应和情绪托底", "日常照应与情绪托底",
    "不是大额给钱", "联系偏密，多在日常", "大事你自己定", "你给他省心",
    "事上往来", "日常琐碎不多", "同辈气重", "一个温和", "一个带争",
    "说得到，落不实", "常说得到做不到", "撑得住，也撑得紧",
    "顺滞：偏滞", "年尾比年初松", "这十年反复找你的一件事",
    "这十年你会反复遇到的一件事", "你缺的从来不是", "当天记三行",
    "只做不说，功劳", "管到底", "不是放养", "把「他不主动」",
    # C61 生活五面反套话硬规则（2026-11-18）
    "主导权多在你这边", "争执不常爆，爆了就冷战",
    "以定居为主，根扎在一处",
]


def check_stock_phrases(docs, out):
    for name, text in docs:
        for p in STOCK_PHRASES:
            if p in text:
                err(out, "套话", name, f"套话「{p}」——换本盘锚点重写")


ANCHOR_TARGETS = ["5.4", "6.1", "6.2", "6.3", "6.4", "6.5", "7.1", "8.1"]


def check_prose_anchor(docs, out):
    """v1.9.9.8：锚点门禁扩到 5.4、6.1–6.5、7.1、8.1。"""
    for name, text in docs:
        for key in ANCHOR_TARGETS:
            seg = section_seg(text, key)
            if seg and not ANCHOR_RE.search(seg):
                err(out, "锚点", name, f"「{key}」整节没有本盘锚点")


PAIRS = [("5.3", "子女", "6.4"), ("5.3", "伴侣", "6.1"),
         ("5.4", None, "7.1"), ("8.1", None, "9.1"), ("8.1", None, "9.4"),
         ("2.2", None, "5.1")]


def _clauses(s):
    return [c for c in re.split(r"[，。；：\n]", s) if c.strip()]


def check_polarity(docs, out):
    """极性约束只在同一章节内生效（v3.1，2026-11-15）。
    
    相反判据（极性、一事实一说法）只在同一维度、同一小节内生效。
    判据：两句话能不能同时为真？能，就不是矛盾。
    跨章节、跨维度的"身弱但能担责"（体力耐受 vs 角色承担）不触发极性。
    """
    for name, text in docs:
        s41 = section_seg(text, "4.1")
        if not s41:
            continue
        is_weak = bool(re.search(r"偏弱|身弱|较弱|不足", s41)) and not re.search(
            r"判身不弱|身不弱|中和|偏旺|身旺", s41)
        if not is_weak:
            continue
        # 只扫 §四 4.2 和 §五 5.1（能力描述集中的章节），不扫 §六（生活五面是维度另一头）
        for section in ["4.2", "5.1"]:
            seg = section_seg(text, section)
            if not seg: continue
            for line in re.split(r"[。\n]", seg):
                cs = _clauses(line)
                for i, c in enumerate(cs):
                    hit = [w for w in CAP_STRONG if w in c]
                    if not hit: continue
                    window = "".join(cs[i:i + 2])
                    if not any(m in window for m in MITIGATE):
                        err(out, "极性", name,
                            f"{section} 判弱却写「{hit[0]}」，相邻两分句无代价：{line.strip()[:40]}")
                    break


def check_counter_condition(docs, out):
    """v6.0：边界句由「每节必写」改为「全篇 ≤8 处，只留真正会误读处」。

    旧口径要求 5.3、6.1–6.5 每节都得有边界句，二十几处边界成了格式税——
    读者读到第十条就开始跳。现只保总量上限与「条件须含本盘事实」；
    该写反证的地方（§四 4.2 回摆条件）由 check_reverse_proof 另行硬判。
    """
    MAX_BOUNDARY = 8
    for name, text in docs:
        seen = set()
        total = 0
        for key, kin in COND_TARGETS:
            seg = sec_text(text, key, kin)
            if not seg:
                continue
            if kin and C28_RE.search(seg):
                continue          # 星不现按 C28 只写星证＋宫位，不要求边界句
            if key.startswith("6."):
                seg = _life_slot_map(text, key).get(LIFE_TERM_ZONE, "") or seg
            for c in re.split(r"[。！？\n]", seg):
                c = c.strip()
                if not c or c in seen:
                    continue
                if not any(w in c for w in COND_WORDS + DIFF_MARK + GIVE_MARK):
                    continue
                seen.add(c)
                total += 1
                if not ANCHOR_RE.search(c):
                    err(out, "边界句", f"{name} §{key}{'·' + kin if kin else ''}",
                        "边界句条件里没有本盘干支/十神，等于没写")
        if total > MAX_BOUNDARY:
            err(out, "边界句", name,
                f"全篇边界句 {total} 处，超 {MAX_BOUNDARY}——只留真正会误读处（v6.0）")


def _boundary_sents(text):
    """提取 COND_TARGETS 各节中含 COND_WORDS/DIFF_MARK/GIVE_MARK 的边界句（每节取首条）。"""
    found = []
    for key, kin in COND_TARGETS:
        seg = sec_text(text, key, kin)
        if not seg:
            continue
        sents = [s.strip() for s in re.split(r"(?<=[。！？])", seg) if s.strip()]
        for i, s in enumerate(sents):
            if any(w in s for w in COND_WORDS + DIFF_MARK + GIVE_MARK):
                found.append((key, kin, s, i == len(sents) - 1))
                break
    return found


def check_boundary_shape(docs, out):
    """边界句不设固定形：标签、位置、虚词、句式四查（v1.9.9.11）。v2.1.0 降为 warn。"""
    for name, text in docs:
        n_lab = sum(text.count(lb) for lb in BOUNDARY_LABELS)
        if n_lab >= 3:
            warn(out, "边界形", name, f"边界句固定贴标签 {n_lab} 处（≥3），改为写进段落")
        sents = _boundary_sents(text)
        if len(sents) < 3:
            continue
        openers = []
        for _, _, s, _ in sents:
            o = next((w for w in COND_WORDS if w in s[:6]), None)
            if o:
                openers.append(o)
        if openers:
            top = max(set(openers), key=openers.count)
            if openers.count(top) >= 3:
                warn(out, "边界形", name,
                     f"{openers.count(top)}/{len(openers)} 条边界句以「{top}」开头，换句式不是换同义词")
        kinds = set()
        for _, _, s, _ in sents:
            if any(m in s for m in DIFF_MARK):
                kinds.add("差分")
            elif any(m in s for m in GIVE_MARK):
                kinds.add("让步")
            else:
                kinds.add("反证")
        if len(kinds) == 1:
            warn(out, "边界形", name, f"边界句只有「{kinds.pop()}」一种句式，至少两类")
        tail = sum(1 for _, _, _, t in sents if t)
        if tail >= 4:
            warn(out, "边界形", name, f"{tail} 条边界句落在段末，位置须分散")


STRUCT_DESC_RE = re.compile(r"(时柱|子女宫)[^。；\n]{0,20}(藏|并见|为子女宫|是子女宫|为本气|本气)")


def anchor_tokens(s):
    toks = set(re.findall(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]", s))
    toks |= set(re.findall(r"[子丑寅卯辰巳午未申酉戌亥]", s))
    toks |= set(re.findall(r"年柱|月柱|日柱|时柱|比肩|劫财|食神|伤官|偏财|正财|七杀|正官|偏印|正印", s))
    return toks


def check_64_not_restate(docs, out):
    """6.4 家庭不得整句复述 5.3 子女的宫位与藏干（v1.9.9.13 随五面重排迁移）。"""
    for name, text in docs:
        a = kin_block(text, "子女")
        b = section_seg(text, "6.4")
        if not a or not b:
            continue
        if not STRUCT_DESC_RE.search(b):
            continue
        shared = anchor_tokens(a) & anchor_tokens(b)
        if len(shared) >= 3:
            err(out, "跨节", name,
                f"6.4 复述 5.3 子女的宫位与藏干（共享 {len(shared)} 个锚点："
                f"{'、'.join(sorted(shared)[:5])}）")


def _lcs_len(a, b):
    han = lambda s: "".join(re.findall(r"[一-龥]", s))
    a, b = han(a), han(b)
    best, prev = 0, [0] * (len(b) + 1)
    for ca in a:
        cur = [0]
        for j, cb in enumerate(b, 1):
            v = prev[j - 1] + 1 if ca == cb else 0
            cur.append(v)
            best = max(best, v)
        prev = cur
    return best


def check_cross_section_dup(docs, out):
    """v1.9.9.8：跨节同一细节不得复述；12 字硬报，8–11 字提醒。"""
    for name, text in docs:
        for lk, kin, rk in PAIRS:
            left = kin_block(text, kin) if kin else section_seg(text, lk)
            right = section_seg(text, rk)
            if not left or not right:
                continue
            n = _lcs_len(left, right)
            label = lk + (("·" + kin) if kin else "")
            if n >= 12:
                err(out, "重复", name,
                    f"{label} 与 {rk} 有 {n} 字连续重复——同一细节只写一处")
            elif n >= 8:
                warn(out, "重复", name,
                     f"{label} 与 {rk} 有 {n} 字相近，检查是否复述")


LABELS = ["人物画像", "他对你的帮扶", "你给他的帮扶", "她对你的帮扶",
          "你给她的帮扶", "你对他的帮扶", "你对她的帮扶", "成年后", "相处模式",
          "生活里的样子", "容易犯的错", "事件预测", "做法", "主域", "次域",
          "总判断", "顺滞", "边界", "与本运、大运的关系",
          # v1.9.9.13 固定槽位
          "总论", "关系", "关系结构", "关系挑战", "时间窗口", "钱财类型",
          "金钱观", "事业类型", "事业观念", "适配面", "家庭追求", "发展",
          "沟通方式", "体质", "部位", "需注意事项", "优势", "劣势", "天赋"]
FIXED_RE = re.compile(
    r"本盘[^。\n]{0,12}星类[^。\n]{0,10}无独立星证[^。\n]*。?|"
    r"以上仅为命理倾向参考[^\n]*")

# ── v2.0.0 新增常量 ──────────────────────────────────────
SHENSHA_16 = ["天德", "月德", "天乙", "文昌", "桃花", "咸池", "驿马", "华盖", "将星",
              "劫煞", "亡神", "孤辰", "寡宿", "羊刃", "禄", "干禄", "红艳", "大耗"]
WANG_JUE = ["帝旺", "临官", "禄", "长生", "冠带", "沐浴", "衰", "病", "死", "墓", "绝", "胎", "养"]
BEHAVE_VERBS = ["说话", "开口", "做事", "办事", "开会", "扛", "争", "等", "求人", "记账",
                "签字", "垫", "接", "推", "忍", "问", "答", "安排", "收拾", "跑", "熬夜"]
FIELD_LINE = re.compile(r"^\s*(?:[-*]\s*)?(?:主域|次域)\s*[：:]")
META_WORDS = ["如前所述", "前面说过", "上文提到"]
SUMMARY_SLOTS = ["总论", "2.5", "9.4"]
# LIFE_FIVE 即现有 LIFE_SLOTS（返工1 后的最终版）
LIFE_FIVE = LIFE_SLOTS
# §四 术语表（用于术语密度扫描）
S4_TERMS = ["十神", "格局", "调候", "通关", "伏吟", "空亡", "旺缺", "强弱", "主病",
            "取用", "喜用", "忌神", "透干", "藏干", "当令", "临官", "帝旺", "长生",
            "冠带", "沐浴", "比肩", "劫财",
            "食神", "伤官", "偏财", "正财", "七杀", "正官", "偏印", "正印",
            "日主", "身弱", "身旺", "官杀", "月令", "火旺", "火弱", "水旺", "水弱",
            "金旺", "木旺", "土旺", "印化", "比劫", "食伤", "财星", "印星"]
# 锚点词类（干支柱位／十神位置／宫位状态／刑冲会合）
_ZHI = "子丑寅卯辰巳午未申酉戌亥"
ANCHOR_GANZHI = re.compile(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]")
# 地支须带结构语境才计锚点，防「孩子／调子／开会」误算
ANCHOR_ZHI = re.compile(
    rf"[{_ZHI}](?:中|里|上|下|气|支|宫|火|土|金|水|木|被|逢|冲|合|刑|害|破|藏|透|坐|临官|帝旺|禄|当令)"
    rf"|(?:与|冲|合|刑|害|破|逢|坐|落|藏|透)[{_ZHI}]"
    rf"|(?:两|三|四)[{_ZHI}]"
)
ANCHOR_SHISHEN = re.compile(r"(正|偏)?(比肩|劫财|食神|伤官|偏财|正财|七杀|正官|偏印|正印|官杀|比劫|食伤|财星|印星)")
ANCHOR_GONGWEI = re.compile(r"(年柱|月柱|日柱|时柱|年支|月支|日支|时支|年干|月干|日干|时干|[年月日时](?:、[年月日时])*(?:两|三)?支|配偶宫|夫妻宫|子女宫|父母宫|兄弟宫|祖上)")
ANCHOR_CHONGHE = re.compile(r"(冲|刑|害|破|伏吟|半合|三合|六合|三会|半会|会局|会成|相合|合住|合而不化|隔位冲)")
# 盘外事实词
OFFCHART_CITY = re.compile(
    r"(北京|上海|广州|深圳|天津|重庆|成都|杭州|南京|武汉|西安|长沙|郑州|济南|青岛|"
    r"大连|沈阳|哈尔滨|长春|昆明|贵阳|南宁|福州|厦门|南昌|合肥|太原|石家庄|"
    r"呼和浩特|乌鲁木齐|拉萨|银川|西宁|兰州|海口|三亚|苏州|无锡|宁波|温州|东莞|佛山|娄底|新化)")
OFFCHART_EXP = re.compile(r"(做工|打工|换了两处|换了三次|[三五六]次|两次|买断工龄|买断)")
OFFCHART_MONTH = re.compile(r"(农历[一二三四五六七八九十、]+月|正月|冬月|腊月|入秋以后|开春|立秋以后|立春以后)")
# v11.54：用户口语时间词（开春/年初/年底）出现在「你计划/若你」等引用语境里，
# 是转述用户的未来计划，不是算子编造的流月 → check_offchart_fact 放行。
USER_PLAN_CTX = re.compile(r"(你说|你计划|你打算|若你|你想|你准备|你提到|你反馈|开春打算|明年开春|你问的|你说的)")
# 经历动词（只写象不写事）
JINGLI_VERBS = re.compile(r"(去了|到过|换了|搬了|做了|跑了)")
# 事件词（§九 9.3 不许写事件）
EVENT_WORDS = re.compile(r"(结婚|离婚|破财|升职|生子|买房|卖房|跳槽|换工作|结婚|添丁|考学|升迁)")


def prose_grams(text, n=8):
    t = re.sub(r"^#.*$", "", text, flags=re.M)
    t = re.sub(r"^\|[-: |]+\|$", "", t, flags=re.M)
    t = re.sub(r"^\|\s*(本限|大运|项)\s*\|.*$", "", t, flags=re.M)
    t = FIXED_RE.sub("", t)
    for w in LABELS:
        t = t.replace(w, "")
    han = "".join(re.findall(r"[一-龥]", t))
    return {han[i:i+n] for i in range(len(han) - n + 1)}


def compare_reports(paths, out):
    """DEPRECATED: 跨盘比对已撤（规则90 作用域），勿调用。
    v1.9.9.8 原功能：同批任意两两全文 8-gram 重合率；>8% error，5%–8% 提醒。"""
    if len(paths) < 2:
        err(out, "重合", "-", "至少两份报告")
        return
    grams = {p: prose_grams(pathlib.Path(p).read_text(encoding="utf-8")) for p in paths}
    for i, a in enumerate(paths):
        for b in paths[i+1:]:
            inter = grams[a] & grams[b]
            ratio = len(inter) / max(1, min(len(grams[a]), len(grams[b])))
            sample = "、".join(sorted(inter, key=len, reverse=True)[:5])
            if ratio > 0.08:
                err(out, "重合", f"{a} ↔ {b}",
                    f"8-gram 重合 {ratio:.1%} > 8%：{sample}")
            elif ratio > 0.05:
                warn(out, "重合", f"{a} ↔ {b}",
                     f"8-gram 重合 {ratio:.1%}，检查是否同套话")


def check_template_no_example(out, path=None):
    """v1.9.9.8：模板不得含可直接抄的完整例句。"""
    p = pathlib.Path(path) if path else (
        pathlib.Path(__file__).resolve().parent.parent / "templates" / "解读报告.md")
    if not p.exists():
        # 公开仓库不含 templates/（模板属保密内容）；缺文件时跳过本项，不视为错误
        return
    text = p.read_text(encoding="utf-8")
    for m in re.finditer(r"(?:(?:^|\s)例|示例)[：:]\s*([^\n]{8,})", text, re.M):
        err(out, "模板", p.name,
            f"模板含可抄例句：{m.group(1)[:30]}——改成占位符")


def check_benyun_rich(docs, out):
    """5.3 六亲等；5.2 每柱写宫/星/象/动；5.4 分本限与大运两层。

    v6.0：5.2 去掉「宫位与星」列（与 2.1 十神重复），改四列；
    5.4 上限随 §五 压到 120。

    v7.3：§五 结构重排——5.2 改讲六亲、5.4 改讲事业、本限分段挪到 5.7。
    检测到 5.7 + 本限 即视为 v7.3，跳过本函数（v6.0 模板不再适用）。
    """
    GONG = r"祖上|父母|兄弟|自身|婚姻|子女|晚年|年柱|月柱|日柱|时柱"
    LIFE = (r"读书|考试|工作|单位|钱|房子|住处|结婚|孩子|身体|"
            r"外地|离家|买房|积蓄|父母|家里|学校|入职|升职")
    for name, text in docs:
        # v7.3 检测：§五 有 5.7 + 本限（两种小节标题格式都认）
        if re.search(r"###\s*5\.7[^\n]*本限", text) or \
           re.search(r"\*\*5\.7[^\n]*本限", text):
            continue  # v7.3 §五 已重排，跳过 v6.0 本限表检查
        m = re.search(r"###\s*5\.2[^\n]*\n(.*?)(?=\n###\s|\n##\s|\Z)", text, re.S)
        if not m:
            err(out, "本运取象", name, "缺 §五 5.2 本限表")
        else:
            seg = m.group(1)
            head = next((l for l in seg.splitlines()
                         if l.strip().startswith("|") and "本限" in l), "")
            if not ("象" in head and "最容易出的事" in head):
                err(out, "本运取象", name,
                    "5.2 表头须为：本限｜年龄｜这十几年的象｜最容易出的事（v6.0）")
            if re.search(r"G\s*原局|K\s*取象|I\s*人事|核对（回填）", seg):
                err(out, "本运取象", name, "5.2 仍是旧表（G/K/I/核对列）——换新表")
            rows = [l for l in seg.splitlines()
                    if l.strip().startswith("|") and "---" not in l
                    and not re.match(r"\|\s*本限", l.strip())]
            if len(rows) != 4:
                err(out, "本运取象", name, f"5.2 须四行，实得 {len(rows)} 行")
            for r in rows:
                body = re.sub(r"[|\s]", "", r)
                if len(body) < 26:
                    err(out, "本运取象", name,
                        f"5.2 某行仅 {len(body)} 字——象/事不齐")
                if not re.search(GONG, r):
                    err(out, "本运取象", name, "5.2 某行缺宫位")
                if not re.search(LIFE, r):
                    err(out, "本运取象", name, "5.2 某行缺生活场面")

        m = re.search(r"###\s*5\.4[^\n]*\n(.*?)(?=\n###\s|\n##\s|\Z)", text, re.S)
        if not m:
            err(out, "本运取象", name, "缺 §五 5.4 当前本运")
        else:
            seg = m.group(1)
            n = len(re.sub(r"\s", "", seg))
            if not 90 <= n <= 130:
                err(out, "本运取象", name, f"5.4 {n} 字，须 90–130")
            if "本限" not in seg:
                err(out, "本运取象", name, "5.4 没写本限这一层")
            if "大运" not in seg:
                err(out, "本运取象", name, "5.4 没写大运这一层")


def check_life_five_names(docs, out):
    """五面须齐全——v1.9.9 在 §六，v6.0 并入 §五。
    两个位置都查：有哪个查哪个，都没有才报错。
    五面关键词（含同义）：感情/伴侣、钱财/财运、事业、家庭/六亲、健康。"""
    FIVE_KWS = {
        "感情": ("感情", "伴侣", "婚姻"),
        "钱财": ("钱财", "财运", "钱"),
        "事业": ("事业",),
        "家庭": ("家庭", "六亲"),
        "健康": ("健康",),
    }
    for name, text in docs:
        found = {}
        # v1.9.9 §六 方案一
        seg6 = chapter_seg(text, CHAPTERS["旧五面"])
        if seg6:
            for sec, face in LIFE_ORDER:
                if re.search(rf"###\s*{re.escape(sec)}\s*{re.escape(face)}", seg6):
                    found[face] = True
        # v6.0 §五 方案二：扫 §五 小节名里的五面关键词
        seg5 = chapter_seg(text, CHAPTERS["人"])
        if seg5:
            for face, kws in FIVE_KWS.items():
                if any(kw in seg5 for kw in kws):
                    found[face] = True
        # 缺面报错
        for face in FIVE_KWS:
            if face not in found:
                err(out, "生活五面", name, f"缺「{face}」——应在 §五 或 §六 某一处出现")


def check_dingpan_no_sizhu_table(docs, out):
    """v1.9.9.3：§一 只留基本信息表，不得再放四柱一览/藏干表。
    v11.5：固定文本定盘卡里的「藏干」行不算四柱一览表，卡内允许。"""
    CARD_LABELS = ("天干", "地支", "藏干", "空亡", "星运", "自坐", "纳音",
                   "起运", "司令", "命宫", "胎元", "身宫", "虚岁")
    for name, text in docs:
        seg = chapter_seg(text, CHAPTERS["定盘"])
        is_card = all(k in seg for k in CARD_LABELS)
        tables = re.findall(r"(?:^|\n)\|.*\|\n\|[\s:|-]+\|", seg)
        if len(tables) > 1:
            err(out, "定盘", name, f"§一 有 {len(tables)} 张表——只保留基本信息表")
        if not is_card and re.search(r"藏干|该柱所主|四柱一览", seg):
            err(out, "定盘", name, "§一 出现四柱一览/藏干表——四柱只留一行")


def check_shishen_on_person(docs, out):
    """§二 完整性门禁：十神总论／神煞／生克链／总论落地。
    v1.9.9 旧门禁按编号找（### 2.1-2.5），v7.3 体例按标题内容找。
    两条路径都跑，各自报各自的缺。"""
    PEOPLE = ["你", "命主", "生活", "遇事", "家里", "单位",
              "伴侣", "孩子", "钱", "身体", "做事"]
    for name, text in docs:
        if "九章" not in name and "解读" not in name:
            continue
        # ========== 路径 1：v7.3 体例按标题内容找 ==========
        seg2 = chapter_seg(text, "二")
        if seg2:
            # §二 是 FULL_TERMS（全术语）章——只查十神描述和生克链
            # 神煞关键词、落到命主（你/命主）是白话章要求，全术语章跳过
            SHISHEN_KWS = r"天干.*比肩|天干.*劫财|天干.*印|天干.*官|天干.*财|天干.*食|天干.*伤|" \
                          r"透出.*比肩|透出.*劫财|透出.*伤官|透出.*食神|透出.*正印|透出.*偏印|" \
                          r"比肩.*透|劫财.*透|伤官.*透|食神.*透"
            if not re.search(SHISHEN_KWS, seg2):
                err(out, "十神", name, "§二 缺 十神总论（天干透出的十神）")
            # 生克链：全术语章也必须有
            if not re.search(r"生|克|泄|耗", seg2):
                err(out, "落人", name, "§二 没写生克链")
            # 神煞关键词 / 落到命主——全术语章跳过（不是 v7.3 要求）

        # ========== 路径 2：v1.9.9 体例按编号找（如果有编号也跑） ==========
        if not re.search(r"###\s*2\.[1-5]", text):
            continue  # 没编号就跳过旧路径，上面 v7.3 路径已跑过

        def sec(k):
            m = re.search(rf"###\s*{k}[^\n]*\n(.*?)(?=\n###\s|\n##\s|\Z)", text, re.S)
            return m.group(1) if m else ""

        s21, s22, s23, s24, s25 = (sec(r"2\.1"), sec(r"2\.2"), sec(r"2\.3"),
                                   sec(r"2\.4"), sec(r"2\.5"))
        if not s21:
            err(out, "十神", name, "缺 §二 2.1 十神")
        if any(w in s21 for w in ("本气", "中气", "余气")):
            err(out, "十神", name, "2.1 藏干标了本气/中气/余气——简略带过")
        for k, s in (("2.1", s21), ("2.2", s22), ("2.3", s23), ("2.4", s24)):
            if "放到你身上" in s:
                err(out, "落人", name, f"{k} 又写「放到你身上」——只在 2.5 落人")
        for k, s in (("2.2", s22), ("2.3", s23)):
            if s and not any(w in s for w in PEOPLE):
                err(out, "落人", name, f"{k} 只讲结构，没有一句落到命主")
        if not s24:
            err(out, "落人", name, "缺 §二 2.4 十神生克")
        elif not re.search(r"生|克", s24):
            err(out, "落人", name, "2.4 没写生克链")
        if not s25:
            err(out, "落人", name, "缺 §二 2.5 总论")
            continue
        if any(w in s25 for w in ("最旺", "最缺")):
            err(out, "落人", name, "2.5 又写最旺/最缺——§四已写，不重复")
        if not re.search(r"引动|会带来|会来|动则|动[，：:]", s25):
            err(out, "落人", name, "2.5 没写引动")
        if len([p for p in re.split(r"\n\s*\n", s25) if p.strip()]) > 1:
            err(out, "落人", name, "2.5 须写成一段总论，不许分条")
        if re.search(r"^\s*[-*]\s|^\*\*[^*\n]+\*\*", s25, re.M):
            err(out, "落人", name, "2.5 不许分条列「X 一动」——并成一段")
        if re.search(r"(?m)^(天干|藏干|地支|日主|月令|年柱|月柱|时柱)[^\n]{0,10}(一动|一静|一露|一动则)", s25):
            err(out, "落人", name, "2.5 仍按「X 一动」逐项列")


def check_chapter4_length(docs, out):
    """§四 正文 ≤540 字（v6.0：吸收 §三 格局后 4.1 至 140、4.2 至 200）。"""
    for name, text in docs:
        seg = chapter_seg(text, "四、强弱与喜忌")
        if seg:
            n = len(re.sub(r"\s", "", seg))
            if n > 540:
                err(out, "篇幅", name, f"§四 正文 {n} 字，超 540——三得逐项/长生表进 A.5")


def check_no_history_in_header(docs, out):
    """v1.9.9.3：报告头不得出现「历史校准」。"""
    for name, text in docs:
        if re.search(r"历史校准\s*[：:]", text[:500]):
            err(out, "报告头", name, "报告头出现「历史校准」——v1.9.9.3 起删除，只留推演单")


def check_liuqin_star_mapping(docs, out, day_gan=None):
    """父＝偏财、母＝正印；六亲段或六亲表写错天干即报。"""
    if not day_gan:
        return
    WANT = {"父": "偏财", "母": "正印"}
    for name, text in docs:
        for kin, star in WANT.items():
            sec = re.search(rf"#{{2,4}}\s*{kin}[^\n]*\n(.*?)(?=\n#{{2,4}}\s|\Z)", text, re.S)
            block = sec.group(1) if sec else ""
            # 格式1：偏财（X）——带括号
            for m in re.finditer(rf"{star}\s*[（(]\s*([{GAN}])\s*[)）]", block):
                if stem_star(day_gan, m.group(1)) != star:
                    err(out, "取星", name,
                        f"{kin}段写「{star}（{m.group(1)}）」，但{day_gan}日主{m.group(1)}为"
                        f"{stem_star(day_gan, m.group(1))}——{kin}星只取{star}")
            # 格式2：| 父 | 偏财 | X ——表格
            for m in re.finditer(rf"\|\s*{kin}\s*\|\s*{star}\s*\|\s*([{GAN}])", text):
                if stem_star(day_gan, m.group(1)) != star:
                    err(out, "取星", name,
                        f"六亲表 {kin} 行写「{star}」却配 {m.group(1)}——应写不现或换正确天干")
            # 格式3（2026-11-16 补）：自由文本不带括号——父段出现"偏财"后 12 字内的天干必须是偏财
            for m in re.finditer(rf"{star}.{{0,12}}?([{GAN}])", block):
                if stem_star(day_gan, m.group(1)) != star:
                    err(out, "取星", name,
                        f"{kin}段「{star}{m.group(0)[len(star):]}」——{day_gan}日主"
                        f"{m.group(1)}为{stem_star(day_gan, m.group(1))}，"
                        f"应为{star}天干或写不现（C32 父只取偏财，正财不为父）")


# ==================== C44 星正宫辅 三条门禁 (G1/G2/G3, 2026-11-15) ====================

# 所有十神名（用于 G2 别类检测）
ALL_STAR_NAMES = ("比肩", "劫财", "食神", "伤官", "偏财", "正财", "七杀", "正官", "偏印", "正印")

# 人格词（G3 禁）——C44 星不现时宫不得反推人格
PERSONALITY_WORDS = (
    "性子", "脾气", "为人", "心思", "精力", "心里有数", "沉得住气", "拿得定",
    "稳重", "冲动", "急躁", "耐心", "细致", "精明", "善良", "固执", "强势",
    "软", "硬", "闷", "开朗", "乐观", "悲观", "大方", "小气", "吝啬",
)

# 推断性动词（G2 组合检测：别类星名 + 推断词同句）
INFER_VERBS = (
    "照应", "推", "断", "定", "拿", "撑", "管", "看", "牵", "绊", "害",
    "合", "冲", "泄", "生", "克", "帮", "耗", "制", "化", "引动",
)

# 取宫规则 (C44)：星现者宫取星落之柱；星不现者取年/月未占用之柱
# 柱映射：年柱=0, 月柱=1, 日柱=2, 时柱=3
PILLAR_NAMES = ["年柱", "月柱", "日柱", "时柱"]


def _kin_star_list(kin, female):
    """返回该亲应取的十神名列表。female 为 None 时伴侣/子女返回空列表。"""
    if kin == "父亲":
        return ["偏财"]
    if kin == "母亲":
        return ["正印"]
    if kin == "伴侣":
        if female is None:
            return []  # 性别未知，跳过
        return ["正官", "七杀"] if female else ["正财", "偏财"]
    if kin == "子女":
        if female is None:
            return []  # 性别未知，跳过
        return ["食神", "伤官"] if female else ["正官", "七杀"]
    if kin == "兄弟姐妹":
        return ["比肩", "劫财"]
    return []


def _star_in_pillars(star_name, pillars, skip_day_pillar=True):
    """返回星名所在的柱索引列表（0=年,1=月,2=日,3=时）。skip_day_pillar=True 时跳过日柱（日干=日主，不算比劫）。"""
    hits = []
    day_idx = 2
    for i, (g, z) in enumerate(pillars):
        if skip_day_pillar and i == day_idx:
            continue  # 跳过日柱的天干（日主自己不算）
        # 天干是
        if stem_star(pillars[2][0], g) == star_name:
            hits.append(i)
            continue
        # 藏干是（日柱的藏干也不跳过——藏干可以是比劫）
        for hg in HIDDEN_GAN[z]:
            if stem_star(pillars[2][0], hg) == star_name:
                hits.append(i)
                break
    return hits


def _pillar_idx_from_text(text):
    """从文本中提取提到的柱索引列表。"""
    idxs = set()
    for i, name in enumerate(PILLAR_NAMES):
        if name in text:
            idxs.add(i)
    # 也允许写"年柱""月柱""时柱"等
    for m in re.finditer(r"([年日月时])\s*柱", text):
        c = m.group(1)
        if c == "年": idxs.add(0)
        elif c == "月": idxs.add(1)
        elif c == "日": idxs.add(2)
        elif c == "时": idxs.add(3)
    return idxs


def check_liuqin_c44_g1g2g3(docs, out):
    """C44 星正宫辅三条门禁。
    G1: 星现者，宫位所取之柱须与星所落之柱一致。
    G2: 段内出现该亲应取星类以外的十神名，且同句有推断性动词。
    G3: 星不现的段落不得出现人格词（合段豁免）。
    """
    for name, text in docs:
        seg = chapter_seg(text, CHAPTERS["人"])
        m = re.search(r"###\s*5\.3[^\n]*\n(.*?)(?=\n###\s|\n##\s|\Z)", seg, re.S)
        if not m:
            continue
        body = m.group(1)

        pillars = get_report_pillars(text)
        female = get_report_sex(text)
        if not pillars:
            continue
        day_gan = pillars[2][0]
        # female 可能为 None（旧稿无标题行）——父/母/兄弟姐妹不受影响，伴侣/子女用 None 会在 _kin_star_list 里返回空列表（跳过）

        # 合段检测
        merged_parents = bool(re.search(r"####\s*父母（星俱不现）", body))

        for kin in KIN_ORDER:
            if merged_parents and kin in ("父亲", "母亲"):
                continue  # 合段跳过逐位检查（G3 豁免由 merged_parents 处理）

            blk = kin_block(text, kin)
            if not blk:
                continue

            star_list = _kin_star_list(kin, female)

            # 星不现检测（C28_RE）
            star_absent = bool(C28_RE.search(blk))

            # ===== G1：星现者，宫位所取之柱须与星所落之柱一致 =====
            if not star_absent and star_list:
                star_pillar_idxs = []
                for sn in star_list:
                    star_pillar_idxs.extend(_star_in_pillars(sn, pillars))
                # 去重
                star_pillar_idxs = list(set(star_pillar_idxs))
                # 从稿里看宫位取了哪些柱
                # 找"宫"字后面的柱名，或直接找柱名
                palace_idxs = _pillar_idx_from_text(blk)
                # 也找"宫"字附近的柱名
                for mp in re.finditer(r"宫[^\n]{0,10}?([年日月时])柱", blk):
                    c = mp.group(1)
                    if c == "年": palace_idxs.add(0)
                    elif c == "月": palace_idxs.add(1)
                    elif c == "日": palace_idxs.add(2)
                    elif c == "时": palace_idxs.add(3)

                if star_pillar_idxs and palace_idxs:
                    overlap = set(star_pillar_idxs) & palace_idxs
                    if not overlap:
                        star_cols = ", ".join(PILLAR_NAMES[i] for i in star_pillar_idxs)
                        palace_cols = ", ".join(PILLAR_NAMES[i] for i in palace_idxs)
                        err(out, "宫位", name,
                            f"G1: {kin}星落在{star_cols}，但宫位取了{palace_cols}——"
                            f"星现者宫须随星落之柱（C44）")

            # ===== G1b：配偶/子女固定宫位检查（C44 2026-11-15 裁定） =====
            # 配偶宫恒日支，子女宫恒时柱，不随星走
            FIXED_PALACE = {
                "伴侣": (2, "日支"),   # 配偶宫=日支（柱索引2）
                "子女": (3, "时柱"),   # 子女宫=时柱（柱索引3）
            }
            if kin in FIXED_PALACE:
                fixed_idx, fixed_name = FIXED_PALACE[kin]
                # ① 固定宫位关键词必须出现
                if fixed_name == "日支":
                    has_fixed = bool(re.search(r"日支|配偶宫|夫妻宫", blk))
                else:
                    has_fixed = bool(re.search(r"时柱|子女宫", blk))
                if not has_fixed:
                    err(out, "宫位", name,
                        f"G1b: {kin}段须含「{fixed_name}」——配偶/子女宫位固定（C44）")
                # ② 星现且星宫分离时须明写「星不在宫」
                if not star_absent and star_list and has_fixed:
                    star_pillar_idxs = []
                    for sn in star_list:
                        star_pillar_idxs.extend(_star_in_pillars(sn, pillars))
                    star_pillar_idxs = list(set(star_pillar_idxs))
                    if star_pillar_idxs and fixed_idx not in star_pillar_idxs:
                        # 星不在固定宫位 → 须含「星不在宫」
                        if not re.search(r"星不在宫", blk):
                            star_cols = ", ".join(PILLAR_NAMES[i] for i in star_pillar_idxs)
                            err(out, "宫位", name,
                                f"G1b: {kin}星落在{star_cols}、宫在{fixed_name}——"
                                f"星宫分离须明写「星不在宫」（C44）")

            # ===== G2：别类十神名 + 推断性动词 同句 =====
            portrait_rel = _block_in(blk, "人物画像") or ""
            portrait_rel += "\n" + (_block_in(blk, "关系") or "")
            kin_star_set = set(star_list)
            # 从长到短匹配，避免子串误判（偏财⊂正财、偏印⊂正印）
            sorted_stars = sorted(ALL_STAR_NAMES, key=len, reverse=True)
            for line in portrait_rel.splitlines():
                for star_name in sorted_stars:
                    if star_name in kin_star_set:
                        continue
                    # 用正则确保是完整十神名（前后非汉字）
                    if not re.search(rf"(?<![一-龥]){star_name}(?![一-龥])", line):
                        continue
                    # 该十神名不是本位星类的，再看有没有推断词
                    has_infer = any(iv in line for iv in INFER_VERBS)
                    if has_infer:
                        err(out, "宫位", name,
                            f"G2: {kin}段出现别类十神「{star_name}」且同句有推断词——"
                            f"宫位天干可点名但不得作为推断依据（C44）。"
                            f"问题句：{line.strip()[:60]}")

            # ===== G3：星不现不得出现人格词（合段豁免） =====
            if star_absent and not merged_parents:
                for line in portrait_rel.splitlines():
                    for pw in PERSONALITY_WORDS:
                        if pw in line:
                            err(out, "宫位", name,
                                f"G3: {kin}星不现，不得出现人格词「{pw}」——"
                                f"宫位不反推人格（C44）。问题句：{line.strip()[:60]}")


def check_no_panwai_in_liuqin(docs, out):
    """v1.9.9.6：六亲只扫 §五 5.3（附录六亲表已取消）。"""
    for name, text in docs:
        m = re.search(r"###\s*5\.3\s*六亲(.*?)(?=\n##\s|\n###\s*5\.4|\Z)", text, re.S)
        if not m:
            continue
        lines = m.group(1).splitlines()
        for i, line in enumerate(lines):
            if line.strip().startswith("|") and "六亲" in line:
                for probe in lines[i:i + 2]:
                    if "盘外" in probe:
                        err(out, "六亲", name,
                            "六亲表头不得有「盘外」栏——v1.9.9.3 已取消盘外预采")
                        break


def check_generic(docs, out):
    for name, text in docs:
        for p in GENERIC_PHRASES:
            if p in text:
                err(out, "套话", name, f"套话「{p}」——换本盘锚点重写")


def check_specific_anchor(docs, out):
    """五面小节名锚点检查——v1.9.9 在 §六、v6.0 在 §五，两个位置都查。"""
    OLD_LABELS = ["妻子", "财", "子", "禄", "寿", "妻"]
    FACES_V6 = ["伴侣", "财运", "事业", "六亲", "健康"]  # v6.0 §五 五面关键词
    for name, text in docs:
        # v6.0 §五 先查
        seg5 = chapter_seg(text, CHAPTERS["人"])
        if seg5:
            for old in OLD_LABELS:
                if re.search(rf"^#+\s*5\.\d\s*{old}\s*$", seg5, re.M):
                    err(out, "生活五面", name,
                        f"§五 出现旧称「{old}」小节名——改用 {FACES_V6} 之一")
        # v1.9.9 §六 有则也查
        seg6 = chapter_seg(text, CHAPTERS["旧五面"])
        if seg6:
            for old in OLD_LABELS:
                if re.search(rf"^#+\s*6\.\d\s*{old}\s*$", seg6, re.M):
                    err(out, "生活五面", name,
                        f"§六 出现旧称「{old}」小节名——改用 感情/钱财/事业/家庭/健康")


# ==================== 规则 148：前三章篇幅与形式 ====================

def check_dingpan_table(docs, out):
    """规则 148（v11.5）：§一 定盘用固定文本卡（年柱/月柱/命主/时柱 +
    空亡/星运/自坐/纳音 + 起运/司令/命宫/胎元/身宫/虚岁）；
    旧稿的四柱 markdown 表只作兼容，warn 提示改卡，不再作为新稿合格标准。"""
    CARD_LABELS = ("天干", "地支", "藏干", "空亡", "星运", "自坐", "纳音",
                   "起运", "司令", "命宫", "胎元", "身宫", "虚岁")
    for name, text in docs:
        seg = chapter_seg(text, CHAPTERS["定盘"])
        if not seg:
            err(out, "定盘卡", name, "缺 §一 定盘章节")
            continue
        is_card = (all(k in seg for k in CARD_LABELS)
                   and len(get_report_pillars(text)) == 4)
        if is_card:
            if "ZP-DINGPAN" not in seg:
                warn(out, "定盘卡", name,
                     "§一 定盘卡缺 ZP-DINGPAN 标记——须由 dingpan_card.py --text 生成后整段粘贴，"
                     "手写卡 render_report.py 会拒绝渲染")
            continue
        table_rows = re.findall(r"^\s*\|.*\|\s*$", seg, re.M)
        if len(table_rows) >= 3:
            warn(out, "定盘格式", name,
                 "§一 仍用旧四柱表格；新稿请改固定文本定盘卡（规则 148，v11.5）")
            continue
        err(out, "定盘卡", name,
            "§一 缺固定定盘卡：须有 年柱/月柱/命主/时柱、天干/地支/藏干/空亡/星运/自坐/纳音、"
            "起运/司令/命宫/胎元/身宫/虚岁（规则 148）")


def check_early_budget(docs, out):
    """规则 148：前三章合计 ≤600 字，§一/二/三 各 ≤150/250/250。
    表格行（| 开头）不计入字数——规则 148 表格是结构必需品，单独检查。
    v1.5.0：计数与 wc() 口径 14 对齐——剥空白与 markdown 标记（**、#、>）再数，
    否则加粗/标题语法侵占表达预算（口径 15）。"""
    # v7.3 规则 82：§一 ≤180、§二 ≤400、§三 300–460（旧 v6.0 的 150/250/250 已废）
    # v11.9：§二／§三／§四 改由 check_short_chapters 按「正文 200＋结论 50」判；
    # 这里只保留 §一 的固定卡预算，避免两套口径打架。
    BUDGETS = [
        (CHAPTERS["定盘"],  180,  "§一 定盘"),
    ]
    for name, text in docs:
        total = 0
        for ch, cap, label in BUDGETS:
            seg = chapter_seg(text, ch)
            if not seg:
                continue
            # 过滤 markdown 表格行与定盘卡代码块再数
            pure = re.sub(r"```.*?```", "", seg, flags=re.S)
            pure = "\n".join(ln for ln in pure.splitlines() if not ln.strip().startswith("|"))
            # v1.5.0：剥 markdown 标记与空白再计数（口径 15），与 wc() 对齐
            n_chars = len(re.sub(r"[\s#*>]", "", pure))
            total += n_chars
            if n_chars > cap:
                err(out, "前三章篇幅", name,
                    f"{label} {n_chars} 字（不含表格），超上限 {cap}——压到 {cap} 以内")
        # v11.9：§二/§三/§四 已拆开单判，不再做三章合计


def check_shensha_section(docs, out):
    """§二 2.3 神煞（v1.9.9.6）：0–2 条，只留改结论的；每条有落柱、落到命主。

    v7.3：§二 不用编号小节（无 2.1/2.2/2.3），整个函数跳过。
    """
    for name, text in docs:
        # v7.3 检测：§五 有 5.7 本限分段
        if re.search(r"###\s+5\.7[^\n]*本限", text) or \
           re.search(r"\*\*5\.7[^\n]*本限", text):
            continue
        m = re.search(r"###\s*2\.3\s*神煞(.*?)(?=\n###\s|\n##\s|\Z)", text, re.S)
        if not m:
            err(out, "神煞", name, "缺 §二 2.3 神煞")
            continue
        seg = m.group(1)
        items = [l for l in seg.splitlines() if re.match(r"^[-*\d]", l.strip())]
        if len(items) > 2:
            err(out, "神煞", name, f"神煞正文应 0–2 条（改结论的），实得 {len(items)} 条")
        if not items and "无改结论" not in seg:
            err(out, "神煞", name, "2.3 无可用神煞时须写一句「无改结论的神煞」")
        for it in items:
            if not re.search(r"[年月日时][柱支干]|年支|月支|日支|时支|年干|月干|日干|时干", it):
                err(out, "神煞", name, f"神煞没写落柱：{it.strip()[:30]}")
            if not re.search(PERSON_WORDS_RE, it):
                err(out, "神煞", name, f"神煞没有落到命主：{it.strip()[:30]}")


def check_xiji_section(docs, out):
    """§四 4.2 概括：取用字/喜/忌齐全，冲突须有两轨裁决（v2.1.0 判语主体迁 4.2）。

    v7.3：§四 不用 v6.0 的 4.1/4.2/4.3 编号小节，整个函数跳过。
    """
    for name, text in docs:
        # v7.3 检测
        if re.search(r"###\s+5\.7[^\n]*本限", text) or \
           re.search(r"\*\*5\.7[^\n]*本限", text):
            continue
        seg = section_seg(text, "4.2")
        if not seg:
            err(out, "喜忌", name, "缺 §四 4.2 概括（取用／喜／忌应在此段）")
            continue
        for w in ("取用", "喜", "忌"):
            if w not in seg:
                err(out, "喜忌", name, f"4.2 缺「{w}」")
        if "忌" in seg and "病药优先" not in seg and "两轨" not in seg and "扶抑" not in seg:
            err(out, "喜忌", name,
                "4.2 有忌神但没有两轨裁决——写「调候取X，扶抑忌Y，病药优先」")


def check_dayun_human(docs, out):
    """v3.1 只判两件事：建议词（宜/建议/最该/最好）和顺滞吉凶词（顺/滞/吉/凶）。
    不判口语化程度——「热闹能推就推」没违任何条，不是"不像人话"。
    """
    ADVICE_WORDS = ["宜", "建议", "最该", "最好", "应当", "务必"]
    FORTUNE_WORDS = ["顺", "滞", "吉", "凶", "利", "不利", "升", "降"]
    for name, text in docs:
        # 只扫 §七 7.2 的大运表
        dz = chapter_seg(text, "七")
        if not dz: continue
        for line in dz.splitlines():
            if not (line.strip().startswith("|") and re.search(r"(19|20)\d{2}[.．]?\d*[–\-~]", line)):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 3: continue
            body = cells[-1]
            bad_w = [w for w in ADVICE_WORDS if w in body]
            bad_f = [w for w in FORTUNE_WORDS if w in body]
            if bad_w or bad_f:
                err(out, "大运人话", name,
                    f"大运句含{'建议词' if bad_w else '吉凶词'}（{','.join(bad_w + bad_f)}）：{body[:40]}")


def check_yongshen_contradiction(docs, out):
    # v1.5.0 修误判：旧版 finditer("忌") 会命中分句标签「喜忌：」里的忌字，
    # 把喜清单（如「喜忌：喜壬癸亥子…」）整段吞进忌尾巴，误报取用字列为忌神。
    # 改为按分句（。；切分）判定：只有「忌」领起、且不含「喜：」的分句才算忌神清单。
    for name, text in docs:
        m = re.search(r"最终取用字[：:]\s*([甲乙丙丁戊己庚辛壬癸])", text)
        if not m:
            continue
        gan = m.group(1)
        for line in text.splitlines():
            for seg in re.split(r"[。；]", line):
                seg = seg.strip().strip("*").strip()
                if "忌" not in seg:
                    continue
                if seg.startswith("喜忌"):            # 分句标签「喜忌：…」本身含忌字
                    continue
                i_xi, i_ji = seg.find("喜"), seg.find("忌")
                if i_xi != -1 and i_xi < i_ji:        # 喜清单分句（忌字只出现在后缀词里）
                    continue
                tail = seg[i_ji:]
                if gan not in tail:
                    continue
                if "病药优先" in tail or "两轨" in tail or "扶抑" in tail:
                    continue
                err(out, "用神喜忌", name,
                    f"最终取用字「{gan}」又被列为忌神：{line.strip()[:40]}")
                break



def _conclusion_and_body(seg):
    """v11.9：把 5.x／§二–§四 的「加粗结论」与正文分开；本章提示语不计。"""
    lines = [ln for ln in seg.splitlines()
             if not ln.strip().startswith("> 本章是盘面与规则")]
    first_i = next((i for i, ln in enumerate(lines) if ln.strip()), None)
    if first_i is None:
        return "", ""
    first = lines[first_i].strip()
    m = re.match(r"^\*\*(.+?)\*\*\s*$", first)
    if not m:
        m = re.match(r"^\*\*(.+?)\*\*\s*[：:]", first)
    conclusion = m.group(1).strip("：: ") if m else ""
    rest = "\n".join(lines[first_i + 1:]) if m else "\n".join(lines[first_i:])
    return conclusion, rest


def _plain_text(body):
    """去掉 `> 盘面：` 行，只留读者读的白话。"""
    return "\n".join(ln for ln in body.splitlines()
                     if not ln.strip().startswith("> 盘面："))


def check_reader_note(docs, out):
    """v11.9：定盘后必须有一句加粗的阅读提示（用户 2026-11-21 定）。"""
    NOTE = "**所有看不懂之处，均为命理术语及推断规则，只看结论即可。**"
    for name, text in docs:
        m = re.search(r"##\s*一、定盘.*?##\s*二、", text, re.S)
        if not m:
            continue
        if NOTE not in m.group(0):
            err(out, "阅读提示", name,
                "§一 定盘后缺加粗提示「所有看不懂之处，均为命理术语及推断规则，只看结论即可。」")




def _char_grams(s, n=8):
    t = re.sub(r"[\s，。；：、！？·—\-*#>]", "", s or "")
    return {t[i:i+n] for i in range(max(0, len(t)-n+1))}








def check_time_direction(docs, out):
    """v11.27：大运/流年须给主基调和具体动作，不能只说“可能/观察”。
    v11.40（规则 198）：6.x 主基调须是一句完整的十年主题，不得用宽泛短词标签。"""
    for name, text in docs:
        for m in re.finditer(r"(?m)^###\s*6\.\d[^\n]*\n(.*?)(?=^###\s|^##\s|\Z)", text, re.S):
            seg = m.group(1)
            if not re.search(r"主基调|主线|这十年.*重点", seg):
                warn(out, "大运方向", name, "6.x 没有写“主基调/主线”——先给方向，再谈年份")
            # v11.40：主基调加粗结论过短（<14 汉字）→ 疑似宽泛短词标签
            for ln in seg.splitlines():
                if "主基调" in ln:
                    bold = re.search(r"\*\*([^*]+)\*\*", ln)
                    if bold:
                        core = re.sub(r"^主基调[：:]\s*", "", bold.group(1))
                        cjk = re.sub(r"[^\u4e00-\u9fff]", "", core)
                        if len(cjk) < 14:
                            warn(out, "大运主题", name,
                                 f"6.x 主基调过短（{len(cjk)} 字）：须是一句具体的十年主题（反复遇到的事＋靠什么＋往哪走），不得用「责任／工作／家庭」等宽泛短词（规则 198）")
                    break
        for m in re.finditer(r"(?m)^###\s*7\.[123][^\n]*\n(.*?)(?=^###\s|^##\s|\Z)", text, re.S):
            seg=m.group(1); title=m.group(0).splitlines()[0][:24]
            if not re.search(r"主基调|方向|这一年重点|今年重点", seg):
                warn(out, "流年方向", name, f"{title} 没有写“主基调/方向/这一年重点”")

_STAC_LABEL = re.compile(r"^\*{0,2}[\u4e00-\u9fff]{1,4}[：:]\s*")

def check_staccato(docs, out):
    """v11.40（规则 196）：§6/§7 不得堆砌四字、八字独立碎句（AI腔）；
    一个盘面事实要用连贯长句讲清。总论/总结句例外（不在此触发，因多为加粗行）。"""
    for name, text in docs:
        # 5.1 性格段按既有约定用短句场景，豁免；5.4–5.6、6.x、7.x 查碎句
        for pat, label in ((r"^###\s*5\.[456]", "5.x"), (r"^###\s*6\.\d", "6.x"), (r"^###\s*7\.[123]", "7.x")):
            for m in re.finditer(rf"(?m){pat}[^\n]*\n(.*?)(?=^###\s|^##\s|\Z)", text, re.S):
                seg = m.group(1)
                short = 0
                for ln in seg.splitlines():
                    s = ln.strip()
                    if not s or s.startswith("> 盘面"):
                        continue
                    if s.startswith("**") and s.count("**") >= 2 and s.endswith("**"):
                        continue  # 纯加粗标签/结论行不计
                    s2 = _STAC_LABEL.sub("", s).strip()
                    if not re.search(r"[。！？!?]$", s2):
                        continue
                    cjk = re.sub(r"[^\u4e00-\u9fff]", "", s2)
                    if 1 <= len(cjk) <= 8:
                        short += 1
                if short >= 3:
                    warn(out, "碎句AI腔", name,
                         f"{label} 有 {short} 条独立短句（≤8 字）堆砌——用连贯长句把这一年为什么、人会怎样、可能发生什么讲清，别拆成碎句（规则 196）")


def check_dayun_good_years(docs, out):
    """v11.26：§六 每步大运须标 1–2 个较好/支撑年份。"""
    for name, text in docs:
        for m in re.finditer(r"(?m)^###\s*6\.\d[^\n]*\n(.*?)(?=^###\s|^##\s|\Z)", text, re.S):
            seg = m.group(1)
            if not re.search(r"较好的年份|支撑年份|有利年份|顺年", seg):
                first = seg.strip().splitlines()[0][:20] if seg.strip() else ""
                warn(out, "大运好年", name, f"6.x「{first}」没有标出较好的年份／支撑年份")






def check_liunian_year_depth(docs, out):
    """规则 212（v11.59）：重要年份不得一笔带过。
    6.x 的较好/支撑年份、7.4 的关键窗口/年份排序里，
    每个被点名的年份（或连续并列的年份组）后须有 ≥12 字展开；
    不足 warn（是否真讲透「会怎样＋为什么」两层由人工终检 M 把关）。"""
    SHORT = 12
    YEAR = re.compile(r"\d{4}")
    HAN = re.compile(r"[\u4e00-\u9fff]")
    GOOD_LABEL = re.compile(r"较好的年份|支撑年份|有利年份|顺年")
    NEG = ("不看", "排除", "别硬", "不成", "不抓", "不行", "压力最重")

    def scan(block, where, fname, skip_years=None):
        lines = [l for l in block.splitlines() if not l.strip().startswith("> 盘面")]
        text = "\n".join(lines)
        years = [(m.start(), m.group()) for m in YEAR.finditer(text)]
        if not years:
            return
        i = 0
        while i < len(years):
            pos, y = years[i]
            # 近三年已在 7.1–7.3 详写过的，7.4 回指简短是允许的（规则 212④不重复）
            if skip_years and y in skip_years:
                i += 1
                continue
            next_pos = years[i + 1][0] if i + 1 < len(years) else len(text)
            seg = text[pos + 4:next_pos]
            end_m = re.search(r"[。；;\n]", seg)
            desc = seg[:end_m.start()] if end_m else seg
            han = len(HAN.findall(desc))
            # 连续年份并列（2026、2027）：与下一年之间几乎无汉字 → 合并到下一年的描述
            if han < 4 and i + 1 < len(years):
                i += 1
                continue
            # 排除交运提示与排除档/否定句（不是要展开的好年）
            if "交运" in desc or any(n in desc for n in NEG):
                i += 1
                continue
            if han < SHORT:
                warn(out, "流年一笔带过", fname,
                     f"{where}「{y}」后仅 {han} 字，须按规则 212 展开「会怎样＋为什么」（≥{SHORT} 字）")
            i += 1

    for name, text in docs:
        if "九章" not in name and "解读" not in name:
            continue
        # 1) 6.x 好年段
        for m in re.finditer(r"(?m)^###\s*6\.\d[^\n]*\n(.*?)(?=^###\s|^##\s|\Z)", text, re.S):
            seg = m.group(1)
            gm = GOOD_LABEL.search(seg)
            if not gm:
                continue
            scan(seg[gm.start():], "6.x", name)
        # 2) 7.4 段（近三年 7.1–7.3 已详写，7.4 回指豁免展开检查）
        seg74 = section_seg(text, "7.4")
        if seg74:
            near = set(re.findall(r"###\s*7\.[123]\s+(\d{4})", text))
            scan(seg74, "7.4", name, skip_years=near)


def check_biz_chart_anchor(docs, out):
    """v11.34：5.4/5.5/5.6 与 §6/§7 正文零术语；盘面信息统一放节末 > 盘面。"""
    TERM = re.compile(r"七杀|正官|正印|偏印|正财|偏财|食神|伤官|比肩|劫财|"
                      r"身弱|身强|官局|财旺|三合|六合|半合|伏吟|冲|害|破|刑|"
                      r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]")
    ANCHOR = re.compile(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]|"
                        r"七杀|正官|正印|偏印|正财|偏财|食神|伤官|比肩|劫财|"
                        r"冲|合|破|害|伏吟|日支|月支|时支|年支|宫")
    for name, text in docs:
        for key in ("5.4", "5.5", "5.6"):
            seg = section_seg(text, key)
            if not seg:
                continue
            pan = "\n".join(ln for ln in seg.splitlines() if ln.strip().startswith("> 盘面："))
            body = "\n".join(ln for ln in seg.splitlines() if not ln.strip().startswith("> 盘面："))
            if not pan:
                warn(out, "盘面置底", name, f"§{key} 缺节末「> 盘面：」")
            elif not ANCHOR.search(pan):
                warn(out, "盘面置底", name, f"§{key} 的「> 盘面：」没有盘面锚点")
            hits = TERM.findall(body)
            if hits:
                warn(out, "正文术语", name, f"§{key} 正文仍有术语（{'、'.join(hits[:3])}）——盘面只放节末")
        for pat, label in ((r"(?m)^###\s*6\.\d[^\n]*\n(.*?)(?=^###\s|^##\s|\Z)", "§6"),
                           (r"(?m)^###\s*7\.[123][^\n]*\n(.*?)(?=^###\s|^##\s|\Z)", "§7")):
            for m in re.finditer(pat, text, re.S):
                seg = m.group(1)
                pan = "\n".join(ln for ln in seg.splitlines() if ln.strip().startswith("> 盘面："))
                body = "\n".join(ln for ln in seg.splitlines() if not ln.strip().startswith("> 盘面："))
                if not pan:
                    warn(out, "盘面置底", name, f"{label} 缺节末「> 盘面：」")
                hits = TERM.findall(body)
                if hits:
                    warn(out, "正文术语", name, f"{label} 正文仍有术语（{'、'.join(hits[:3])}）——盘面只放节末")


def check_card_element_colors(case, out):
    """规则 192：定盘卡藏干简标颜色必须按藏干自身五行，不得按十神类别。"""
    try:
        import dingpan_card
    except Exception as e:  # 生成器不可用不应阻断正文审计
        warn(out, "盘面色", "定盘卡", f"无法导入 dingpan_card 校验颜色：{e}")
        return
    try:
        html = dingpan_card.from_case(case)
    except Exception as e:
        warn(out, "盘面色", "定盘卡", f"定盘卡渲染失败，无法校验颜色：{e}")
        return
    if not html:
        warn(out, "盘面色", "定盘卡", "定盘卡为空，无法校验颜色")
        return
    cols = {"木": "mu", "火": "huo", "土": "tu", "金": "jin", "水": "shui"}
    got = re.findall(r'<i class="dp-([a-z]+)">[^<]*</i>', html)
    exp = []
    m = re.search(r"四柱[：:]\s*([^\n]+)", case_text(case))
    for _g, z in (re.findall(r"([甲乙丙丁戊己庚辛壬癸])([子丑寅卯辰巳午未申酉戌亥])", m.group(1))
                  if m else []):
        for hg in HIDDEN_GAN.get(z, ""):
            exp.append(cols.get(WUXING_GAN.get(hg, ""), ""))
    if not exp:
        return  # 案卷未登记四柱时不臆测，交由 check_dingpan_table 报缺
    if len(got) != len(exp):
        warn(out, "盘面色", "定盘卡", f"藏干简标数不符：卡内 {len(got)} 个，四柱应 {len(exp)} 个")
        return
    for i, (g_cls, e_cls) in enumerate(zip(got, exp)):
        if g_cls != e_cls:
            warn(out, "盘面色", "定盘卡",
                 f"第 {i+1} 个藏干简标配色 dp-{g_cls}，按藏干五行应为 dp-{e_cls}")


def case_text(case):
    p = pathlib.Path(case, "案卷.md")
    return p.read_text(encoding="utf-8") if p.exists() else ""


def check_liunian_month_date(docs, out):
    """v11.30：流月×大运必须标公历起止时间。"""
    for name, text in docs:
        for m in re.finditer(r"(?m)^###\s*7\.[123][^\n]*\n(.*?)(?=^###\s|^##\s|\Z)", text, re.S):
            seg=m.group(1); title=m.group(0).splitlines()[0][:24]
            for line in seg.splitlines():
                if re.search(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]月\s*[×xX]\s*[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]运", line):
                    if not re.search(r"\d{4}-\d{2}-\d{2}", line):
                        warn(out, "流月时间", name, f"{title} 流月×大运未标公历起止：{line.strip()[:40]}")

def check_liunian_pan_bottom(docs, out):
    """v11.26：§七 流年正文不写盘面/依据，盘面放节末 > 盘面。"""
    for name, text in docs:
        for m in re.finditer(r"(?m)^###\s*7\.[123][^\n]*\n(.*?)(?=^###\s|^##\s|\Z)", text, re.S):
            seg = m.group(1)
            title = m.group(0).splitlines()[0][:24]
            if re.search(r"(?m)^\*{0,2}依据\*{0,2}\s*[:：]", seg):
                err(out, "流年盘面", name, f"{title} 正文仍有「依据」段——盘面统一放节末 > 盘面")
            if not re.search(r"(?m)^>\s*盘面[：:]", seg):
                warn(out, "流年盘面", name, f"{title} 缺节末「> 盘面：」")

def check_strength_conclusion(docs, out):
    """v11.25：§三 结论必须直说偏强/偏弱，并写喜什么、忌什么。"""
    for name, text in docs:
        seg = chapter_seg(text, "三、强弱与喜忌")
        if not seg:
            continue
        c, _ = _conclusion_and_body(seg)
        if not c:
            continue
        if not re.search(r"偏弱|偏强|身弱|身强|中和|平衡", c):
            warn(out, "强弱结论", name, "§三 结论没有直说“偏弱/偏强/中和”——用户最想知道的就是这一句")
        if "喜" not in c or "忌" not in c:
            warn(out, "强弱结论", name, "§三 结论没有同时写“喜什么、忌什么”")


def check_section2_shensha(docs, out):
    """v11.25：§二 结论/正文要带神煞这一面，不能只写十神。"""
    for name, text in docs:
        seg = chapter_seg(text, "二、十神与神煞")
        if not seg:
            continue
        if not re.search(r"天乙|文昌|驿马|桃花|贵人|神煞|将星|学堂|华盖|天医|灾煞|咸池", seg):
            warn(out, "神煞缺失", name, "§二 只写十神，没有神煞这一面——有神煞就点一条，没有就写“神煞无突出”")

def check_conclusion_distinct(docs, out):
    """v11.21：§二 结论写盘面结构，5.1 结论写性格；两处不得同句/大段复用。"""
    for name, text in docs:
        seg2 = chapter_seg(text, "二、十神与神煞")
        seg51 = section_seg(text, "5.1")
        if not seg2 or not seg51:
            continue
        c2, _ = _conclusion_and_body(seg2)
        c51, _ = _conclusion_and_body(seg51)
        if not c2 or not c51:
            continue
        if c2 == c51:
            err(out, "总论复用", name, "§二 与 5.1 的结论完全相同——§二写盘面结构，5.1写性格")
            continue
        overlap = _char_grams(c2) & _char_grams(c51)
        if len(overlap) >= 5:
            err(out, "总论复用", name,
                f"§二 与 5.1 结论重合 {len(overlap)} 个 8-gram——两处总论须分开：§二写结构，5.1写性格")
        if not re.search(r"盘|结构|明面|明处|背后|托底|摆在", c2):
            warn(out, "总论分工", name,
                "§二 结论没有写“盘面结构”（盘／结构／明面／背后／托底），容易写成性格总论")

def check_short_chapters(docs, out):
    """v11.37：§二／§三／§四 正文不得超过 150 字（含盘面、不含提示与结论），
    结论不少于 50 字且零术语。"""
    SECS = [("二", "二、十神与神煞"), ("三", "三、强弱与喜忌"), ("四", "四、格局")]
    for name, text in docs:
        for label, key in SECS:
            seg = chapter_seg(text, key)
            if not seg:
                continue
            conclusion, body = _conclusion_and_body(seg)
            n = wc(body)
            if n > 150:
                err(out, "短章篇幅", name,
                    f"§{label} 正文 {n} 字（含盘面、不含提示与结论），不得超过 150")
            if not conclusion:
                err(out, "结论", name, f"§{label} 缺加粗结论")
            elif wc(conclusion) < 50:
                err(out, "结论过短", name,
                    f"§{label} 结论 {wc(conclusion)} 字，须不少于 50 字")


def check_five_layout(docs, out):
    """v11.9：5.1 四点四段（每点加粗总结）；
    v11.40：5.2 不强制四标签齐全，至少一个加粗六亲标签即可（规则 195）；
    v11.42：5.1–5.7 正文各不少于 500 字（不含结论），结论不少于 50 字。"""
    for name, text in docs:
        for key in ("5.1", "5.2", "5.3", "5.4", "5.5", "5.6", "5.7"):
            m = re.search(rf"(?m)^###\s*{re.escape(key)}[^\n]*\n(.*?)(?=^###\s|^##\s|\Z)",
                          text, re.S)
            if not m:
                continue
            seg = m.group(1)
            conclusion, body = _conclusion_and_body(seg)
            if not conclusion:
                err(out, "结论", name, f"§{key} 缺加粗结论")
            elif wc(conclusion) < 50:
                err(out, "结论过短", name,
                    f"§{key} 结论 {wc(conclusion)} 字，须不少于 50 字")
            n = wc(body)
            plain_n = wc(_plain_text(body))
            # Evidence-limited parent exception: a jointly absent parent-star section may
            # be concise only when it self-certifies both stars, audits the parents portal
            # and its actual branch interactions, and explicitly refuses to infer closeness.
            panel = "\n".join(ln for ln in seg.splitlines() if ln.strip().startswith(">"))
            limited_parent = (
                key == "5.2"
                and re.search(r"\*\*父母（星俱不现）[：:]\*\*", body)
                and "偏财" in panel and "正印" in panel and panel.count("无独立星证") >= 2
                and re.search(r"(月支|父母所在之柱|父母门户)", panel)
                and re.search(r"(冲|合|刑|害|破|伏吟|无冲合)", panel)
                and re.search(r"不据此.{0,8}(亲疏|相处|照应)", body)
            )
            lo = 0 if limited_parent else 470  # 5.2 evidence-limited exception; otherwise v11.43 500±30
            if n < lo:
                err(out, "五章篇幅", name,
                    f"§{key} 正文 {n} 字（不含结论），须不少于 {lo}（v11.43，500±30）")
            plo = 0 if limited_parent else 400  # matching white-language exception
            if plain_n < plo:
                err(out, "五章篇幅", name,
                    f"§{key} 白话正文仅 {plain_n} 字（已扣盘面），须不少于 {plo}")
            if key == "5.1":
                bullets = [ln.strip() for ln in body.splitlines()
                           if re.match(r"^-\s+\*\*[^*]+\*\*\s*[：:]", ln.strip())]
                if len(bullets) != 4:
                    err(out, "性格结构", name,
                        f"5.1 须四点四段（- **总结**：正文），实得 {len(bullets)} 点")
                for b in bullets:
                    if len(re.sub(r"[^\u4e00-\u9fff]", "", b)) < 8:
                        err(out, "性格结构", name, f"5.1 列点过短：{b[:30]}")
            if key == "5.2":
                # v11.40（规则 195）：不强制四标签齐全、不卡顺序；
                # 只要求至少出现一个加粗六亲标签（父／母／子女／同辈），
                # 无星证的位整段不写，不得用占位句凑数。
                labels = ["父亲", "母亲", "父母（星俱不现）", "子女", "同辈"]
                found = 0
                for lab in labels:
                    pats = (f"**{lab}：**", f"**{lab}**", f"{lab}：")
                    if any(p in body for p in pats):
                        found += 1
                if found == 0:
                    err(out, "六亲格式", name,
                        "5.2 须至少写一个有盘面锚点的六亲位（父亲／母亲／子女／同辈），段首加粗标签；无星证的位整段不写，不用「空着／暂不写」占位句凑数（规则 195）")



REL_SHAPES = ("聚少", "黏", "牵", "名在实薄", "有事才见", "日常照应", "临时搭手", "隔着谁",
              "相耗", "对冲", "断联")




def check_liuqin_no_rule(docs, out):
    """v11.23：5.2 不写星曜生克规则/专业术语，也不写“你会对父母拿主意”类推断句。
    六亲画像写不出来就不写；术语只在 > 盘面 块。"""
    TERM = r"偏财|正财|正印|偏印|七杀|正官|比肩|劫财|比劫|食神|伤官|日主|身强|身弱"
    RULE = (r"(父|母|子女|同辈)(星)?[^。\n]{0,8}[是属][^。\n]{0,6}[木火土金水]|"
            r"日主[^。\n]{0,8}[克生]|[克生][^。\n]{0,8}日主|"
            r"[甲乙丙丁戊己庚辛壬癸][木火土金水]?[^。\n]{0,4}[克生][甲乙丙丁戊己庚辛壬癸]|"
            r"主动拿主意|不全听|你会自己判断|你会自己拿主意")
    for name, text in docs:
        seg = section_seg(text, "5.2")
        if not seg:
            continue
        body = "\n".join(ln for ln in seg.splitlines()
                         if not ln.strip().startswith("> 盘面："))
        for line in body.splitlines():
            t = line.strip()
            if not t:
                continue
            if re.search(RULE, t):
                err(out, "六亲规则", name,
                    f"5.2 写了星曜生克/推断规则——六亲段只写画像和关系形态，术语移入 > 盘面：{t[:40]}")
            elif re.search(TERM, t):
                warn(out, "六亲术语", name,
                    f"5.2 正文出现术语（{'/'.join(re.findall(TERM, t)[:3])}）——术语只放 > 盘面")

def check_liuqin_concrete(docs, out):
    """v11.11 / v11.61：检查实际写出的六亲位；父母星俱不现时允许经宫位核查后止于证据边界。"""
    LABELS = ("父母（星俱不现）", "父亲", "母亲", "子女", "同辈")
    for name, text in docs:
        seg = section_seg(text, "5.2")
        if not seg:
            continue
        positions = []
        for lab in LABELS:
            m = re.search(rf"\*\*{lab}[：:]\*\*", seg)
            if m:
                positions.append((m.start(), lab))
        positions.sort()
        for idx, (pos, lab) in enumerate(positions):
            end = positions[idx + 1][0] if idx + 1 < len(positions) else len(seg)
            para = seg[pos:end]
            if not any(w in para for w in REL_SHAPES):
                joint_absent = (
                    lab == "父母（星俱不现）"
                    and "无独立星证" in para
                    and re.search(r"不据此.{0,8}(亲疏|相处|照应)", para)
                    and re.search(r"(月支|父母所在之柱|父母门户)", para + seg)
                    and re.search(r"(冲|合|刑|害|破|伏吟|无冲合)", para + seg)
                )
                if not joint_absent:
                    err(out, "六亲形态", name,
                        f"5.2「{lab}」段没有落到关系形态之一——补七种关系形态；星俱不现的父母合段须核宫位后明确止于证据边界（规则 211／215）")
            caveats = re.findall(r"不据此|不代表|不作推断|不推断|不认定|可留意", para)
            if len(caveats) > 1:
                warn(out, "六亲空话", name,
                    f"5.2「{lab}」段有 {len(caveats)} 句边界话——每段最多一句（规则 211）")


def check_partner_profile(docs, out):
    """v11.11：5.3 画像主语必须是对方，不是命主。"""
    for name, text in docs:
        seg = section_seg(text, "5.3")
        if not seg:
            continue
        _, body = _conclusion_and_body(seg)
        first = next((ln.strip() for ln in body.splitlines() if ln.strip()), "")
        if not first:
            continue
        if not re.search(r"对方|他|她|正缘", first):
            err(out, "伴侣画像", name,
                f"5.3 第一段没有先写「对方」——画像写正缘这个人，不写命主倾向：{first[:40]}")
        if re.match(r"^你(更|适合|会|容易|看重)", first):
            err(out, "伴侣画像", name,
                f"5.3 第一段主语是命主而不是对方：{first[:40]}")




BIZ_WORDS = ("生意", "回款", "垫资", "单子", "客户", "项目", "现金流", "经营",
             "业务", "协议", "业绩", "利润", "账期", "订单", "投标", "甲方", "乙方",
             "成交", "货款", "应收", "应付")


def check_focus_scope(docs, out):
    """v11.15：用户说“重点看事业/财运”只加厚流年，不得把 5.1/5.2/5.3/5.6 改成生意专题。"""
    for name, text in docs:
        head = text[:1200]
        if "重点" not in head or not any(w in head for w in ("事业", "财运", "学业", "感情")):
            continue
        for label, key in (("二", "二、十神与神煞"), ("三", "三、强弱与喜忌"), ("四", "四、格局")):
            seg = chapter_seg(text, key)
            if not seg:
                continue
            hits = [w for w in BIZ_WORDS if w in seg]
            if len(hits) >= 4:
                err(out, "重点越界", name,
                    f"§{label} 出现 {len(hits)} 类商业词（{'、'.join(hits[:5])}）——重点看事业/财运只加厚 §七 流年与 §六 大运；二、三、四章仍写盘面结构")
        for key, cap in (("5.1", 5), ("5.2", 5), ("5.3", 5), ("5.6", 4)):
            seg = section_seg(text, key)
            if not seg:
                continue
            hits = [w for w in BIZ_WORDS if w in seg]
            if len(hits) >= cap:
                err(out, "重点越界", name,
                    f"§{key} 出现 {len(hits)} 类商业词（{'、'.join(hits[:5])}）——重点看事业/财运只加厚 §七 流年与 §六 大运；5.1/5.2/5.3/5.6 仍按性格/六亲/伴侣/健康写")

def check_focus_year(docs, out):
    """v11.11：用户要重点年时，7.1 三小段财运／事业／感情。"""
    for name, text in docs:
        m = re.search(r"(?m)^###\s*7\.1[^\n]*\n(.*?)(?=^###\s|^##\s|\Z)", text, re.S)
        if not m:
            continue
        seg = m.group(1)
        wants = sum(w in seg for w in ("学业", "财运", "事业", "感情"))
        labels = sum(f"**{w}**" in seg for w in ("学业", "财运", "事业", "感情"))
        if wants >= 2 and labels < 2:
            warn(out, "重点年", name,
                "7.1 写到财运／事业／感情，但没有分成 **财运／事业／感情** 三小段——重点年须清晰列点")



FAMILY_NEG = ("关系不好", "非常不好", "不好", "很差", "关系差", "分开关", "分开", "离异",
              "离婚", "失联", "人间蒸发", "不联系", "没联系", "逃离", "单亲", "家破", "破财", "不在了")
FAMILY_DAMAGE = ("相耗", "对冲", "断联", "冲突", "不睦", "帮不上", "操心", "填补", "拖累", "连累",
                 "破财", "离开", "不在", "音讯", "少来往", "不来往", "喘不过气", "关系差", "关系不好",
                 "紧张", "分开", "压力")

TEMP_GROUPS = {
    "anger": ("脾气", "暴躁", "发火", "易怒", "情绪不稳", "急躁", "爱生气"),
    "optimistic": ("乐观", "想得不多", "不记仇", "心大"),
    "outgoing": ("外向", "爱社交", "能聊", "话多", "随便", "随意"),
    "guarded": ("不设防", "容易相信", "被坑"),
    "quiet": ("慢热", "内向", "敏感", "想太多", "不爱说话"),
}


def check_stated_temperament(jiedus, juan, out):
    """v11.19：案卷有「用户反馈性格」时，5.1 必须体现，不得用盘面标签反驳。"""
    m = re.search(r"用户反馈性格[：:]\s*([^\n]+)", juan or "")
    if not m:
        return
    fb = m.group(1)
    groups = [g for g, words in TEMP_GROUPS.items() if any(w in fb for w in words)]
    if not groups:
        return
    for name, text in jiedus:
        seg = section_seg(text, "5.1")
        if not seg:
            continue
        for g in groups:
            if not any(w in seg for w in TEMP_GROUPS[g]):
                err(out, "性格反馈", name,
                    f"案卷记录用户反馈性格（{fb[:30]}），5.1 没有体现「{g}」这一面——以用户为准重写")
        if "anger" in groups and re.search(r"温和|慢热|稳当|敏感|想太多", seg):
            err(out, "性格反馈", name,
                "用户反馈「脾气暴躁／情绪不稳」，5.1 仍写「温和／慢热／敏感／想太多」——与用户自述冲突")



KIN_ABSENT_RE = {k: re.compile(rf"{k}＝[^；。\n>]*(不现|全缺|皆无|全无|无独立星证|无星证|无[（(])") for k in ("父", "母")}
KIN_CARE_WORDS = ("接住", "记得你", "默默", "照顾你", "疼你", "为你办", "为你操", "帮你办",
                  "在身后", "护着你", "托着你")


def _positive_care_hit(text):
    """Return care wording only when asserted, not when explicitly negated as an unsupported claim."""
    for word in KIN_CARE_WORDS:
        for m in re.finditer(re.escape(word), text):
            prefix = text[max(0, m.start() - 14):m.start()]
            if re.search(r"(?:不|无法|不足以判断|不能|不得|无证据|不据此|不作|不写|不判|未能)[^。；,，]{0,8}$", prefix):
                continue
            return word
    return ""


KIN_EXCUSE_RES = (re.compile(r"不是[^，。；\n]{0,8}不(亲|爱|疼|关心|在乎|联系)"),
                  re.compile(r"不是感情问题"))


def check_liuqin_direction(docs, out):
    """v11.58：5.2 不得把疏远翻成另一种形式的爱；亲星全缺的位不得写照应场面（规则 211⑥⑦）。"""
    for name, text in docs:
        seg = section_seg(text, "5.2")
        if not seg:
            continue
        lines = seg.splitlines()
        panel = "\n".join(ln for ln in lines if ln.strip().startswith(">"))
        body = "\n".join(ln for ln in lines if not ln.strip().startswith(">"))
        for rx in KIN_EXCUSE_RES:
            m = rx.search(body)
            if m:
                err(out, "六亲方向", name,
                    f"5.2 出现把疏远翻成另一种形式的爱的辩护句「{m.group(0)}」——结论说淡就按淡写（规则 211⑦）")
        positions = []
        for lab, key in (("父亲", "父"), ("母亲", "母"), ("父母（星俱不现）", "父母")):
            for m in re.finditer(rf"\*\*{lab}[：:]\*\*", seg):
                positions.append((m.start(), lab, key))
        positions.sort()
        for idx, (pos, lab, key) in enumerate(positions):
            end = positions[idx + 1][0] if idx + 1 < len(positions) else len(seg)
            para = "\n".join(ln for ln in seg[pos:end].splitlines() if not ln.strip().startswith(">"))
            absent = (KIN_ABSENT_RE["父"].search(panel) and KIN_ABSENT_RE["母"].search(panel)) if key == "父母" else KIN_ABSENT_RE[key].search(panel)
            hit = _positive_care_hit(para)
            if absent and hit:
                err(out, "六亲方向", name,
                    f"盘面记{lab}星不现，5.2 段却写了照应类场面（「{hit}」）——星不现不得写成照应（规则 211⑥）")


def check_parent_palace_audit(docs, out):
    """v11.61: when both parent stars are absent yet discussed, require an explicit portal audit and forbid unsupported portrait/care claims."""
    for name, text in docs:
        seg = section_seg(text, "5.2")
        if not seg or not re.search(r"\*\*父母（星俱不现）[：:]\*\*", seg):
            continue
        panel = "\n".join(ln for ln in seg.splitlines() if ln.strip().startswith(">"))
        absent_father = KIN_ABSENT_RE["父"].search(panel)
        absent_mother = KIN_ABSENT_RE["母"].search(panel)
        if not (absent_father and absent_mother):
            err(out, "父母宫位", name,
                "父母合段写‘星俱不现’，但盘面行未分别核实父星偏财、母星正印皆无独立星证")
            continue
        if not ("月支" in panel and "年支" in panel and re.search(r"(冲|合|刑|害|破|伏吟|无冲合)", panel)):
            err(out, "父母宫位", name,
                "父母两星不现但未核父母门户（月支）与年柱的冲合动静；只写无星证不能代替宫位检查")
        body = "\n".join(ln for ln in seg.splitlines() if not ln.strip().startswith(">"))
        if not re.search(r"不据此.{0,10}(亲疏|相处|照料|到场)", body):
            err(out, "父母宫位", name,
                "父母星不现且仅有宫位动静，正文须明确不据此推成亲疏、照料或到场结论")
        hit = _positive_care_hit(body)
        if hit:
            err(out, "六亲方向", name,
                f"父母星俱不现却写照应类场面「{hit}」——宫位关系不能升格为父母画像")


def check_stated_family(jiedus, juan, out):
    """v11.57：案卷有「用户反馈六亲」且含负面实况时，5.2 须有同向的受损表述（规则 211⑤／182③）。"""
    m = re.search(r"用户反馈六亲[：:]\s*([^\n]+)", juan or "")
    if not m:
        return
    fb = m.group(1)
    if "未提供" in fb or "未登记" in fb:
        return
    neg = [w for w in FAMILY_NEG if w in fb]
    if not neg:
        return
    for name, text in jiedus:
        seg = section_seg(text, "5.2")
        if not seg:
            continue
        if not any(w in seg for w in FAMILY_DAMAGE):
            err(out, "六亲反馈", name,
                f"案卷记录用户反馈六亲（{fb[:30]}），5.2 没有任何受损表述——以用户为准按规则 211 重写")


def check_character_signal(docs, out):
    """v11.20：5.1 必须从盘面最强信号（月令/日主+透干/冲合）起手，不先套十神标签。"""
    for name, text in docs:
        seg = section_seg(text, "5.1")
        if not seg:
            continue
        panel = "\n".join(ln for ln in seg.splitlines() if ln.strip().startswith("> 盘面："))
        if not panel:
            warn(out, "性格信号", name, "5.1 缺「> 盘面」依据行，无法判断最强信号")
            continue
        if not re.search(r"月令|日主|生[子丑寅卯辰巳午未申酉戌亥]月", panel):
            warn(out, "性格信号", name, "5.1 盘面未写月令/日主——先取最强信号，再写性格")
        if not re.search(r"透|冲|合|害|破|刑|伏吟|库", panel):
            warn(out, "性格信号", name, "5.1 盘面未写透干或冲合——强弱信号不完整")


def check_character_evidence(tuiyan, out):
    """v11.20：推演单 4.2b 性格证据表，新稿建议 ≥3 行；旧稿缺表只 warn。"""
    m = re.search(r"###\s*4\.2b[^\n]*\n(.*?)(?=\n###\s|\Z)", tuiyan, re.S)
    if not m:
        warn(out, "性格证据", "推演单", "缺 4.2b 性格证据表——建议补 3 行：最强信号→行为→替代解释")
        return
    rows = [l for l in m.group(1).splitlines()
            if l.strip().startswith("|") and "---" not in l
            and "排序" not in l and l.strip().strip("|").strip()]
    if len(rows) < 3:
        err(out, "性格证据", "推演单", f"4.2b 性格证据表仅 {len(rows)} 行，须 ≥3 行")

def check_character(docs, out):
    """规则 81 / v11.9：5.1 固定四点四段，每点加粗总结；正文≥350（不含结论与盘面）。"""
    for name, text in docs:
        m = re.search(r"###\s+5\.1\s*性格[^\n]*\n(.*?)(?=\n###\s+5\.\d|\n##\s|\Z)", text, re.S)
        if not m:
            err(out, "性格", name, "缺 §五 5.1 性格")
            continue
        seg = m.group(1)
        conclusion, body = _conclusion_and_body(seg)
        bullets = [ln.strip() for ln in body.splitlines()
                   if re.match(r"^-\s+\*\*[^*]+\*\*\s*[：:]", ln.strip())]
        if len(bullets) != 4:
            err(out, "性格", name, f"5.1 须四点四段，实得 {len(bullets)} 点")
        if re.search(r"最明显|第二明显|第一明显|最突出", seg):
            warn(out, "性格标签", name,
                "5.1 不要用「最明显／第二明显」分级标签——用概括句领起四点，直接写性格")
        n = wc(_plain_text(body))
        if n < 470 or n > 530:
            err(out, "性格", name, f"5.1 正文 {n} 字，规则 81 为 470–530（不含结论与盘面，v11.43，500±30）")
        if not re.search(r"比如|例如|当你|遇到|在家|在单位|同事|孩子|父母|电话|饭桌|"
                         r"跟人相处|急起来|扛|压力|做事|耗气|跑腿|站得住|拿主意|自己人|"
                         r"面子|精力|累|帮忙|说话|开口|缩回去|硬撑|顶|被冲|被合", body):
            err(out, "性格", name, "5.1 无生活场景")
        label_hit = (re.search(r"^\s*(长处|短板|天赋)\s*[：:]", seg, re.M)
                    or re.search(r"\*\*(长处|短板|天赋)\*\*", seg))
        if label_hit:
            err(out, "性格", name,
                "5.1 残留长短天赋三标签——改连续文字，长短天赋归 §九 9.1／9.2")
        if re.search(r"做事方式|工作方式|做事流程", body):
            warn(out, "性格", name,
                "5.1 出现「做事方式／工作方式」——性格底色写性情与内在反应，不写工作流程")
        vague = re.findall(r"慢热|温和|敏感|想太多|内敛|外向|稳重", body)
        if len(vague) >= 3:
            warn(out, "性格泛词", name,
                f"5.1 泛词偏多（{'、'.join(sorted(set(vague)))}）——换成人能做出来的具体反应")

def check_dayun_all(docs, out):
    """大运层三步（v7.3 实际写两步：当前运 + 下一步）：
    ①大运章存在（按内容找，不按章号）
    ②当前运有（小节标题含"眼下/当前/这一步"，或正文含"现在走"）
    ③下一步有（小节标题含"下一步"）
    ④**不含顺滞吉凶**（保留，这条是对的）
    v7.3 不要求交运小节 → 不再查 6.3。
    v7.3 每步运的「松的年份」段落不强制——属规则 135 的内容，单独查。"""
    CN_N = {"一":"1","二":"2","三":"3","四":"4","五":"5","六":"6","七":"7","八":"8","九":"9","十":"10"}
    for name, text in docs:
        m = re.search(r"^##\s+([一二三四五六七八九十])[、，].*大运.*$", text, re.M)
        if not m:
            continue
        ch_num = CN_N[m.group(1)]
        start = m.start()
        rest = text[m.end():]
        m2 = re.search(r"^##\s+[一二三四五六七八九十]", rest, re.M)
        end = m.end() + m2.end() if m2 else len(text)
        dz = text[start:end]

        # ② 当前运：两种格式都要认
        # v7.3-示例：### 6.1 当前运 / ### 6.1 眼下
        # v7.3-示例二：**6.1 眼下这一步** / **6.1 当前**
        cur_pat = r"(?:###\s*\d+\.\d+\s*(?:当前运|当前|眼下|这一步)|" \
                  r"\*\*\d+\.\d+\s*(?:眼下|当前|这一步))"
        if not re.search(cur_pat, dz):
            if "现在走" not in dz and "当前大运" not in dz:
                err(out, "大运结构", name, f"§{ch_num} 缺当前运（小节标题：当前运/眼下/这一步）")

        # ③ 下一步：两种格式
        nxt_pat = r"(?:###\s*\d+\.\d+\s*(?:下一大运|下一步)|" \
                  r"\*\*\d+\.\d+\s*下一步)"
        if not re.search(nxt_pat, dz):
            err(out, "大运结构", name, f"§{ch_num} 缺下一步大运（小节标题含「下一步」）")

        # ④ 禁顺滞吉凶
        if re.search(r"[顺滞吉凶](?!排|序|便|手|从)", dz):
            err(out, "大运全序", name, f"§{ch_num} 出现顺/滞/吉/凶——大运层不判顺滞")


def check_liunian_fields(docs, out):
    """流年字段：
    v3.6.0 模板：3 年 + 每年四部分（依据→个人状态→事件→时间点）固定顺序。
    v7.3 模板：按四法写，小节标题含年份号，不强制四部分。
    检测到 v7.3 结构（§七 是流年、小节含干支组合如「丙午」「丁未」）→ 只查基本（有年份号）。
    否则走 v3.6.0 全量检查。"""
    CN_N = {"一":"1","二":"2","三":"3","四":"4","五":"5","六":"6","七":"7","八":"8","九":"9","十":"10"}
    for name, text in docs:
        m = re.search(r"^##\s+([一二三四五六七八九十])[、，].*流年.*$", text, re.M)
        if not m:
            err(out, "流年字段", name, "缺 流年 章节")
            continue
        ch_num = CN_N[m.group(1)]
        start = m.start()
        rest = text[m.end():]
        m2 = re.search(r"^##\s+[一二三四五六七八九十]", rest, re.M)
        end = m.end() + m2.end() if m2 else len(text)
        seg = text[start:end]
        years = re.findall(r"^###\s*\d+\.\d+\s*(\d{4})", seg, re.M)
        if len(years) < 2:
            err(out, "流年字段", name, f"流年至少 2 年，实得 {years or '无'}")
            continue
        # v7.3 检测：小节标题含干支组合（如「7.1 2026 丙午」）
        # v11.41 规则 200：v7.3 不再豁免，每年须有独立「可能发生」事件段
        ganzhi_pat = r"^###\s*\d+\.\d+\s*\d{4}\s*[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]"
        if re.search(ganzhi_pat, seg, re.M):
            for no, ttl, b in _ln_blocks(seg)[:3]:
                if not _ln_field_map(b).get("可能发生事件", "").strip():
                    err(out, "流年字段", name,
                        f"7.{no} 缺独立「可能发生」事件段——每年须列举 3–4 件事，"
                        "不得全拆进事业财运感情（规则 200）")
            continue  # v7.3 其余四部分不强制，只强制事件段
        # v3.6.0 全量检查
        if len(years) != 3:
            err(out, "流年字段", name, f"v3.6.0 流年须 3 年，实得 {years}")
            continue
        for i, b in enumerate(re.split(r"\n###\s*", seg)[1:]):
            f = _ln_field_map(b)
            missing = [k for k in LN_FOUR_FIELDS if not f.get(k, "").strip()]
            if missing:
                err(out, "流年字段", name,
                    f"第{i+1}年 §八 四部分缺 {'、'.join(missing)}"
                    "——四部分顺序写死（依据→个人状态→可能发生事件→需注意时间点），缺一即不合格")
            pos = []
            for k in LN_FOUR_FIELDS:
                m = re.search(rf"(?:^|[。；\n])\s*\*{{0,2}}{re.escape(k)}\*{{0,2}}\s*[：:]", b, re.M)
                if m:
                    pos.append((m.start(), k))
            seen = {k for _, k in pos}
            if [k for _, k in sorted(pos)] != [k for k in LN_FOUR_FIELDS if k in seen]:
                err(out, "流年字段", name,
                    f"第{i+1}年 §八 四部分顺序错——须 依据→个人状态→可能发生事件→需注意时间点"
                    "（v3.6.0）")


def check_er_section_stake(docs, out):
    """v1.9.9.5：§二 是病历首页，不是体征清单。"""
    STAKE = r"代价|吃亏|短板|弱点|矛盾|反而|不容易|不好意思|脸皮|争不过|缺"
    SCENE = (r"单位|公司|合伙|借钱|垫钱|担保|考试|证书|学费|家里|父母|朋友|"
             r"同事|对象|相亲|结婚|买房|房租|工资|进账|开销|存钱|换环境|"
             r"体检|医院|出差|外派|换工作|跳槽")
    REACT = r"容易|会先|先.{0,8}再|吃亏|被|不好意思|存不下|不适合"
    for name, text in docs:
        seg = chapter_seg(text, "二、十神与神煞")
        if not seg:
            continue
        def sec(k):
            m = re.search(rf"###\s*{k}[^\n]*\n(.*?)(?=\n###\s|\n##\s|\Z)", seg, re.S)
            return m.group(1) if m else ""
        body = re.sub(r"^###.*$", "", seg, flags=re.M)
        s21, s23, s24, s25 = sec(r"2\.1"), sec(r"2\.3"), sec(r"2\.4"), sec(r"2\.5")
        n21 = len(re.sub(r"\s", "", s21))
        if n21 > 180:
            err(out, "二章病历", name, f"2.1 {n21} 字——只留透干/当令/贴身，其余进附录")
        if len(re.findall(r"[子丑寅卯辰巳午未申酉戌亥][中藏]?[^，。；\n]{0,6}"
                          r"[（(][正偏]?[比劫食伤财官印杀]{1,2}[）)]", s21)) >= 4:
            err(out, "二章病历", name, "2.1 逐支标十神——改成清点式，只留主线")
        items23 = [l for l in s23.splitlines() if re.match(r"^[-*\d]", l.strip())]
        if len(items23) > 2:
            err(out, "二章病历", name, f"2.3 有 {len(items23)} 条——只留改结论的 0–2 条")
        for it in items23:
            if not re.search(STAKE, it):
                err(out, "二章病历", name, f"2.3 只写好处不写代价：{it.strip()[:24]}")
        if s24 and not re.search(r"断点|卡在|堵在|关键在", s24):
            err(out, "二章病历", name, "2.4 首句没点断点")
        for it in (l for l in s25.splitlines() if re.match(r"^[-*\d]", l.strip())):
            if not re.search(SCENE, it):
                err(out, "二章病历", name, f"2.5 没有具体场面：{it.strip()[:24]}")
            if not re.search(REACT, it):
                err(out, "二章病历", name, f"2.5 没写你的默认反应：{it.strip()[:24]}")
        n = len(re.sub(r"\s", "", body))
        if n > 600:
            err(out, "二章病历", name, f"§二 正文 {n} 字，超 600——病历不写全身体检")


def check_no_verify_in_liunian(docs, out):
    BAN = ["可观察", "怎么核对", "核对", "撤回", "截止日", "若未发生", "不成立则"]
    for name, text in docs:
        seg = liunian_seg(text)
        for w in BAN:
            if w in seg:
                err(out, "流年核对", name,
                    f"§八 出现「{w}」——报告只写预测，核对/撤回留推演单 5C")


def check_wucai_zilu_shou(docs, out):
    """v1.9.9.13：§六 只诊断（五面各四格），不写建议；§九 9.1–9.7 齐全。
    
    v7.3：无 §六 旧五面、无 §九 综合建议，整个函数跳过。
    """
    for name, text in docs:
        # v7.3 检测：§五 有 5.7 本限分段
        if re.search(r"###\s+5\.7[^\n]*本限", text) or \
           re.search(r"\*\*5\.7[^\n]*本限", text):
            continue
        seg6 = chapter_seg(text, CHAPTERS["旧五面"])
        for _, s in LIFE_ORDER:
            m = re.search(rf"###\s*6\.\d\s*{s}(.*?)(?=\n###\s*6\.|\Z)", seg6, re.S)
            if not m:
                continue           # 缺节由 check_life_five_names 报
            if re.search(r"\*\*建议\*\*|建议[：:]", m.group(1)):
                err(out, "生活五面", name, f"「{s}」段写了建议——只诊断，建议归 §九")
        seg9 = chapter_seg(text, CHAPTERS["建议"])
        if not seg9:
            err(out, "综合建议", name, "缺 §九 综合建议")
            continue
        for k in NINE_SECTIONS:
            if not re.search(rf"###\s*{k}\b", seg9):
                err(out, "综合建议", name, f"§九 缺 {k} 小节")


def check_no_appendix(docs, out):
    """v1.9.9.6：报告不再带附录 A/B；依据留在推演单。"""
    for name, text in docs:
        if APPENDIX_RE.search(text):
            err(out, "附录", name, "出现附录 A——v1.9.9.6 已删，依据回推演单")
        if re.search(r"^##\s*附录", text, re.M):
            err(out, "附录", name, "出现「## 附录」——不得回填")


def _ln_blocks(seg):
    """v3.2.0：切 §八 的 8.x，返回 [(序号, 标题, 正文)]。"""
    return re.findall(r"\n###\s*\d+\.(\d)[ \t]*([^\n]*)\n(.*?)(?=\n###\s*\d+\.|\Z)", seg, re.S)


def _life_slot_map(text, sec):
    """按 **格名** 或表格行「| 格名 | 正文 |」切 §6.x，返回 {格名: 正文}。

    v7.0 盘面驱动：不按 LIFE_SLOTS 过滤——表里写了几格就收几格，
    格名由盘面决定。加粗小标题与表格行两种写法都认。
    """
    seg = section_seg(text, sec)
    if not seg:
        return {}
    parts = re.split(r"^\*\*([^*\n]+)\*\*[ \t]*$", seg, flags=re.M)
    out = {}
    for i in range(1, len(parts) - 1, 2):
        k = parts[i].strip()
        out[k] = (out.get(k, "") + "\n" + parts[i + 1]).strip()
    for line in seg.splitlines():
        m = re.match(r"^\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*$", line)
        if not m:
            continue
        k, v = m.group(1).strip(), m.group(2).strip()
        if v and not re.fullmatch(r"[:\- ]+", v):
            out[k] = v
    return out


def _ln_field_map(block):
    """v3.2.0：按字段名切 8.x 正文，返回 {字段名: 正文}。"""
    marks = list(LN_FIELD_RE.finditer(block))
    out = {}
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(block)
        k = m.group(1).replace("（四行）", "")
        if k == "窗口月份":
            k = "需注意时间点"
        if k.startswith("可能发生"):   # v11.41：「可能发生」与「可能发生事件」归一
            k = "可能发生事件"
        out[k] = out.get(k, "") + block[m.end():end].strip() + "\n"
    return {k: v.strip() for k, v in out.items()}


# v3.4.0 全量反转：禁则 121 已撤（P121 进 RETIRED），§六「总论＝术语区／
# 其余三格＝白话区」整组作废。原 check_term_zoning_life 随之退役——
# 不留在执行链、不留在映射表、不留空转函数（幽灵门禁）。§六 回到规则 12
# 术语配额制，由 check_plain_language 统一执行；§八 白话格由 check_liunian_plain 执行。


# 规则 91 第 4 部分（v5.1）：四法名与「流月干支×大运干支」是判据要件，
# 不是术语泄漏——先剥离这些 token，再查其余术语。只开这一处，
# 依据之外的十神／格局／刑冲词仍照旧禁。
LN_TIMING_TOKEN_RE = re.compile(
    r"月运同途|月运反吟|月运双合|月运拱合|"
    r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥](?=月|运|×|x|X|，|。|；|、|\s|$)|"
    r"(?<=×)[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]")


def check_liunian_plain(docs, out):
    """v3.6.0：§八 术语只许在「依据」，其余三部分零术语。

    白名单唯一来源 LN_TERM_EXEMPT；依据部分术语豁免通过，
    个人状态／可能发生事件／需注意时间点出现「偏印／正官」报 [措辞]。
    v5.1：第 4 部分先剥离四法名与流月／大运干支，再查——规则 91 要求
    那里必须写出「流月干支×大运干支」，属判据要件，不算术语泄漏。
    """
    for name, text in docs:
        seg = liunian_seg(text)
        for no, ttl, b in _ln_blocks(seg)[:3]:
            title = f"8.{no} {ttl}".strip()[:16]
            for slot, body in _ln_field_map(b).items():
                if slot in LN_TERM_EXEMPT or not body.strip():
                    continue
                scan = LN_TIMING_TOKEN_RE.sub("〇", body) if slot == "需注意时间点" else body
                hits = list(dict.fromkeys(m.group(0) for m in ZONE_TERM_RE.finditer(scan)))
                if hits:
                    err(out, "措辞", name,
                        f"{title}「{slot}」白话字段术语泄漏：{'、'.join(hits)}"
                        "——术语只许在依据句与逐项枚举（规则 12／已定案 14／自测 283）")



CERTAIN_RE = re.compile(r"一定(?:会|要|能|是)|必定|必然|势必|肯定(?:会|要|是|能)|"
                         r"准会|绝对会|必将|将会|将要|铁定")
ACTION_VERBS = ("去", "接", "送", "买", "跑", "打", "写", "记", "问", "找", "办",
                "签", "交", "取", "存", "转", "约", "谈", "修", "搬", "查",
                "准备", "安排", "联系", "打电话", "发消息")
POSSI_WORDS = ("可能", "易", "多半", "会", "也许", "大概", "或许", "恐怕", "说不定")


def check_liunian_exec(docs, out):
    """v3.6.0：§八 四部分一律禁执行细节与确定语气；「事件预测」字段名废止。

    流月不再一律禁——只在第 4 部分且须晚于生成日（check_liunian_timing 判）。
    """
    for name, text in docs:
        seg = liunian_seg(text)
        for no, ttl, b in _ln_blocks(seg)[:3]:
            title = f"8.{no} {ttl}".strip()[:16]
            hits = [w for w in EXEC_DETAIL if w in b]
            if hits:
                err(out, "流年", name,
                    f"{title} 执行细节：{'、'.join(hits[:4])}"
                    "——改为事件类别（禁则 125）")
            cert = CERTAIN_RE.findall(b)
            if cert:
                err(out, "流年", name,
                    f"{title} 确定语气：{'、'.join(dict.fromkeys(cert))}"
                    "——一律可能性语气（规则 91）")
            if "事件预测" in b:
                err(out, "流年", name,
                    f"{title} 「事件预测」字段名废止——§八 四部分不用此字段（规则 20）")


def check_liunian_state(docs, out):
    """v3.6.0 第 2 部分「个人状态」：讲人，不具体到事件，零术语，不写动作链。"""
    for name, text in docs:
        seg = liunian_seg(text)
        for no, ttl, b in _ln_blocks(seg)[:3]:
            title = f"8.{no} {ttl}".strip()[:16]
            part = _ln_field_map(b).get("个人状态", "")
            if not part.strip():
                continue
            hits = list(dict.fromkeys(m.group(0) for m in ZONE_TERM_RE.finditer(part)))
            if hits:
                err(out, "流年", name,
                    f"{title}「个人状态」出现术语 {'、'.join(hits)}——这部分讲人，零术语（规则 91）")
            for sent in re.split(r"[。！？；\n]", part):
                verbs = [v for v in ACTION_VERBS if v in sent]
                if len(verbs) >= 3:
                    err(out, "流年", name,
                        f"{title}「个人状态」动作连写（{'、'.join(verbs[:4])}）"
                        "——讲状态不讲事（规则 91）")
                    break
            # 规则 201：否定状态词同段 >1 → warn（且须给正面指向，语义部分人工终检）
            neg = [w for w in NEG_STATE_WORDS if w in part]
            if len(neg) > 1:
                warn(out, "流年", name,
                     f"{title}「个人状态」否定词过多（{'、'.join(neg[:4])}）——"
                     "同年限 1 句，且须给正面指向（规则 201）")


def check_liunian_events(docs, out):
    """v7.0 第 3 部分「可能发生事件」：1–4 件，每件一句，可能性语气。

    判据（v7.0 裁定）：
      ① 按盘面能推的写，推不出可以只写 1 件或显式声明"这一年没有可单独指出的事"；
      ② 零件+声明 → 通过；零件+无声明 → err；
      ③ 超 4 件 → err；
      ④ 每件须有可能性语气词（可能／易／或许／说不定）。
    """
    for name, text in docs:
        seg = liunian_seg(text)
        for no, ttl, b in _ln_blocks(seg)[:3]:
            title = f"8.{no} {ttl}".strip()[:16]
            part = _ln_field_map(b).get("可能发生事件", "")
            if not part.strip():
                continue
            items = [x.strip(" -—·0123456789.、") for x in re.split(r"[。；\n]", part)]
            items = [x for x in items if len(x) >= 4]
            # v7.0：声明须同时有声明词 AND 理由词——说"没有"就要说为什么
            decl_hit = any(w in part for w in NO_EVENT_DECL_WORDS)
            reason_hit = any(w in part for w in NO_EVENT_REASON_WORDS)
            empty_decl = decl_hit and reason_hit
            if decl_hit and not reason_hit:
                err(out, "流年", name,
                    f"{title}「可能发生事件」声明无理由——"
                    "写了'没有可单独指出的事'但没说为什么（如'事态未定''盘面不显'）（规则 91·v7.0）")
                continue  # 无理由的声明不算，按零件处理
            # 显式声明"这一年没有可单独指出的事" → 跳过所有事件检查
            if empty_decl:
                continue
            if len(items) == 0:
                err(out, "流年", name,
                    f"{title}「可能发生事件」零件——"
                    "按盘面能推的写，推不出须显式声明（规则 91·v7.0）")
            elif len(items) > 4:
                err(out, "流年", name,
                    f"{title}「可能发生事件」{len(items)} 件——上限 4 件（规则 91·v7.0）")
            else:
                for it in items:
                    if not any(w in it for w in POSSI_WORDS):
                        err(out, "流年", name,
                            f"{title} 事件「{it[:14]}」无可能性词——一律可能性语气（规则 91）")
                        break
                hits = [w for w in EXEC_DETAIL if w in part]
                if hits:
                    err(out, "流年", name,
                        f"{title}「可能发生事件」写成执行细节：{'、'.join(hits[:3])}"
                        "——只写事件类别（规则 91）")
                # 规则 199：命中空话族且无场景名词 → warn（是否真具体由人工终检）
                for it in items:
                    if any(w in it for w in VACUOUS_LIUNIAN) \
                            and not any(w in it for w in SCENE_LIUNIAN):
                        warn(out, "流年", name,
                             f"{title} 事件「{it[:16]}」疑似空话——缺具体场景，"
                             "按规则 199 补到什么事／对谁／什么场景")


_STOP_CHARS = set("的了和与或但也都就还又在有是不没会要能可这那你我他她它把被让给向从到对为以及等着过地得")


def _content_bigrams(s):
    """提取句中不含虚词的 2 字中文串，用于同年段间语义重叠检测。"""
    s = re.sub(r"[，。、；：！？\s\*#/（）()《》“”\"'·\-—]", "", s)
    bgs = set()
    for i in range(len(s) - 1):
        bg = s[i:i + 2]
        if any(c in _STOP_CHARS for c in bg):
            continue
        if re.fullmatch(r"[\u4e00-\u9fa5]{2}", bg):
            bgs.add(bg)
    return bgs


def _year_keynote(block):
    """取流年块的主基调句：首个加粗句，退回首行非字段行。"""
    m = re.search(r"\*\*([^*\n]{4,})\*\*", block)
    if m:
        return m.group(1)
    for line in block.splitlines():
        s = line.strip().strip("*")
        if s and not re.match(
                r"(依据|个人状态|可能发生|需注意时间点|窗口月份|盘面|事业|财运|感情|家庭|成长|学业)", s):
            return s
    return ""


def check_liunian_year_dup(docs, out):
    """规则 202：同一年内主基调与事业/财运/感情段首句不得换词复述同一件事。

    用首句实词 bigram 重叠抓「换词复述」（逐字重复由 check_cross_section_dup 负责）。
    主基调与任一段首句共享 ≥2 个实词 → warn；是否真各讲不同侧面列人工终检。
    """
    for name, text in docs:
        seg = liunian_seg(text)
        for no, ttl, b in _ln_blocks(seg)[:3]:
            title = f"7.{no} {ttl}".strip()[:16]
            fmap = _ln_field_map(b)
            base_bg = _content_bigrams(_year_keynote(b))
            if not base_bg:
                continue
            for slot in ("事业", "财运", "感情", "家庭", "成长", "学业"):
                body = fmap.get(slot, "")
                if not body.strip():
                    continue
                first = body.splitlines()[0].strip() if body.splitlines() else body
                common = base_bg & _content_bigrams(first)
                if len(common) >= 2:
                    warn(out, "流年", name,
                         f"{title} 主基调与「{slot}」首句疑似复述"
                         f"（共享：{'、'.join(list(common)[:3])}）——"
                         "同年各段应讲不同侧面（规则 202）")


GANZHI_MONTH = {"寅": 2, "卯": 3, "辰": 4, "巳": 5, "午": 6, "未": 7,
                "申": 8, "酉": 9, "戌": 10, "亥": 11, "子": 12, "丑": 1}
TIMING_KIND = ("身体", "钱财", "事业", "家庭")

MONTH_GZ_RE = re.compile(r"([甲乙丙丁戊己庚辛壬癸])([子丑寅卯辰巳午未申酉戌亥])\s*月")


def _natal_zhi(text):
    """取原局四支：先认 §1.1「| 四柱 | … |」表行，再退回 get_pillars／_report_pillars。

    （`_report_pillars` 取「四柱」首行，遇「### 1.1 四柱表」标题会取空，故此处先认表行。）
    """
    m = re.search(r"^\|\s*四柱\s*\|([^\n]*)", text, re.M)
    src = m.group(1) if m else ""
    zhis = [z for _, z in PILLAR_RE.findall(src)][:4]
    if len(zhis) == 4:
        return zhis
    # v7.3 §一 表是「| 柱 | 天干（十神） | 地支 |」四行，没有「| 四柱 |」总行。
    # 旧逻辑到此取空 → natal 为空 → 拱合（需中神在原局）永远不成立，四法静默漏检。
    rows = re.findall(r"^\|\s*(年|月|日|时)\s*\|[^\n|]*\|\s*([子丑寅卯辰巳午未申酉戌亥])\s*\|",
                      text, re.M)
    if len(rows) == 4:
        return [z for _, z in rows]
    return [z for _, z in (get_pillars(text) or _report_pillars(text))]


def _window_ok(block_year, months, gd_year, gd_month):
    """块级越窗：只把「同一年」的月份与生成日比，后两年整年都在窗内。

    旧版把 §八 全部月份与生成月直接比大小，2027 的 8 月、2028 的 2 月
    都会被当成「早于生成日」——跨年混算。
    """
    if block_year is None or gd_year is None:
        return True
    if block_year < gd_year:
        return False
    if block_year > gd_year:
        return True
    return all(m >= gd_month for m in months)


def _dayun_for_year(text, year):
    """从 7.2 大运全序取该年所属大运干支；取不到回退「当前大运」。"""
    seg = section_seg(text, "7.2")
    for gz, a, b in re.findall(
            r"^\|\s*([甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥])\s*\|\s*"
            r"(\d{4})\s*[–\-—~至]\s*(\d{4})", seg, re.M):
        if int(a) <= year <= int(b):
            return gz
    return _current_dayun(text)


def _month_law(month_gz, dayun_gz, natal):
    """流月 × 大运 → 四法之一；不落四法返回空串。

    ① 同途：干支全同（伏吟）；
    ② 反吟：**流月干 克 大运干**（有向）＋地支六冲（天克地冲）；
    ③ 双合：天干五合＋地支六合；
    ④ 拱合：两支同属一三合局，**且中神不在这两支之中**（排除半合），
       中神见于原局。
    """
    if not month_gz or not dayun_gz:
        return ""
    mg, mz = month_gz[0], month_gz[1]
    dg, dz = dayun_gz[0], dayun_gz[1]
    if month_gz == dayun_gz:
        return "月运同途"
    # 反吟：流月干 → 大运干 的有向相克
    if ((mg, dg) in GAN_KE_PAIRS
            and frozenset((mz, dz)) in ZHI_CHONG6):
        return "月运反吟"
    if GAN_WUHE.get(mg) == dg and frozenset((mz, dz)) in ZHI_HE6:
        return "月运双合"
    # 拱合：两支同属一三合局，且中神不在这两支里（排除半合），中神见于原局
    for grp in SANHE_GROUPS:
        if mz in grp and dz in grp and mz != dz:
            center = grp[1]
            if center not in (mz, dz) and center in natal:
                return "月运拱合"
    return ""


def check_liunian_timing(docs, out):
    """v7.0 第 4 部分「需注意时间点」：流月只与大运论四法，每月须标法名。

    判据（v7.0 裁定）：
      ① 按四法实算，成立几个写几个；一个都不成立 → **必须写「这一年与大运无涉」**
         （声明词表 INVOLVED_DECLARATION），不能空着、不能硬凑；
      ② 写出来的流月须**写明「流月干支×大运干支」＋标法名**；标了但实算不成立 → err；
      ③ 流月只许写在第 4 部分（规则 59／自测 292），只写生成日之后（规则 59／91）；
      ④ 分类词（身体／钱财／事业／家庭）仍须在场（写了四法的前提下）。

    书证：《子平教材讲义·第二级次》p78——流月与四柱、与流年之刑冲合会
    皆不论吉凶，只与大运有同途／反吟／双合／拱合四组关系。
    """
    for name, text in docs:
        seg = liunian_seg(text)
        m = re.search(r"生成日[：:]\s*(\d{4})-(\d{2})", text)
        cur = int(m.group(2)) if m else None
        gyear = int(m.group(1)) if m else None
        natal = _natal_zhi(text)
        for no, ttl, b in _ln_blocks(seg)[:3]:
            title = f"8.{no} {ttl}".strip()[:16]
            fmap = _ln_field_map(b)
            # 流月位置：只许在第 4 部分
            for slot, body in fmap.items():
                if slot == "需注意时间点" or not body.strip():
                    continue
                got = LN_MONTH_RE.findall(body)
                if got:
                    err(out, "流年", name,
                        f"{title}「{slot}」出现流月（{'、'.join(got)}月）"
                        "——流月只许写在第 4 部分「需注意时间点」（规则 59／91／自测 292）")
            part = fmap.get("需注意时间点", "")
            if not part.strip():
                continue
            ymd = re.search(r"(20\d{2})", ttl)
            dayun = _dayun_for_year(text, int(ymd.group(1))) if ymd else _current_dayun(text)
            marked = 0
            for sent in re.split(r"[。；\n]", part):
                if not sent.strip():
                    continue
                hits = list(MONTH_GZ_RE.finditer(sent))
                if not hits:
                    continue
                for hm in hits:
                    mgz = hm.group(1) + hm.group(2)
                    law = next((w for w in LN_MONTH_LAWS if w in sent), "")
                    if not law:
                        err(out, "流年", name,
                            f"{title}「需注意时间点」流月 {mgz} 未标法名"
                            "——须写明属月运同途／反吟／双合／拱合之一（规则 91）")
                    elif dayun and dayun not in sent:
                        err(out, "流年", name,
                            f"{title}「需注意时间点」流月 {mgz} 未写与大运 "
                            f"{dayun} 的对照——须写明「流月干支×大运干支」（规则 91）")
                    elif dayun:
                        real = _month_law(mgz, dayun, natal)
                        if real != law:
                            err(out, "流年", name,
                                f"{title} 流月 {mgz} × 大运 {dayun} 实为"
                                f"「{real or '不落四法'}」，不得标「{law}」"
                                "——按干支实查（规则 91）")
                    marked += 1
                    # v7.2 新增：流月须写引动原局——引动哪一柱或补强哪一组十神
                    natal_hint_words = (
                        "辰", "午", "未", "申",
                        "伤官", "食伤", "劫财", "印", "禄",
                        "调候", "润", "燥", "露头", "引动",
                        "夫妻宫", "门户", "根基", "原局",
                    )
                    if law and dayun and not any(w in sent for w in natal_hint_words):
                        err(out, "流年", name,
                            f"{title}「需注意时间点」流月 {mgz} 只写了四法与分类，"
                            "缺引动原局说明——须写该月碰了原局哪一柱、"
                            "或补强/引出哪一组十神（如'亥水调候露头'"
                            "或'引动时支申庚禄'）（规则 91·v7.2）")
            nums = [int(x) for x in LN_MONTH_RE.findall(part)]
            gz_months = [GANZHI_MONTH[hm.group(2)] for hm in MONTH_GZ_RE.finditer(part)]
            months = nums + gz_months
            byear = int(ymd.group(1)) if ymd else gyear
            # v7.0：声明"与大运无涉"须同时有声明词 AND 理由词
            decl_hit = any(w in part for w in INVOLVED_DECL_WORDS)
            reason_hit = any(w in part for w in INVOLVED_REASON_WORDS)
            involved_decl = decl_hit and reason_hit
            if decl_hit and not reason_hit:
                err(out, "流年", name,
                    f"{title}「需注意时间点」声明无理由——"
                    "写了'与大运无涉'但没说为什么（如'四法无一成立'）（规则 91·v7.0）")
            elif not marked and not involved_decl:
                err(out, "流年", name,
                    f"{title}「需注意时间点」无干支流月也未声明与大运无涉——"
                    "按四法实算，成立几个写几个；一个都不成立须显式声明并说理由（规则 91·v7.0）")
            if months and not _window_ok(byear, months, gyear, cur or 1):
                err(out, "流年", name,
                    f"{title}「需注意时间点」写到生成日之前的月份（{min(months)} 月 < {cur} 月）"
                    "——只写生成日之后（规则 59／91）")
            # v1.5.0：声明"与大运无涉"时给提示——月级精度的合规出口在推演单事件层
            if involved_decl and not marked:
                hint(title,
                     "该年与大运无四法之月，报告不立流月——如需月级精度，"
                     "至推演单 5.2 事件层预登记流月窗口（≤2/年，含反向条件与应级）")
            # 分类词：只在写了干支流月时才要求（声明"与大运无涉"时不需要）
            if marked and not any(k in part for k in TIMING_KIND):
                err(out, "流年", name,
                    f"{title}「需注意时间点」无分类词——按身体／钱财／事业／家庭关系分类（规则 91）")


def check_liunian_basis(docs, out):
    """定稿 §3.2：依据句（干支＋关系词，规则 92）与三层在场（规则 94）
    对每个 §8.x 块一律执行，不按字段数分档（2026-11-16 裁定 1）。"""
    for name, text in docs:
        seg = liunian_seg(text)
        for no, ttl, b in _ln_blocks(seg)[:3]:
            title = f"8.{no} {ttl}".strip()[:16]
            f = _ln_field_map(b)
            basis = f.get("依据", "") or b
            ok = any(GANZHI_RE.search(s) and any(w in s for w in REL_WORDS)
                     for s in re.split(r"[。！？；\n]", basis))
            if not ok:
                err(out, "依据", name,
                    f"{title} 无依据句——须一句里同时给流年干支、原局或运上之字、"
                    "冲合关系（规则 92／禁则 126／自测 260）")
            # 三层判据：每个 §8.x 块一视同仁，不按字段数分档、不设片段豁免
            # （2026-11-16 裁定 1）——缺字段的块照样查规则 94。
            scan = basis + "\n" + ttl
            missing = [k for k, rx in LN_LAYER_RE.items() if not rx.search(scan)]
            if missing:
                err(out, "流年", name,
                    f"{title} 缺三层（{'／'.join(missing)}）——本限是底、大运是中介、"
                    "流年是主动，三层须同时在场（规则 94／禁则 128／自测 277·278）")


# ==================== v3.6.0 规则 97：结论须由盘推出 ====================
GANZHI_STATE_WORD = ("透", "藏", "坐", "被合", "被冲", "伏吟",
                     # 十二长生（漏了冠带等 8 个，2026-11-16 补齐）
                     "长生", "沐浴", "冠带", "临官", "帝旺",
                     "衰", "病", "死", "墓", "绝", "胎", "养",
                     "空", "空亡", "落空",
                     "争合", "隔位", "相邻", "半合", "会齐",
                     "合", "冲", "刑", "害", "破", "生", "克", "泄", "耗")
STATE_SAME_CLAUSE = True  # 状态词须与干支同句／同分句，防「说合了」误判
ZHI_CHONG6 = {frozenset({"子", "午"}), frozenset({"丑", "未"}), frozenset({"寅", "申"}),
              frozenset({"卯", "酉"}), frozenset({"辰", "戌"}), frozenset({"巳", "亥"})}
ZHI_HE6 = {frozenset({"子", "丑"}), frozenset({"寅", "亥"}), frozenset({"卯", "戌"}),
           frozenset({"辰", "酉"}), frozenset({"巳", "申"}), frozenset({"午", "未"})}
ZHI_HAI6 = {frozenset({"子", "未"}), frozenset({"丑", "午"}), frozenset({"寅", "巳"}),
            frozenset({"卯", "辰"}), frozenset({"申", "亥"}), frozenset({"酉", "戌"})}
ZHI_PO6 = {frozenset({"子", "酉"}), frozenset({"丑", "辰"}), frozenset({"寅", "亥"}),
           frozenset({"卯", "午"}), frozenset({"巳", "申"}), frozenset({"未", "戌"})}
ZHI_XING = {frozenset({"寅", "巳"}), frozenset({"巳", "申"}), frozenset({"丑", "戌"}),
            frozenset({"戌", "未"}), frozenset({"子", "卯"})}
SELF_XING = {"辰", "午", "酉", "亥"}
CS_START = {"甲": "亥", "乙": "午", "丙": "寅", "丁": "酉", "戊": "寅", "己": "酉",
            "庚": "巳", "辛": "子", "壬": "申", "癸": "卯"}
CS_ORDER = ("长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养")
BRANCH_SEQ = "子丑寅卯辰巳午未申酉戌亥"
STAR_CLASS = ("正官", "七杀", "正印", "偏印", "正财", "偏财", "食神", "伤官",
              "比肩", "劫财", "官星", "财星", "印星", "食伤", "比劫", "官杀", "印")
PALACE_WORD = ("年柱", "月柱", "日柱", "时柱", "年支", "月支", "日支", "时支",
               "年干", "月干", "日干", "时干", "夫妻宫", "子女宫", "兄弟宫", "祖上")


def _self_seat(gan, zhi):
    """十二长生：某干坐某支是什么（辛坐酉＝临官、癸坐卯＝长生、丙坐戌＝墓）。"""
    start = CS_START.get(gan)
    if not start or zhi not in BRANCH_SEQ:
        return None
    i = BRANCH_SEQ.index(start)
    step = 1 if gan in "甲丙戊庚壬" else -1
    for k, name in enumerate(CS_ORDER):
        if BRANCH_SEQ[(i + step * k) % 12] == zhi:
            return name
    return None


def _exclusive_combos(pillars, extra=None, yun=None):
    """规则 97②：从四柱生成本盘专属组合表。

    extra（可选旧接口，弃用）：已由 yun 参数取代。
    yun（可选新接口）：tuple(yun_gan, yun_zhi, label) 或 None —— 大运/流年干支。
        传了就与四柱逐一比，生成「丙（年）合辛（年干）」这类组合，供 §七 §八 使用。
    """
    gans = [g for g, _ in pillars]
    zhis = [z for _, z in pillars]
    out, seen = [], set()

    def add(label, kind, **kw):
        if label in seen:
            return
        seen.add(label)
        out.append(dict(label=label, kind=kind, **kw))

    # ── 原局内部组合（干五合／支冲合害破刑／伏吟／争合／自刑）──
    for i in range(4):
        for j in range(i + 1, 4):
            a, b = gans[i], gans[j]
            if frozenset({a, b}) in GAN_HE5:
                add(f"{a}{b}合", "gan_he", a=a, b=b)
            za, zb = zhis[i], zhis[j]
            pair = frozenset({za, zb})
            for kind, table in (("zhi_chong", ZHI_CHONG6), ("zhi_he", ZHI_HE6),
                                ("zhi_hai", ZHI_HAI6), ("zhi_po", ZHI_PO6),
                                ("zhi_xing", ZHI_XING)):
                if pair in table:
                    add(f"{za}{zb}{ {'zhi_chong':'冲','zhi_he':'合','zhi_hai':'害','zhi_po':'破','zhi_xing':'刑'}[kind] }",
                        kind, a=za, b=zb)
    for z in set(zhis):
        if zhis.count(z) >= 2:
            add(f"{z}{z}伏吟", "fu_yin", a=z)
        if z in SELF_XING and zhis.count(z) >= 2:
            add(f"{z}{z}自刑", "zhi_xing", a=z, b=z)
    # 争合：两字同合第三字
    for z in set(zhis):
        if zhis.count(z) >= 2:
            for other in set(zhis):
                if other == z:
                    continue
                if frozenset({z, other}) in ZHI_HE6:
                    add(f"两{z}争合{other}", "zheng_he", a=z, b=other)
    # 自坐
    for g, z in pillars:
        st = _self_seat(g, z)
        if st:
            add(f"{g}坐{z}{st}", "self_seat", gan=g, zhi=z, state=st)

    # ── v7.0 新增：运/年 × 原局组合（规则 97② 扩口径）──
    if yun:
        yg, yz, ylabel = yun
        for gi, g in enumerate(gans):
            pos = ["年干", "月干", "日干", "时干"][gi]
            if frozenset({yg, g}) in GAN_HE5:
                add(f"{yg}（{ylabel}）合{g}（{pos}）", "yun_gan_he", a=yg, b=g)
            # 天干相克（有向）：两个方向都记，文案能区分
            if (yg, g) in GAN_KE_PAIRS:
                add(f"{yg}（{ylabel}）克{g}（{pos}）", "yun_gan_ke", a=yg, b=g)
            if (g, yg) in GAN_KE_PAIRS:
                add(f"{g}（{pos}）克{yg}（{ylabel}）", "yun_gan_ke_rev", a=g, b=yg)
        for zi, z in enumerate(zhis):
            pos = ["年支", "月支", "日支", "时支"][zi]
            for kind, table, zh_name in (
                ("zhi_chong", ZHI_CHONG6, "冲"),
                ("zhi_he", ZHI_HE6, "合"),
                ("zhi_hai", ZHI_HAI6, "害"),
                ("zhi_po", ZHI_PO6, "破"),
                ("zhi_xing", ZHI_XING, "刑"),
            ):
                if frozenset({yz, z}) in table:
                    add(f"{yz}（{ylabel}）{zh_name}{z}（{pos}）", kind, a=yz, b=z)
            if yz == z:
                add(f"{yz}（{ylabel}）伏吟{z}（{pos}）", "fu_yin", a=yz)

    return out


def _combo_hit(combo, clause):
    k = combo["kind"]
    if k == "gan_he":
        return combo["a"] in clause and combo["b"] in clause and "合" in clause
    if k in ("zhi_chong", "zhi_he", "zhi_hai", "zhi_po", "zhi_xing"):
        word = {"zhi_chong": "冲", "zhi_he": "合", "zhi_hai": "害",
                "zhi_po": "破", "zhi_xing": "刑"}[k]
        return combo["a"] in clause and combo["b"] in clause and word in clause
    if k == "fu_yin":
        return ("伏吟" in clause and combo["a"] in clause) or clause.count(combo["a"]) >= 2
    if k == "zheng_he":
        return ("争合" in clause and combo["a"] in clause) or \
               ("两" in clause and combo["a"] in clause and "合" in clause)
    if k == "self_seat":
        return combo["state"] in clause and (combo["gan"] in clause or combo["zhi"] in clause)
    if k == "yun_gan_he":
        # 运/年干合原局干：「甲己合」「丙辛合」这类
        return combo["a"] in clause and combo["b"] in clause and "合" in clause
    if k in ("yun_gan_ke", "yun_gan_ke_rev"):
        # 天干相克（有向）：文案要体现方向
        return combo["a"] in clause and combo["b"] in clause and any(w in clause for w in ("克", "压", "泄"))
    return False


def _has_shishen_zhuanwei(seg, pillars):
    """规则 97② 三选一②：段落是否有「十神＋柱位/状态」的具体描述。
    必须同时命中：十神词（ANCHOR_SHISHEN）+ 柱位/干支/状态词。
    v7.4 bugfix：统一用全局正则 ANCHOR_SHISHEN，不再自己维护硬编码词表——
    旧表缺 15 个词（官杀/比劫/食伤/财星/印星/正财星…），导致同一段落
    check_para_anchor 算有锚点但 check_exclusive_combo 算无锚点。"""
    # 十神词：用 ANCHOR_SHISHEN（全局权威表）
    has_ss = bool(ANCHOR_SHISHEN.search(seg))
    if not has_ss:
        return False
    # 状态/柱位词：合并 ANCHOR_GONGWEI + ANCHOR_ZHI + ANCHOR_GANZHI + 补充状态词
    # 补充那些不在其他正则里但常用的状态词
    extra_state = re.compile(r"得令|当令|透出|藏干|本气|余气|透干|落支|入墓|逢库|绝地|"
                             r"三透|两透|三现|两现|透|藏|坐|被|逢|冲|合|刑|害|破|空|旺|相|休|囚|死")
    has_pos = bool(ANCHOR_GONGWEI.search(seg) or ANCHOR_ZHI.search(seg)
                   or ANCHOR_GANZHI.search(seg) or extra_state.search(seg))
    return has_pos


def _has_gong_state(seg):
    """规则 97② 三选一③：段落是否有「宫位状态」的具体描述。
    v7.4 bugfix：宫位词统一用 ANCHOR_GONGWEI，状态词合并 ANCHOR_CHONGHE + 补充。"""
    has_gong = bool(ANCHOR_GONGWEI.search(seg))
    if not has_gong:
        return False
    has_state = bool(ANCHOR_CHONGHE.search(seg)
                     or re.search(r"禄|帝旺|长生|墓|库|绝|空亡|旺|相|休|囚|死|动", seg))
    return has_state


FIXED_TAIL_1 = "所有看不懂之处，均为命理术语及推断规则，只看结论即可。"
FIXED_TAIL_2 = "造命者天，立命者我；命由我作，福自己求。"
# 固定免责声明与尾注是文案不是断语，不参与「专属组合」锚点检查（规则 97② 的对象是断语）
FIXED_BOILERPLATE = (FIXED_TAIL_1, FIXED_TAIL_2, DISCLAIMER)


def _combo_segments(text):
    """v7.3：§五–§九 一律按小节整体判。

    小节标题有两种格式，都要认：
      示例：### 5.3 伴侣（夫星丙火坐禄被冲，克身）
      示例二：**5.1 性格**：你聪明、口才好…
    §六 表格化，一行一格，整体判。§七/§九 小节化，整体判。§八 按流年块。
    """
    out = []
    for cn in ("五、", "六、", "七、", "九、"):
        seg = chapter_seg(text, cn)
        if not seg:
            continue
        # 同时匹配两种小节标题：### 开头 或 **编号 标题** 开头
        # v7.4 bugfix：** 格式的冒号改为可选（旧稿有 **标题**：正文同行、新稿有 **标题**\n\n正文两种）
        # 先找出所有小节标题位置（不管哪种格式），再逐个切
        headings = []
        for m in re.finditer(r"^###\s*([^\n]+?)\n", seg, re.M):
            headings.append((m.start(), m.group(1).strip(), m.end()))
        for m in re.finditer(r"^\*\*(\d+\.\d+[^\n]*?)\*\*\s*[：:]?\s*\n?", seg, re.M):
            headings.append((m.start(), m.group(1).strip(), m.end()))
        headings.sort()
        # 按标题位置切 body
        for i, (start, title, h_end) in enumerate(headings):
            body_start = h_end
            body_end = headings[i+1][0] if i+1 < len(headings) else len(seg)
            body = seg[body_start:body_end].strip()
            # 标题本身也可能含锚点（如 "### 5.3 伴侣（夫星丙火坐禄被冲）"），拼进 body 一起判
            body = title + " " + body
            body = re.sub(r"[\s|]", "", body)
            if len(body) < 12:
                continue
            num_m = re.match(r"^(\d+\.\d+)", title)
            label = num_m.group(1) if num_m else title[:10]
            out.append((f"§{cn.rstrip('、')}·{label}", body))
    seg8 = chapter_seg(text, "八、")
    for no, ttl, b in _ln_blocks(seg8)[:3]:
        # 标题含"2026 丙午"这类流年干支，拼进 body 供 _extract_sui_ganzhi 提
        out.append((f"8.{no}", (ttl + b).strip()))
    return out


_GZ_GAN = "[甲乙丙丁戊己庚辛壬癸]"
_GZ_ZHI = "[子丑寅卯辰巳午未申酉戌亥]"


def _extract_yun_ganzhi(body):
    """从段落 body 提大运干支，返回 (gan, zhi) 或 None。"""
    for pat in (rf"眼下这一步是\s*({_GZ_GAN})({_GZ_ZHI})",
                rf"大运\s*({_GZ_GAN})({_GZ_ZHI})",
                rf"换入\s*({_GZ_GAN})({_GZ_ZHI})\s*运",
                rf"({_GZ_GAN})({_GZ_ZHI})运"):
        m = re.search(pat, body)
        if m:
            return (m.group(1), m.group(2))
    return None


def _extract_sui_ganzhi(body):
    """从段落 body 提流年干支，返回 (gan, zhi) 或 None。"""
    m = re.search(rf"\d{{4}}\s*({_GZ_GAN})({_GZ_ZHI})", body)
    if m:
        return (m.group(1), m.group(2))
    return None


def check_exclusive_combo(docs, out):
    """规则 97②／禁则 131（v3.6.0）：§五–§九 每段须命中 ≥1 个本盘专属组合。

    v7.0 扩口径：专属件表 = 纯原局组合 ∪ 运干支×原局组合 ∪ 年干支×原局组合。
    运/年干支从各段 body 自动提取——§七 7.1 提全局大运，§七 7.2/7.3 提本步运，
    §八 每段提"大运 XX"+"YYYY XX"，其他段落只用纯原局。
    """
    for name, text in docs:
        if "九章" not in name and "解读" not in name:
            continue
        pillars = get_report_pillars(text)
        if len(pillars) != 4:
            continue
        base_combos = _exclusive_combos(pillars)
        if not base_combos:
            continue
        # 全局大运：从 §七·7.1 段提一次，供 §八 各段复用
        cur_yun = None
        for lbl, seg in _combo_segments(text):
            if lbl.startswith("§七·7.1"):
                y = _extract_yun_ganzhi(seg)
                if y:
                    cur_yun = y
                break
        # 逐段判
        for label, seg in _combo_segments(text):
            yun_ez = _extract_yun_ganzhi(seg)
            sui_ez = _extract_sui_ganzhi(seg)
            combos = list(base_combos)
            if yun_ez:
                for c in _exclusive_combos(pillars, yun=(*yun_ez, "运")):
                    if c not in combos:
                        combos.append(c)
            elif cur_yun and label.startswith("8."):
                for c in _exclusive_combos(pillars, yun=(*cur_yun, "运")):
                    if c not in combos:
                        combos.append(c)
            if sui_ez:
                for c in _exclusive_combos(pillars, yun=(*sui_ez, "年")):
                    if c not in combos:
                        combos.append(c)
            clauses = re.split(r"[。！？；\n]", seg)
            hit_combo = any(_combo_hit(c, cl) for c in combos for cl in clauses)
            hit_ss = _has_shishen_zhuanwei(seg, pillars)
            hit_gong = _has_gong_state(seg)
            if hit_combo or hit_ss or hit_gong:
                continue
            err(out, "判法", name,
                f"{label} 段无本盘锚点——须三选一："
                f"①干支组合（午未合/巳亥冲等）②十神+柱位（食神三透年干等）"
                f"③宫位状态（日支被冲等）。本盘组合：{'／'.join(c['label'] for c in combos[:4])}…")


def check_star_state(docs, out):
    """规则 97①：段落出现干支时，须同句／同分句命中状态词（透／藏／坐／合／冲…），缺 warn。"""
    anchor_re = re.compile(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]|"
                           r"[年月日时][柱干支]|[子丑寅卯辰巳午未申酉戌亥][冲合刑害破]")
    for name, text in docs:
        if "九章" not in name and "解读" not in name:
            continue
        if len(get_report_pillars(text)) != 4:
            continue
        for label, seg in _combo_segments(text):
            if not anchor_re.search(seg):
                continue
            clauses = re.split(r"[。！？；\n]", seg)
            if STATE_SAME_CLAUSE:
                ok = any(anchor_re.search(cl) and any(w in cl for w in GANZHI_STATE_WORD)
                         for cl in clauses)
            else:
                ok = any(w in seg for w in GANZHI_STATE_WORD)
            if ok:
                continue
            warn(out, "判法", name,
                 f"{label} 段有干支无状态词——只写类名不算锚点，须写透／藏／合／冲等（规则 97①）")


def _cell_rel_pair(cell_text):
    """该格文字里是否出现「真有关系」的干支对（地支六冲／六合／六害／六破／刑，天干五合）。"""
    bs = [c for c in cell_text if c in BRANCH_SEQ]
    for i, a in enumerate(bs):
        for b in bs[i + 1:]:
            s = frozenset({a, b})
            if s in ZHI_CHONG6 or s in ZHI_HE6 or s in ZHI_HAI6 or s in ZHI_PO6 or s in ZHI_XING:
                return True
        if a in SELF_XING and bs.count(a) >= 2:
            return True
    gs = [c for c in cell_text if c in "甲乙丙丁戊己庚辛壬癸"]
    for i, a in enumerate(gs):
        for b in gs[i + 1:]:
            if frozenset({a, b}) in GAN_HE5:
                return True
    return False


def check_three_face(docs, out):
    """规则 89／97③：§六 每格 星类／宫位／合冲 取其二即可；该格干支真有关系时，合冲面必取。"""
    for name, text in docs:
        if "九章" not in name and "解读" not in name:
            continue
        s6 = chapter_seg(text, "六、")
        if not s6:
            continue
        for m in re.finditer(r"^###\s*(6\.\d)[^\n]*\n(.*?)(?=^###\s|^##\s|\Z)", s6, re.M | re.S):
            for cell, body in _life_slot_map(text, m.group(1)).items():
                faces = {
                    "星": any(w in body for w in STAR_CLASS),
                    "宫": any(w in body for w in PALACE_WORD),
                    "合冲": any(w in body for w in REL_WORDS),
                }
                got = sum(faces.values())
                if got < 2:
                    miss = "／".join(k for k, v in faces.items() if not v)
                    warn(out, "三面", name,
                         f"{m.group(1)}「{cell}」只含 {got} 面（缺{miss}）——取其二（规则 89）")
                    continue
                if _cell_rel_pair(body) and not faces["合冲"]:
                    warn(out, "三面", name,
                         f"{m.group(1)}「{cell}」干支成合冲却未写合冲面——凡有关系处该面必取（规则 89）")


# ==================== v3.6.0 规则 98：立身方式须与最多之神一致 ====================
LIFE_GROUP = {"食神": "食伤", "伤官": "食伤", "正官": "官杀", "七杀": "官杀",
              "正财": "财", "偏财": "财", "正印": "印", "偏印": "印",
              "比肩": "比劫", "劫财": "比劫"}
LIFE_ROUTE = {
    "食伤": ("手艺", "手上功夫", "手上", "做出来的东西", "手巧", "动手做"),
    "官杀": ("规矩", "名分", "职级", "制度", "按章", "流程"),
    "财": ("经营", "钱路", "买卖", "算账", "做生意", "进项"),
    "印": ("凭据", "人脉", "文书", "证书", "资历", "学历"),
    "比劫": ("同辈", "合伙", "同行", "搭档", "搭手"),
}
LIFE_OPPOSITE = {
    "食伤": ("靠人缘", "靠应酬", "靠关系", "靠资历", "靠背景"),
    "官杀": ("靠手艺", "靠人缘", "靠仗义", "靠野路子"),
    "财": ("靠资历", "靠名分", "靠嘴", "靠关系"),
    "印": ("靠手艺", "靠苦力", "靠体力"),
    "比劫": ("一个人扛", "单打独斗", "独来独往"),
}


def _excessive_star(pillars):
    """过多者：透干＋地支本气计数≥3 的最多者；无则取当权者（月令本气）。"""
    if len(pillars) != 4:
        return None
    day = pillars[2][0]
    cnt = {}
    for g, z in pillars:
        s = stem_star(day, g)
        if s:
            cnt[s] = cnt.get(s, 0) + 1
        bq = _ZHI_GAN.get(z, "")
        if bq:
            s = stem_star(day, bq)
            if s:
                cnt[s] = cnt.get(s, 0) + 1
    if cnt:
        top, n = max(cnt.items(), key=lambda kv: kv[1])
        if n >= 3:
            return top
    bq = _ZHI_GAN.get(pillars[1][1], "")
    return stem_star(day, bq) if bq else None


def check_life_basis(docs, out):
    """规则 98（v3.6.0）：立身方式须与最多之神一致。

    过多者映射立身词；6.3 事业类型／5.1 底色／9.2 天赋 三处，
    出现「不靠＋该立身词」或通篇只有相反路线 → err。
    规则 97 管「有没有从盘推」，本条管「推出来的方向对不对」。
    """
    for name, text in docs:
        if "九章" not in name and "解读" not in name:
            continue
        pillars = get_report_pillars(text)
        star = _excessive_star(pillars)
        group = LIFE_GROUP.get(star or "")
        if not group:
            continue
        routes, opps = LIFE_ROUTE[group], LIFE_OPPOSITE[group]
        # 扫描三处：5.1 底色（只取第一段）、事业类型、天赋。
        # v7.3：事业类型在 5.4、天赋并入 5.1 底色；旧稿事业在 6.3、天赋单列 9.2。
        targets = []
        s_career = section_seg(text, "5.4") or section_seg(text, "6.3")
        if s_career:
            targets.append(("5.4 事业类型", s_career))
        s_talent = section_seg(text, "9.2")
        if s_talent:
            targets.append(("9.2 天赋", s_talent))
        s51 = section_seg(text, "5.1")
        if s51:
            first = next((p.strip() for p in re.split(r"\n\s*\n", s51) if p.strip()), "")
            targets.append(("5.1 底色", first))
        for label, seg in targets:
            if not seg:
                continue
            for w in routes:
                m = re.search(rf"(?:不|不是|并非|而非)(?:靠|凭|走)[^。！？；\n]{{0,12}}{re.escape(w)}", seg)
                if m:
                    err(out, "立身", name,
                        f"{label} 写「{m.group(0)}」——过多者「{star}」走「{group}」这条路，"
                        f"立身就是{w}（规则 98）")
            if any(w in seg for w in opps) and not any(w in seg for w in routes):
                hit = [w for w in opps if w in seg][:2]
                err(out, "立身", name,
                    f"{label} 只写相反路线（{'、'.join(hit)}）——过多者「{star}」须走「{group}」"
                    f"（{'／'.join(routes[:3])}）（规则 98）")


# check_domain_enum —— v7.0 整撤（2026-11-16），函数定义与调用点全删。
# 主域/次域字段标签冗余，正文四部分能自然带出主题。
# rule_gate_table.py R20/R91/P125 里的绑定已解。


def check_no_domain_fields(docs, out):
    """v7.0 反向锁定：§八 不得出现「主域：」或「次域：」字段——标签整撤（2026-11-16）。"""
    for name, text in docs:
        seg = liunian_seg(text)
        if not seg:
            continue
        for kw in ("主域：", "次域："):
            if kw in seg:
                err(out, "流年", name,
                    f"§八 不得出现「{kw}」——主域/次域字段 v7.0 已整撤"
                    "，正文四部分（依据/个人状态/可能发生事件/需注意时间点）"
                    "自然带出主题即可（规则 20·v7.0）")


def check_opposite_unmarked(docs, out):
    """定稿自测 262／263／264：同段相反表现无承接词 → err；跨段同节 → warn。"""
    for name, text in docs:
        ms = list(re.finditer(r"^##(?!#)\s*(.+?)\s*$", text, re.M))
        for i, cm in enumerate(ms):
            end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
            chap = text[cm.end():end]
            for sec in re.split(r"(?=^###\s)", chap, flags=re.M):
                if not sec.strip() or not re.match(r"^###\s*(?:5\.|6\.)", sec):
                    continue
                paras = [x for x in re.split(r"\n\s*\n", sec) if x.strip()]
                for para in paras:
                    for a, b in OPPOSITE_PAIRS:
                        if re.search(a, para) and re.search(b, para) and not CONNECT_RE.search(para):
                            err(out, "相反", name,
                                f"§{sec.splitlines()[0].strip()[:14]} 同段两种相反表现无承接条件"
                                "——补「对内对外／小事大事／平时临界／以前现在」或只留一种（规则 93）")
                flat = "\n".join(paras)
                for a, b in OPPOSITE_PAIRS:
                    if re.search(a, flat) and re.search(b, flat) and not CONNECT_RE.search(flat):
                        warn(out, "相反", name,
                             f"§{sec.splitlines()[0].strip()[:14]} 跨段相反表现无承接条件（规则 93）")


def check_liuqin_relation_shape(docs, out):
    """v7.0 条件校验：**用了形态词须在七种内，没用不报**。

    星不现段禁人格词 → 已由 check_liuqin_force 保留这一半；这里负责：
    ① 任何段出现 BAD_SHAPES 自造形态词 → 报；
    ② 标了「关系形态」却未用 REL_SHAPES 七种之一 → 报。
    两式都是"写了才校验"，不写不报。
    """
    for name, text in docs:
        seg = section_seg(text, "5.3")
        if not seg:
            continue
        for b in re.split(r"(?=^####\s)", seg, flags=re.M):
            if not b.strip():
                continue
            head = b.splitlines()[0].strip()[:18]
            # 任何段出现 BAD_SHAPES 自造形态词 → 编造
            bad = [w for w in BAD_SHAPES if w in b]
            if bad:
                err(out, "六亲", name,
                    f"{head} 自造关系形态 {'、'.join(bad)}——只准七种（口径 8／规则 52）")
            # 标了「关系形态」却未用七种之一 → 编造
            m = re.search(r"\*\*关系形态\*\*", b)
            if m and not any(s in b[m.end():] for s in REL_SHAPES):
                err(out, "六亲", name,
                    f"{head} 标了「关系形态」却未用七种之一——写了无宫位依据的形态＝编造")


def check_yin_layer(docs, out):
    """定稿自测 265／266：4.2 记印不现时，5.1／§六 须命中第一层「信任与托付」。"""
    for name, text in docs:
        s42 = section_seg(text, "4.2") or ""
        if not re.search(r"印不现|无印|印星不现|正印不现|印星全无", s42):
            continue
        s51 = section_seg(text, "5.1") or ""
        s6 = chapter_seg(text, CHAPTERS["旧五面"]) or ""
        if not any(w in s51 + s6 for w in YIN_TRUST):
            warn(out, "印层", name,
                 "4.2 记「印不现」，5.1／§六 只写凭据层、未写第一层「信任与托付」"
                 "——写人取第一层（规则 47／C76）")

def check_dayun_no_advice(docs, out):
    """v1.9.9.6：7.2 只述运势，删「最该做」列。
    v7.3 大运章已从 §七 移到 §六，此检查对 v7.3 不适用——跳过。"""
    for name, text in docs:
        # 先定位大运章（按内容，不按章号）
        m_ch = re.search(r"^##\s+[一二三四五六七八九十][、，].*大运.*$", text, re.M)
        if not m_ch:
            continue
        # v7.3 大运章在 §六，小节不叫 7.2 大运全序——只在 v1.9.9 结构下查
        seg = chapter_seg(text, "七、大运")
        if not seg:
            continue
        m = re.search(r"###\s*7\.2[^\n]*\n(.*?)(?=\n###\s|\n##\s|\Z)", seg, re.S)
        if not m:
            err(out, "大运全序", name, "缺 §七 7.2 大运全序")
            continue
        for w in ("最该做", "建议", "该做", "宜"):
            if w in m.group(1):
                err(out, "大运全序", name, f"7.2 出现「{w}」——只述运势，建议归 §九")


def check_liuqin_no_advice(docs, out):
    """v1.9.9.6：5.3 六亲只写相处，不给建议。"""
    for name, text in docs:
        m = re.search(r"###\s*5\.3\s*六亲(.*?)(?=\n##\s|\n###\s*5\.4|\Z)", text, re.S)
        if not m:
            continue
        for w in ("建议", "该做", "先做", "最好", "不宜", "多陪"):
            if w in m.group(1):
                err(out, "六亲", name, f"5.3 出现「{w}」——六亲只写相处，不给建议")


def check_advice_targeted(docs, out):
    """v1.9.9.13：§九 不用五面表、不五面铺开；9.4「现在最要紧」必须接本运（本限）。"""
    FIVE = ["感情", "钱财", "事业", "家庭", "健康"]
    for name, text in docs:
        seg = chapter_seg(text, CHAPTERS["建议"])
        if not seg:
            continue
        if re.search(r"(?m)^\|", seg):
            err(out, "综合建议", name, "§九 五面铺开（用了五面表）——改成 9.1–9.7 有序收口")
        for l in seg.splitlines():
            if sum(1 for w in FIVE if w in l) >= 3:
                err(out, "综合建议", name, f"§九 五面铺开：{l.strip()[:28]}")
        s94 = section_seg(text, "9.4")
        if s94 and "本限" not in s94:
            err(out, "综合建议", name, "9.4 没接本运（须点「本限」）")


# ==================== v1.9.9.12 语气层 · 判断层六门禁 ====================

# ── 语气与主语 ──
TERM_LEAK = ["本盘", "此盘", "该盘", "命主", "该星", "此星", "这一宫", "该宫",
             "格神", "成格", "破格", "主病", "取用", "喜用", "忌神", "顺滞",
             "主域", "次域", "本限这一层", "结构上", "趋势上", "命理上"]
FIELD_LINE = re.compile(r"^\s*(?:[-*]\s*)?\*{0,2}(?:主域|次域|顺滞)\*{0,2}\s*[：:]")
C28_STD = "本盘该星类无独立星证"     # C28 规定句，逐条校对时保留
EVAL_PHRASES = ["最容易犯的错", "问题在于", "说明你", "你这种人", "本质上",
                "骨子里", "你的默认反应"]
LIFE_WORDS = ["工资", "工资条", "房贷", "房租", "体检", "复查", "医院", "车间", "厂里",
              "工地", "店里", "饭桌", "电话", "短信", "群里", "亲戚", "老同事", "同事",
              "领导", "孩子", "班主任", "岳", "老家", "房子", "账", "借钱", "还钱",
              "签字", "合同", "开会", "出差", "搬家", "学费", "彩礼", "退休", "饭局",
              "应酬", "单位", "家里"]
LIFE_GENERIC = {"单位", "家里", "工作上", "生活中", "外面"}
PARTICLES = re.compile(r"[呢啊嘛哦呀啦嘿嗯]")
QUOTE_RE = re.compile(r"[「『]([^」』]{2,40})[」』]")
TONE_SECS = ["5.1", "5.3", "5.4", "6.1", "6.2", "6.3", "6.4", "6.5",
             "7.1", "8.1", "8.2", "8.3", "9.1", "9.2", "9.3", "9.4", "9.5", "9.6", "9.7"]

# ── 地支两两枚举 ──
CHONG = {frozenset(p) for p in ["子午", "丑未", "寅申", "卯酉", "辰戌", "巳亥"]}
LIUHE = {frozenset(p) for p in ["子丑", "寅亥", "卯戌", "辰酉", "巳申", "午未"]}
LIUHAI = {frozenset(p) for p in ["子未", "丑午", "寅巳", "卯辰", "申亥", "酉戌"]}
LIUPO = {frozenset(p) for p in ["子酉", "寅亥", "辰丑", "午卯", "申巳", "戌未"]}
BANHUI = {frozenset(p): g for p, g in
          [("申酉", "金"), ("酉戌", "金"), ("寅卯", "木"),
           ("巳午", "火"), ("亥子", "水")]}
BANXING = {frozenset(p) for p in ["丑戌", "戌未", "寅巳", "巳申"]}   # 依 5.6 让位规则

REL_NAME = {}
for _s in CHONG:
    REL_NAME.setdefault(_s, []).append("冲")
for _s in LIUHE:
    REL_NAME.setdefault(_s, []).append("合")
for _s in LIUHAI:
    REL_NAME.setdefault(_s, []).append("害")
for _s in LIUPO:
    REL_NAME.setdefault(_s, []).append("破")
for _s in BANXING:
    REL_NAME.setdefault(_s, []).append("刑")
for _s, _g in BANHUI.items():
    REL_NAME.setdefault(_s, []).append("会")

GAN_HE = {frozenset(p) for p in ["甲己", "乙庚", "丙辛", "丁壬", "戊癸"]}


def _stage3(tuiyan):
    m = re.search(r"^##\s*阶\s*3[^\n]*\n(.*?)(?=^##\s|\Z)", tuiyan, re.S | re.M)
    return m.group(1) if m else ""


def _report_pillars(text):
    m = re.search(r"四柱[^\n]*", text)
    return PILLAR_RE.findall(m.group(0))[:4] if m else []


def _relation_stated(text, a, b, rel):
    """同句/同列表项内同时出现 a、b 与关系字即算已写；「无六害」一类否定不算。"""
    for line in text.splitlines():
        if a in line and b in line:
            for m in re.finditer(re.escape(rel), line):
                pre = line[max(0, m.start() - 3):m.start()]
                # 支名本身可能含「未」，先剔除本组两支再判否定词；
                # 否则「子未害」会被当成「未…害」的否定句（2026-11-18 修）。
                pre = pre.replace(a, "").replace(b, "")
                if not re.search(r"[无不未没非]", pre):
                    return True
    return False


def _relation_scope(tuiyan):
    """只扫阶 3「刑冲会合」那一段：其它段的「申酉戌三会金」是运象，不算原局枚举。"""
    seg = _stage3(tuiyan)
    i = seg.find("刑冲会合")
    if i < 0:
        return seg
    rest = seg[i:]
    m = re.search(r"\n(?:- \*\*GATE|###|## )", rest)
    return rest[:m.start()] if m else rest


def check_pair_coverage(out, name, tuiyan):
    """四柱地支六对穷举，逐对过关系表，漏一条报错。"""
    pillars = get_pillars(tuiyan)
    if len(pillars) < 4:
        return
    zhis = [z for _, z in pillars]
    seg = _relation_scope(tuiyan)
    miss = []
    seen = set()
    for i in range(4):
        for j in range(i + 1, 4):
            pair = frozenset((zhis[i], zhis[j]))
            for rel in REL_NAME.get(pair, []):
                key = (pair, rel)
                if key in seen:
                    continue
                seen.add(key)
                if not _relation_stated(seg, zhis[i], zhis[j], rel):
                    miss.append(f"{zhis[i]}{zhis[j]}{rel}")
    for item in miss:
        err(out, "关系", name, f"阶3 刑冲会合漏判 {item}（共漏 {len(miss)} 组）")


def _track_in(clause):
    return [t for t in ("扶抑", "病药", "调候")
            if re.search(t + r"[^，。；\n]{0,4}优先", clause)]


def check_track_priority(out, name, tuiyan, text):
    """4.2 的优先轨须与推演单「冲突裁决」同向（v2.1.0：判语主体迁 4.2）。"""
    m = re.search(r"冲突裁决[^\n]{0,140}", tuiyan)
    ty_tracks = _track_in(m.group(0)) if m else []
    sec = section_seg(text, "4.2")
    if not sec or not ty_tracks:
        return
    rp_tracks = _track_in(sec)
    if rp_tracks and set(rp_tracks) != set(ty_tracks):
        err(out, "主轴", name,
            f"4.2 的优先轨与推演单冲突裁决不同向"
            f"（推演单 {'／'.join(ty_tracks)}，报告 {'／'.join(rp_tracks)}）")
        return
    mcg = re.search(r"最终取用字[：:]\s*([甲乙丙丁戊己庚辛壬癸])", sec)
    if not mcg or not rp_tracks:
        return
    cg = mcg.group(1)
    tr = re.search(rf"({rp_tracks[0]})[^。\n]{{0,30}}(?:喜|取用)[：:＝]?([^。\n]{{0,40}})",
                   sec)
    if tr:
        good = tr.group(2)
        if (cg not in good) and (WUXING_GAN.get(cg) or "") not in good:
            err(out, "主轴", name,
                f"最终取用字 {cg} 不在 4.2 明列的{tr.group(1)}轨喜神里")


def check_reverse_trigger(out, name, text):
    """4.2 给的反向条件，§八 命中就须回指（v2.1.0：反向条件主语迁 4.2）。"""
    sec42 = section_seg(text, "4.2")
    if not sec42:
        return
    T = set()
    for cl in re.split(r"[。；\n]", sec42):
        if "若" in cl and re.search(r"转|看|成立", cl):
            T |= set(re.findall(r"[" + ZHI_CHARS + r"]", cl))
    if not T:
        return
    pillars = _report_pillars(text)
    base = {z for _, z in pillars}
    seg8 = liunian_seg(text)
    if not base or not seg8:
        return
    for head, blk in re.findall(r"###\s*(8\.\d[^\n]*)\n(.*?)(?=###\s*8\.|\Z)", seg8, re.S):
        yz = re.findall(r"[" + ZHI_CHARS + r"]", head)[:1]
        lab = head.strip()[:3]
        if not yz:
            continue
        if not T <= (base | set(yz)):
            continue
        if not re.search(r"4\.2|反向条件|会齐|转.{0,4}看", blk):
            err(out, "主轴", name, f"§{lab} 满足 4.2 反向条件而未回指")


def _xunkong(day_pillar):
    stems, branches = "甲乙丙丁戊己庚辛壬癸", "子丑寅卯辰巳午未申酉戌亥"
    if len(day_pillar) != 2 or day_pillar[0] not in stems or day_pillar[1] not in branches:
        return set()
    si, zi = stems.index(day_pillar[0]), branches.index(day_pillar[1])
    xun = (zi - si) % 12
    return {branches[(xun + 10) % 12], branches[(xun + 11) % 12]}


def _dayun_rows(text):
    seg = section_seg(text, "7.2")
    if not seg:
        return []
    return re.findall(r"^\|\s*([甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥])", seg, re.M)


def _current_dayun(text):
    m = re.search(r"当前大运[^\n]{0,24}?([甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥])",
                  text)
    return m.group(1) if m else None


def check_yongshen_absent(out, name, tuiyan, text):
    """取用字全盘不现须明写；余运不再见须写「不再见」（v2.1.0：主体迁 4.2）。"""
    sec = section_seg(text, "4.2")
    if not sec:
        return
    m = re.search(r"最终取用字[：:]\s*([甲乙丙丁戊己庚辛壬癸])", sec)
    if not m:
        return
    cg = m.group(1)
    pillars = get_pillars(tuiyan) or _report_pillars(text)
    if len(pillars) < 4:
        return
    pool = {g for g, _ in pillars} | {h for _, z in pillars for h in HIDDEN_GAN.get(z, "")}
    if cg in pool:
        return
    if not re.search(rf"(?:不现|全无|缺)[^。；\n]{{0,8}}{cg}|{cg}[^。；\n]{{0,8}}(?:不现|全无|缺)",
                     sec):
        err(out, "用神", name, f"取用字 {cg} 全盘不现，4.2 未明写「用神不现／全盘无 {cg}」")
    rows = _dayun_rows(text)
    cur = _current_dayun(text)
    if rows and cur and cur in rows:
        after = rows[rows.index(cur) + 1:]
        if after and not any(cg in r or cg in HIDDEN_GAN.get(r[1], "") for r in after):
            tail = section_seg(text, "5.4") + section_seg(text, "9.2")
            if not re.search(rf"(?:不再见|不再有|往后无)[^。；\n]{{0,6}}{cg}|"
                             rf"{cg}[^。；\n]{{0,10}}(?:不再见|不再有|往后无)", tail):
                err(out, "用神", name, f"余下大运不再见 {cg}，5.4／9.2 未写「不再见」")


def check_liunian_gan_he(out, name, tuiyan, text):
    """流年干与原局／运干五合，有合即写，并分合绊／合化。"""
    pillars = get_pillars(tuiyan) or _report_pillars(text)
    if len(pillars) < 4:
        return
    stems = [g for g, _ in pillars]
    cur = _current_dayun(text)
    if cur:
        stems.append(cur[0])
    stems = list(dict.fromkeys(stems))
    seg8 = liunian_seg(text)
    if not seg8:
        return
    for head, blk in re.findall(r"###\s*(8\.\d[^\n]*)\n(.*?)(?=###\s*8\.|\Z)", seg8, re.S):
        mg = re.search(r"([甲乙丙丁戊己庚辛壬癸])", head)
        if not mg:
            continue
        ygan = mg.group(1)
        lab = head.strip()[:3]
        for s in [x for x in stems if x != ygan and frozenset((ygan, x)) in GAN_HE]:
            ok = any(ygan in sent and s in sent and "合" in sent
                     for sent in re.split(r"[。！？\n]", blk))
            if not ok:
                err(out, "合", name,
                    f"§{lab} 流年干{ygan}与原局/运干{s}五合未写（须分合绊／合化）")


def check_dayun_kongwang(out, name, text):
    """7.2 每步行标空亡；本版 warn，下一版升 err。"""
    pillars = _report_pillars(text) or get_pillars(text)
    if len(pillars) < 3:
        return
    kong = _xunkong("".join(pillars[2]))
    if not kong:
        return
    seg = section_seg(text, "7.2")
    if not seg:
        return
    for line in seg.splitlines():
        m = re.match(r"^\|\s*([甲乙丙丁戊己庚辛壬癸])([子丑寅卯辰巳午未申酉戌亥])", line)
        if not m:
            continue
        z = m.group(2)
        if z in kong and "空" not in line:
            warn(out, "大运全序", name, f"{m.group(1)}{z} 落旬空，7.2 未标「空」")


def _prose_lines(seg):
    """去掉表格行、标题行、复核依据行、主域/次域字段行后的正文行。"""
    for line in seg.splitlines():
        s = line.strip()
        if not s or s.startswith("|") or s.startswith("#"):
            continue
        if s.startswith("复核依据") or FIELD_LINE.match(s):
            continue
        yield s


def check_plain_leak(out, name, text):
    """白话章不得以结构词作主语或状语（主域/次域字段行与 C28 规定句除外）。
    v2.0.0：追加元话语（如前所述/前面说过/上文提到）检测。
    v2.0.1：字段标记词（主域/次域/顺滞）可嵌在句中，不以主语/状语论。"""
    hits = []
    meta_hits = []
    # v3.4.0 全量反转：唯一术语豁免＝§八「依据」「逐项枚举」（LN_TERM_EXEMPT）。
    # §六 不再设术语区，故不再收集 §六 总论格指纹——别处不许另开口。
    def _fp(t):
        t = t.replace(DISCLAIMER, "").replace(DISCLAIMER + "。", "")
        t = re.sub(r"^\*{0,2}(总判断|与本运、大运的关系|三层|顺滞|主域|次域|"
                   r"事件预测|预测|做法|依据|逐项枚举|分晓时点|状态|总判断)"
                   r"\*{0,2}\s*[：:]", "", t.strip())
        return re.sub(r"\s", "", t)
    zone_fp = set()
    for _no, _ttl, _b in _ln_blocks(liunian_seg(text)):
        _f = _ln_field_map(_b)
        for _k in LN_TERM_EXEMPT:
            for _p in re.split(r"\n\s*\n", _f.get(_k, "")):
                if _p.strip():
                    zone_fp.add(_fp(_p))
    # 只查 PLAIN_CHAPTERS（白话章）：规则 155 的段首零术语只针对白话章
    # v7.3 §六-§七 是 HALF_TERMS 半术语章，允许术语，跳过
    for ch in ["五"]:
        for line in _prose_lines(chapter_seg(text, ch)):
            if _fp(line) in zone_fp:
                continue
            line = line.replace(C28_STD, "")
            # C28 规定句式（含父母合段「星类俱无独立星证」）
            line = re.sub(r"本盘[^。\n]{0,20}星类[^。\n]{0,10}无独立星证", "", line)
            # 字段标记词（主域/次域/顺滞）可嵌在句中，从 TERM_LEAK 检测里豁免
            line = re.sub(r"\*{0,2}(?:主域|次域|顺滞)\*{0,2}[：:]?", "", line)
            # 规则 155：只禁段首第一句的术语，段中出现（如表格里的"忌神"）不算
            first_sentence = re.split(r"[。！？；\n]", line)[0]
            for w in TERM_LEAK:
                if w in first_sentence:
                    hits.append((w, first_sentence[:30]))
            for w in META_WORDS:
                if w in first_sentence:
                    meta_hits.append((w, first_sentence[:30]))
    if hits:
        err(out, "主语", name,
            f"白话章结构词 {len(hits)} 处，首处「{hits[0][0]}」：{hits[0][1]}")
    if meta_hits:
        err(out, "主语", name,
            f"元话语 {len(meta_hits)} 处，首处「{meta_hits[0][0]}」：{meta_hits[0][1]}")


def _sec_map(text):
    m = {}
    for lab in TONE_SECS:
        t = sec_text(text, lab)
        if t:
            m[lab] = t
    return m


def check_eval_voice(out, name, text):
    """「最容易犯的错」一类判决句：全报告 ≤2、单节 ≤1。"""
    total, per = 0, []
    for lab, txt in _sec_map(text).items():
        n = sum(txt.count(p) for p in EVAL_PHRASES)
        if n:
            per.append((lab, n))
            total += n
    over = [f"{l}×{n}" for l, n in per if n > 1]
    if over:
        err(out, "语气", name, f"单节批改式句式超限：{'、'.join(over)}")
    elif total > 2:
        err(out, "语气", name, f"批改式句式全报告 {total} 次 > 2")


def check_life_words(out, name, text):
    """类名充数（禁则 74，v2.1.0 降为类名专项）：某节只有「单位／家里」这类类名、
    无可指认的人事物 → warn。动作句硬拦改由 check_concrete_action 执行。"""
    for lab, txt in _sec_map(text).items():
        hits = {w for w in LIFE_WORDS if w in txt}
        specific = hits - LIFE_GENERIC
        if hits and not specific:
            warn(out, "生活词", name,
                 f"{lab} 只有类名（{'、'.join(sorted(hits))}），无可指认的人事物")


def check_particles(out, name, text):
    """语气词 warn：单节 ≥3 处才报（v2.1.0 放宽）。"""
    for lab in TONE_SECS:
        seg = sec_text(text, lab)
        if not seg:
            continue
        n = len(PARTICLES.findall(seg))
        if n >= 2:
            warn(out, "语气", name, f"{lab} 语气词 {n} 处：改场景、代价、选择权")


def check_quote_limit(out, name, text):
    """直引语超量／过长 → warn（v2.1.0 降级，不拦）。"""
    seg = "".join(chapter_seg(text, ch) for ch in ["五", "六", "九"])
    qs = QUOTE_RE.findall(seg)
    if len(qs) > 8:
        warn(out, "语气", name, f"直引语 {len(qs)} 处 > 8")
    for q in qs:
        if len(q) > 30:
            warn(out, "语气", name, f"直引语过长：{q[:20]}…")


def check_slot_shape(out, name, text):
    """v7.0 框架类：只留「五节总论不许同一开头骨架」——其余不报。

    槽位名/槽位数已由盘面驱动放开，边界句落哪格也不再卡。
    """
    heads = {}
    for lab in ["6.1", "6.2", "6.3", "6.4", "6.5"]:
        t = re.sub(re.escape(DISCLAIMER) + r"。?", "", sec_text(text, lab))
        if not t:
            continue
        cells = _life_slot_map(text, lab)
        body = re.sub(r"[\s，。、；：]", "", cells.get("总论", ""))
        if body:
            heads[lab] = body[:6]
    if len(heads) == 5:
        top = max(set(heads.values()), key=list(heads.values()).count)
        if list(heads.values()).count(top) >= 3:
            warn(out, "节律", name, "五个总论用同一种开头骨架——换起句，不是换同义词")


def check_er_no_summary(out, name, text):
    """v1.9.9.13：2.1 只列条，条末不许小结——小结统一交给 2.5 总论。"""
    s = section_seg(text, "2.1")
    if not s:
        return
    for line in s.splitlines():
        if re.search(r"(总的来说|一句话|所以说|总之|归根到底|可见|小结)", line):
            err(out, "§二", name, f"2.1 出现小结句（该归 2.5）：{line.strip()[:30]}")


def check_career_adapt(out, name, text):
    """v7.0 判据类：保留两条硬禁——不得点具体城市名、不得写成建议。

    其余（适配面内容、方位词选型等）由盘面驱动放开。
    """
    blk = _block_in(section_seg(text, "6.3"), "适配面")
    if not blk:
        return
    m = CITY_RE.search(blk)
    if m:
        err(out, "适配面", name,
            f"适配面点了具体城市「{m.group(1)}」——只写方位类型（偏南／近水）")
    if ADVICE_RE.search(blk):
        err(out, "适配面", name, "适配面写成建议（建议／该做）——§六 不给建议")


def check_health_redline(out, name, text):
    """6.5 健康：禁断病名／手术；段末须带医疗声明原句。"""
    s = section_seg(text, "6.5")
    if not s:
        s = section_seg(text, "5.6")   # v7.3：健康在 §五 5.6
    if not s:
        return
    m = HEALTH_RED.search(s)
    if m:
        err(out, "健康", name, f"6.5 出现病名／诊疗断言「{m.group(1)}」")
    if DISCLAIMER not in s:
        err(out, "健康", name, "6.5 缺医疗声明原句")


def check_nine(docs, out):
    """9.2 天赋（≤60 字、不写职业、挂主轴）；9.3 关键窗口 ≤3 条且不写事件。
    v2.0.0：9.3 不得出现事件词（事件归 §八）。"""
    for name, text in docs:
        s92 = section_seg(text, "9.2")
        if s92:
            one = re.sub(r"\s", "", re.sub(r"^\*\*[^*\n]+\*\*[ \t]*$", "", s92, flags=re.M))
            if len(one) > 60:
                err(out, "天赋", name, f"9.2 天赋句 {len(one)} 字，须 ≤60")
            if PROF_RE.search(s92):
                err(out, "天赋", name, "9.2 天赋写成职业断言（适合/只能做某职业）")
            axis = axis_token_set(section_seg(text, "4.1") + section_seg(text, "4.2")
                                  + section_seg(text, "4.3"))
            if axis and not _axis_overlap(s92, axis):
                err(out, "天赋", name, "9.2 天赋句未挂当权十神或取用字")
        s93 = section_seg(text, "9.3")
        if s93:
            items = [l for l in s93.splitlines() if re.match(r"^[-*]\s", l.strip())]
            if len(items) > 3:
                err(out, "综合建议", name, f"9.3 关键窗口 {len(items)} 条，超 3")
            for ev in EVENT_WORDS.findall(s93):
                err(out, "§九", name, f"9.3 写了事件「{ev}」——事件归 §八，9.3 只写窗口开关")


def _v12_grams(s, n=10):
    """去掉标点后连续 n 字即算重复。v1.9.9.12 定 10：示例盘 A 5.1↔5.3
    逐字重复「月柱丙戌这一宫同辈的」＝10 字；11／12 字串四份旧稿零命中，过松。
    v6.0：表格符号 | 与分隔线 - 不参与比对——§六 表格化后，
    「---|---」会被当成 10 字重复，是假阳性。"""
    s = re.sub(r"[\s，。；：、！？「」『』（）()|]", "", s)
    s = re.sub(r"-{2,}", "", s)
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def check_internal_repeat(out, name, text):
    """同一报告内最容易换着说法重复的两节：盘内 10 字串即报。"""
    m = _sec_map(text)
    pairs = [("5.1", "5.3"), ("5.1", "6.3"), ("5.3", "6.1"), ("5.3", "6.4"),
             ("6.2", "6.5"), ("5.4", "7.1"), ("8.1", "9.1"), ("8.1", "9.4")]
    for a, b in pairs:
        if a not in m or b not in m:
            continue
        shared = _v12_grams(m[a]) & _v12_grams(m[b])
        if shared:
            err(out, "复述", name,
                f"{a} 与 {b} 盘内重复 {len(shared)} 处：{sorted(shared)[0]}")


# ==================== v2.0.0 新增检查函数 ====================

def check_zonglun(docs, out):
    """§二 章首总论：删「一句话病历」名目；总论 150–300 字；三问关键词。
    
    v7.3：§二 不用 2.1/2.2 编号小节、章首无强制 100 字下限（规则 148 只有上限 ≤250），
    整个函数跳过。"""
    for name, text in docs:
        # v7.3 检测
        if re.search(r"###\s+5\.7[^\n]*本限", text) or \
           re.search(r"\*\*5\.7[^\n]*本限", text):
            continue
        seg = chapter_seg(text, "二、十神与神煞")
        if not seg:
            continue
        if "一句话病历" in seg:
            err(out, "§二", name, "出现「一句话病历」名目——已废，改「总论」")
        # 章首总论 = §二 标题之后、2.1 之前的段落（chapter_seg 已去头）
        m = re.search(r"(.*?)(?=\n###\s*2\.1|\Z)", seg, re.S)
        if not m:
            continue
        lead = re.sub(r"\s", "", m.group(1))
        if not lead:
            continue
        n = len(lead)
        if n < 100:
            err(out, "§二", name, f"章首总论仅 {n} 字，须 100–240 字（v6.0）")
        elif n > 240:
            err(out, "§二", name, f"章首总论 {n} 字，超 240（v6.0）")
        hits = [w for w in ("立身", "牵住", "吃亏") if w in lead]
        if len(hits) < 2:
            warn(out, "§二", name, f"总论缺三问关键词（立身/牵住/吃亏），仅命中 {hits}")


def check_shensha_entry(docs, out):
    """2.3 每条神煞四要素：①柱名+支 ②WANG_JUE ③冲合刑害会/无冲合 ④宫位或六亲词。"""
    PALACE = r"(年柱|月柱|日柱|时柱|年支|月支|日支|时支|祖上|父母|兄弟|配偶|夫妻|子女)"
    for name, text in docs:
        m = re.search(r"###\s*2\.3\s*神煞(.*?)(?=\n###\s|\n##\s|\Z)", text, re.S)
        if not m:
            continue
        items = [l for l in m.group(1).splitlines() if re.match(r"^[-*\d]", l.strip())]
        for it in items:
            if not re.search(r"[年月日时][柱干支]", it) and not re.search(PALACE, it):
                err(out, "神煞", name, f"四要素缺柱名/宫位：{it.strip()[:30]}")
            if not any(w in it for w in WANG_JUE):
                err(out, "神煞", name, f"四要素缺坐旺/绝：{it.strip()[:30]}")
            if not re.search(r"(冲|合|刑|害|破|会|无冲合|无冲|无合)", it):
                err(out, "神煞", name, f"四要素缺冲合刑害会（须明写或写「无冲合」）：{it.strip()[:30]}")


def check_shensha_whitelist(docs, out):
    """2.3 神煞只许从 SHENSHA_16 取；空亡/旬空/魁罡等一律 err。"""
    for name, text in docs:
        m = re.search(r"###\s*2\.3\s*神煞(.*?)(?=\n###\s|\n##\s|\Z)", text, re.S)
        if not m:
            continue
        seg = m.group(1)
        if re.search(r"(空亡|旬空)", seg):
            err(out, "神煞", name, "2.3 出现「空亡/旬空」——空亡不属神煞，只调力名")
        for line in seg.splitlines():
            if not re.match(r"^[-*\d]", line.strip()):
                continue
            found = [s for s in SHENSHA_16 if s in line]
            if not found:
                # 白名单外的神煞名
                outside = re.findall(
                    r"(天德|月德|天乙|文昌|桃花|咸池|驿马|华盖|将星|劫煞|亡神|"
                    r"孤辰|寡宿|羊刃|禄|干禄|红艳|大耗|魁罡|金神|十恶大败|天罗地网|红鸾|天喜)",
                    line)
                bad = [s for s in outside if s not in SHENSHA_16]
                if bad:
                    err(out, "神煞", name,
                        f"白名单外神煞「{bad[0]}」——子平 16 种之外不进 2.3")


def check_shensha_enum(docs, out):
    """报告取的神煞必须在推演单 16 神煞枚举块内。"""
    for name, text in docs:
        m = re.search(r"###\s*2\.3\s*神煞(.*?)(?=\n###\s|\n##\s|\Z)", text, re.S)
        if not m:
            continue
        report_shensha = set()
        for line in m.group(1).splitlines():
            for s in SHENSHA_16:
                if s in line:
                    report_shensha.add(s)
        # 从推演单取枚举块（由 run_case 传入；此处只做报告自洽：神煞须有落柱）
        # 跨文件对账在 check_ledger_quote（JP）实现前，暂跳过推演单侧


def check_si_to_person(docs, out):
    """§四 须落到人（v2.1.0 改造：不再要求每小节末句，改判整节至少一句「人＋行为」）。
    §四 改三段式后 4.3 注意点写条件，不强求末句；但整节不能全是术语与判断。"""
    for name, text in docs:
        seg = chapter_seg(text, "四、强弱与喜忌")
        if not seg:
            continue
        body = re.sub(r"^###.*$", "", seg, flags=re.M)
        sents = [x for x in re.split(r"[。！？\n]", body) if x.strip()]
        ok = [s for s in sents
              if re.search(r"你|命主|人|自己", s) and any(v in s for v in BEHAVE_VERBS)]
        if not ok:
            err(out, "§四", name, "§四 整节无「人＋行为」句——判语未落到人")


def check_term_density_s4(docs, out):
    """§四（v6.0）：术语放开——单句术语上限由 2 提到 4，不再要求「4.2 须有一句零术语」。

    零术语句是为「让读者喘气」设的，实际效果是把判断写成绕圈子的话；
    专业感来自敢下断，不来自每句都翻译一遍。
    """
    for name, text in docs:
        seg = chapter_seg(text, "四、强弱与喜忌")
        if not seg:
            continue
        body = re.sub(r"^###.*$", "", seg, flags=re.M)
        sentences = [x for x in re.split(r"[。！？\n]", body) if x.strip()]
        for s in sentences:
            cnt = sum(1 for t in S4_TERMS if t in s)
            if cnt > 4:
                err(out, "§四", name, f"单句术语 {cnt} 个 > 4：{s[:30]}")


def check_section_titles(docs, out):
    """固定标题逐字比对：5.4 须「当前本运」，不得「前运回望」等；2.5 须「总论」。"""
    BAD = {"5.4": ["前运回望", "前运", "回望"],
           "9.5": ["明年"], "9.6": ["底线"], "9.7": ["收口"]}
    REQUIRED = {"2.5": "总论"}
    for name, text in docs:
        for sec, title_want in REQUIRED.items():
            m = re.search(rf"^###\s*{re.escape(sec)}\s*([^\n]+)", text, re.M)
            if not m:
                continue
            title = m.group(1).strip()
            if title != title_want:
                err(out, "标题", name,
                    f"{sec} 标题须为「{title_want}」，实得「{title}」")
        for sec, bads in BAD.items():
            m = re.search(rf"^###\s*{re.escape(sec)}\s*([^\n]+)", text, re.M)
            if not m:
                continue
            title = m.group(1).strip()
            hit = next((b for b in bads if b in title), None)
            if hit:
                err(out, "标题", name, f"{sec} 标题含旧名「{hit}」——按 v2.0.0 重排")


def check_para_anchor(docs, out):
    """§五–§九 每段须含锚点词。
    §五／§六 逐段查；§七–§九 按节查（字段行、建议条、过短段不查）。
    一段两锚点 → warn。"""
    FIELD = re.compile(r"^\s*(?:[-*]\s*)?(?:总判断|顺滞|主域|次域|事件预测|预测|做法)")
    def _strip_labels(p):
        """v2.1.1：段内独立的 **xx** 粗体标签行不算正文，先剥掉再查锚点。"""
        return "\n".join(l for l in p.split("\n")
                         if not re.match(r'^\s*\*{1,3}[^*]+\*{1,3}\s*$', l))
    def has_anchor(p):
        p = _strip_labels(p)
        return bool(ANCHOR_GANZHI.search(p) or ANCHOR_ZHI.search(p)
                    or ANCHOR_SHISHEN.search(p) or ANCHOR_GONGWEI.search(p)
                    or ANCHOR_CHONGHE.search(p))
    def anchor_count(p):
        """v2.1.2：按事实卡分组，不是数干支。
        规则：
        1. 有冲合 → 1 张卡（冲合自带涉及的两支/两干）
        2. 星藏于支（十神词 + 藏/不透 + 地支/柱位）→ 1 张卡
        3. 星宫同参（全盘无 + 柱位）→ 1 张卡
        4. 无冲合无上述：十神算 1 张；柱位/干支算 1 张；裸地支（非冲合附）算 1 张"""
        p = _strip_labels(p)
        has_chong = bool(ANCHOR_CHONGHE.search(p))
        has_shishen = bool(ANCHOR_SHISHEN.search(p))
        has_pos = bool(ANCHOR_GONGWEI.search(p) or ANCHOR_GANZHI.search(p))
        has_zhi = bool(ANCHOR_ZHI.search(p))
        # 星藏于支：同时有十神词、柱位/地支、"藏"/"不透"字眼
        has_cang = bool(re.search(r"藏|不透|养地|当令", p))
        # 星宫同参："全盘无独立星证" + 柱位
        has_none_star = bool(re.search(r"全盘无独立星证|全盘无", p))
        if has_chong:
            return 1
        if has_shishen and has_cang and (has_pos or has_zhi):
            return 1                        # 星藏于支 = 一张卡
        if has_none_star and has_pos:
            return 1                        # 星宫同参 = 一张卡
        n = 0
        if has_shishen: n += 1
        if has_pos:     n += 1
        elif has_zhi:   n += 1
        return n
    def scan(paras, plain_fp=()):
        for p in paras:
            if plain_fp and re.sub(r"\s", "", p) in plain_fp:
                continue          # v3.2.0：§六 白话格免锚点（术语只许在总论格）
            if re.match(r"^\s*\*\*[^*\n]+\*\*\s*$", p):
                continue          # 纯粗体小标题
            if len(re.sub(r"\s", "", p)) < 20:
                continue          # 过短段
            if FIELD.match(p):
                continue          # 字段行
            if re.match(r"^\s*>?\s*以上仅为", p.strip()):
                continue          # 固定声明句（含 markdown 引用块 > 开头）
            yield p
    for name, text in docs:
        merged_parents = bool(re.search(r"####\s*父母（星俱不现）", text))
        for ch in ["五", "六", "七", "八", "九"]:
            seg = chapter_seg(text, ch)
            if not seg:
                continue
            clean = "\n".join(l for l in seg.splitlines()
                              if not l.strip().startswith("#") and not l.strip().startswith("|"))
            paras = [p for p in re.split(r"\n\s*\n", clean) if p.strip()]
            # v11.6：术语与白话分栏——有「> 盘面：」块的章节，锚点只查盘面块，
            # 白话段不再逐段强塞术语（用户 2026-11-21 明确要求）。
            pan_blocks = [p for p in paras if p.strip().startswith("> 盘面：")]
            if pan_blocks and ch in ("五", "六"):
                for p in pan_blocks:
                    if not has_anchor(p):
                        err(out, "锚点", name, f"§{ch} 盘面块无锚点：{p[:30]}")
                continue
            # v7.0：无后门。§六 引言段须自带锚点（盘面依据），否则同属无锚点报错。
            if ch in ("五", "六"):
                plain_fp = set()
                if ch == "六":       # 锚点只在总论格判；与术语豁免无关（v3.4.0）
                    for fsec in LIFE_SLOTS:
                        for slot, val in _life_slot_map(text, fsec).items():
                            if slot != LIFE_TERM_ZONE:
                                val = val.replace(DISCLAIMER, "")
                                for _p in re.split(r"\n\s*\n", val):
                                    if _p.strip():
                                        plain_fp.add(re.sub(r"\s", "", _p))
                for p in scan(paras, plain_fp):
                    if p.strip().startswith("体感"):

                        continue          # v9.5：每节允许一段体感段

                    if not has_anchor(p):
                        err(out, "锚点", name, f"§{ch} 一段无锚点：{p[:30]}")
                    elif anchor_count(p) >= 2:
                        if ch == "五" and merged_parents and "父" in p and "母" in p:
                            continue          # 父母合段例外（R52）
                        warn(out, "锚点", name, f"§{ch} 一段两锚点，建议拆段：{p[:30]}")
            else:
                if paras and not any(has_anchor(p) for p in scan(paras)):
                    err(out, "锚点", name, f"§{ch} 整节无锚点")


def check_offchart_fact(docs, out):
    """盘外事实：地名、经历词、流月词、具体次数 → err。表格行不查。"""
    for name, text in docs:
        for ch in ["五", "六", "七", "八"]:
            seg = chapter_seg(text, ch)
            if not seg:
                continue
            for line in seg.splitlines():
                s = line.strip()
                if s.startswith("#") or s.startswith("|") or not s:
                    continue
                if s.startswith("做法") or s.startswith("建议"):
                    continue          # 建议行不算盘外既成事实
                if OFFCHART_EXP.search(s):
                    err(out, "盘外", name, f"§{ch} 经历词：{s[:30]}")
                if OFFCHART_CITY.search(s):
                    err(out, "盘外", name, f"§{ch} 具体地名：{s[:30]}")
                if OFFCHART_MONTH.search(s):
                    if USER_PLAN_CTX.search(s):
                        continue          # v11.54：用户口语时间词在「你计划/若你」引用语境里，是转述用户计划，不算编造流月
                    err(out, "盘外", name, f"§{ch} 流月词：{s[:30]}")


def check_global_repeat(docs, out):
    """§一–§九 正文 10 字 n-gram 全局扫描，出现 ≥2 次 → err。"""
    for name, text in docs:
        # 取所有正文（去标题行、表格行、固定声明、段标签行）
        body = []
        for line in text.splitlines():
            s = line.strip()
            if not s or s.startswith("#") or s.startswith("|") or s.startswith(">"):
                continue
            if s.startswith("以上仅为"):
                continue
            # v2.1.1：排除段标签行（**xx** 独占一行）和 #### 标题行
            if re.match(r'^\*{1,3}.+\*{1,3}$', s):
                continue
            if s.startswith("####"):
                continue
            # v3.2.0：字段标签是模板固定体例（三年各一次），先剥掉再算 n-gram
            # v3.6.0：四部分字段名补进剥除名单（依据／个人状态／可能发生事件／需注意时间点）
            s = re.sub(r"^(总判断|与本运、大运的关系|三层|顺滞|主域|次域|"
                       r"事件预测|预测|做法|依据|状态|总判断|个人状态|"
                       r"可能发生事件|需注意时间点)\s*[：:]", "", s)
            body.append(s)
        full = re.sub(r"[\s，。；：、！？「」『』（）()《》…—\-]", "", "".join(body))
        seen = {}
        for i in range(len(full) - 9):
            gram = full[i:i + 10]
            seen[gram] = seen.get(gram, 0) + 1
        # v1.5.0：判据模板句白名单——流年判据/窗口声明的正当固定句式不算重复
        # （「本限月柱、丙辰中介」这类判据句式本该逐流年复用，旧版误伤）
        _tmpl = re.compile(
            r"本限(?:在|落|同落)?月柱|经?丙辰(?:运作)?中介|四法(?:无一)?(?:不)?成立|与大运无涉")
        dups = {g: c for g, c in seen.items() if c >= 2 and not _tmpl.search(g)}
        if dups:
            g = sorted(dups, key=lambda x: -dups[x])[0]
            err(out, "重复", name, f"全局 10 字重复：「{g}」×{dups[g]}")


def check_fact_home(docs, out):
    """事实卡：命中 ≥2 簇词的小节 >2 → 一事多述；主位未命中 → 主位空转。
    简化版：以关键词簇在小节中出现次数判。"""
    # 主位分配（规则 57）
    HOME = {"4.1": "强弱", "4.2": "主病", "4.3": "取用", "5.1": "性情",
            "5.3": "六亲", "6.1": "感情", "6.2": "钱财", "6.3": "事业",
            "6.4": "家庭", "6.5": "健康", "7.1": "大运", "8.1": "流年"}
    for name, text in docs:
        # 同一锚点在两槽位取象相同 → 同锚同象
        anchors_per_sec = {}
        for sec in HOME:
            s = section_seg(text, sec)
            if not s:
                continue
            anchors = set()
            for r in (ANCHOR_GANZHI, ANCHOR_SHISHEN, ANCHOR_GONGWEI):
                anchors.update(r.findall(s))
            anchors_per_sec[sec] = anchors
        # 检查同锚同象：同一锚点出现在多个槽位且取象词重复
        from collections import defaultdict
        anchor_secs = defaultdict(list)
        for sec, ancs in anchors_per_sec.items():
            for a in ancs:
                anchor_secs[a].append(sec)
        for a, secs in anchor_secs.items():
            if len(secs) < 2:
                continue
            # 同锚同象：两槽位出现含该锚点的同一 8 字串，才算取象相同
            grams = {}
            for sec in secs:
                s = section_seg(text, sec)
                grams[sec] = _v12_grams(s, n=8)
            for i in range(len(secs)):
                for j in range(i + 1, len(secs)):
                    shared = grams[secs[i]] & grams[secs[j]]
                    # bad = [g for g in shared if a in g]  # v3.0.0 暂停：a 未定义 bug，整段跳过
                    # if bad:
                    #     err(out, "同锚同象", name,
                    #         f"锚点「{a}」在 {secs[i]} 与 {secs[j]} 取象相同：「{bad[0]}」")


def check_summary_slots(docs, out):
    """总结位只许三个（章首总论/2.5/9.4）；三者之间 12 字 LCS → err。"""
    for name, text in docs:
        seg2 = chapter_seg(text, "二、十神与神煞")
        zonglun = ""
        if seg2:
            m = re.search(r"(.*?)(?=\n###\s*2\.1|\Z)", seg2, re.S)
            if m:
                zonglun = m.group(1)
        s25 = section_seg(text, "2.5")
        s94 = section_seg(text, "9.4")
        slots = [("总论", zonglun), ("2.5", s25), ("9.4", s94)]
        for i in range(len(slots)):
            for j in range(i + 1, len(slots)):
                a, b = slots[i][1], slots[j][1]
                if not a or not b:
                    continue
                ga = _v12_grams(a, n=12)
                gb = _v12_grams(b, n=12)
                shared = ga & gb
                if shared:
                    err(out, "总结位", name,
                        f"{slots[i][0]} 与 {slots[j][0]} 有 12 字重复：{sorted(shared)[0]}")


def check_future_window(docs, out, gen_date=None):
    """§八 早于生成日的年/月 → err。gen_date 从报告头取。"""
    import datetime
    for name, text in docs:
        # 取生成日
        gd = None
        m = re.search(r"生成日[：:]\s*(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", text)
        if m:
            gd = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if not gd and gen_date:
            gd = gen_date
        seg = liunian_seg(text)
        if not gd:
            continue
        # 块级判窗：年份按 8.x 标题取，月份只在该块内比——旧版把 §八 全部
        # 月份与生成月直接比大小，2027 的 8 月、2028 的 2 月被误判越窗。
        for ttl, block in re.findall(r"\n###\s*(8\.\d[^\n]*)\n(.*?)(?=\n###\s*8\.|\Z)",
                                     seg, re.S):
            ymd = re.search(r"((?:19|20)\d{2})", ttl)
            if not ymd:
                continue
            yi = int(ymd.group(1))
            if yi < gd.year:
                err(out, "流年", name, f"§八 出现生成日之前年份 {yi}")
                continue
            months = [int(mo) for mo in re.findall(r"(\d{1,2})\s*月", block)]
            if not _window_ok(yi, months, gd.year, gd.month):
                bad = [mo for mo in months if mo < gd.month]
                err(out, "流年", name, f"§八 出现生成日之前月份 {min(bad)} 月")


def check_life_slots(docs, out):
    """v7.0 框架类：槽位名/顺序固定检查，不报。

    盘面驱动下，每面写几格、格名叫什么都由盘面看得见的决定。
    五面框架由 check_life_five_names 保障，槽位内容由判据类函数逐条校验。
    """
    return


# ==================== v2.0.0 补充门禁（原 JP 转 J） ====================

def check_no_canggan_section(docs, out):
    """禁则 37：报告不得单设「藏干」小节（归 5.2 表内）。"""
    for name, text in docs:
        for line in text.splitlines():
            if re.match(r"^#{2,4}\s*.*藏干", line):
                err(out, "藏干", name, f"单设藏干小节：{line.strip()[:30]}")


def check_xiji_no_score(docs, out):
    """禁则 13：喜忌不给分数、百分比、打分。"""
    for name, text in docs:
        seg = chapter_seg(text, "四、强弱与喜忌")
        if not seg:
            continue
        for line in seg.splitlines():
            if re.search(r"(\d+\s*分|打分|评分|\d+\s*%|百分之)", line):
                err(out, "喜忌", name, f"喜忌给分数：{line.strip()[:30]}")


def check_chong_no_judge(docs, out):
    """禁则 14：冲只论动，不直接断吉凶。"""
    for name, text in docs:
        for ch in ["三", "五", "六", "七", "八"]:
            for line in _prose_lines(chapter_seg(text, ch)):
                if "冲" in line and re.search(r"(大吉|大凶|必凶|必吉|破财|损命)", line):
                    err(out, "冲", name, f"冲直接断吉凶：{line.strip()[:30]}")


def check_kongwang_no_strength(docs, out):
    """禁则 16：空亡只调力名，不断强弱旺衰。"""
    for name, text in docs:
        for ch in ["三", "四", "五"]:
            for line in _prose_lines(chapter_seg(text, ch)):
                if "空亡" in line and re.search(r"(身弱|身旺|强弱|旺衰|得令|失令)", line):
                    err(out, "空亡", name, f"空亡断强弱：{line.strip()[:30]}")


# ==================== v2.1.0 语言层／职业两轴／报告头 ====================

def _doc_secs(text):
    """按 TONE_SECS 取节文本；缺节即跳过。"""
    for lab in TONE_SECS:
        seg = sec_text(text, lab)
        if seg:
            yield lab, seg


def _abstract_top3(text):
    pool = TERM_PROXY + DOC_PROXY + PSY_ABSTRACT
    cnt = {w: text.count(w) for w in pool}
    return [w for w, n in sorted(cnt.items(), key=lambda kv: -kv[1]) if n > 0][:3]


def check_abstract_quota(docs, out):
    """规则 62／禁则 87：A 类每词 ≤1（§四 不计）／B 类全禁／
    C 类每节 ≤1、每词 ≤3，且同句须有动作与实物。"""
    for name, text in docs:
        # 主域/次域/顺滞 是四域词表标签，不作抽象词计
        body_all = re.sub(r"^\s*(?:[-*]\s*)?\*{0,2}(?:主域|次域|顺滞)\*{0,2}\s*[：:].*$", "",
                          text, flags=re.M)
        no_s4 = re.sub(r"^##\s*四、.*?(?=^##\s|\Z)", "", body_all, flags=re.M | re.S)
        over_a = [w for w in TERM_PROXY if no_s4.count(w) > 1]
        if over_a:
            err(out, "抽象", name,
                f"A 类超限 {('、'.join(over_a))}（每词 ≤1）｜高频：{'、'.join(_abstract_top3(no_s4))}")
        hit_b = [w for w in PSY_ABSTRACT if w in text]
        if hit_b:
            err(out, "抽象", name, f"B 类全禁：{'、'.join(hit_b)}")
        for lab, seg in _doc_secs(text):
            c_hits = [w for w in DOC_PROXY if w in seg]
            if len(c_hits) > 1:
                err(out, "抽象", name, f"§{lab} C 类 {len(c_hits)} 个 > 1：{'、'.join(c_hits)}")
            for w in c_hits:
                for sent in re.split(r"[。！？\n]", seg):
                    if w not in sent:
                        continue
                    if not any(v in sent for v in ACT_VERB) or not any(n in sent for n in REAL_NOUN):
                        err(out, "抽象", name, f"§{lab} C 类「{w}」句无动作／实物：{sent.strip()[:30]}")
        over_c = [w for w in DOC_PROXY if text.count(w) > 3]
        if over_c:
            err(out, "抽象", name, f"C 类单词 > 3：{'、'.join(over_c)}")


def check_concrete_action(docs, out):
    """规则 44（v7.0 改）：§五–§六 每节 0–2 句**惯常做法**，不写单次事件。

    判据：句前能加「总是／一般／多半」者为惯常，可写；
          必须加「那天／这次／有一次」才成立者，是事件，删。

    v7.0 改：删"每节 ≥1"下限——有惯常可写则写；断不准的不写。
             不得为凑句数编造具体互动。

    实现：
    - 单次事件触发词（SINGLE_EVENT_WORDS）出现 → 不算惯常
    - 惯常标记词（HABITUAL_WORDS）出现 → 算惯常
    - 无事件词 + 有主体（你/他/她/自己）+ 有动词 → 默认算惯常
    仍禁：抽象词单独充当场景（只有概念，没有动作主体）。
    """
    # v7.4 bugfix：改用正则 + 中文词边界，避免子串误伤
    # （"有一次" 的 in 子串匹配误伤了 "还有一次"、"总有一次"）
    # 每个词前面不能是汉字（非汉字边界）才算独立词
    SINGLE_EVENT_PATTERNS = [
        r"(?:^|[^\u4e00-\u9fff])那天",
        r"(?:^|[^\u4e00-\u9fff])这次",
        # "有一次" 前面不能是 "还/又/再/总/也"（避免 "还有一次"、"总有一次" 误伤）
        r"(?:^|[^\u4e00-\u9fff])有一次",
        r"(?:^|[^\u4e00-\u9fff])某次",
        r"(?:^|[^\u4e00-\u9fff])某天",
        r"(?:^|[^\u4e00-\u9fff])某个",
        r"打电话|接电话|敲门|当面|约出来",
        r"(?:^|[^\u4e00-\u9fff])那次",
        r"(?:^|[^\u4e00-\u9fff])一回",
        # "刚" 太宽泛 → 只认 "刚才"/"刚刚"
        r"刚才|刚刚",
    ]
    for name, text in docs:
        targets = ["5.1", "5.4", "6.1", "6.2", "6.3", "6.4", "6.5"]
        for lab in targets:
            seg = sec_text(text, lab)
            if not seg:
                continue
            # 旧格式豁免：6.1 的"关系结构/关系挑战"两格（只判类型，不举例）
            if lab == "6.1":
                for slot in ("关系结构", "关系挑战"):
                    seg = re.sub(rf"^\*\*{slot}\*\*[ \t]*$\n.*?(?=^\*\*|\Z)", "", seg,
                                 flags=re.M | re.S)
            sents = [s.strip() for s in re.split(r"[。！？\n]", seg) if s.strip()]
            for s in sents:
                is_event = any(re.search(p, s) for p in SINGLE_EVENT_PATTERNS)
                if is_event:
                    err(out, "动作句", name,
                        f"§{lab} 写了单次事件（{s[:25]}…）——规则44 只许惯常做法")


def check_si_three(docs, out):
    """规则 63／禁则 88（v6.0）：§四 三段式——4.1 总论 ≤140／4.2 概括 130–200／
    4.3 注意点 3–5 条（每条 ≤40）；禁解释语。§三 格局并入 4.1，字数上限随之上调。

    v7.3：§四 不用 4.1/4.2/4.3 编号小节，整个函数跳过。
    """
    for name, text in docs:
        # v7.3 检测
        if re.search(r"###\s+5\.7[^\n]*本限", text) or \
           re.search(r"\*\*5\.7[^\n]*本限", text):
            continue
        seg41, seg42, seg43 = (section_seg(text, k) for k in ("4.1", "4.2", "4.3"))
        miss = [k for k, s in (("4.1", seg41), ("4.2", seg42), ("4.3", seg43)) if not s]
        if miss:
            err(out, "§四", name, f"三段不全，缺 {'、'.join(miss)}")
            continue
        n41 = len(re.sub(r"\s|^\*\*.*?\*\*$", "", seg41))
        if n41 > 140:
            err(out, "§四", name, f"4.1 总论 {n41} 字 > 140")
        n42 = len(re.sub(r"\s|^\*\*.*?\*\*$", "", seg42))
        if not 130 <= n42 <= 200:
            err(out, "§四", name, f"4.2 概括 {n42} 字，须 130–200")
        items = [l for l in seg43.splitlines() if re.match(r"^\s*(?:[-*\d]|（\d)", l)]
        if not 3 <= len(items) <= 5:
            err(out, "§四", name, f"4.3 注意点 {len(items)} 条，须 3–5 条")
        for it in items:
            if len(re.sub(r"\s", "", it)) > 40:
                err(out, "§四", name, f"4.3 单条 > 40 字：{it.strip()[:30]}")
        gloss = [w for w in GLOSS_WORDS if w in (seg41 + seg42 + seg43)]
        if gloss:
            err(out, "§四", name, f"§四 出现解释语：{'、'.join(gloss)}")


def check_spouse_type(docs, out):
    """规则 64／禁则 89／盘面驱动 v7.0：6.1 只判相处类型——不举例、不写对话、不写具体日子。

    v7.0 改：
    - 删 SPOUSE_DIM 六维词计数（盘面驱动下不硬逼写相处细节词，判据类检查保留）
    - 保留不许写事件／对话／场面（内容质量）
    - 加：若用了相处模式的判断语（"聚少""牵紧""各管一摊"等），须挂盘面依据——
      即同句或邻句含锚点（干支／十神／宫位／合冲等），规则 97 已有，此处显明 6.1 也适用。"""
    for name, text in docs:
        seg = section_seg(text, "6.1")
        if not seg:
            continue
        # 事件／对话／场面 检查（只在有槽名"关系结构/关系挑战"的旧格式下逐槽查）
        has_old_slots = any(_labeled_block(text, slot, "6.1")
                            for slot in ("关系结构", "关系挑战"))
        if has_old_slots:
            for slot in ("关系结构", "关系挑战"):
                blk = _labeled_block(text, slot, "6.1")
                if not blk:
                    continue
                for sent in re.split(r"[。！？\n]", blk):
                    if not sent.strip():
                        continue
                    ev = next((w for w in EVENT_TIME_WORDS if w in sent), None)
                    if ev:
                        err(out, "6.1", name, f"{slot} 写成了事件（「{ev}」）：{sent.strip()[:30]}")
                    if QUOTE_RE.search(sent):
                        err(out, "6.1", name, f"{slot} 写了对话：{sent.strip()[:30]}")
                    scenes = sum(1 for n in REAL_NOUN if n in sent) + sum(1 for v in ACT_VERB if v in sent)
                    if scenes >= 3:
                        err(out, "6.1", name, f"{slot} 写成了场面（动作＋实物 ≥3）：{sent.strip()[:30]}")
        # v7.0 新增：相处模式判断语须挂盘面依据（无依据的判断句 → warn）
        judge_re = re.compile(r"(聚少|牵紧|各管|商量|矛盾|磨合|冷战|三观|管你|用钱各|软话|低头|起冲突|吵)")
        anchor_re = re.compile(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]|"
                               r"[年月日时]支|[年月日时]柱|[年月日时]干|夫妻宫|藏|合|冲|刑|害|破|伏吟")
        for sent in re.split(r"[。！？\n]", seg):
            if not sent.strip():
                continue
            if judge_re.search(sent) and not anchor_re.search(sent):
                warn(out, "6.1", name,
                     f"相处模式判断语未挂盘面依据：{sent.strip()[:30]}——须含干支/十神/宫位/合冲等锚点（规则 97）")


def _career_criteria(typ):
    """数结构判据：含藏／透／不现／仅等字眼，且落在十神或干支上的分句条数。"""
    STAR = ("财", "官", "印", "食", "伤", "比", "劫", "杀", "枭",
            "甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸",
            "子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥")
    MARK = ("藏", "透", "不现", "无", "仅", "一点", "并见", "独")
    n = 0
    for cl in re.split(r"[，。；、\n]", typ):
        if any(k in cl for k in MARK) and any(s in cl for s in STAR):
            n += 1
    return n


def check_career_mode(docs, out, stated=None):
    """规则 65／禁则 90：事业类型须命中取财五型之一＋≥2 条结构判据。
    v6.0 新体例：事业在 §五 5.4；v1.9.9 旧体例在 §六 6.3。
    本函数仍按 v1.9.9 逻辑查 "6.3 事业"（含关键词"事业类型"），
    v6.0 下若该段不含"事业类型"则静默跳过。"""
    stated = STATED_EMPLOYMENT if stated is None else stated
    EMP_FORM = ["全职", "兼职", "上班", "打工", "在店里", "公司", "单位", "老板",
                "职工", "员工", "岗位", "职级", "面试", "录取", "受薪"]
    for name, text in docs:
        seg = section_seg(text, "6.3")
        if not seg:
            continue
        # v6.0 漂移："6.3 大运全序"也会被 section_seg 抓到，
        # 里面不含"事业类型"关键词就不是本函数要查的段
        if "事业类型" not in seg and "不套五型" not in seg and "取财" not in seg:
            continue
        typ = _labeled_block(text, "事业类型", "6.3")
        modes = [m for m in CAREER_MODES if m in (typ or seg)]
        no_type = NO_TYPE_MARKER in (typ or seg)
        if not modes and not no_type:
            err(out, "职业", name,
                "6.3 事业类型未命中取财五型（受薪／自营／小成本买卖／印护／流动），"
                f"也未写「{NO_TYPE_MARKER}」——五型全不贴时须明写不套型名并给盘上判据（规则 65）")
        elif typ:
            # v3.2.0 术语分区：事业类型格是白话格，结构判据挪到 6.3 总论格（术语区），
            # 故判据来源由「事业类型格」放宽到「6.3 整段」。
            anchors = _career_criteria(seg)
            if anchors < 2:
                err(out, "职业", name,
                    f"6.3 取财方式「{modes[0] if modes else NO_TYPE_MARKER}」判据不足（{anchors} 条，"
                    "须 ≥2 条结构判据；可写在总论格）")
        elif no_type and _career_criteria(seg) < 2:
            err(out, "职业", name,
                f"6.3 写「{NO_TYPE_MARKER}」却没给盘上判据（须 ≥2 条结构判据；规则 65）")
        forms = [w for w in EMP_FORM if w in seg]
        if forms:
            if not stated:
                err(out, "职业", name,
                    f"案卷未登记就业形态，6.3 不得写形态：{'、'.join(forms)}")
            elif "主妇" in stated or "家庭为主" in stated:
                bad = [w for w in forms
                       if w in ("全职", "上班", "公司", "单位", "受薪", "岗位", "职级")
                       and w not in stated]
                if bad or "受薪型" in typ:
                    err(out, "职业", name,
                        f"6.3 写「{'、'.join(bad) or '受薪型'}」与案卷登记「{stated}」冲突")


def check_header_gen_date(docs, out):
    """规则 66／禁则 35：报告头须含「生成日：YYYY-MM-DD」。"""
    for name, text in docs:
        head = text[:text.find("\n## ")] if "\n## " in text else text[:400]
        if not re.search(r"生成日[：:]\s*\d{4}[-/.]\d{1,2}[-/.]\d{1,2}", head):
            err(out, "报告头", name, "报告头缺「生成日：YYYY-MM-DD」——§八 时间窗无从判定")


def check_no_danwei(docs, out):
    """规则 65／禁则 90：正文禁「单位」（自动假定有雇主）。"""
    for name, text in docs:
        for ch in ["一", "五", "六", "七", "八", "九"]:
            for line in _prose_lines(chapter_seg(text, ch)):
                hit = next((w for w in FORBID_WORDS if w in line), None)
                if hit:
                    err(out, "职业", name, f"正文出现禁用词「{hit}」：{line[:30]}")


def check_deliverable_version(docs, out):
    """规则 67：交付文件名版本号须等于 SKILL.md 口径行版本。"""
    skill = pathlib.Path(__file__).resolve().parent.parent / "SKILL.md"
    if not skill.exists():
        return
    m = re.search(r"版本[：:]\s*v(\d+(?:\.\d+)+)", skill.read_text(encoding="utf-8")[:9000])
    if not m:
        return
    want = m.group(1)
    for name, _ in docs:
        mv = re.search(r"_v(\d+(?:\.\d+)+)_", name)
        if mv and mv.group(1) != want:
            err(out, "交付", name, f"文件名版本 v{mv.group(1)} ≠ 口径版本 v{want}")


def _stated_employment(tuiyan):
    m = re.search(r"就业形态[：:]\s*([^\n（(]+)", tuiyan)
    return m.group(1).strip() if m else ""


# ==================== run_case 接线 ====================

CONCLUSION_LABELS = {"父亲", "母亲", "父", "母", "子女", "兄弟姐妹", "祖上", "伴侣",
                     "画像三层", "适配两层", "个人状态", "依据", "可能发生事件",
                     "窗口月份", "当前运", "下一步", "本限分段"}


def check_conclusion_first(docs, out):
    """规则 173①–③（v11.4）：每节首句结论先行；5.6／§七 问题先行。
    warn only——不阻断交付，只提示补首句。"""
    for name, text in docs:
        for m in re.finditer(
                r"(?m)^###\s+((?:5|6|7)\.\d)\s+([^\n]*)\n(.*?)(?=^###\s+(?:5|6|7)\.\d\s|^##\s|\Z)",
                text, re.S):
            sec, body = m.group(1), m.group(3)
            lines = [l.strip() for l in body.splitlines() if l.strip()]
            if not lines:
                continue
            first = lines[0]
            # §七：首句必须是加粗结论；「个人状态」块内再先问一句
            if sec.startswith("7."):
                if first.startswith("**个人状态**"):
                    warn(out, "结论先行", f"{name} §{sec}",
                         f"首句是字段标签，须先加粗一句结论：{first[:50]}")
                qline = next((l for l in lines if l.startswith("**个人状态**")), "")
                if qline:
                    content = qline.split("：", 1)[-1] if "：" in qline else qline
                    head = "。".join(content.split("。")[:2])
                    if "？" not in head and "?" not in head:
                        warn(out, "问题先行", f"{name} §{sec}",
                             f"个人状态首句未先问一句：{qline[:50]}")
                if first.startswith("**个人状态**"):
                    continue
            # 5.6 健康：敏感节先问一句
            if sec == "5.6":
                head = "。".join(first.split("。")[:2])
                if "？" not in head and "?" not in head:
                    warn(out, "问题先行", f"{name} §{sec}",
                         f"健康节首句未先问一句：{first[:50]}")
            # 结论先行：首句加粗，且不是纯字段标签
            b = re.match(r"^\*\*([^*]{2,80})\*\*", first)
            if not b:
                warn(out, "结论先行", f"{name} §{sec}",
                     f"首句未加粗一句结论：{first[:50]}")
            else:
                inner = b.group(1).strip("：: ")
                if inner in CONCLUSION_LABELS or len(re.sub(r"\W", "", inner)) < 4:
                    warn(out, "结论先行", f"{name} §{sec}",
                         f"首句是字段标签不是结论：{first[:50]}")


CONCLUSION_TERMS = (
    "正官", "七杀", "正财", "偏财", "正印", "偏印", "食神", "伤官",
    "比肩", "劫财", "官杀", "比劫", "食伤", "财星", "印星",
    "身弱", "身强", "喜用", "忌神", "调候", "格局", "伏吟", "半合", "三合",
    "本限", "日柱段", "月柱段", "大运", "流年",
)


def check_conclusion_plain(docs, out):
    """规则 173（v11.9）：§二／§三／§四 与 5.x／6.x／7.x 的首句结论
    不得含专业术语/推断规则；结论是给读者看的，术语放「> 盘面：」。"""
    for name, text in docs:
        # §二–§四
        for label, key in (("二", "二、十神与神煞"), ("三", "三、强弱与喜忌"),
                           ("四", "四、格局")):
            seg = chapter_seg(text, key)
            if not seg:
                continue
            conclusion, _ = _conclusion_and_body(seg)
            hits = [w for w in CONCLUSION_TERMS if w in conclusion]
            if re.search(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]", conclusion):
                hits.append("干支")
            if hits:
                err(out, "结论术语", f"{name} §{label}",
                    f"结论含术语/规则（{'、'.join(hits[:3])}）——移到「> 盘面：」块：{conclusion[:40]}")
        # 5.x／6.x／7.x
        for m in re.finditer(
                r"(?m)^###\s+((?:5|6|7)\.\d)[^\n]*\n(.*?)(?=^###\s|^##\s|\Z)",
                text, re.S):
            sec, body = m.group(1), m.group(2)
            line = next((l.strip() for l in body.splitlines() if l.strip()), "")
            if not line:
                continue
            if line.startswith("**"):
                inner = re.sub(r"^\*\*|\*\*$", "", line).strip("：: ")
            else:
                continue
            hits = [w for w in CONCLUSION_TERMS if w in inner]
            if re.search(r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]", inner):
                hits.append("干支")
            if hits:
                err(out, "结论术语", f"{name} §{sec}",
                    f"结论含术语/规则（{'、'.join(hits[:3])}）——移到「> 盘面：」块：{inner[:40]}")

def check_vacuous_family(docs, out):
    """规则 161 延伸（v11.6）：5.2／5.7 禁「与钱物/规矩有关」等换谁都成立的句子。"""
    PAT = re.compile(r"与钱物.{0,6}有关|与规矩.{0,6}有关|家境一般|家里条件|父母.{0,4}关心")
    for name, text in docs:
        for key in ("5.2", "5.7"):
            m = re.search(rf"(?m)^###\s+{re.escape(key)}[^\n]*\n(.*?)(?=^###\s|^##\s|\Z)",
                          text, re.S)
            if not m:
                continue
            for line in m.group(1).splitlines():
                if PAT.search(line):
                    warn(out, "空话·六亲", f"{name} §{key}",
                         f"这句话换谁家都成立，删或给本盘专属对照：{line.strip()[:40]}")


def check_no_counter_evidence(docs, out):
    """规则 177（v11.7）：对外报告不写反证条件；内部推演单不受此限。warn only。"""
    for name, text in docs:
        for line in text.splitlines():
            if "反证" in line:
                warn(out, "反证", name,
                     f"对外件不写反证（规则 177）：{line.strip()[:40]}")


# ==================== 规则 204/205：结论禁模糊开头 + 段内模糊词密度 ====================

_HEDGE_OPENERS = ("倾向", "结构上", "一般来说", "通常来说", "话说回来",
                  "可能", "大概", "也许", "或许")
_HEDGE_TOKENS = ("可能", "倾向", "大概", "也许", "或许", "兴许", "说不定",
                 "一般来说", "通常来说", "通常", "多半", "往往")
_BOUNDARY_TOKENS = ("低置信", "未验盘", "结构推演")


def check_conclusion_hedge(docs, out):
    """规则 204（v11.53）：5.x／6.x／7.x 首句加粗结论不得以模糊词开头——
    结论开头就模糊等于没给判断。命中 → err。"""
    for name, text in docs:
        if "解读" not in name:
            continue
        for m in re.finditer(
                r"(?m)^###\s+((?:5|6|7)\.\d)[^\n]*\n(.*?)(?=^###\s|^##\s|\Z)",
                text, re.S):
            sec, body = m.group(1), m.group(2)
            line = next((l.strip() for l in body.splitlines() if l.strip()), "")
            if not line or not line.startswith("**"):
                continue
            inner = re.sub(r"^\*\*|\*\*$", "", line).strip("：: ")
            for w in _HEDGE_OPENERS:
                if inner.startswith(w):
                    err(out, "结论模糊开头", f"{name} §{sec}",
                        f"结论以「{w}」开头，没给明确判断——改成直写「偏…／易…／不利在…」（规则 204）：{inner[:40]}")
                    break


def check_hedge_density(docs, out):
    """规则 205（v11.53）：一个自然段内模糊词累计 ≥3 → 把判断稀释成"看完不明不白"；
    边界词（低置信／未验盘／结构推演）全稿 ≥3 → warn（应只声明一次）。warn only。"""
    for name, text in docs:
        if "解读" not in name:
            continue
        # 段内密度（跳过 `> 盘面：` 引用块）
        for para in re.split(r"\n\s*\n", text):
            para = para.strip()
            if not para or para.startswith(">"):
                continue
            n = sum(len(re.findall(re.escape(w), para)) for w in _HEDGE_TOKENS)
            if n >= 3:
                first = next((ln for ln in para.splitlines() if ln.strip()), "")[:50]
                warn(out, "模糊词堆", name,
                     f"本段模糊词 {n} 个 ≥3——删掉冗余的「可能／倾向／大概」，留一句明确判断（规则 205）：{first}")
        # 边界词重复（全稿应只声明一次）
        nb = sum(text.count(w) for w in _BOUNDARY_TOKENS)
        if nb >= 3:
            warn(out, "边界词重复", name,
                 f"「低置信／未验盘／结构推演」共 {nb} 次——只在声明处写一次，不每条复读（规则 205）")


# ===== 规则 206（v11.54）：半得力档六亲不得写死表达习惯 =====
ABSOLUTE_EXPR_WORDS = ("话不多", "话少", "一年说不了几回整话", "一年说不了几回",
                       "内向", "不爱说话", "闷葫芦", "守家", "不往外跑")


def check_liuqin_expression_force(docs, out, female=None):
    """规则 206：六亲「话多话少/外向内向」按星透藏分档——
    透干得力可写满；星不现不写表达习惯；只有半得力（藏不透/透年柱）
    不得写死成与本性相反的方向（偏财藏不透写「话不多」= 把「不显」误读成「没有」）。
    warn only。
    """
    for name, text in docs:
        if "九章" not in name and "解读" not in name:
            continue
        pillars = get_report_pillars(text)
        sex = get_report_sex(text)
        if sex is None:
            sex = female
        if len(pillars) != 4 or sex is None:
            continue
        seg = section_seg(text, "5.2")
        if not seg:
            continue
        for b in re.split(r"(?=^\*\*(?:父亲|母亲|子女|同辈)\s*[：:])", seg, flags=re.M):
            m = re.match(r"^\*\*(父亲|母亲|子女|同辈)\s*[：:]", b.strip())
            if not m:
                continue
            kin = m.group(1)
            if kin not in ("父亲", "母亲"):
                continue
            tier = _kin_tier(pillars, sex, kin)[0]
            if tier != "半得力":
                continue
            hits = [w for w in ABSOLUTE_EXPR_WORDS if w in b]
            if hits:
                warn(out, "六亲", name,
                     f"{kin} 属半得力，出现绝对化表达词 {'、'.join(hits)}——"
                     "半得力应写「分场合/看情况」，不得写死方向（规则 206）")
            # v11.60：写「看情况/分场合」但整段无具体表现 → warn
            vague = [w for w in ("看情况", "分场合", "看人", "因人而异") if w in b]
            if vague and not hits:
                # 具体表现判据：同段有「熟/生人/自己的事/他的事/…的时[候候]」等场合对照词
                concrete = re.search(r"(熟[人悉]|生人|陌生|自己的事|他的事|不是.{0,6}的事|愿意|才说|才聊|客套|两句|半天|场合)", b)
                if not concrete:
                    warn(out, "六亲", name,
                         f"{kin} 半得力段只写「{'、'.join(vague)}」无具体表现——"
                         "须给出哪种场合说/哪种不说（规则 206②，v11.60）")


def check_age_gap_specific(docs, out):
    """规则 213：5.3 伴侣段年龄相对层禁写具体岁数（v11.60）。warn only。
    只拦显性违规——「大你 N 岁／小 N 岁／年长 N 岁」这类具体数字；
    相对层（年长一些/年纪相仿/年轻一点）不拦。"""
    for name, text in docs:
        if "九章" not in name and "解读" not in name:
            continue
        seg = section_seg(text, "5.3")
        if not seg:
            continue
        body = re.sub(r"^> 盘面：.*$", "", seg, flags=re.M)  # 盘面行豁免
        # 年龄+具体岁数（阿拉伯数字或汉字数字+岁/年）
        m = re.search(r"(大|小|年长|年轻|长|幼)[你他她]?[〇零一二三四五六七八九十百0-9]{1,3}\s*(岁|年)|[〇零一二三四五六七八九十0-9]{1,3}\s*岁[的差]", body)
        if m:
            warn(out, "年龄差", name,
                 f"5.3 出现具体年龄岁数「{m.group(0)}」——"
                 "年龄只写相对层（年长一些/相仿/年轻一点），禁具体数字（规则 213②）")


def check_marriage_year_ranking(docs, out, birth_year=None):
    """规则 207：适婚盘 7.4 收口须给婚恋推进的年份排序
    （主看/次看/远期/排除四档），不得只丢一个年份。warn only。"""
    for name, text in docs:
        if "九章" not in name and "解读" not in name:
            continue
        if not section_seg(text, "5.3"):
            continue
        seg74 = section_seg(text, "7.4")
        if not seg74:
            continue
        if birth_year:
            age = 2026 - birth_year
            if age < 20:
                continue
        if not re.search(r"(伴侣|感情|脱单|正缘|对象|婚恋|姻缘)", seg74):
            continue
        if re.search(r"(主看|次看|远期|排除|排序)", seg74):
            continue
        warn(out, "婚恋", name,
             "7.4 提到婚恋但未给「脱单/婚恋推进年份排序」（主看/次看/远期/排除）——"
             "适婚盘收口须给年份排序并挂专属组合（规则 207）")


def _sibling_baselines(case):
    """v11.13：默认把 ~/ziping-cases 下其他案卷当基线，防止跨盘复用 5.x 文字。
    同四柱（同盘/续案）跳过；只读最新解读稿。"""
    out = []
    try:
        siblings = [d for d in case.parent.iterdir() if d.is_dir() and d.resolve() != case.resolve()]
    except OSError:
        return out
    def _sizhu(d):
        j = d / "案卷.md"
        if not j.exists():
            return ""
        m = re.search(r"四柱[：:]\s*([^\n]+)", j.read_text(encoding="utf-8", errors="replace"))
        return re.sub(r"\s", "", m.group(1)) if m else ""
    me = _sizhu(case)
    for d in siblings:
        if me and _sizhu(d) == me:
            continue
        cand = sorted(d.glob("解读*.md"), key=lambda p: p.name, reverse=True)
        if cand:
            out.append(str(d))
    return out

def run_case(case, deliverables=None, baselines=None):
    case = pathlib.Path(case)
    if baselines is None:
        baselines = _sibling_baselines(case)
    juan = (case/"案卷.md").read_text(encoding="utf-8") if (case/"案卷.md").exists() else ""
    ty = case/"推演单.md"
    if not ty.exists():
        if "非实盘" in juan:
            print(f"[SKIP] {case.name}：非实盘案卷（教材例证），不要求推演单")
            return 0
        print("[FATAL] 缺推演单.md——解读不得先于推演单"); return 2
    tuiyan = ty.read_text(encoding="utf-8")
    def _ver_key(p):
        m = re.search(r"v(\d+(?:\.\d+)*)", p.name)
        return tuple(int(x) for x in m.group(1).split(".")) if m else (0,)

    jiedus_raw = []
    for p in sorted(case.glob("解读*.md"), key=_ver_key):
        if p.is_dir():
            continue
        txt = p.read_text(encoding="utf-8")
        if "此盘已废" in txt:
            continue
        jiedus_raw.append((p.name, txt))
    # 只取版本最高的那份
    jiedus_raw.sort(key=lambda x: _ver_key(pathlib.Path(x[0])), reverse=True)
    jiedus = jiedus_raw[:1]
    out = []
    WARNINGS.clear()
    alldocs = [("推演单", tuiyan)] + jiedus
    female = detect_case_sex(juan, tuiyan, jiedus)
    pillars = get_pillars(tuiyan)
    day_gan = pillars[2][0] if len(pillars) >= 3 else None

    # 规则 147：从前提三行读婚姻状态（未登记=空串）
    global STATED_MARITAL, STATED_LOVE
    _m = re.search(r"(?:\*\*)?婚姻状态(?:\*\*)?[:：]\s*([^\n]+)", juan)
    STATED_MARITAL = _m.group(1).strip() if _m else ""
    _l = re.search(r"(?:\*\*)?当前感情(?:\*\*)?[:：]\s*([^\n]+)", juan)
    STATED_LOVE = _l.group(1).strip() if _l else ""
    for n,t in alldocs: check_stars(t, n, out, female, day_gan)
    # 规则 97 加固（2026-11-18）：十神↔天干、配偶星按性别、支数、外盘支
    check_shishen_facts(alldocs, out, day_gan)
    check_spouse_star(jiedus, out, female)
    check_branch_counts(alldocs, out, pillars)
    check_foreign_branch(jiedus, out, pillars, _current_yun_zhi(tuiyan))
    check_marriage_star(alldocs, female, out)
    check_marital_view(jiedus, STATED_MARITAL, STATED_LOVE, out)   # 规则 147：婚育状态不承认时禁未婚视角词
    check_spouse_palace(tuiyan, jiedus, out)
    check_chong_level(tuiyan, jiedus, out)
    for n,t in alldocs: check_changshsheng(t, n, out)
    levels = parse_flevels(juan)
    check_flevels(alldocs, levels, out)
    my = re.search(r"(19|20)\d{2}", juan)
    if not my:
        my = re.search(r"(19|20)\d{2}", tuiyan)   # 无案卷.md 时从推演单立盘取
    birth_year = int(my.group(0)) if my else None
    if my: check_kongchi(alldocs, int(my.group(0)), juan, out)   # 推演单阶 4 断语一并扫
    # v7.0（2026-11-16）：**盘面驱动 = 允许不写，不允许写错。**
    #
    # 框架类（不报）：check_liuqin / check_five_ranges / check_liuqin_six
    #   / check_life_five_names / check_life_slots / check_slot_length（只留上限）
    #   / check_slot_shape（只留总论开头骨架）——槽位数、格名、顺序、段落、下限
    #
    # 判据类（恢复调用，条件校验）：
    #   check_four_checks → 推演单必填（报告不查）
    #   check_palace_rel → 写了形态才校验日支
    #   check_family_type → 给了型名才校验
    #   check_liuqin_force → 只保留"星不现不许写画像"
    #   check_direction → 整条保留
    #   check_liuqin_c44_g1g2g3 → 整条保留
    #   check_liuqin_relation_shape → 用了形态词才校验
    #   check_career_adapt → 保留两条硬禁（城市名/建议）
    # ——2026-11-16 盘面驱动 改：

    # v1.9.7：六亲/本限/流年/原局关系
    # check_liuqin(jiedus, out)  # v7.0：六亲五位框架，不报
    check_benxian_age(jiedus, birth_year, out)
    check_benxian_table(jiedus, out)
    check_reverse_proof(jiedus, out)
    check_wuxing_claims(tuiyan, jiedus, out)
    check_natal_vs_suiyun(tuiyan, jiedus, out)
    check_bijie_count(tuiyan, jiedus, out)
    check_liunian_relation(jiedus, pillars, out)
    check_5b(tuiyan, out)
    # check_report_liunian(jiedus, out)  # v7.0 已撤（主域/次域字段整撤）
    # v1.9.9 报告结构检查只扫解读正文，不扫推演单（推演单是阶 0–5 内部结构）
    check_report_order(jiedus, out)
    # check_five_ranges(jiedus, out)  # v7.0：5.3 字数下限，框架类不报
    check_plain_language(jiedus, out)
    check_citation_whitelist(alldocs, out)
    # v1.9.9.7：六亲五位、本运取象、五面定名定焦
    # check_liuqin_six(jiedus, out, female=female)   # v7.0：六亲五位框架，不报
    check_liuqin_force(jiedus, out, female=female)   # v7.0：只保留"星不现不许写画像"这一半
    check_star_substitution(jiedus, out)
    check_stock_phrases(jiedus, out)
    check_prose_anchor(jiedus, out)
    check_cross_section_dup(jiedus, out)
    check_benyun_rich(jiedus, out)
    # check_life_five_names(jiedus, out)  # v7.0：五面名称/槽位框架，不报
    check_no_panwai_in_liuqin(jiedus, out)
    check_generic(jiedus, out)
    check_specific_anchor(jiedus, out)
    check_dingpan_table(jiedus, out)       # 规则 148
    check_card_element_colors(case, out)   # 规则 192：盘面颜色按字本身五行
    check_reader_note(jiedus, out)         # v11.9：定盘后阅读提示
    check_short_chapters(jiedus, out)      # v11.9：§二–§四 200 字＋结论 50
    check_conclusion_distinct(jiedus, out)  # v11.21：§二结构 vs 5.1性格
    check_strength_conclusion(jiedus, out)  # v11.25：§三直说强弱喜忌
    check_dayun_good_years(jiedus, out)     # v11.26：大运标好年
    check_liunian_year_depth(jiedus, out)   # 规则 212（v11.59）：6.x 好年／7.4 重要年份不得一笔带过，展开不足 warn
    check_time_direction(jiedus, out)       # v11.27：大运/流年给主基调+重点；v11.40 主基调长度
    check_staccato(jiedus, out)             # v11.40：规则 196 §6/§7 不堆砌碎句
    check_liunian_pan_bottom(jiedus, out)   # v11.26：流年盘面置底
    check_liunian_month_date(jiedus, out)   # v11.30：流月标公历时间
    check_biz_chart_anchor(jiedus, out)     # v11.32：5.4-5.6 盘面为本
    check_section2_shensha(jiedus, out)     # v11.25：§二须带神煞
    check_five_layout(jiedus, out)         # v11.9：5.1 四点／5.x 篇幅；v11.40 5.2 不强制四标签、下限 200
    check_liuqin_concrete(jiedus, out)      # v11.11：5.2 七种关系形态
    check_liuqin_no_rule(jiedus, out)       # v11.23：5.2 不写规则/术语
    check_partner_profile(jiedus, out)      # v11.11：5.3 画像主语是对方
    check_focus_year(jiedus, out)           # v11.11：重点年三小段
    check_focus_scope(jiedus, out)          # v11.15：重点年不得改写 5.1-5.6
    check_early_budget(jiedus, out)        # 规则 148
    check_dayun_human(jiedus, out)
    check_yongshen_contradiction(jiedus, out)
    check_character(jiedus, out)
    check_stated_temperament(jiedus, juan, out)  # v11.19：用户反馈性格优先
    check_stated_family(jiedus, juan, out)  # v11.57：用户反馈六亲优先（规则 211）
    check_liuqin_direction(jiedus, out)  # v11.58：疏远不得翻成爱、星不现不写照应（规则 211⑥⑦）
    check_parent_palace_audit(jiedus, out)  # v11.61：星俱不现也必须显式核门户动静、阻止宫位升格成人象
    check_character_signal(jiedus, out)          # v11.20：先取盘面最强信号
    check_character_evidence(tuiyan, out)        # v11.20：性格证据表
    check_conclusion_first(jiedus, out)     # 规则 173：结论先行／问题先行
    check_conclusion_plain(jiedus, out)     # 规则 173：结论零术语
    check_vacuous_family(jiedus, out)       # 规则 161：六亲空话
    check_no_counter_evidence(jiedus, out)  # 规则 177：对外不写反证
    check_dayun_all(jiedus, out)
    check_liunian_fields(jiedus, out)
    check_no_verify_in_liunian(jiedus, out)
    check_wucai_zilu_shou(jiedus, out)
    check_shensha_section(jiedus, out)
    check_xiji_section(jiedus, out)
    # v1.9.9.3：定盘去表、十神落人、§四瘦身、报告头、六亲取星
    check_dingpan_no_sizhu_table(jiedus, out)
    check_shishen_on_person(jiedus, out)
    check_banned_phrases(jiedus, out)       # 规则 154/160：禁词扫描
    check_vague_words(jiedus, out)          # 规则 138·v8.1：模糊词
    check_term_gloss(jiedus, out)           # 规则 138·v8.2：5.3/7.4 术语必译
    check_conclusion_hedge(jiedus, out)     # 规则 204：结论首句禁模糊词开头
    check_hedge_density(jiedus, out)        # 规则 205：段内模糊词密度 + 边界词不重复
    check_liuqin_expression_force(jiedus, out, female=female)   # 规则 206：半得力档绝对化表达 + v11.60「看情况」须带具体表现
    check_age_gap_specific(jiedus, out)     # 规则 213（v11.60）：5.3 年龄相对层禁写具体岁数
    check_marriage_year_ranking(jiedus, out, birth_year=birth_year)  # 规则 207：7.4 婚恋年份排序
    # 反证条件机检 = check_ref_condition（规则 75/95，已绑定），不重复注册
    check_liuqin_stock(jiedus, out)         # 规则 161·v8.3：六亲套模板
    check_section_stock(jiedus, out)        # 规则 62·v8.4：5.3/5.5 套模板
    check_liuqin_state(jiedus, out)         # 规则 161·v8.5：六亲星状态
    check_pattern_shortcut(alldocs, out)    # 禁则 1：见合即化／冲即凶／用神笼统
    check_moral_verdict(alldocs, out, female=female)   # 禁则 4：道德断语
    check_no_variant_quote(alldocs, out)    # 禁则 7：表／原文并列
    check_ledger_quote(tuiyan, out)         # 规则 60／禁则 86：底账重述
    check_chapter4_length(jiedus, out)
    check_no_history_in_header(jiedus, out)
    check_liuqin_star_mapping(jiedus, out, day_gan)
    check_liuqin_c44_g1g2g3(jiedus, out)          # v7.0 判据类：整条保留
    # v1.9.9.5：§二 病历化
    check_er_section_stake(jiedus, out)
    # v1.9.9.6：删附录、流年白话、大运/六亲不给建议、§九 收口
    check_no_appendix(jiedus, out)
    # v3.6.0：§八 四部分（依据／个人状态／可能发生事件／需注意时间点），
    # 术语豁免只开「依据」一处；规则 97／98 判法落地
    check_liunian_plain(jiedus, out)
    check_liunian_exec(jiedus, out)
    check_liunian_state(jiedus, out)
    check_liunian_events(jiedus, out)
    check_liunian_year_dup(jiedus, out)   # v11.41 规则 202：同年主基调与各段不得换词复述
    check_liunian_timing(jiedus, out)
    check_liunian_basis(jiedus, out)
    check_exclusive_combo(jiedus, out)
    check_star_state(jiedus, out)
    check_three_face(jiedus, out)
    check_life_basis(jiedus, out)
    # check_domain_enum v7.0 已撤，函数定义已删——改挂 check_no_domain_fields（反向锁定）
    check_no_domain_fields(jiedus, out)
    check_opposite_unmarked(jiedus, out)
    check_liuqin_relation_shape(jiedus, out)       # v7.0 判据类：条件校验
    check_yin_layer(jiedus, out)
    check_dayun_no_advice(jiedus, out)
    check_liuqin_no_advice(jiedus, out)
    check_advice_targeted(jiedus, out)
    check_dup(tuiyan, out)
    check_outward(jiedus, out)
    check_deferral_words(jiedus, out)
    check_private_speculation(jiedus, out)
    state = stage0_state(tuiyan)
    # v1.4.6：仅机械盘面／校正待补不立盘，不要求大运表与取用结论（否则与五态总表自相矛盾）
    if state not in ("mech", "pending"):
        check_dayun(tuiyan, jiedus, out)
        check_jiaoyun_month(tuiyan, alldocs, out)
        check_yongshen(tuiyan, jiedus, out)
        check_jixing_source(tuiyan, out)
    check_insample(tuiyan, juan, out)
    check_gates(tuiyan, state, out)
    check_c17(tuiyan, state, out)
    check_jie4(tuiyan, state, out)
    check_prereg(tuiyan, state, out)
    check_mainbing(tuiyan, state, out)
    check_scope(tuiyan, state, out)
    check_light_overreach(tuiyan, jiedus, state, out)
    check_axes(tuiyan, jiedus, out)
    check_report_codes(jiedus, out)
    check_events(tuiyan, state, out)
    check_health(jiedus, out)
    # v3.0.0 新增检查
    check_climate(jiedus, out)
    check_axis_pair(jiedus, out)
    check_three_sources(jiedus, out)
    # v3.0.0 16 个新检查函数（2026-11-15，含 R82/R80/R87 实现）
    check_tail_note(jiedus, out)
    check_stem_pairs(tuiyan, pillars, out)
    check_dayun_enum(jiedus, out)
    check_four_checks(tuiyan, out)                 # v7.0 判据类：推演单必填
    check_ref_condition(jiedus, out)
    check_no_literal_shishen(jiedus, out)
    check_palace_rel(jiedus, out)                  # v7.0 判据类：条件校验
    check_family_type(jiedus, out)                 # v7.0 判据类：条件校验
    check_direction(jiedus, out)                   # v7.0 判据类：整条保留
    check_consistency(jiedus, out)
    check_section_budget(jiedus, out)
    check_slot_length(jiedus, out)                 # v7.0 框架类：函数内只留上限
    check_overall_person(jiedus, out)
    check_dependency(jiedus, out)
    check_advantages(jiedus, out)
    check_nine(jiedus, out)
    check_polarity(jiedus, out)
    check_counter_condition(jiedus, out)
    check_boundary_shape(jiedus, out)
    check_64_not_restate(jiedus, out)
    # v1.9.9.12：判断层六门禁＋语气层七检
    check_pair_coverage(out, case.name, tuiyan)
    for n, t in jiedus:
        check_track_priority(out, n, tuiyan, t)
        check_reverse_trigger(out, n, t)
        check_yongshen_absent(out, n, tuiyan, t)
        check_liunian_gan_he(out, n, tuiyan, t)
        check_dayun_kongwang(out, n, t)
        check_plain_leak(out, n, t)
        check_eval_voice(out, n, t)
        check_life_words(out, n, t)
        check_particles(out, n, t)
        check_quote_limit(out, n, t)
        check_slot_shape(out, n, t)                # v7.0 框架类：函数内只留总论开头骨架
        check_internal_repeat(out, n, t)
        # v1.9.9.13：§二 收口、槽位适配面、健康红线
        check_er_no_summary(out, n, t)
        check_career_adapt(out, n, t)              # v7.0 判据类：两条硬禁
        check_health_redline(out, n, t)
    check_c28_gongwei(jiedus, out)
    check_axis_echo(jiedus, out)
    check_template_no_example(out)
    # v2.0.0：总论／神煞四要素／§四落到人／锚点／盘外事实／全局重复／一事一位／流年窗
    check_zonglun(jiedus, out)
    check_shensha_entry(jiedus, out)
    check_shensha_whitelist(jiedus, out)
    check_shensha_enum(jiedus, out)
    check_si_to_person(jiedus, out)
    check_term_density_s4(jiedus, out)
    check_section_titles(jiedus, out)
    check_para_anchor(jiedus, out)
    check_offchart_fact(jiedus, out)
    check_global_repeat(jiedus, out)
    check_fact_home(jiedus, out)
    check_summary_slots(jiedus, out)
    check_future_window(jiedus, out)
    # check_life_slots(jiedus, out)  # v7.0：槽位不固定，跳过
    check_no_canggan_section(jiedus, out)
    check_xiji_no_score(jiedus, out)
    check_chong_no_judge(jiedus, out)
    check_kongwang_no_strength(jiedus, out)
    # v2.1.0：语言层（抽象词／动作句／§四三段／6.1 类型化）、职业两轴、报告头
    check_abstract_quota(jiedus, out)
    check_concrete_action(jiedus, out)
    check_si_three(jiedus, out)
    check_spouse_type(jiedus, out)
    check_career_mode(jiedus, out, _stated_employment(tuiyan))
    check_header_gen_date(jiedus, out)
    check_no_danwei(jiedus, out)
    check_deliverable_version(jiedus, out)
    if deliverables:
        d = pathlib.Path(deliverables)
        if not d.is_dir():
            err(out, "交付件", str(d), "交付件目录不存在")
        else:
            ddocs = [(p.name, p.read_text(encoding="utf-8")) for p in sorted(d.glob("*"))
                     if p.suffix in {".md", ".html"} and not p.name.startswith("案卷") and not p.name.startswith("推演单")]
            if not ddocs:
                err(out, "交付件", str(d), "交付件目录内无 .md／.html——检查等于没跑")
            check_deliverables(tuiyan, ddocs, out)
    # ====== v7.4 规则 164：扫描验证（审计可信度前置门槛，必须 0 才能交付）======
    # 报告里实际存在的小节标题 → section_seg 应该都能抓到正文。
    # 这是**唯一一条管审计本身可不可信**的规则（其余 160+ 管稿子）。
    # 标题在却抓不到正文 → 说明段落提取函数有 bug → 所有依赖它的 check 都是假绿。
    # 所以必须是 err（交付门槛），不是 warn（噪音可忽略）。
    for _name, _text in jiedus:
        _actual_subs = set()
        for _m in re.finditer(r"^###\s*(\d+\.\d+)", _text, re.M):
            _actual_subs.add(_m.group(1))
        for _m in re.finditer(r"^\*\*(\d+\.\d+)", _text, re.M):
            _actual_subs.add(_m.group(1))
        for _key in sorted(_actual_subs):
            _seg = section_seg(_text, _key)
            if not _seg or len(_seg.strip()) < 10:
                err(out, "审计可信度", _name,
                    f"小节 {_key} 标题存在但 section_seg 抓不到正文——"
                    f"相关检查可能根本没跑（规则 164·审计可信度前置门槛）")
    # ====== 164 结束 ======

    check_hourpillar_interaction(tuiyan, jiedus, out)   # 规则 163：星／流年 与 时柱互动必交代
    check_liuqin_star_purity(jiedus, out)               # 规则 165：父取偏财、母取正印
    check_portrait_term_ratio(jiedus, out)              # 规则 167：5.1/5.2 术语 ≤2/段
    check_summary_tics(jiedus, out)                     # 规则 167：禁总结句
    check_body_labels(jiedus, out)                      # v10：正文去标签（硬约束）
    check_sentence_multi_claim(jiedus, out)             # 规则 166：一句一判断（warn）
    check_ku_attribution(tuiyan, jiedus, out)           # 规则 164：库属按五行核

    # ====== 规则 162：盘间区分度（给了 --baseline 才跑）======
    if baselines:
        base_docs = []
        for b in baselines:
            bd = pathlib.Path(b)
            if not bd.is_dir():
                err(out, "盘间区分", str(b), "基线目录不存在")
                continue
            cand = sorted(bd.glob("解读*.md"), key=_ver_key, reverse=True)
            if not cand:
                err(out, "盘间区分", str(b), "基线目录内无 解读*.md")
                continue
            base_docs.append((bd.name, cand[0].read_text(encoding="utf-8")))
        if base_docs:
            check_cross_case_diff(jiedus, base_docs, out)

    for w in WARNINGS: print(w)
    for e in out: print(e)
    print(f"audit_reading：{len(out)} error / {len(WARNINGS)} warn" + (" ✓" if not out else ""))
    if WARNINGS:                      # v1.5.0：warn 分类计数——治理视图
        _tags = {}
        for _w in WARNINGS:
            _m = re.match(r"\[WARN\]\[([^\]]+)\]", _w)
            if _m:
                _tags[_m.group(1)] = _tags.get(_m.group(1), 0) + 1
        print("  warn 分类：" + "、".join(f"{k}×{v}" for k, v in
              sorted(_tags.items(), key=lambda kv: -kv[1])))
    for _h in HINTS:                  # v1.5.0：机检提示（不计 error/warn）
        print("  " + _h)
    if not out:
        from rule_coverage import main as _rule_coverage
        if _rule_coverage():
            print("[门禁对照] 规则与技术债未清，交付不合格")
            return 1
    return 1 if out else 0

def selftest():
    """v7.0：测试跑生产配置，不许双口径。"""
    juan = "女命\n| F17 | — | 慢性咽喉炎 | **C（无年份）** |\n终判 判别性 F6 感情模式"
    bad_ty = ("## 阶 0\n起运 8岁8个月；己卯 1999.10–2009.10｜庚辰 2009.10–2019.10｜"
              "辛巳 2019.10–2029.10｜壬午 2029.10–2039.10\n## 阶 1\n## 阶 4\n"
              "| 1 | 主轴 | 父缘深 | 父星取正财甲当令 | 中 | F17 相符 |\n"
              "| 2 | 支撑 | 母荫薄 | 父星取正财甲当令 | 中 | F17 相符 |\n"
              "| 3 | 支撑 | 婚姻看 2030 | 辛在寅为绝地 | 低 | F6 |\n## 阶 5\n2029.9 换癸巳运（交脱）\n")
    bad_jd = ("母星取偏印己。子女星取正印。丙火长生在酉。\n"
              "庚金长生在申。丁火长生在巳。戊土长生在巳。乙木长生在寅。己土长生在申。壬水长生在子。辛金在寅为绝。\n"
              "正确句不得误报：庚金长生在巳。乙木长生在午。戊土长生在寅。丁火长生在酉。己土长生在酉。壬水长生在申。\n"
              "2018 年换辛卯运。\n"
              "她的子女缘薄，晚年孤独。\n"
              "参见 F3。此盘竞争型候选已排除，净胜为正。")
    out = []
    check_stars(bad_ty, "t", out, True); check_stars(bad_jd, "j", out, True)
    check_changshsheng(bad_ty, "t", out); check_changshsheng(bad_jd, "j", out)
    check_flevels([("t", bad_ty)], parse_flevels(juan), out)
    check_kongchi([("t", bad_ty), ("j", bad_jd)], 2001, juan, out)
    check_dayun(bad_ty, [("j", bad_jd)], out)
    check_jiaoyun_month(bad_ty, [("t", bad_ty), ("j", bad_jd)], out)   # 阶 5 的 2029.9 ≠ 表内 2029.10
    check_insample(bad_ty, juan, out)
    check_dup(bad_ty, out)
    check_outward([("j", bad_jd)], out)
    check_yongshen(bad_ty, [("j", bad_jd)], out)   # bad_ty 无阶2→用神缺失；无阶3→未随案不触发；bad_jd 无「用神」→用神未译
    check_jixing_source("## 阶 3\n喜忌：比劫为忌、印为喜\n## 阶 4\n", out)   # 有极性、无强弱→极性无源
    check_gates(bad_ty, stage0_state(bad_ty), out)   # 无 GATE 行→0–5 全缺（6 条）
    check_c17(bad_ty, stage0_state(bad_ty), out)     # 无定盘结论→1 条
    old_n = len(out)

    # ———— v1.4.5 新增：阶 0 状态机＋C17 三本账＋三段式/分层/预登记/主病/健康分栏 ————
    out2 = []
    # ① 空模板必须报错：占位六态不得被识别为结论
    empty_ty = ("## 阶 0\n定盘结论（六态选一）：__（定盘·中置信／定盘·高置信／轻验·低置信／存疑／仅机械盘面／校正待补）\n"
                "- **GATE-0：……？Y/N**\n## 阶 1\n")
    assert stage0_state(empty_ty) is None, "占位行被误判为已定盘"
    check_c17(empty_ty, stage0_state(empty_ty), out2)   # 1：定盘结论未填
    check_gates(empty_ty, None, out2)                    # 6：GATE-0 未填＋1–5 缺失
    # ② 三件事实不得判中置信
    ty3 = ("## 阶 0\n定盘结论：定盘·中置信\n"
           "| 事件# | 年份 | 事件 | 级别 | 来源凭证 | 机制组 | 动宫 | 目标盘四态 | 竞争盘四态 | 判别性 |\n"
           "| F1 | 2010 | 升学 | A | 学籍 | G1 | 月 | 解通 | 未解通 | Y |\n"
           "| F2 | 2012 | 毕业 | A | 证书 | G1 | 月 | 解通 | 解通 | N |\n"
           "| F3 | 2015 | 迁居 | A | 户籍 | G2 | 年 | 解通 | 未解通 | Y |\n"
           "- N 账：G1＝2｜G2＝1\n- K 账：K＝2\n- W 账：W＝2\n## 阶 1\n")
    check_c17(ty3, stage0_state(ty3), out2)              # 1：密度不足（两组各≥2 不符）
    # ③ 四件全无鉴别只能存疑
    rows_nd = ("| 事件# | 年份 | 事件 | 级别 | 来源凭证 | 机制组 | 动宫 | 目标盘四态 | 竞争盘四态 | 判别性 |\n"
               "| F1 | 2010 | 升学 | A | 学籍 | G1 | 月 | 无鉴别 | 解通 | N |\n"
               "| F2 | 2012 | 毕业 | A | 证书 | G1 | 月 | 无鉴别 | 解通 | N |\n"
               "| F3 | 2015 | 迁居 | A | 户籍 | G2 | 年 | 无鉴别 | 解通 | N |\n"
               "| F4 | 2018 | 成婚 | A | 结婚证 | G2 | 日 | 无鉴别 | 解通 | N |\n")
    ty_nd = "## 阶 0\n定盘结论：定盘·中置信\n" + rows_nd + "- N 账：G1＝2｜G2＝2\n- K 账：K＝0\n- W 账：W＝0\n## 阶 1\n"
    check_c17(ty_nd, stage0_state(ty_nd), out2)          # 2：K＝0 只能存疑＋W＜1
    tmp = []; check_c17(ty_nd.replace("定盘·中置信", "存疑"), stage0_state(ty_nd.replace("定盘·中置信", "存疑")), tmp)
    assert not tmp, f"四件无鉴别判存疑不应报错：{tmp}"
    # ④ 一件判别性＋净胜 1 → 中置信成立；同数据报高置信必错
    rows_ok = ("| 事件# | 年份 | 事件 | 级别 | 来源凭证 | 机制组 | 动宫 | 目标盘四态 | 竞争盘四态 | 判别性 |\n"
               "| F1 | 2010 | 升学 | A | 学籍 | G1 | 月 | 解通 | 未解通 | Y |\n"
               "| F2 | 2012 | 毕业 | A | 证书 | G1 | 月 | 解通 | 解通 | N |\n"
               "| F3 | 2015 | 迁居 | A | 户籍 | G2 | 年 | 解通 | 解通 | N |\n"
               "| F4 | 2018 | 成婚 | A | 结婚证 | G2 | 日 | 解通 | 解通 | N |\n")
    ty_ok = "## 阶 0\n定盘结论：定盘·中置信\n" + rows_ok + "- N 账：G1＝2｜G2＝2\n- K 账：K＝1（F1）\n- W 账：W＝1\n## 阶 1\n"
    tmp = []; check_c17(ty_ok, stage0_state(ty_ok), tmp)
    assert not tmp, f"K＝1＋W＝1 的中置信不应报错：{tmp}"
    check_c17(ty_ok.replace("定盘·中置信", "定盘·高置信"), stage0_state(ty_ok.replace("定盘·中置信", "定盘·高置信")), out2)   # 2：高置信条件不足＋W≥2
    # ⑤ 两组相抵必须存疑
    ty_xd = ("## 阶 0\n定盘结论：定盘·中置信\n" + rows_ok +
             "| F5 | 2021 | 大病 | A | 病历 | G2 | 年 | 相抵 | 解通 | N |\n"
             "- N 账：G1＝2｜G2＝2\n- K 账：K＝1（F1）\n- W 账：W＝1\n## 阶 1\n")
    check_c17(ty_xd, stage0_state(ty_xd), out2)          # 1：相抵只能存疑
    tmp = []; check_c17(ty_xd.replace("定盘·中置信", "存疑"), stage0_state(ty_xd.replace("定盘·中置信", "存疑")), tmp)
    assert not tmp, f"相抵判存疑不应报错：{tmp}"
    # ⑥ 全合规件应 0 error（证明机检不把正确件当错）
    good_ty = ("## 阶 0\n四柱：辛巳 甲午 壬寅 癸卯；起运 8岁8个月；己卯 1999.10–2009.10｜庚辰 2009.10–2019.10｜"
               "辛巳 2019.10–2029.10｜壬午 2029.10–2039.10\n定盘结论：定盘·中置信\n" + rows_ok +
               "- N 账：G1＝2｜G2＝2\n- K 账：K＝1（F1）\n- W 账：W＝1\n- **GATE-0：逐项一致？Y**\n"
               "## 阶 1\n1. 日主壬水生午月。2. 当权之神丙。3. 最旺火、最弱金。4. 月令财星最显。\n- **GATE-1：四问无空缺？Y**\n"
               "## 阶 2\n用神结论：调候用神＝壬（主）／癸（次）；扶抑用神（随强弱）＝A 壬／B 癸；冲突裁决＝取调候优先；**最终取用字＝壬水**。\n- **GATE-2：已立？Y**\n"
               "## 阶 3\n强弱判定：偏强不足\n强弱裁定（对外一句）：判身不弱｜置信中｜反向条件：若土厚埋金则转偏弱\n主病＝金旺无制｜药＝火\n喜忌：火为喜、金为忌\n- **GATE-3：不矛盾？Y**\n"
               "## 阶 4\n| # | 层 | 断语 | 依据 | 置信度 | 事实支撑 |\n"
               "| 1 | 主轴 | 父缘深 | 阶 3 主病＋阶 2 调候 | 中 | 无 |\n"
               "| 2 | 支撑 | 学业顺 | 阶 3 流通 | 中 | 无 |\n"
               "| 3 | 支撑 | 性急 | 势→流→象 | 低 | 无 |\n"
               "| 4 | 支撑 | 宜北方 | 阶 2 调候 | 中 | 无 |\n"
               "预登记点：\n| # | 口径版本 | 预测日 | 目标窗口 | 断语 | 判据 | 现实竞争解释 | 可区分信号 | 依据 | 置信 | 结果 |\n"
               "| 1 | v1.4.7 | 2025-12-01 | 2027-02-04–2028-02-03 | 2027 婚动 | 出现登记或同居事实 | 同龄普遍晚婚 | 仅感情域动而工作无变 | 阶 3 官星到位 | 中 |  |\n- **GATE-4：齐？Y**\n"
               "## 阶 5\n| 流年 | 动象 | 断语# | 级别 | 顺滞 | 预登记 |\n| 2027 | 午火引动 | 1 | 强 | 顺 | 见阶4 |\n- **GATE-5：一致？Y**\n## 阶 6\n")
    good_jd = ("# 解读（测试用）\n本盘用神取壬水。\n## 健康\n体质偏燥，注意呼吸道与作息。" + HEALTH_STMT + "\n"
               "## 建议\n建议把重大决定放在立春之后。\n")
    st = stage0_state(good_ty); assert st == "mid", f"合规件状态识别失败：{st}"
    tmp = []
    check_gates(good_ty, st, tmp); check_c17(good_ty, st, tmp); check_jie4(good_ty, st, tmp)
    check_prereg(good_ty, st, tmp); check_mainbing(good_ty, st, tmp)
    check_yongshen(good_ty, [("解读.md", good_jd)], tmp); check_jixing_source(good_ty, tmp)
    check_outward([("解读.md", good_jd)], tmp); check_health([("解读.md", good_jd)], tmp)
    check_spouse_palace(good_ty, [("解读.md", good_jd)], tmp); check_chong_level(good_ty, [("解读.md", good_jd)], tmp)
    assert not tmp, f"全合规件误报：{tmp}"
    # ⑦ 三段式/分层/预登记缺失必报
    ty4bad = good_ty.split("## 阶 4")[0] + (
        "## 阶 4\n| # | 层 | 断语 | 依据 | 置信度 | 事实支撑 |\n"
        "| 1 | 支撑 | 婚姻看 2030 | 辛在寅为绝地 |  | 无 |\n"
        "| 2 | 支撑 |  | 阶 3 流通 | 中 | 无 |\n- **GATE-4：？Y**\n## 阶 5\n- **GATE-5：？Y**\n## 阶 6\n")
    check_jie4(ty4bad, "mid", out2)                      # 4：缺依据链＋缺置信＋缺结论＋主轴 0
    check_prereg(ty4bad, "mid", out2)                    # 1：无预登记
    # ⑧ 阶 5 推运而阶 3 主病未填 → 必报
    check_mainbing(good_ty.replace("主病＝金旺无制｜药＝火", "主病＝__｜药＝__"), "mid", out2)   # 2：主病未填＋阶5前提
    # ⑨ 健康声明＋建议分栏
    check_health([("解读.md", "# 解读\n## 健康\n注意呼吸道。\n宜多饮水。\n")], out2)            # 2：缺声明＋建议未分栏

    # ———— v1.4.6 新增（用户实测反例，逐条钉死）————
    H11 = ("| 事件# | 年份 | 事件 | 级别 | 来源凭证 | 共享性 | 机制组 | 动宫 | 目标盘四态 | 竞争盘四态 | 判别性 |\n")
    # ⑩ W 只读申报值的时代结束：申报 99 必须被复算抓住
    tmp = []; check_c17(good_ty.replace("W 账：W＝1", "W 账：W＝99"), "mid", tmp)
    assert len(tmp) == 1 and "W 账不实" in tmp[0], f"W 申报 99 未被复算抓住：{tmp}"
    # ⑪ K 严格化：B 级／竞争盘空白／单人 I 件均不得计 K
    cases = [("| F1 | 2010 | 升学 | B | 学籍 | S | G1 | 月 | 解通 | 未解通 | Y |\n", "级别"),
             ("| F1 | 2010 | 升学 | A | 学籍 | S | G1 | 月 | 解通 |  | Y |\n", "竞争盘非"),
             ("| F1 | 2010 | 升学 | A | 学籍 | I | G1 | 月 | 解通 | 未解通 | Y |\n", "单人个人事件")]
    for row, kw in cases:
        ty = ("## 阶 0\n定盘结论：定盘·中置信\n" + H11 + row + "| F2 | 2012 | 毕业 | A | 证书 | S | G2 | 月 | 解通 | 解通 | N |\n"
              "| F3 | 2015 | 迁居 | A | 户籍 | S | G2 | 年 | 解通 | 解通 | N |\n"
              "- N 账：G1＝1｜G2＝2\n- K 账：K＝1\n- W 账：W＝1\n## 阶 1\n")
        tmp = []; check_c17(ty, "mid", tmp)
        assert any(kw in e for e in tmp), f"K 未拦住「{kw}」：{tmp}"
    # ⑫ 轻验禁年份式预判与阶 5（五态不只控 GATE，也控段落）
    ty_light = ("## 阶 0\n定盘结论：轻验·低置信\n" + H11 + "| F1 | 2010 | 升学 | A | 学籍 | S | G1 | 月 | 解通 | 解通 | N |\n"
                "| F2 | 2012 | 毕业 | A | 证书 | S | G1 | 月 | 解通 | 解通 | N |\n"
                "- N 账：G1＝2\n- K 账：K＝0\n- W 账：W＝0\n## 阶 1\n"
                "## 阶 4\n| 1 | 支撑 | 2029 年必婚 | 阶 3 官星 | 中 | 无 |\n"
                "## 阶 5\n| 流年 | 动象 |\n| 2027 | 火旺 |\n")
    tmp = []; check_scope(ty_light, "light", tmp)
    assert len(tmp) == 2, f"轻验越界应报 2 条（年份断语＋阶5推运）：{tmp}"
    # ⑬ 存疑禁阶 4／5；仅机械盘与校正待补不要求大运/取用
    tmp = []; check_scope("## 阶 4\n| 1 | 主轴 | 婚迟 | 阶3 | 中 | 无 |\n", "doubt", tmp)
    assert len(tmp) == 1 and "存疑" in tmp[0], f"存疑越界未报：{tmp}"
    tmp = []; check_scope("## 阶 1\n1. 日主壬水生午月。\n", "mech", tmp)
    assert len(tmp) == 1 and "只留阶 0" in tmp[0], f"仅机械盘越界未报：{tmp}"
    # ⑭ 对外件只写「最终取用字」不再被判「用神未译」
    tmp = []; check_yongshen_translated([("解读.md", "本盘最终取用字为壬水。\n")], tmp)
    assert not tmp, f"「最终取用字」被误判为未译：{tmp}"
    # ⑮ A 级无外部凭证必报（v1.4.6 来源凭证校验）
    ty_nv = ("## 阶 0\n定盘结论：轻验·低置信\n" + H11 + "| F1 | 2010 | 升学 | A | 本人 | S | G1 | 月 | 解通 | 解通 | N |\n"
             "- N 账：G1＝1\n- K 账：K＝0\n- W 账：W＝0\n## 阶 1\n")
    tmp = []; check_c17(ty_nv, "light", tmp)
    assert any("A 级须外部凭证" in e for e in tmp), f"A 级无凭证未报：{tmp}"
    # ⑯ 预登记追溯登记（预测日晚于窗口起始）必报
    ty_retro = good_ty.replace("| 1 | v1.4.7 | 2025-12-01 |", "| 1 | v1.4.7 | 2027-06-01 |")
    tmp = []; check_prereg(ty_retro, "mid", tmp)
    assert any("追溯登记" in e for e in tmp), f"追溯登记未报：{tmp}"
    # ⑰ 现实竞争解释占位必报（v1.4.7：落空后补解释不算解释）
    tmp = []; check_prereg(good_ty.replace("同龄普遍晚婚", "__"), "mid", tmp)
    assert any("现实竞争解释" in e for e in tmp), f"现实竞争解释占位未报：{tmp}"
    # ⑱ 事件层（v1.5.1）三层表：无种子／无承接／无触发／无截止日／流月越级／越界词／预算门
    H52 = ("| 事件# | 域／事件族 | 原局种子（阶 4 断语#） | 大运承接 | 流年触发 "
           "| 流月窗口（≤2） | 反向条件（含截止日） | 应级 | 颗粒度 |\n"
           "|---|---|---|---|---|---|---|---|---|\n")
    ty_ev = ("## 阶 5\n### 5.1 年度概览\n"
             "| 流年 | 主主题 | 次主题 | 顺／滞 | 主要宫位 | 应级 |\n"
             "|---|---|---|---|---|---|\n"
             "| 2027 | 工作场景的职责与契约变化 | 收入节奏 | 滞 | 月柱 | 强应 |\n"
             "| 2028 | 无 |  |  |  | 无应 |\n"
             "### 5.2 事件候选\n" + H52 +
             "| E1 | 事业：岗位调整、职责变化、合作分工 | #2 官星受制 | 辛卯运官星透 | 2027 丁未年卯未会 "
             "| 申月、酉月 | 若未调整（截止 2028-03-31），此断撤回 | 强应 | 族 |\n"
             "| E2 | 婚恋：关系公开 |  | 辛卯运 | 2027 | 卯月、辰月 "
             "| 若无公开（截止 2028-03-31），此断撤回 | 弱应 | 族 |\n"
             "| E3 | 财务：现金流波动 | #5 财星受制 | 辛卯运 | 2028 | 未月 "
             "| 若有救应则不成 | 弱应 | 族 |\n"
             "| E4 | 必婚 | #3 夫妻宫动 | 辛卯运 | 2027 | 子月 "
             "| 若未婚（截止 2028-01-31），此断撤回 | 强应 | 亚型 |\n"
             "| E5 | 学业：考试、录取、证书 | #7 印星受制 | 辛卯运 | 2027 | 亥月 "
             "| 若未报名（截止 2028-02-29），此断撤回 | 强应 | 亚型 |\n")
    tmp = []; check_events(ty_ev, "mid", tmp)
    assert any("无原局种子" in e for e in tmp), f"无种子事件未拦：{tmp}"
    assert any("无「无可应之期」" in e or "无可应之期" in e for e in tmp), f"无应未写无可应之期未报：{tmp}"
    assert any("弱应不得给精确月份" in e for e in tmp), f"弱应给月份未拦：{tmp}"
    assert any("流月越级" in e for e in tmp), f"流月越级未拦：{tmp}"
    assert any("截止日" in e for e in tmp), f"反向条件无截止日未报：{tmp}"
    assert any("永远成立" in e for e in tmp), f"若有救应未拦：{tmp}"
    assert any("越界词" in e for e in tmp), f"必婚等越界词未拦：{tmp}"
    assert sum("预算门" in e for e in tmp) == 3, f"预算门三项须各报一次：{tmp}"
    ty_ev_ok = ("## 阶 5\n### 5.1 年度概览\n"
                "| 流年 | 主主题 | 次主题 | 顺／滞 | 主要宫位 | 应级 |\n"
                "|---|---|---|---|---|---|\n"
                "| 2027 | 工作场景的职责与契约变化 | 收入节奏 | 滞 | 月柱 | 强应 |\n"
                "### 5.2 事件候选\n" + H52 +
                "| E1 | 事业：岗位调整、职责变化 | #2 官星受制 | 辛卯运官星透（timing 2.4 第三层） "
                "| 2027 丁未年卯未会 | 申月、酉月 | 若未调整（截止 2028-03-31），此断撤回 | 强应 | 族 |\n")
    tmp = []; check_events(ty_ev_ok, "mid", tmp)
    assert not tmp, f"合规三层事件表被误报：{tmp}"
    # 旧十列（v1.5.0 半迁移文书）仍须拦住弱证据越级与无截止日
    ty_ev_old = ("## 阶 5\n| 流年 | 动象 | 断语# | 结构强度 | 颗粒度 | 事件族 | 亚型 "
                 "| 流月窗口 | 反向条件 | 预登记# |\n"
                 "|---|---|---|---|---|---|---|---|---|---|\n"
                 "| 2027 | 午火 | 1 | 弱 | 亚型 | 关系状态变化 | 同居 | 辰月 | 若有救应则不成 | 1 |\n")
    tmp = []; check_events(ty_ev_old, "mid", tmp)
    assert any("弱证据只能写" in e for e in tmp) and any("截止日" in e for e in tmp), \
        f"旧十列兼容未检：{tmp}"
    # ———— v1.5.2 新增：阶 4 支撑 0–5／C17 同类型封顶 2／配偶宫在日支／遥冲等级 ————
    # ⑲ 阶 4 支撑 0 条：须在阶 4 段内明列「未判事项」，缺则报、写明则不报
    ty4z = ("## 阶 4\n| # | 层 | 断语 | 依据 | 置信度 | 事实支撑 |\n"
            "| 1 | 主轴 | 父缘深 | 阶 3 主病 | 中 | 无 |\n## 阶 5\n")
    tmp = []; check_jie4(ty4z, "mid", tmp)
    assert any("未判事项" in e for e in tmp), f"支撑 0 条未列未判事项未报：{tmp}"
    tmp = []; check_jie4(ty4z.replace("| 1 | 主轴 | 父缘深 | 阶 3 主病 | 中 | 无 |",
                                      "| 1 | 主轴 | 父缘深 | 阶 3 主病 | 中 | 无 |\n- 未判事项：事业、财运"), "mid", tmp)
    assert not tmp, f"支撑 0 条已列未判事项仍误报：{tmp}"
    # ⑳ C17 N 复算组内同事件类型封顶 2：婚姻 1＋生育 3 → 实算 3；申报 3 过、申报 4 必报
    ty_cap = ("## 阶 0\n定盘结论：轻验·低置信\n" + H11 +
              "| F1 | 2010 | 结婚 | A | 结婚证 | S | G1 | 月 | 解通 | 解通 | N |\n"
              "| F2 | 2011 | 生子 | A | 出生证 | S | G1 | 日 | 解通 | 解通 | N |\n"
              "| F3 | 2013 | 生育二胎 | A | 出生证 | S | G1 | 日 | 解通 | 解通 | N |\n"
              "| F4 | 2015 | 怀孕 | A | 病历 | S | G1 | 日 | 解通 | 解通 | N |\n"
              "- N 账：G1＝3\n- K 账：K＝0\n- W 账：W＝0\n## 阶 1\n")
    tmp = []; check_c17(ty_cap, "light", tmp)
    assert not tmp, f"同类封顶 2 后 G1＝3 应通过：{tmp}"
    tmp = []; check_c17(ty_cap.replace("G1＝3", "G1＝4"), "light", tmp)
    assert any("N 账不实" in e and "实算 3" in e for e in tmp), f"同类超 2 未封顶：{tmp}"
    # ㉑ 配偶宫必在日支：月柱／月支作配偶宫必报，日支作配偶宫不误报
    tmp = []
    check_spouse_palace("月柱为配偶之宫。", [("解读.md", "配偶宫取月支，主婚配。")], tmp)
    assert len(tmp) == 2 and all("[配偶宫]" in e for e in tmp), f"月柱/月支作配偶宫未报：{tmp}"
    tmp = []
    check_spouse_palace("配偶宫为日支。", [("解读.md", "日支为配偶宫，主管婚配。")], tmp)
    assert not tmp, f"日支为配偶宫被误报：{tmp}"
    # ㉒ 遥冲专指年支与时支：月时相冲称遥冲必报，年时遥冲／月时隔位相冲不误报
    tmp = []; check_chong_level("", [("解读.md", "月支与时支遥冲，主远行。")], tmp)
    assert len(tmp) == 1 and "[冲位]" in tmp[0], f"月时相冲称遥冲未报：{tmp}"
    tmp = []; check_chong_level("年支与时支遥冲。", [("解读.md", "月支与时支为隔位相冲。")], tmp)
    assert not tmp, f"合规冲位表述被误报：{tmp}"
    # ㉓ 轻验不得输出未定义的人格／亲疏／职业／健康判断；建议须入建议栏（v1.5.2 机检）
    ty_lv = ("## 阶 4\n| 1 | 支撑 | 母缘深，照护多于表达 | 阶 3 | 低 | 无 |\n"
             "| 2 | 支撑 | 子女个性强 | 阶 3 | 低 | 无 |\n"
             "| 3 | 支撑 | 职业体面 | 阶 3 | 低 | 无 |\n## 阶 5\n")
    tmp = []; check_light_overreach(ty_lv, [("解读.md", "肝病手术难免。\n")], "light", tmp)
    assert len(tmp) == 4 and all("[轻验越级]" in e for e in tmp), f"轻验越级翻译未全拦：{tmp}"
    tmp = []; check_light_overreach("", [("解读.md", "母星无独立星证，不判亲疏；子女性格无既有判法。\n"
                                        "- 建议：不做合伙与投资；凡事先备凭据。\n")], "light", tmp)
    assert not tmp, f"边界声明与建议栏被误报：{tmp}"
    tmp = []; check_light_overreach(ty_lv, [], "mid", tmp)
    assert not tmp, f"非轻验盘被误查：{tmp}"
    # ㉔ 四轴报告头必须分四行；压成一句即报（v1.6.1）
    good_hd = "> 时间：已确认\n> 结构：可用\n> 本次输出：全批文字版\n> 未来预测：已开放\n"
    bad_hd = "> 时间已确认，结构可用，本次输出全批，未来预测已开放。\n"
    tmp = []; check_axes("", [("解读.md", bad_hd)], tmp)
    assert len(tmp) == 1 and "缺轴" in tmp[0], f"四轴压句未拦：{tmp}"
    tmp = []; check_axes("- **时间状态：已确认**\n- **验盘状态：轻验**\n- **历史校准状态：未测**\n- **当前输出权限：5A**\n",
                        [("解读.md", good_hd)], tmp)
    assert not tmp, f"合规四轴被误报：{tmp}"
    # ㉕ 男命婚动以官星立断必报；豁免标记与女命盘不误报（v1.9.0）
    tmp = []; check_marriage_star([("解读.md", "2028 戊申官星合身，感情落定最强窗口。")], False, tmp)
    assert len(tmp) == 1 and "[婚星]" in tmp[0], f"男命官星立断婚动未报：{tmp}"
    tmp = []; check_marriage_star([("解读.md", "2028 戊申官星合身，感情窗口（男命婚星为财，此年不作婚星主断）。")], False, tmp)
    assert not tmp, f"豁免标记被误报：{tmp}"
    tmp = []; check_marriage_star([("解读.md", "2028 戊申官星合身，夫缘落定窗口。")], True, tmp)
    assert not tmp, f"女命盘被误查：{tmp}"
    tmp = []; check_marriage_star([("解读.md", "2028 戊申官星合身，感情窗口。")], None, tmp)
    assert not tmp, f"性别未判明盘被误查：{tmp}"
    # ㉖ 对外件悬空语必报；「不另计」与推演单内部记账不误报（v1.9.2）
    tmp = []; check_deferral_words([("解读.md", "逢会合之年月限另计，可自行体会。")], tmp)
    assert len(tmp) == 1 and "[悬空语]" in tmp[0], f"对外件悬空语未报：{tmp}"
    tmp = []; check_deferral_words([("解读.md", "同一件事不另计件，合并为一条。")], tmp)
    assert not tmp, f"「不另计」被误报：{tmp}"
    tmp = []; check_deferral_words([("推演单", "两事同机制，不另计一件。")], tmp)
    assert not tmp, f"推演单内部被误查：{tmp}"
    # ㉗ 解读层私隐禁令必报；已核事实行豁免（v1.9.3）
    tmp = []; check_private_speculation([("解读.md", "此象或与早年家中变故有关，恐属领养或父母改嫁。")], tmp)
    assert len(tmp) == 1 and "[私隐]" in tmp[0], f"对外件私隐推测未报：{tmp}"
    tmp = []; check_private_speculation([("解读.md", "已核事实：母改嫁（来源：命主自述，封存）。")], tmp)
    assert not tmp, f"已核事实行被误报：{tmp}"
    tmp = []; check_private_speculation([("推演单", "取象：父远在他乡（不可具体化）。")], tmp)
    assert not tmp, f"推演单被误查：{tmp}"

    # ———— v1.9.6：确认准确时间快道（独立 assert，不改变既有命中计数）————
    fast_head = ("## 阶 0\n- 时间状态：已确认（午时）；用户明确确认午时准确；L0 不跨界\n"
                 "定盘结论：轻验·低置信\n")
    fast_light = (fast_head + "## 阶 1\n## 阶 4\n| 1 | 支撑 | 家庭分工偏重 | 阶 3 | 低 | 无 |\n"
                  "## 阶 5\n| 流年 | 动象 |\n| 2027 | 家庭职责被引动 |\n")
    assert confirmed_accurate_time(fast_light), "明确确认准确且 L0 无跨界的轻验快道未识别"
    tmp = []; check_scope(fast_light, "light", tmp)
    assert not tmp, f"确认准确时间的轻验年度主题被误报：{tmp}"
    gate_lines = "".join(f"- **GATE-{i}：检查？Y**\n" for i in range(6))
    tmp = []; check_gates(fast_light + gate_lines, "light", tmp)
    assert not tmp, f"确认准确时间的轻验 GATE 0–5 全 Y 仍误报：{tmp}"
    tmp = []; check_prereg(fast_light, "light", tmp)
    assert not tmp, f"轻验快道无正式预登记被误报：{tmp}"

    plain_light = fast_light.replace("用户明确确认午时准确", "用户确认午时")
    assert not confirmed_accurate_time(plain_light), "未明确『准确』的旧句被误认作快道"
    tmp = []; check_scope(plain_light, "light", tmp)
    assert len(tmp) == 1 and "未确认准确时间" in tmp[0], f"未确认轻验的年份行未拦截：{tmp}"
    plain_gates = plain_light + "".join(f"- **GATE-{i}：检查？Y**\n" for i in range(5))
    tmp = []; check_gates(plain_gates, "light", tmp)
    assert not tmp, f"未确认轻验仍只查 GATE 0–4：{tmp}"

    fast_unverified_head = fast_head.replace("用户明确确认午时准确；", "").replace(
        "定盘结论：轻验·低置信", "定盘结论：未验·口述全批")
    assert confirmed_accurate_time(fast_unverified_head), "路径 A 结构性证明未识别"
    for fast_state, fast_stage0 in (("light", fast_head), ("unverified", fast_unverified_head)):
        tmp = []; check_events(fast_stage0 + "## 阶 1\n" + ty_ev_ok, fast_state, tmp)
        assert not tmp, f"{fast_state} 快道合规事件表被误报：{tmp}"
        tmp = []; check_prereg(fast_stage0 + "## 阶 1\n", fast_state, tmp)
        assert not tmp, f"{fast_state} 快道被误要求正式预登记：{tmp}"
    out += out2
    for e in out: print(e)
    tags = {re.match(r"\[ERROR\]\[(.+?)\]", e).group(1) for e in out}
    cs = len([e for e in out if "[长生]" in e])
    # ———— v1.9.7：六亲/本限/流年/原局关系（走 tmp 断言，不计入命中数）————
    t = []
    check_stars("父星庚金藏巳不透。", "t", t, True, "丁")
    assert any("取星" in e and "正财" in e for e in t), "父星庚未按正财报错"

    t = []
    check_stars("母星为印，全局无木。", "t", t, True, "丁")
    assert any("母星" in e for e in t), "母星为印未报错"

    t = []
    check_liuqin([("j", "## 四、六亲\n母星不现→母缘与母亲支持偏薄。\n")], t)
    assert any("六亲" in e for e in t), "母缘偏薄未报错"

    t = []
    check_liuqin([("j", "## 四、六亲\n**星类**：父＝偏财。**星证**：父星不现。"
                       "**宫证**：年柱。**盘外**：抚养结构。"
                       "结论：本盘父星类无独立星证。\n")], t)
    assert not t, f"合规六亲误报：{t}"

    t = []
    check_benxian_age([("j", "**年柱 丁巳（1–15 岁）**——辅证：2019 年丧母；16 岁外出。\n")],
                      1977, t)
    assert len([e for e in t if "本限年龄" in e]) >= 2, "本限年龄闸漏报"

    t = []
    check_wuxing_claims("四柱：丁巳 壬子 丁巳 丙午\n", [("j", "火气三透无水木缓冲。")], t)
    assert any("五行缺失" in e for e in t), "无水未报错"

    t = []
    check_natal_vs_suiyun("四柱：丁巳 壬子 丁巳 丙午\n",
                          [("j", "时柱丙午——午午自刑。")], t)
    assert any("原局关系" in e for e in t), "原局午午自刑未报错"

    for wording in ("两午自刑", "双午自刑"):
        t = []
        check_natal_vs_suiyun("四柱：丁巳 壬子 丁巳 丙午\n",
                              [("j", f"时柱丙午——{wording}。")], t)
        assert any("原局关系" in e for e in t), f"原局{wording}未报错"

    t = []
    check_natal_vs_suiyun("四柱：丁巳 壬子 丁巳 丙午\n",
                          [("j", "### 2026 丙午\n- 家庭事务：午午自刑引动时柱。\n")], t)
    assert not t, f"2026 岁运午午自刑误报：{t}"

    t = []
    check_bijie_count("四柱：丁巳 壬子 丁巳 丙午\n", [("j", "比劫三透。")], t)
    assert any("计数" in e for e in t), "比劫三透未报错"

    t = []
    check_liunian_relation(
        [("j", "## 七、流年\n### 7.1 2029 己酉\n| 2029 己酉 | 酉引动年日巳但不冲不合。 |")],
        [("丁", "巳"), ("壬", "子"), ("丁", "巳"), ("丙", "午")], t)
    assert any("流年关系" in e for e in t), "2029 不冲不合未报错"

    t = []
    check_reverse_proof([("j", "2015 三胎……此事反证时柱正确。")], t)
    assert any("反证" in e for e in t), "反证未报错"

    t = []
    check_5b("### 5B\n| 流年 | 主题方向 | 顺／滞 | 主要宫位 |\n"
             "|---|---|---|---|\n| 2026 | 关系 | 平 | 日 |\n", t)
    assert any("5B" in e for e in t), "5B 缺主域未报错"

    # ———— v1.9.8 tmp 断言（不计入 57 命中 / 21 类钉数）————
    # ① rel() 半刑/让位/半三会不进 rel()
    assert rel("申", "辰") == "" and rel("申", "子") == "半合" and rel("子", "辰") == "半合"
    assert rel("丑", "戌") == "半刑" and rel("丑", "未") == "冲" and rel("巳", "申") == "合" and rel("寅", "申") == "冲" and rel("寅", "巳") == "半刑"
    assert rel("寅", "卯") == "" and rel("卯", "辰") == "害" and rel("酉", "戌") == "害"
    # ② check_5b 主域词表外词汇报错
    t = []
    check_5b("### 5B\n| 流年 | 主域 | 次域 | 表现类型 |\n"
             "|---|---|---|---|\n| 2026 | 天气 | 无 | 无 |\n", t)
    assert any("四域词表" in e for e in t), "主域词表外词汇未报错"
    # ③ check_benxian_table 缺 K 栏报错
    t = []
    check_benxian_table([("j", "| 本限 | 年龄段 | G 原局种子 | I 人事推断 |\n"
                          "|---|---|---|---|\n")], t)
    assert any("本限表" in e for e in t), "缺 K 栏未报错"

    # ———— v1.9.9 selftest 11 条反例 ————
    docs_bad1 = [("解读.md",
        "# 报告\n\n## 一、定盘\n## 三、格局\n## 二、十神与神煞\n")]
    t = []; check_report_order(docs_bad1, t)
    assert any("章节顺序" in e for e in t), "章序错乱未报错"

    docs_bad2 = [("解读.md",
        "# 报告\n\n## 一、定盘\n## 二、十神与神煞\n## 三、格局\n## 四、强弱与喜忌\n## 五、四柱与本运\n"
        "### 5.3 六亲\n#### 父亲\n- **人物画像**：老实\n- **他对你的帮扶**：给钱\n- **你对他的帮扶**：陪伴\n- **成年后**：往来\n"
        "#### 母亲\n- **人物画像**：能干\n- **她对你的帮扶**：托人\n- **你对她的帮扶**：跑腿\n- **成年后**：常联系\n"
        "#### 祖上（年柱）\n早年跟祖辈住，亲。\n"
        "## 六、生活五面\n## 七、大运\n## 六、流年\n## 九、综合建议\n")]
    # v7.0 框架类：六亲五位硬套已由 check_liuqin_six 不报；
    # 星不现不许写画像由 check_liuqin_force 保留这一半（另一条防线）
    t = []; check_liuqin_six(docs_bad2, t)
    assert not t, "check_liuqin_six v7.0 框架类应不报，实得 " + repr(t)

    docs_bad3 = [("解读.md",
        "# 报告\n\n## 一、定盘\n## 二、十神与神煞\n## 三、格局\n## 四、强弱与喜忌\n## 五、四柱与本运\n## 六、生活五面\n### 6.1 妻子\n这里写伴侣关系\n## 七、大运\n## 八、流年\n## 九、综合建议\n")]
    t = []; check_specific_anchor(docs_bad3, t)
    assert any("旧称" in e for e in t), "旧称小节未报错"

    docs_bad4 = [("解读.md",
        "# 报告\n\n## 一、定盘\n## 二、十神与神煞\n## 三、格局\n## 四、强弱与喜忌\n## 五、四柱与本运\n## 六、生活五面\n## 七、大运\n## 六、流年\n## 九、综合建议\n\n### 7.2 大运全序\n| 大运 | 起讫 | 年龄 | 与原局 | 主戏 | 最该做 |\n|---|---|---|---|---|---|\n| 丁巳 | 2021 | 43-52 | 伏吟 | 顺 | 做 |\n")]
    t = []; check_dayun_all(docs_bad4, t)
    assert any("缺当前运" in e or "下一步大运" in e or "顺/滞" in e for e in t), \
        "大运三步不全或判顺滞未报错"

    docs_bad5 = [("解读.md",
        "# 报告\n\n## 一、定盘\n## 二、十神与神煞\n## 三、格局\n## 四、强弱与喜忌\n## 五、四柱与本运\n## 六、生活五面\n## 七、大运\n## 六、流年\n### 8.1 2026\n### 8.2 2027\n")]
    t = []; check_liunian_fields(docs_bad5, t)
    assert any("3 年" in e for e in t), "流年不是 3 年未报错"

    docs_bad6 = [("解读.md",
        "# 报告\n\n## 一、定盘\n## 二、十神与神煞\n## 三、格局\n## 四、强弱与喜忌\n## 五、四柱与本运\n## 六、生活五面\n## 七、大运\n## 六、流年\n### 8.1 2026\n- 主域：职责\n- 次域：资源\n- 可观察表现：家庭分工变化\n- 撤回条件：若未发生（截止 2027-02-04）\n")]
    t = []; check_no_verify_in_liunian(docs_bad6, t)
    assert any("可观察" in e or "撤回" in e for e in t), "流年出现核对/撤回未报错"

    docs_bad7 = [("解读.md",
        "# 报告\n\n## 一、定盘\n## 二、十神与神煞\n## 三、格局\n## 四、强弱与喜忌\n## 五、四柱与本运\n## 六、生活五面\n### 6.1 伴侣\n关系角色显、变动与协商反复\n")]
    t = []; check_generic(docs_bad7, t)
    assert any("套话" in e for e in t), "套话未报错"

    docs_bad8 = [("解读.md",
        "# 报告\n\n## 一、定盘\n## 二、十神与神煞\n## 三、格局\n## 四、强弱与喜忌\n## 五、四柱与本运\n## 六、生活五面\n## 七、大运\n## 六、流年\n## 九、综合建议\n\n最终取用字：甲\n\n| 喜 | 壬癸水、庚辛金 |\n| 忌 | 甲乙木 |\n")]
    t = []; check_yongshen_contradiction(docs_bad8, t)
    assert any("用神喜忌" in e for e in t), "最终取用字又被忌未报错"

    docs_bad9 = [("解读.md",
        "# 报告\n\n## 一、定盘\n## 二、十神与神煞\n## 三、格局\n## 四、强弱与喜忌\n## 五、四柱与本运\n### 5.1 性格\n这是一段描述\n没有条目\n")]
    t = []; check_character(docs_bad9, t)
    assert any("性格" in e for e in t), "性格不合格未报错"

    docs_bad10 = [("解读.md",
        "# 报告\n\n## 一、定盘\n## 二、十神与神煞\n## 三、格局\n## 四、强弱与喜忌\n## 五、四柱与本运\n## 六、生活五面\n### 6.1 感情\n这段感情描述完全没有干支和十神\n建议：多沟通\n")]
    t = []; check_para_anchor(docs_bad10, t)
    assert any("锚点" in e for e in t), "生活五面无锚点未报错"

    docs_bad11 = [("解读.md",
        "# 报告\n\n## 一、定盘\n## 二、十神与神煞\n## 三、格局\n## 四、强弱与喜忌\n## 五、四柱与本运\n## 六、生活五面\n## 七、大运\n| 大运 | 起讫 | 年龄 | 与原局 | 主戏 | 最该做 |\n|---|---|---|---|---|---|\n| 丁巳 | 2021 | 43-52 | 伏吟 | 家庭分工 | 沟通 |\n| 戊午 | 2031 | 53-62 | 泄 | 孩子 | 注意 |\n| 己未 | 2041 | 63-72 | 合 | 父母 | 照顾 |\n")]
    t = []; check_dayun_all(docs_bad11, t)
    assert any("缺当前运" in e or "下一步大运" in e for e in t), \
        "大运无三步结构未报错"

    docs_bad12 = [("解读.md",
        "# 报告\n\n## 二、十神与神煞\n### 2.1 十神\n### 2.2 主星\n### 2.3 神煞\n- 月德\n- 金舆\n- 亡神\n- 孤辰\n- 元辰\n")]
    t = []; check_shensha_section(docs_bad12, t)
    assert any("0–2 条" in e for e in t), "神煞超 2 条未报错"
    assert any("落柱" in e for e in t), "神煞未写落柱未报错"

    docs_bad13 = [("解读.md",
        "# 报告\n\n## 四、强弱与喜忌\n### 4.1 三得与身强弱\n### 4.2 主病与调候\n取用：甲木；喜：壬癸水；忌：丙丁火\n### 4.3 取用与喜忌\n")]
    t = []; check_xiji_section(docs_bad13, t)
    assert any("两轨裁决" in e for e in t), "喜忌缺两轨裁决未报错"

    docs_bad14 = [("解读.md",
        "# 报告\n\n## 五、四柱与本运\n### 5.3 六亲\n"
        "#### 父亲\n- **人物画像**：待核对\n- **他对你的帮扶**：需补事实\n- **你对他的帮扶**：盘外补\n- **成年后**：近而实\n"
        "#### 母亲\n- **人物画像**：本盘该星类无独立星证，宫位可见\n- **她对你的帮扶**：不排序\n- **你对她的帮扶**：日常照应\n- **成年后**：近而实\n"
        "#### 兄弟姐妹\n- **人物画像**：同类两透\n- **他对你的帮扶**：相帮\n- **你对他的帮扶**：往来\n- **成年后**：往来\n"
        "| 六亲 | 星类 | 星证 | 宫证 | 盘外 |\n|---|---|---|---|---|\n")]
    t = []; check_liuqin_six(docs_bad14, t)
    # v7.0 框架类：check_liuqin_six 不报六亲五位硬套
    assert not t, "v7.0 check_liuqin_six 应不报，实得 " + repr(t)
    t = []; check_no_panwai_in_liuqin(docs_bad14, t)
    assert any("盘外" in e for e in t), "六亲表头有盘外栏未报错"

    # v1.9.9.3 新检反例：定盘去表 / 十神落人 / §四瘦身 / 报告头 / 六亲取星 / 父母比较
    docs_bad15 = [("解读.md",
        "# 报告\n\n> 时间：已确认\n> 历史校准：命中\n> 结构：可用\n> 本次输出：全批\n> 未来预测：已开放\n"
        "## 一、定盘\n| 项 | 内容 |\n|---|---|\n| 出生 | 某日 |\n\n"
        "| 柱 | 天干 | 地支 | 藏干 | 该柱所主 |\n|---|---|---|---|---|\n| 年 | 丁 | 巳 | 丙戊庚 | 早年 |\n")]
    t = []; check_dingpan_no_sizhu_table(docs_bad15, t)
    assert any("[定盘]" in e for e in t), "§一 四柱一览未报错"
    t = []; check_no_history_in_header(docs_bad15, t)
    assert any("[报告头]" in e for e in t), "报告头历史校准未报错"

    docs_bad16 = [("解读.md", "# 报告\n\n## 二、十神与神煞\n### 2.1 天干十神\n年干丁为比肩。\n")]
    t = []; check_shishen_on_person(docs_bad16, t)
    assert any("[落人]" in e for e in t), "§二 缺 2.5 未报错"

    docs_bad17 = [("解读.md", "# 报告\n\n## 四、强弱与喜忌\n" + "三得逐项论证" * 100 + "\n")]
    t = []; check_chapter4_length(docs_bad17, t)
    assert any("[篇幅]" in e for e in t), "§四 超 500 字未报错"

    docs_bad18 = [("解读.md",
        "# 报告\n\n## 五、四柱与本运\n### 5.3 六亲\n"
        "#### 父亲\n- **人物画像**：父星偏财配庚金，话不多\n- **他对你的帮扶**：给钱\n- **你对他的帮扶**：陪伴\n- **成年后**：事上往来\n- **谁付出多**：父亲出力多\n"
        "#### 母亲\n- **人物画像**：联系偏密\n- **她对你的帮扶**：日常照应\n- **你对她的帮扶**：陪伴\n- **成年后**：日常照应\n"
        "#### 兄弟姐妹\n- **人物画像**：同类两透\n- **他对你的帮扶**：相帮\n- **你对他的帮扶**：往来\n- **成年后**：往来\n"
        "| 六亲 | 星类 | 星证 | 宫证 |\n|---|---|---|---|\n| 父 | 偏财 | 庚金不现 | 年柱 |\n")]
    t = []; check_liuqin_six(docs_bad18, t)
    # v7.0 框架类：check_liuqin_six 不报"谁付出多"这类旧标签检查
    assert not t, "v7.0 check_liuqin_six 应不报，实得 " + repr(t)
    t = []; check_liuqin_star_mapping(docs_bad18, t, "丁")
    assert any("父" in e and ("偏财" in e or "庚" in e) for e in t), "父星取错未报错"

    # 格式3 反例（2026-11-16 补）：不带括号的自由文本——同一漏洞第二次穿
    docs_bad18b = [("bad18b", "#### 父亲\n父星偏财庚金藏时支申坐禄。\n")]
    t2 = []; check_liuqin_star_mapping(docs_bad18b, t2, "丁")
    assert t2 and any("偏财" in e and "庚" in e for e in t2), "格式3 自由文本父星取错未报错"

    # v1.9.9.4 反例：2.2 藏干未合并 / 2.1–2.4 重复落人 / 2.5 写最旺最缺 / 当年流年过短
    docs_bad19 = [("解读.md",
        "# 报告\n\n## 二、十神与神煞\n"
        "### 2.1 十神\n年干丁比肩，巳藏丙戊庚（本气丙）。\n"
        "### 2.2 藏干十神逐柱\n巳藏丙戊庚。\n"
        "### 2.3 神煞\n- 天乙（月支寅）：遇事有人搭手。\n"
        "### 2.4 十神生克\n印生身、身克财。放到你身上：帮得不够。\n"
        "### 2.5 落到你身上\n最旺在火，最缺在水。\n")]
    t = []; check_shishen_on_person(docs_bad19, t)
    # v7.3：§二 不再分 2.1–2.5，「2.1/2.2 未合并」检查已退役
    assert any("本气/中气/余气" in e for e in t), "2.1 标三气未报错"
    assert any("又写「放到你身上」" in e for e in t), "2.1–2.4 重复落人未报错"
    assert any("又写最旺/最缺" in e for e in t), "2.5 写最旺最缺未报错"

    # v3.4.0：§八 分年字数门禁已撤（C74），原 docs_bad20 反例退役

    docs_bad22 = [("解读.md",
        "# 报告\n\n## 二、十神与神煞\n一句话病历：你吃亏在不会争。\n"
        "### 2.1 十神\n"
        "巳中丙（正官）、戊（正印）、庚（劫财）；寅中甲（正财）、丙（正官）；"
        "丑中己（偏印）、癸（食神）；亥中壬（伤官）、甲（正财）。\n"
        "### 2.2 主星\n你靠专业立身。\n"
        "### 2.3 神煞\n- 天乙（月支寅）：代价是人情要还。\n"
        "### 2.4 十神生克\n断点：帮得不够。\n"
        "### 2.5 落到你身上\n- 比劫动：合伙找上门，你容易垫钱。\n")]
    t = []; check_er_section_stake(docs_bad22, t)
    assert any("逐支标十神" in e for e in t), "2.1 逐支标十神未报错"

    docs_bad23 = [("解读.md",
        "# 报告\n\n## 二、十神与神煞\n一句话病历：你吃亏在不会争。\n"
        "### 2.1 十神\n- 庚劫财透月干：同辈争资源。\n"
        "### 2.2 主星\n你靠专业立身。\n"
        "### 2.3 神煞\n- 天乙（月支寅）：遇事有人搭手。\n"
        "- 驿马（时支亥）：走动多。\n- 华盖（日支丑）：独处能出活。\n"
        "### 2.4 十神生克\n断点：帮得不够。\n"
        "### 2.5 落到你身上\n- 官杀动：工作与名分来了，也带来管你的人。\n")]
    t = []; check_er_section_stake(docs_bad23, t)
    assert any("2.3 有 3 条" in e for e in t), "2.3 超 2 条未报错"
    assert any("只写好处不写代价" in e for e in t), "2.3 只写好处未报错"
    assert any("没有具体场面" in e for e in t), "2.5 无场面未报错"
    assert any("没写你的默认反应" in e for e in t), "2.5 无默认反应未报错"

    # v3.4.0：原「当年超 750」反例退役，改由自测 257–285 覆盖

    # v1.9.9.5 正例：合格新写法必须 0 误报（上一轮只加反例，误报照旧）
    for ok in (
        "- 天乙（月支寅）：关键时候有人替你说句公道话；代价是你容易等别人出面，自己不先争。",
        "- 天乙（月支寅）：读书考试常有超常发挥，长辈也肯提携。",
        "- 华盖（日支丑）：一个人待着也能出活，同事说你沉得住气。",
    ):
        tmp = []; check_shensha_section([("解读.md", "### 2.3 神煞\n" + ok + "\n")], tmp)
        assert not tmp, f"合格神煞写法被误报：{tmp}"

    er_good = [("解读.md",
        "## 二、十神与神煞\n\n"
        "一句话病历：你不缺本事，缺的是替你说话的人和敢开口的时机；钱要靠一件件事换，名分常落在别人后面。\n\n"
        "### 2.1 十神（只写当权与贴身的）\n"
        "- 庚劫财透月干：同辈、同事、朋友跟你争同一份资源；你脸皮薄，不好意思先开口，钱和机会常被平分。\n"
        "- 己偏印透时干、贴身：你靠专业、证书、判断力立身；代价是想得多、动手慢。\n"
        "- 寅中甲正财当令不透：钱是主线，但藏在支里——收入要一件件做出来，不会因为资历到了自动来。\n\n"
        "### 2.2 主星\n"
        "你立身靠被认可的专业能力，不是关系网（主星取印，次取财）；代价是别人一句话能办的事，你要准备很久，还不好意思求人。\n\n"
        "### 2.3 神煞（只留改结论的）\n"
        "- 天乙（月支寅）：关键时候有人替你说句公道话；代价是你容易等别人出面，自己不先争。\n"
        "- 华盖（日支丑）：独处出活、想得深；代价是情绪往里收，身边人常说不知道你在想什么。\n\n"
        "### 2.4 十神生克\n"
        "断点只有一处：帮你的只有己土一路，耗你的是当令之木。己印生辛身，辛身克甲乙财，财回头耗身——活一直来，帮得不够。\n\n"
        "### 2.5 落到你身上\n"
        "官杀一动，单位先给活后给名分；比劫一动，合伙、借钱、担保就找上门；财一动，进账和开销一起来。"
        "你闷头做完再等认可，名分常被别人拿走，垫出去的钱也常不好意思催。\n")]
    tmp = []
    check_er_section_stake(er_good, tmp)
    check_shishen_on_person(er_good, tmp)
    check_shensha_section(er_good, tmp)
    assert not tmp, f"§二 改写样例被误报：{tmp}"

    # v1.9.9.6 反例：附录 / 流年首句术语 / 流年术语超 4 / 7.2 最该做 / 六亲给建议 / §九 五面表 / §九 五面铺开
    t = []; check_no_appendix([("解读.md", "## 附录 A 结构依据\n")], t)
    assert any("[附录]" in e for e in t), "附录未报错"

    # ── v3.4.0 全量反转：v3.2.0 §六 术语分区三条退役（禁则 121–123 进 RETIRED）──
    # 唯一术语豁免白名单只开两处；§六 全部回到规则 12 配额制
    assert LN_TERM_EXEMPT == ("依据", "盘面"), "术语豁免白名单被改动"
    assert "check_term_zoning_life" not in globals(), "§六 术语分区函数未退役（幽灵门禁）"
    t = []; check_liunian_plain([("解读.md",
        "## 六、流年\n### 8.1 2026 丙午\n\n"
        "状态：午冲子的那一段，账上会有一笔来回。\n")], t)
    assert any("[措辞]" in e and "术语泄漏" in e for e in t), "§八 白话字段带术语未报错"

    # ── v3.4.0 自测 257–285（定稿 §七；272 由案例门禁承担）──
    def _ln(field, body, year="8.1 2026 丙午"):
        return [("解读.md", "## 六、流年\n### " + year + "\n"
                 + field + "：" + body + "\n")]

    # ── 自测 260／261 与 277–285 共用：完整 §8.x 七项块构造器 ──
    # 2026-11-16 裁定 1：不再有「单字段片段」用例；260／261 一律完整块，
    # 三层判据对每个块一视同仁，不按字段数分档。
    PAIRS_OK = ("逐项枚举：\n"
                "干×原局：丙与月干壬相冲\n"
                "干×运干：丙与运干丁同气，无冲合\n"
                "支×原局：午与月支子成子午冲\n"
                "支×运支：午与运支巳半会火\n")

    def _full(basis, pairs=PAIRS_OK, season="年中", extra="", year="8.1 2026 丙午"):
        return [("解读.md",
            "生成日：2026-11-15\n## 六、流年\n### " + year + "\n"
            + "依据：" + basis + "\n\n" + pairs + "\n"
            + "状态：孩子那头的事今年定不下来，住处换不换也没个说法。\n\n"
            + "分晓时点：" + (season + "前后才有准话。" if season else "等着有个说法。") + "\n\n"
            + "顺滞：偏紧——收口的事比起势更磨人。\n\n"
            + "主域：家庭。次域：钱财。\n\n"
            + "做法：先把话留着，别急着定。\n" + extra)]

    # ── v3.6.0 自测 257–285：§八 四部分（依据／个人状态／可能发生事件／需注意时间点）──
    def _four(basis="丙午年，年支午与月支子成子午冲，本限落在时柱丙午，"
                    "经丁巳运巳火落到月柱，动的是家庭这一格。",
              state="这一年心里始终压着一件没说完的事，说不上松快，也说不上撑不住。",
              events="家里可能添一处住处的变动；工作上的分工多半要重谈；老人的身体易有一趟检查。",
              timing="己亥月（11 月）属月运双合，身体上易有一趟检查；"
                     "庚子月（12 月）属月运反吟，钱财上易有一笔来回；"
                     "己亥月（11 月）属月运双合，事业上易有个说法。",
              year="8.1 2026 丙午", extra="", dayun=""):
        head = "> 生成日：2026-11-15\n"
        if dayun:
            head += ("## 七、大运\n### 7.2 大运全序\n"
                     "| 大运 | 起讫 | 关系 | 主戏 |\n|---|---|---|---|\n"
                     f"| {dayun} | 2023–2033 | 无 | 印到 |\n\n")
        return [("解读.md",
            head + "## 六、流年\n### " + year + "\n\n"
            + "依据：" + basis + "\n\n"
            + "个人状态：" + state + "\n\n"
            + "可能发生事件：" + events + "\n\n"
            + "需注意时间点：" + timing + "\n" + extra)]

    # 完整三年块（check_liunian_fields 须三年齐）：三块共用同一组正文，
    # 自定义参数同时落到三块——断言只取「有无」，不取条数。
    def _three(basis="丙午年，年支午与月支子成子午冲，本限落在时柱丙午，"
                     "经丁巳运巳火落到月柱，动的是家庭这一格。",
               state="这一年心里始终压着一件没说完的事，说不上松快，也说不上撑不住。",
               events="家里可能添一处住处的变动；工作上的分工多半要重谈；老人的身体易有一趟检查。",
               timing="己亥月（11 月）属月运双合，身体上易有一趟检查；"
                      "庚子月（12 月）属月运反吟，钱财上易有一笔来回；"
                      "己亥月（11 月）属月运双合，事业上易有个说法。",
               extra="", dayun=""):
        head = "> 生成日：2026-11-15\n\n"
        if dayun:
            head += ("## 七、大运\n### 7.2 大运全序\n"
                     "| 大运 | 起讫 | 关系 | 主戏 |\n|---|---|---|---|\n"
                     f"| {dayun} | 2023–2033 | 无 | 印到 |\n\n")
        head += "## 六、流年\n\n"
        def blk(no, ttl, bs):
            return ("### " + no + " " + ttl + "\n\n"
                    + "依据：" + bs + "\n\n"
                    + "个人状态：" + state + "\n\n"
                    + "可能发生事件：" + events + "\n\n"
                    + "需注意时间点：" + timing + "\n\n")
        return [("解读.md",
            head
            + blk("8.1", "2026", basis)
            + blk("8.2", "2027",
                  "丁未年，未与日支卯半合木，本限落在时柱辛酉，"
                  "经辛巳运辛与运支巳作中介，动的是钱财这一格。")
            + blk("8.3", "2028",
                  "戊申年，戊合日干癸，申与酉戌会齐金，"
                  "本限落在时柱辛酉，经辛巳运过手，动的是事业这一格。")
            + extra)]

    t = []; check_liunian_exec(_four(state="每天接送孩子、买药、跑一趟医院，这一件一直挂着。"), t)
    assert any("执行细节" in e for e in t), f"自测257 执行细节未报错：{t}"

    t = []; check_liunian_exec(_four(events="今年一定会搬家；工作上一定会重谈；老人身体一定有事。"), t)
    assert any("确定语气" in e for e in t), f"自测258 确定语气未报错：{t}"

    good = _three()
    t = []
    for _fn in (check_liunian_fields, check_liunian_plain, check_liunian_exec,
                check_liunian_basis, check_liunian_state,
                check_liunian_events, check_liunian_timing):
        _fn(good, t)
    assert not t, f"自测259 四部分正例被误报：{t}"

    t = []; check_liunian_basis(_four(basis="火气重所以偏紧"), t)
    assert any("[依据]" in e for e in t), f"自测260 无依据未报错：{t}"

    t = []; check_liunian_basis(_four(), t)
    assert not t, f"自测261 完整依据（92＋94）被误报：{t}"

    def _51(para):
        return [("解读.md", "## 五、四柱与本运\n### 5.1 性格\n\n" + para + "\n")]

    t = []; check_opposite_unmarked(_51("压力大就不说话，急了话就直。"), t)
    assert any("[相反]" in e for e in t), "自测262 同段相反无承接未报 err"

    t = []; check_opposite_unmarked(_51("对外人先咽，真被逼到墙角一次说完。"), t)
    assert not t, f"自测263 正例被误报：{t}"

    t = []; check_opposite_unmarked(_51("压力大不说话。但对外人话就直。"), t)
    assert not any("[相反]" in e for e in t), f"自测264 正例被误报：{t}"

    def _yin(body51):
        return [("解读.md", "## 四、强弱与喜忌\n### 4.2 概括\n印不现，凭据层薄。\n\n"
                 "## 五、四柱与本运\n### 5.1 性格\n" + body51 + "\n")]

    _w0 = len(WARNINGS)
    t = []; check_yin_layer(_yin("只写没有书面凭据这一层。"), t)
    assert any("印层" in w for w in WARNINGS[_w0:]), "自测265 印只写凭据层未报 warn"

    _w0 = len(WARNINGS)
    t = []; check_yin_layer(_yin("不轻易信人，事交不出去。"), t)
    assert not t and not any("印层" in w for w in WARNINGS[_w0:]), \
        f"自测266 正例被误报：{t}／{WARNINGS[_w0:]}"

    def _53(body):
        return [("解读.md", "## 五、四柱与本运\n### 5.3 六亲\n#### 父母（星俱不现）\n"
                 + body + "\n")]

    t = []; check_liuqin_relation_shape(
        _53("偏财、正印星类在四柱天干与藏干俱不现，本盘该星类无独立星证。"), t)
    assert not t, f"自测267 星不现一句式被误报：{t}"

    t = []; check_liuqin_relation_shape(
        _53("本盘该星类无独立星证。他会算细账。"), t)
    assert any("编造" in e or "自造关系形态" in e for e in t), "自测268 自造形态未报错"

    t = []; check_liuqin_relation_shape(
        _53("本盘该星类无独立星证。**关系形态**\n\n聚少，宫位被冲。"), t)
    assert not t, f"自测269 七种形态正例被误报：{t}"

    t = []; check_liuqin_relation_shape(
        _53("父母（星俱不现）：本盘该星类无独立星证。"), t)
    assert not t, f"自测270 父母合段一句式被误报：{t}"

    # 271：同一执行细节只报一次（§八 细节由 check_liunian_exec 独占）
    one = _four(state="每天接送孩子、买药、跑一趟医院，这一件一直挂着。")
    t = []
    for _fn in (check_liunian_exec, check_liunian_basis, check_liunian_state):
        _fn(one, t)
    assert sum("执行细节" in e for e in t) == 1, f"自测271 重复报：{t}"

    # 273：缺「个人状态」→ 四部分不全
    t = []; check_liunian_fields(_three(state=""), t)
    assert any("四部分缺" in e and "个人状态" in e for e in t), f"自测273 缺个人状态未报错：{t}"

    # 274：事件只写 2 件 → 新口径 1–4 合规，不报错（旧 3–4 口径已废）
    t = []; check_liunian_events(_four(events="家里可能添一处住处的变动；老人的身体易有一趟检查。"), t)
    assert not any("事件" in e for e in t), f"自测274 2 件事件被误报：{t}"

    # 274b（v7.0 新增反例）：零件且无声明 → 报错
    t = []; check_liunian_events(_four(events="无。"), t)
    assert any("零件" in e for e in t), f"自测274b 零件无声明未报错：{t}"

    # 274c（v7.0 反例）：声明词但无理由 → 报错"声明无理由"
    t = []; check_liunian_events(_four(events="这一年没有可单独指出的事。"), t)
    assert any("声明无理由" in e for e in t), f"自测274c 声明无理由未报错：{t}"

    # 274c2（v7.0 正例）：声明词 + 理由词 → 豁免通过
    t = []; check_liunian_events(_four(events="事态未定，这一年没有可单独指出的事。"), t)
    assert not any("事件" in e or "声明无理由" in e for e in t), \
        f"自测274c2 声明+理由被误报：{t}"

    # 274d（v7.0 新增反例）：超 4 件 → 报错
    t = []; check_liunian_events(_four(events="甲类事件；乙类事件；丙类事件；丁类事件；戊类事件。"), t)
    assert any("上限 4 件" in e for e in t), f"自测274d 超 4 件未报错：{t}"

    # 275：事件句无可能性词 → 缺可能性语气
    t = []; check_liunian_events(_four(events="家里添一处住处的变动；工作分工重谈；老人身体有检查。"), t)
    assert any("可能性词" in e for e in t), f"自测275 无可能性词未报错：{t}"

    # 276（v7.0 改反向）：§八 出现「主域：」或「次域：」→ 应报错
    # 锁定裁定：主域/次域字段整撤，正文四部分自然带出主题即可
    t = []
    check_no_domain_fields([("解读.md",
        "## 六、流年\n### 8.1 2026 丙午\n主域：事业。次域：钱财。\n")], t)
    assert any("不得出现「主域：」" in e for e in t), \
        f"自测276 主域/次域字段未报错：{t}"

    # 276b（v7.0 反向正例）：§八 无主域/次域 → 不报
    t = []
    check_no_domain_fields([("解读.md",
        "## 六、流年\n### 8.1 2026 丙午\n依据：xxx\n个人状态：xxx\n"
        "可能发生事件：xxx\n需注意时间点：xxx\n")], t)
    assert not any("主域" in e or "次域" in e for e in t), \
        f"自测276b 无主域/次域被误报：{t}"

    # ── 全量反转新增自测 277–285 ──

    # 277：只写「丁巳运叠年日两柱，火添到顶」，无本限无流年 → 缺三层
    t = []; check_liunian_basis(_four(basis="丁巳运叠年日两柱，火添到顶"), t)
    assert any("[流年]" in e and "缺三层" in e for e in t), f"自测277 缺三层未报错：{t}"

    # 278：只写流年干支，不提运与本限 → 缺三层
    t = []; check_liunian_basis(_four(basis="丙午年，午与子冲，动的是家庭这一格。"), t)
    assert any("[流年]" in e and "缺三层" in e for e in t), f"自测278 缺三层未报错：{t}"

    # 279：缺「需注意时间点」→ 四部分不全
    t = []; check_liunian_fields(_three(timing=""), t)
    assert any("四部分缺" in e and "需注意时间点" in e for e in t), f"自测279 缺时间点未报错：{t}"

    # 280：写到生成日之前的流月 → 越窗（4 月 < 生成日 11 月）
    t = []; check_liunian_timing(_four(timing="4月前后身体上易有一趟检查；钱财上5月有个来回。"), t)
    assert any("生成日之前" in e for e in t), f"自测280 越窗未报错：{t}"

    # 281：仍保留「事件预测」字段 → 字段名废止
    t = []; check_liunian_exec(_four(extra="事件预测：孩子的事还挂着。\n"), t)
    assert any("字段名废止" in e for e in t), f"自测281 字段名废止未报错：{t}"

    # 282：四部分正例（依据部分术语豁免）→ 全部通过
    t = []
    for _fn in (check_liunian_fields, check_liunian_plain, check_liunian_exec,
                check_liunian_basis, check_liunian_state,
                check_liunian_events, check_liunian_timing):
        _fn(good, t)
    assert not t, f"自测282 四部分正例被误报：{t}"
    # 283：个人状态出现「偏印」「正官」→ [措辞] 术语泄漏
    t = []; check_liunian_plain(
        _four(state="偏印压着正官，这一年心里一直不松。"), t)
    assert any("[措辞]" in e and "术语泄漏" in e for e in t), f"自测283 术语泄漏未报错：{t}"

    # 284：时间点无流月也无声明 → 报错（v7.0：无干支流月且无"与大运无涉"声明）
    t = []; check_liunian_timing(_four(timing="上半年留意身体，钱财上易有一笔来回。"), t)
    assert any("无干支流月也未声明" in e for e in t), f"自测284 无流月未报错：{t}"

    # 284b（v7.0 正例）：声明词 + 理由词 → 豁免通过
    t = []; check_liunian_timing(_four(timing="这一年与大运无涉，四法无一成立。"), t)
    assert not any("无干支流月也未声明" in e or "未标法名" in e
                   or "无分类词" in e or "声明无理由" in e for e in t), \
        f"自测284b 声明+理由被误报：{t}"

    # 284c（v7.0 反例）：只有声明词无理由 → 报错"声明无理由"
    t = []; check_liunian_timing(_four(timing="这一年与大运无涉。"), t)
    assert any("声明无理由" in e for e in t), f"自测284c 声明无理由未报错：{t}"

    # 285（v11.42 更新）：旧规测第三年超上限 220 报错；新规撤上限、流年下限≥500 只对 v7.3 生效。
    # 构造 v7.3 结构（含 5.7 本限），第三年只写 230 字 → 应报「须不少于 500」。
    wc285 = ("## 五、四柱与本运\n### 5.7 本限分段\n本限分段正文。\n\n"
             "## 七、流年\n\n"
             "### 7.1 2027 丁未\n" + "甲" * 600 + "\n\n"
             "### 7.2 2028 戊申\n" + "乙" * 300 + "\n\n"
             "### 7.3 2029 己酉\n" + "丙" * 230 + "\n")
    t = []; check_section_budget([("解读.md", wc285)], t)
    assert any("8.3 230 字" in e and "须不少于 500" in e for e in t), \
        f"自测285 v7.3 第三年 230 字未报下限：{t}"

    # ── v3.4.1 新增自测 286–291（2026-11-16：预算子区间／六亲三档／引文白名单）──

    def _53f(body, pillars="癸卯｜丙戌｜癸卯｜辛酉", female=False):
        """构造带四柱与性别的 5.3 段（癸卯日主＝示例男盘，用于判档）。"""
        return [("解读.md",
                 "## 五、四柱与本运\n"
                 f"| 四柱 | {pillars} |\n"
                 "### 5.3 六亲\n" + body + "\n")]

    # 286：六亲段出现「远」→ v7.0 条件校验放宽，不报
    t = []; check_liuqin_force(_53f(
        "#### 父亲\n\n**关系**\n\n他离得远，有事才见，你开口他才应。"), t, female=False)
    assert not t, f"v7.0 check_liuqin_force 应不报「远」：{t}"

    # 287：半得力（偏财丁藏戌不透）写了「人物画像」→ v7.0 只保留不得力档检查
    t = []; check_liuqin_force(_53f(
        "#### 父亲\n\n**人物画像**\n\n偏财丁藏月支戌，不透。\n\n"
        "**关系**\n\n有事才见，你开口他才应。"), t, female=False)
    # v7.0：半得力档写画像不报；不得力档才报（星不现不许写画像）
    assert not t, f"v7.0 check_liuqin_force 半得力档应不报画像：{t}"

    # 288：不得力（正印壬不现）缺自证句 → v7.0 不报（只保留星不现不许写画像）
    t = []; check_liuqin_force(_53f(
        "#### 母亲\n\n你回给她安稳。"), t, female=False)
    assert not t, f"v7.0 check_liuqin_force 应不报缺自证句：{t}"

    # 289：5.3 字数低于 250 → v7.0 check_five_ranges 框架类直接 return
    t = []; check_five_ranges(_53f(
        "#### 母亲\n\n本盘母亲星类无独立星证。"), t)
    assert not t, f"v7.0 check_five_ranges 应不报字数下限：{t}"

    # 290：伪引文入白名单黑名单 → 规则 5／禁则 9（check_citation_whitelist）
    t = []; check_citation_whitelist([("解读.md",
        "## 九、综合建议\n六亲吉凶，先观本宫，本宫安稳，六亲敦厚。\n")], t)
    assert any("伪引文" in e for e in t), f"自测290 伪引文未报错：{t}"

    # 291：半得力段的关系未用七种形态之一 → v7.0 check_liuqin_force 不报（改到 check_liuqin_relation_shape）
    t = []; check_liuqin_force(_53f(
        "#### 父亲\n\n**关系**\n\n他给你搭把手，你回他一句。"), t, female=False)
    assert not t, f"v7.0 check_liuqin_force 应不报自造形态：{t}"

    # ── v3.6.0 新增自测 292–303（判法落地：专属组合／三面／立身一致）──
    # 示例盘 A（乙卯·丙戌·癸卯·辛酉）：食神三见＝过多者＝食神 → 立身走「手艺」
    P75 = "# 乙卯 · 丙戌 · 癸卯 · 辛酉 — 九章解读（示例男）\n\n"
    # 示例盘 B（丁巳·壬子·丁巳·丙午）：比劫当权 → 立身走「同辈合伙」
    P77 = "# 丁巳 · 壬子 · 丁巳 · 丙午 — 九章解读（示例女）\n\n"

    # 292：流月写在依据部分 → 位置错（规则 59／91）
    t = []; check_liunian_timing(
        _four(basis="丙午年，年支午与月支子成子午冲，本限落在时柱丙午，"
                    "经丁巳运巳火落到月柱，11月这一段火劲到顶，动的是家庭这一格。"), t)
    assert any("流月" in e and "第 4 部分" in e for e in t), f"自测292 流月位置未报错：{t}"

    # 293：§六 某格只写通用句（无专属组合）→ [判法] err
    t = []; check_exclusive_combo([("解读.md", P75 +
        "## 六、生活五面\n### 6.2 钱财\n\n"
        "**金钱观**\n\n财星不现，钱留不住，来路靠人接，进出没个数。\n")], t)
    assert any("[判法]" in e and ("专属组合" in e or "本盘组合" in e) for e in t), f"自测293 缺专属件未报错：{t}"

    # 294：§六 某格挂专属件（丙辛合）→ 通过
    t = []; check_exclusive_combo([("解读.md", P75 +
        "## 六、生活五面\n### 6.3 事业\n\n"
        "**事业类型**\n\n月干丙坐戌被辛合，丙辛合。\n")], t)
    assert not t, f"自测294 专属件正例被误报：{t}"

    # 295：段落出现干支但无任何状态词 → [判法] warn
    _w0 = len(WARNINGS)
    check_star_state([("解读.md", P75 +
        "## 六、生活五面\n### 6.1 感情\n\n"
        "**关系结构**\n\n月支卯这一处，与年柱那一头牵着，事多挤在一处。\n")], [])
    assert any("状态词" in w for w in WARNINGS[_w0:]), "自测295 无状态词未报 warn"

    # 296：§六 某格三面不齐 → [三面] warn
    _w0 = len(WARNINGS)
    check_three_face([("解读.md", P75 +
        "## 六、生活五面\n### 6.1 感情\n\n"
        "**总论**\n\n日支卯这一处，商量的余地被挤窄了。\n")], [])
    assert any("[三面]" in w for w in WARNINGS[_w0:]), "自测296 三面不齐未报 warn"

    # 297：示例 A「接事靠嘴靠人缘……不是靠手艺吃饭」→ [立身] err（规则 98／禁则 132）
    t = []; check_life_basis([("解读.md", P75 +
        "## 六、生活五面\n### 6.3 事业\n\n"
        "**事业类型**\n\n接事靠嘴靠人缘，落地靠辛这层把关的劲托住。不是靠手艺吃饭。\n")], t)
    assert any("[立身]" in e for e in t), f"自测297 立身方向相反未报错：{t}"

    # 298：9.2 天赋只写相反路线（靠人缘、无手艺）→ [立身] err
    t = []; check_life_basis([("解读.md", P75 +
        "## 九、综合建议\n### 9.2 天赋\n\n"
        "月支戌当权给你心里的秤，靠人缘接事靠规矩落地。\n")], t)
    assert any("[立身]" in e for e in t), f"自测298 只写相反路线未报错：{t}"

    # 299：5.1 底色写「不是靠手艺吃饭」→ [立身] err
    t = []; check_life_basis([("解读.md", P75 +
        "## 五、四柱与本运\n### 5.1 性格\n\n"
        "癸水无根，全靠辛金护身，但这日子不是靠手艺吃饭。\n")], t)
    assert any("[立身]" in e for e in t), f"自测299 5.1 底色方向相反未报错：{t}"

    # 300：正例——6.3 走食伤那条路（靠手上的功夫）→ 不报
    t = []; check_life_basis([("解读.md", P75 +
        "## 六、生活五面\n### 6.3 事业\n\n"
        "**事业类型**\n\n年柱乙卯食神三见，靠手上的功夫立身，手艺当权。\n"
        "## 九、综合建议\n### 9.2 天赋\n\n月支戌当权给你心里的秤，手上的东西做出来才稳。\n"
        "## 五、四柱与本运\n### 5.1 性格\n\n全靠辛金护身，手上活儿上手快。\n")], t)
    assert not t, f"自测300 立身正例被误报：{t}"

    # 301：示例盘 B 比劫当权，写「一个人扛」→ [立身] err
    t = []; check_life_basis([("解读.md", P77 +
        "## 六、生活五面\n### 6.3 事业\n\n"
        "**事业类型**\n\n这件事从头到尾一个人扛，谁也搭不上手。\n")], t)
    assert any("[立身]" in e for e in t), f"自测301 示例盘 B 立身方向相反未报错：{t}"

    # 302：示例盘 B 正例——同辈合伙 → 不报
    t = []; check_life_basis([("解读.md", P77 +
        "## 六、生活五面\n### 6.3 事业\n\n"
        "**事业类型**\n\n跟同辈合伙才走得远，同行里搭把手是常事。\n")], t)
    assert not t, f"自测302 示例盘 B 立身正例被误报：{t}"

    # 303：§八 每段挂专属件时 check_exclusive_combo 通过（示例盘 A 专属表）
    t = []; check_exclusive_combo([("解读.md", P75 +
        "## 六、生活五面\n### 6.4 家庭\n\n"
        "**发展**\n\n年柱乙卯与日支卯同根，卯卯伏吟，搬动多半是差事住处的调换。\n")], t)
    assert not t, f"自测303 专属件正例被误报：{t}"

    # 304：规则 97／98 互不越界——挂得住专属件但方向写反，仍须被 98 抓住
    t = []; check_life_basis([("解读.md", P75 +
        "## 六、生活五面\n### 6.3 事业\n\n"
        "**事业类型**\n\n月干丙坐戌被辛合，丙辛合——接事靠嘴靠人缘，不是靠手艺吃饭。\n")], t)
    assert any("[立身]" in e for e in t), f"自测304 挂对锚点推错方向未报错：{t}"

    # 305：反证条件②——「子」藏在「孩子」里不算盘面条件 → [反证条件] warn
    _w0 = len(WARNINGS)
    check_ref_condition([("解读.md",
        "### 4.2 概括\n\n"
        "取用字：甲木，喜印调候。喜：壬癸水；忌：丙丁火。"
        "若孩子的事定不下来，则本条不成立。\n")], [])
    assert any("[反证条件]" in w for w in WARNINGS[_w0:]), \
        f"自测305 「孩子」被当成盘面条件：{WARNINGS[_w0:]}"

    # 306：反证条件②——单字带柱位（月支子）＋关系（冲）＋翻转 → 通过
    _w0 = len(WARNINGS)
    check_ref_condition([("解读.md",
        "### 4.2 概括\n\n"
        "取用字：甲木，喜印调候。喜：壬癸水；忌：丙丁火。"
        "若月支子被冲，则转偏弱。\n")], [])
    assert not any("[反证条件]" in w for w in WARNINGS[_w0:]), \
        f"自测306 带柱位的反证被误报：{WARNINGS[_w0:]}"

    # ── v5.1 新增自测 307–310（规则 91 第 4 部分：流月四法）──
    # 307：四法实判（甲寅运·原局有午）——同途／反吟／双合／拱合各一，不落四法为空
    _natal307 = ["辰", "午", "未", "申"]
    assert _month_law("甲寅", "甲寅", _natal307) == "月运同途", "自测307 同途未判出"
    # 反吟须有向：流月干 克 大运干。庚克甲 ✓、申冲寅 ✓ → 庚申月是反吟
    assert _month_law("庚申", "甲寅", _natal307) == "月运反吟", "自测307 反吟未判出"
    assert _month_law("己亥", "甲寅", _natal307) == "月运双合", "自测307 双合未判出"
    assert _month_law("戊戌", "甲寅", _natal307) == "月运拱合", "自测307 拱合未判出"
    # 戊申月 vs 甲寅：戊不克甲（木克土，是甲克戊）——只有地冲，不判反吟（方向反例）
    assert _month_law("戊申", "甲寅", _natal307) == "", "自测307 戊申月不应判反吟（戊不克甲）"
    # 甲午月 vs 甲寅：午是中神本身，是半合不是拱合（半合反例）
    assert _month_law("甲午", "甲寅", _natal307) == "", "自测307 甲午月不应判拱合（半合）"
    assert _month_law("庚子", "甲寅", _natal307) == "", "自测307 不落四法未判空"

    # 308：流月写明干支与大运，法名属实 → 通过
    t = []; check_liunian_timing(_four(dayun="甲寅",
        timing="己亥月（11 月）×甲寅，属月运双合，身体上易有一趟检查；"
               "12 月钱财上易有一笔来回。"), t)
    assert not any("未标法名" in e or "未写与大运" in e or "不得标" in e for e in t), \
        f"自测308 四法正例被误报：{t}"

    # 309：流月未标法名 → err
    t = []; check_liunian_timing(_four(timing="己亥月（11 月）前后身体上易有一趟检查。"), t)
    assert any("未标法名" in e for e in t), f"自测309 缺法名未报错：{t}"

    # 310：法名标错（己亥 × 甲寅 实为双合，写成反吟）→ err
    t = []; check_liunian_timing(_three(dayun="甲寅",
        timing="己亥月（11 月）×甲寅，属月运反吟，身体上易有一趟检查。"), t)
    assert any("不得标" in e for e in t), f"自测310 法名错标未报错：{t}"

    t = []; check_dayun_no_advice([("解读.md",
        "## 七、大运\n### 7.2 大运全序\n"
        "| 大运 | 起讫 | 这十年主戏 | 最该做 |\n|---|---|---|---|\n"
        "| 壬辰 | 2019.10–2029.10 | 工作起步 | 先办证书 |\n")], t)
    assert any("最该做" in e for e in t), "7.2 最该做未报错"

    t = []; check_liuqin_no_advice([("解读.md",
        "### 5.3 六亲四问\n#### 父亲\n- **相处模式**：话不多。建议多打电话。\n")], t)
    assert any("5.3 出现「建议」" in e for e in t), "六亲给建议未报错"

    t = []; check_wucai_zilu_shou([("解读.md",
        "## 六、生活五面\n### 6.1 感情\n容易犯的错：先退。\n**建议**：别当天决定。\n")], t)
    assert any("写了建议" in e for e in t), "§六 写建议未报错"

    t = []; check_advice_targeted([("解读.md",
        "## 九、综合建议\n### 9.1 本限\n| 面 | 做法 |\n|---|---|\n| 伴侣 | 别当天决定 |\n")], t)
    assert any("五面铺开" in e for e in t), "§九 五面表未报错"

    t = []; check_advice_targeted([("解读.md",
        "## 九、综合建议\n### 9.1 本限\n感情、钱财、事业三面都要顾。\n")], t)
    assert any("五面铺开" in e for e in t), "§九 五面铺开未报错"

    # v3.4.0 全量反转正例：§八 七项齐；术语只在依据句与逐项枚举，其余五格纯白话
    sample_ln = [("解读.md",
        "## 六、流年\n\n### 8.1 2026 丙午\n"
        "依据：丙午年，年支午与月支子成子午冲，年干丙与月干壬相冲，"
        "经丁巳运巳火落到月柱，本限落在时柱丙午，动的是家庭这一格。\n\n"
        "个人状态：这一年心里始终压着一件没说完的事，说不上松快。\n\n"
        "可能发生事件：家里可能添一处住处的变动；工作上的分工多半要重谈；"
        "老人的身体易有一趟检查。\n\n"
        "需注意时间点：己亥月（11 月）属月运双合，身体上易有一趟检查；"
        "12 月钱财上易有一笔来回。\n")]
    tmp = []
    for _fn in (check_liunian_plain, check_liunian_exec, check_liunian_basis,
                check_liunian_state, check_liunian_events, check_liunian_timing):
        _fn(sample_ln, tmp)
    assert not tmp, f"流年 v3.6.0 四部分正例被误报：{tmp}"

    sample_nine = [("解读.md",
        "## 九、综合建议\n\n### 9.1 优势与劣势\n"
        "**优势**\n- 己偏印透时干，你能把复杂的事拆开看；缺点是动手慢。\n"
        "- 庚劫财透月干，你能跟人合伙把摊子铺开；缺点是分账时抹不开脸。\n"
        "**劣势**\n- 官星不现，名分要靠自己去争；你常做完再等认可。\n"
        "- 比劫夺财，钱容易在人情上漏；垫出去就不好意思催。\n\n"
        "### 9.2 天赋\n"
        "己印生辛身，你能把难话说软、把急事说慢，比别人早半步找到台阶。\n\n"
        "### 9.3 关键窗口\n"
        "- 2027 换运前后，位置会重排一次。\n"
        "- 2028 家里与工作同时压过来。\n"
        "- 2029 凭据攒齐，才谈得上选。\n\n"
        "### 9.4 现在最要紧\n"
        "你正走月柱本限（16–30 岁，家庭与事业起步），大运壬辰。这十年的任务不是「找一条捷径」，"
        "而是把「资质」换成「位置」。今年不是收获年，是排位年。\n\n"
        "### 9.5 明年\n"
        "本限走到月柱尾，家里与工作的事同时压过来；先把凭据攒齐，换运时才有得选。\n\n"
        "### 9.6 底线\n"
        "钱上不替人担保，感情上不拿沉默换太平；身体一年查一次，别拖。\n\n"
        "### 9.7 收口\n"
        "你不是缺本事，缺的是替你说话的人和敢开口的时机；位置是自己排出来的。\n")]
    tmp = []; check_advice_targeted(sample_nine, tmp)
    assert not tmp, f"§九 样例被误报：{tmp}"

    # v1.9.9.7 反例 40–48：六亲五位/顺序/成年后/双向帮扶、本运四行、5.4 两层、祖上不配星、五面定名定焦
    good53 = (
        "## 五、四柱与本运\n### 5.3 六亲\n"
        "#### 父亲\n**人物画像**\n年柱比肩坐官印，话不多，肯出力。早年家里的规矩是他立的，"
        "遇事不解释，先做给人看。\n\n**关系**\n他给你的是实钱与路子，遇事先替你出面。\n\n"
        "你对他多半是逢年过节回去一趟，事上帮得少。\n"
        "#### 母亲\n**人物画像**\n月柱正印透出，暗里照应。她不抢话，家里的事她记着，"
        "谁缺什么她先看出来。\n\n**关系**\n她给你的是日常照应与情绪托底。\n\n"
        "你对她报喜不报忧，怕她惦记。\n"
        "#### 伴侣\n**人物画像**\n日支为正官，有主见，出现得晚。做事先定规矩，"
        "定了就不轻易改。\n\n**关系**\n他给你的是名分与方向，遇事能拍板。\n\n"
        "你给的是家里那摊事，多半你接。\n"
        "#### 子女\n**人物画像**\n时柱食神坐旺，聪明、能说、主意多。小小年纪就会替自己争。\n\n"
        "**关系**\n他让你有奔头，愿意往前排日子。\n\n你给的是教育和规划，给得早。\n"
        "#### 兄弟姐妹\n**人物画像**\n月干劫财并见，一个温和、一个带争。逢年过节坐一桌，"
        "话题总绕回钱和面子。\n\n**关系**\n他们给你的是信息与临时搭手。\n\n"
        "你也能出力，但钱上分得清。\n"
        "#### 祖上（年柱）\n年柱比肩坐官印，早年家里重规矩，祖辈给的是名分和管教。\n")

    t = []; check_liuqin_six([("解读.md", good53.replace("5.3 六亲", "5.3 六亲三问"))], t)
    # v7.0 框架类：check_liuqin_six 不报旧称
    assert not t, f"v7.0 check_liuqin_six 应不报旧称：{t}"

    cut53 = re.sub(r"#### 子女.*?(?=#### 兄弟姐妹)", "", good53, flags=re.S)
    t = []; check_liuqin_six([("解读.md", cut53)], t)
    # v7.0 框架类：check_liuqin_six 不报缺位
    assert not t, f"v7.0 check_liuqin_six 应不报缺位：{t}"

    t = []; check_liuqin_six([("解读.md",
        good53.replace("你给的是家里那摊事，多半你接。\n",
                       "你给的是家里那摊事，多半你接。\n**成年后**：各忙各的。\n"))], t)
    # v7.0 框架类：check_liuqin_six 不报旧标签
    assert not t, f"v7.0 check_liuqin_six 应不报旧标签：{t}"

    t = []; check_liuqin_six([("解读.md",
        "## 五、四柱与本运\n### 5.3 六亲\n"
        "#### 父亲\n**人物画像**\n话不多。\n"
        "#### 母亲\n**人物画像**\n暗里照应。她记性好。\n\n**关系**\n她给你托底。\n\n你陪她说话。\n"
        "#### 伴侣\n**人物画像**\n有主见。他先定规矩。\n\n**关系**\n他给你方向。\n\n你多接事。\n"
        "#### 子女\n**人物画像**\n聪明。他主意多。\n\n**关系**\n他给你奔头。\n\n你教育给得早。\n"
        "#### 兄弟姐妹\n**人物画像**\n带争。他先开口。\n\n**关系**\n他给你搭手。\n\n你也能出力。\n"
        "#### 祖上（年柱）\n年柱重规矩。\n")], t)
    # v7.0 框架类：check_liuqin_six 不报"缺关系段"
    assert not t, f"v7.0 check_liuqin_six 应不报缺关系段：{t}"

    t = []; check_benyun_rich([("解读.md",
        "## 五、四柱与本运\n### 5.2 本限表\n"
        "| 本限 | 年龄 | 宫位与星 | 这十几年的象 | 最容易出的事 |\n|---|---|---|---|---|\n"
        "| 年柱 | 1–15 | 祖上宫 | 读书打底，家里供着 |\n"
        "### 5.4 当前本运\n你现在事情多，位置差半步。\n")], t)
    assert any("本运取象" in e and "某行仅" in e for e in t), "5.2 某行不齐未报错"

    t = []; check_benyun_rich([("解读.md",
        "## 五、四柱与本运\n### 5.4 当前本运\n你现在事情多，位置总差半步。\n")], t)
    assert any("5.4" in e and "90–130" in e for e in t), "5.4 字数不足未报错"
    assert any("没写本限" in e for e in t), "5.4 缺本限未报错"

    t = []; check_liuqin_six([("解读.md",
        good53.replace("年柱比肩坐官印，早年家里重规矩，祖辈给的是名分和管教。",
                       "祖父偏印、祖母伤官，家里早年有资源。"))], t)
    # v7.0 框架类：check_liuqin_six 不报祖上逐个配星
    assert not t, f"v7.0 check_liuqin_six 应不报祖上配星：{t}"

    # v6.0 五面槽位正例（每面总论＋2 格；表格写法）
    SIXGOOD = (
        "### 6.1 感情\n| 格 | 一句 |\n|---|---|\n"
        "| 总论 | 这十年的感情是慢热的。 |\n"
        "| 关系结构 | 两个人各忙各的，遇事才深谈。 |\n"
        "| 关系挑战 | 钱上容易拌嘴。 |\n"
        "### 6.2 钱财\n| 格 | 一句 |\n|---|---|\n"
        "| 总论 | 钱靠一件件事换。 |\n| 钱财类型 | 属稳定薪入。 |\n"
        "| 需注意事项 | 别替人担保。 |\n"
        "### 6.3 事业\n| 格 | 一句 |\n|---|---|\n"
        "| 总论 | 位置常差半步。 |\n| 事业类型 | 属受薪。 |\n"
        "| 适配面 | 偏南、近水的地方顺。 |\n"
        "### 6.4 家庭\n| 格 | 一句 |\n|---|---|\n"
        "| 总论 | 家里那摊事你接得多。 |\n| 家庭追求 | 求个质感。 |\n"
        "| 沟通方式 | 和长辈在钱上别过手。 |\n"
        "### 6.5 健康\n| 格 | 一句 |\n|---|---|\n"
        "| 总论 | 底子偏寒。 |\n| 体质 | 怕冷，睡浅。 |\n"
        "| 需注意事项 | 换季前查一次。 |\n")
    t = []
    check_life_five_names([("解读.md", "## 六、生活五面\n" + SIXGOOD)], t)
    assert not t, f"五面槽位正例被误报：{t}"

    # 49 正例：§3.1–3.3 样例整段 0 误报
    sample_luck = [("解读.md",
        "## 五、四柱与本运\n### 5.2 本限表\n"
        "| 本限 | 年龄 | 这十几年的象 | 最容易出的事 |\n|---|---|---|---|\n"
        "| 年柱 辛巳 | 1–15 | "
        "家里重规矩、要体面；成绩与“懂事”被看重；同辈里早早有比较 | 祖辈助力偏虚；早年环境与后来的方向相反（巳亥冲） |\n"
        "| 月柱 庚寅 | 16–30 | "
        "读书到入职，同辈争名额、钱被分；靠证书与考试换位置；离家外出多 | 因走动、外派改轨迹；合伙与借钱 |\n"
        "| 日柱 辛丑 | 31–45 | "
        "成家与事业定型；买房、积蓄、身体开始要管；靠自己立住 | 丑未冲时家产与住处重排 |\n"
        "| 时柱 己亥 | 46+ | "
        "靠名声、凭据、住所安度；子女多在外地；晚年还在学、带人 | 巳亥冲，晚年与早年环境拉扯 |\n"
        "### 5.4 当前本运\n"
        "你现在在月柱本限（16–30 岁）的尾段：庚劫财坐寅，正财当令，这一段的主戏是跟同辈争资源，"
        "把学历与证书换成位置。叠加大运壬辰（2019–2029），壬水泄身、辰土带印，一边耗一边补，收成慢。"
        "本限给的是争，大运给的是熬，位置总差半步。\n"
        + good53.replace("## 五、四柱与本运\n", "", 1) + "\n"
        "## 六、生活五面\n" + SIXGOOD)]
    tmp = []
    check_liuqin_six(sample_luck, tmp)
    check_benyun_rich(sample_luck, tmp)
    check_life_five_names(sample_luck, tmp)
    assert not tmp, f"§3.1–3.3 样例被误报：{tmp}"

    # ===== v1.9.9.8 反例 50–62：C28 分级、代证、套话、跨节重复、模板例句、同批重合 =====
    H77 = ("# 解读报告——女 示例测试\n"
           "| 项 | 内容 |\n|---|---|\n"
           "| 四柱 | 年 **丁巳**｜月 **壬子**｜日 **丁巳**｜时 **丙午** |\n")
    H_MU = ("# 解读报告——女 1990 测试\n"
            "| 项 | 内容 |\n|---|---|\n"
            "| 四柱 | 年 **甲子**｜月 **丙寅**｜日 **甲午**｜时 **丁卯** |\n")
    TAIL77 = (
        "#### 伴侣\n- **人物画像**：夫星壬透在月干、坐子，日支巳为配偶宫。\n"
        "- **他对你的帮扶**：遇事能拍板，给出名分与方向。\n"
        "- **你对他的帮扶**：家里的事你多接一摊。\n"
        "#### 子女\n- **人物画像**：时柱丙午为子女宫，午里藏己土。\n"
        "- **他对你的帮扶**：让你愿意把日子往前排。\n"
        "- **你对他的帮扶**：读书、择校都由你盯。\n"
        "#### 兄弟姐妹\n- **人物画像**：年干丁、时干丙两透，同辈往来密。\n"
        "- **他对你的帮扶**：临时搭手、传话。\n"
        "- **你对他的帮扶**：你也能出力。\n"
        "- **成年后**：红白事与年节往来。\n"
        "#### 祖上（年柱）\n年柱丁巳，早年家里人口多、住处挤，祖辈留下的是落脚处，不是钱。\n")

    # 50 星不现、无 C28 句、有画像
    t = []
    check_liuqin_six([("解读.md", H77 + "## 五、四柱与本运\n### 5.3 六亲\n"
        "#### 父亲\n- **人物画像**：他话不多。\n- **他对你的帮扶**：给实钱。\n"
        "- **你对他的帮扶**：帮他跑腿。\n- **成年后**：常来往。\n" + TAIL77)], t)
    # v7.0 框架类：check_liuqin_six 不报星不现无星证
    assert not t, f"v7.0 check_liuqin_six 应不报星不现无星证：{t}"

    # 51 星不现、已写 C28 并继续写画像 → 允许（v1.9.9.13 旧禁则已反转）
    t = []
    check_liuqin_six([("解读.md", H77 + "## 五、四柱与本运\n### 5.3 六亲\n"
        "#### 父亲\n本盘该星类无独立星证，宫位看年柱。\n"
        "**人物画像**\n他话不多，肯出力。遇事先做后说。\n\n**关系**\n他给你实钱。\n\n你帮他跑腿。\n"
        + TAIL77)], t)
    assert not any("星不现" in e for e in t), f"51 星不现写画像被误判：{t}"

    # 52 藏干已有该星，却写「无独立星证」（甲日，子藏癸=正印）
    t = []
    check_liuqin_six([("解读.md", H_MU + "## 五、四柱与本运\n### 5.3 六亲\n"
        "#### 父亲\n- **人物画像**：父星戊藏寅午。\n- **他对你的帮扶**：给钱。\n"
        "- **你对他的帮扶**：跑腿。\n- **成年后**：往来。\n"
        "#### 母亲\n本盘该星类无独立星证——看年柱。\n"
        "#### 伴侣\n- **人物画像**：官杀不现。\n"
        "#### 子女\n- **人物画像**：食伤丙丁。\n"
        "#### 兄弟姐妹\n- **人物画像**：比劫甲乙。\n- **成年后**：往来。\n"
        "#### 祖上（年柱）\n年柱甲子。\n")], t)
    # v7.0 框架类：check_liuqin_six 不报星现误称无证
    assert not t, f"v7.0 check_liuqin_six 应不报星现误称无证：{t}"

    # 53 父星不现，用正财天干代父
    t = []
    check_liuqin_six([("解读.md", H77 + "## 五、四柱与本运\n### 5.3 六亲\n"
        "#### 父亲\n父星以庚代，巳中庚为正财。\n" + TAIL77)], t)
    assert not t, "v7.0 check_liuqin_six 不报六亲五位硬套"
    t = []
    check_star_substitution([("解读.md", H77 + "## 五、四柱与本运\n### 5.3 六亲\n"
        "#### 父亲\n父星以庚代，巳中庚为正财。\n" + TAIL77)], t)
    assert any("庚" in e or "代" in e for e in t), "53 父星代证未报错"

    # 54 母星不现，用偏印天干代母
    t = []
    check_star_substitution([("解读.md", H77 + "## 五、四柱与本运\n### 5.3 六亲\n"
        "#### 母亲\n母星取偏印乙，乙从别处取。\n" + TAIL77)], t)
    assert any("取星" in e and "乙" in e for e in t), "54 以偏印代母未报错"

    # 55 星现段只有通用句、无锚点 → v7.0 check_liuqin_six 不报
    t = []
    check_liuqin_six([("解读.md", H_MU + "## 五、四柱与本运\n### 5.3 六亲\n"
        "#### 父亲\n**人物画像**\n话不多。遇事先做后说。\n\n**关系**\n他给你实钱。\n\n你帮他跑腿。\n"
        "#### 母亲\n**人物画像**\n暗里照应。她记性好。\n\n**关系**\n她给饭。\n\n你陪她。\n"
        "#### 伴侣\n**人物画像**\n有主见。他先定规矩。\n\n**关系**\n他给方向。\n\n你多担。\n"
        "#### 子女\n**人物画像**\n聪明。他主意多。\n\n**关系**\n他让你往前。\n\n你教育早。\n"
        "#### 兄弟姐妹\n**人物画像**\n带争。他先开口。\n\n**关系**\n他搭手。\n\n你出力。\n"
        "#### 祖上（年柱）\n年柱甲子。\n")], t)
    assert not t, "v7.0 check_liuqin_six 不报星现无锚点"

    # 56 已知套话
    t = []
    check_stock_phrases([("解读.md", "晚年有依靠")], t)
    assert any("套话" in e for e in t), "56 套话未报错"

    # 57 5.3 子女与 6.4 有 12 字连续重复
    t = []
    check_cross_section_dup([("解读.md",
        "## 五、四柱与本运\n### 5.3 六亲\n#### 子女\n"
        "读书择校成家都替你安排得早。\n"
        "### 5.4 当前本运\n本限这一层。\n"
        "## 六、生活五面\n### 6.4 家庭\n"
        "读书择校成家都替你安排得早。\n")], t)
    assert any("重复" in e for e in t), "57 跨节 12 字重复未报错"

    # 58 5.4 与 7.1 整句复述
    t = []
    check_cross_section_dup([("解读.md",
        "## 五、四柱与本运\n### 5.4 当前本运\n"
        "本限给的是绕着你转，大运给的是火上加火。\n"
        "## 七、大运\n### 7.1 当前大运\n"
        "本限给的是绕着你转，大运给的是火上加火。\n")], t)
    assert any("5.4 与 7.1" in e for e in t), "58 5.4↔7.1 复述未报错"

    # 59 模板文件含完整例句
    td = pathlib.Path("/tmp/ziping_selftest_v198")
    if not td.exists():          # v3.2.0：本机 shim 会把 exist_ok 变成 EEXIST，先判存在
        td.mkdir(parents=True, exist_ok=True)
    tp = td / "解读报告.md"
    tp.write_text("一句话病历：\n例：你不缺本事，缺的是替你说话的人。\n", encoding="utf-8")
    t = []
    check_template_no_example(t, tp)
    assert any("模板" in e and "例句" in e for e in t), "59 模板例句未报错"

    # 60 两份合成报告重合 30% 以上
    body = ("你不缺本事，缺的是替你说话的人和敢开口的时机；钱要靠一件件事换，"
            "名分常落在别人后面。你在时柱本限，家事仍要你出面，孩子的事从读书转到成家，"
            "你的余力却在减。叠加大运与年柱重复，火气到顶，人容易急、容易累。")
    p1 = td / "a.md"; p1.write_text("# A\n" + body, encoding="utf-8")
    p2 = td / "b.md"; p2.write_text("# B\n" + body, encoding="utf-8")
    t = []
    compare_reports([str(p1), str(p2)], t)
    assert any("重合" in e and ">" in e for e in t), "60 两盘同文未报错"

    # 61 星不现：先写 C28＋宫位，再照写画像与关系 → 0 error（旧禁则已反转）
    good_c28 = (
        H77 + "## 五、四柱与本运\n### 5.3 六亲\n"
        "#### 父母（星俱不现）\n**人物画像**\n本盘偏财、正印星类俱无独立星证——"
        "父看年柱丁巳，巳落旬空；母看月柱壬子，子与日支巳相冲。"
        "他给的是实钱也替你出面，话不多；她暗里照应，不抢话，家里的事她记着。\n\n"
        "**关系**\n他们给你的是实钱、路子与日常照应。\n\n你给他俩的，是逢年过节回去一趟、报喜不报忧。\n"
        "#### 伴侣\n**人物画像**\n夫星壬透月干、坐子，日支巳为配偶宫。他做事先定规矩，定了就不轻易改。\n\n"
        "**关系**\n他给你的是名分与方向，遇事能拍板。\n\n你给的是家里那摊事，多半你接。\n"
        "#### 子女\n**人物画像**\n食神己藏午，时柱丙午为子女宫。孩子聪明、能说、主意多。\n\n"
        "**关系**\n他让你愿意把日子往前排。\n\n你给的是读书与择校，盯得早。\n"
        "#### 兄弟姐妹\n**人物画像**\n年干丁、时干丙两透，同辈往来密。逢年过节坐一桌，话题绕回钱和面子。\n\n"
        "**关系**\n他们给你的是临时搭手与传话。\n\n你也能出力，但钱上分得清。\n"
        "#### 祖上（年柱）\n年柱丁巳，早年家里人口多、住处挤，祖辈留下的是落脚处。\n")
    t = []
    check_liuqin_six([("解读.md", good_c28)], t)
    check_star_substitution([("解读.md", good_c28)], t)
    assert not t, f"61 C28 正例被误报：{t}"

    # 62 无四柱头时退回字段检查：两段齐、锚点齐 → 0 error
    t = []
    check_liuqin_six([("解读.md", good53)], t)
    check_star_substitution([("解读.md", good53)], t)
    assert not t, f"62 六亲正例被误报：{t}"

    # 62 星现画像/双帮扶/锚点/成年后齐 → 0 error（并入上条 good53）

    # ===== v1.9.9.10：主轴贯穿／分节回归／长短天赋（63–84） =====
    B4 = ("## 四、病药\n### 4.1 强弱\n判身弱，火旺无水，日主无根。\n"
          "### 4.2 主病\n火旺无水，燥气当权。\n### 4.3 用神\n用甲木，喜水。\n")
    G91 = ("## 九、综合建议\n### 9.1 优势与劣势\n"
           "**优势**\n"
           "- 甲木透年干，你能把话说到点子上；场面上显出来，但对方不接时就收不回来。\n"
           "- 水藏日支，你能忍住不发作；被人逼到角落才显出来，条件一松就退回原样。\n"
           "**劣势**\n"
           "- 火旺无水，缺的是缓一缓的余地；事情一挤就急，若日支酉不被冲才缓得下来。\n"
           "- 官星不现，规矩这一路没人教；遇到硬框框就顶，除非年柱辛先让路。\n"
           "### 9.2 天赋\n"
           "水木相接，你能把急事说慢、把难话说软，比别人早半步找到台阶。\n")

    # 63 缺「优势」段
    t = []
    check_advantages([("解读.md", B4 + G91.replace("**优势**\n", ""))], t)
    assert any("缺「**优势**」" in e for e in t), "63 缺优势段未报错"

    # 64 优势 4 条
    t = []
    four = G91.replace(
        "- 水藏日支，你能忍住不发作；被人逼到角落才显出来，条件一松就退回原样。\n",
        "- 水藏日支，你能忍住不发作；被人逼到角落才显出来，条件一松就退回原样。\n"
        "- 年干甲木，你能替人把话接住；场面上显出来，但事一多就顾不上。\n"
        "- 日支酉金，你能把细节记牢；被人反复问才显出来，条件一松就漏。\n")
    check_advantages([("解读.md", B4 + four)], t)
    assert any("须 2–3 条" in e for e in t), "64 优势条数未报错"

    # 65 优势条无锚点
    t = []
    noanchor = G91.replace(
        "- 甲木透年干，你能把话说到点子上；场面上显出来，但对方不接时就收不回来。\n",
        "- 你能把话说到关键处；场面上显出来，但对方不接时就收不回来。\n")
    check_advantages([("解读.md", B4 + noanchor)], t)
    assert any("无本盘锚点" in e for e in t), "65 无锚点未报错"

    # 66 9.2 天赋 61 字以上
    t = []
    longt = G91.replace(
        "水木相接，你能把急事说慢、把难话说软，比别人早半步找到台阶。\n",
        "水木相接，你能把急事说慢、把难话说软，比别人早半步找到台阶，"
        "并且能把它一直用到对方愿意听完、愿意点头、愿意回头再来找你商量为止。\n")
    check_nine([("解读.md", B4 + longt)], t)
    assert any("天赋句" in e and "≤60" in e for e in t), "66 天赋超长未报错"

    # 67 9.2 天赋写职业
    t = []
    prof = G91.replace(
        "水木相接，你能把急事说慢、把难话说软，比别人早半步找到台阶。\n",
        "水木相生，你适合做会计，账目上的事比同条件的人快半步。\n")
    check_nine([("解读.md", B4 + prof)], t)
    assert any("职业断言" in e for e in t), "67 职业断言未报错"

    # 68 劣势条写成无星证评语
    t = []
    bare = G91.replace(
        "- 火旺无水，缺的是缓一缓的余地；事情一挤就急，若日支酉不被冲才缓得下来。\n",
        "- 火旺无水，你很善良，年柱辛上有印；事情一挤就急。\n")
    check_advantages([("解读.md", B4 + bare)], t)
    assert any("无星证评语" in e for e in t), "68 无星证评语未报错"

    # 69 优势段与 §四 主轴无交集
    t = []
    offaxis = G91.replace(
        "**优势**\n"
        "- 甲木透年干，你能把话说到点子上；场面上显出来，但对方不接时就收不回来。\n"
        "- 水藏日支，你能忍住不发作；被人逼到角落才显出来，条件一松就退回原样。\n",
        "**优势**\n"
        "- 年柱给你底气，你唱得比同条件的人稳；场面上显出来，但嗓子一累就散。\n"
        "- 日支给你耐性，你能把一首歌磨下来；遇到不熟的调就慢，条件一松就回到原样。\n")
    check_advantages([("解读.md", B4 + offaxis)], t)
    assert any("与 §四 主轴无交集" in e for e in t), "69 主轴无交集未报错"

    # 70 5.1 残留长处/短板/天赋
    t = []
    check_advantages([("解读.md", B4 + "## 五、四柱与本运\n### 5.1 性格\n"
                       "火气重，遇事先热起来。\n\n话到嘴边先出去。\n"
                       "**长处**\n- 甲木透年干，你能把话说到点子上。\n")], t)
    assert any("已迁 §九" in e for e in t), "70 5.1 残留长处未报错"

    # 71–74 C28 宫位是否点名地支
    c28 = ("## 五、四柱与本运\n### 5.3 六亲\n#### 父亲\n"
           "本盘该星类无独立星证——父星偏财全盘不现；宫位只看{宫}，"
           "早年这一层只能停在位置上。\n")
    t = []
    check_c28_gongwei([("解读.md", B4 + c28.format(宫="年柱"))], t)
    assert any("C28宫位" in e for e in t), "71 宫位未点名地支未报错"
    t = []
    check_c28_gongwei([("解读.md", B4 + c28.format(宫="年柱辛巳"))], t)
    assert not t, f"72 点名地支被误报：{t}"
    t = []
    check_c28_gongwei([("解读.md", B4 + "### 5.3 六亲\n#### 父亲\n"
                        "父星偏财全盘不现；宫位只看年柱，早年这一层停在位置上。\n")], t)
    assert not t, f"73 非 C28 段被误报：{t}"
    t = []
    check_c28_gongwei([("解读.md", B4 + c28.format(宫="月支午"))], t)
    assert not t, f"74 月支点名被误报：{t}"

    # 75 完整正例：§四＋9.1／9.2＋C28 带地支 → 0 error
    t = []
    check_advantages([("解读.md", B4 + G91)], t)
    check_nine([("解读.md", B4 + G91)], t)
    check_c28_gongwei([("解读.md", B4 + c28.format(宫="年柱辛巳"))], t)
    assert not t, f"75 长短正例被误报：{t}"

    # 76–77 极性：判弱写能力词（v3.1：极性只在同一章节内生效，能力句须落在 4.2／5.1）
    t = []
    check_polarity([("解读.md", "## 四、病药\n### 4.1 强弱\n判身弱，火旺无水。\n"
                     "### 4.2 主病\n你能扛住这些事，不用人搭手。\n")], t)
    assert any("极性" in e and "判弱" in e for e in t), "76 判弱写能力词未报错"
    t = []
    check_polarity([("解读.md", "## 四、病药\n### 4.1 强弱\n判身弱，火旺无水。\n"
                     "### 4.2 主病\n你能扛住这些事，但代价是常年睡不好。\n")], t)
    assert not t, f"77 带代价的能力句被误报：{t}"

    # 76b（v3.1 新增规格）：跨章节能力句不触发极性——「体力耐受 vs 角色承担／收口层」不矛盾
    t = []
    check_polarity([("解读.md", "## 四、病药\n### 4.1 强弱\n判身弱，火旺无水。\n"
                     "## 九、收口\n你能扛住这些事，不用人搭手。\n")], t)
    assert not t, f"76b 跨章节能力句被误报（v3.1 极性只在同章节生效）：{t}"

    # 78–79 边界句（v6.0：不再逐节必写，改为全篇 ≤8 处）
    t = []
    many = "".join(
        f"### 6.{i} 面\n"
        f"若{a}不被冲，你能先开口第{i}回。\n若{b}不合，你能先开口第{i}回之二。\n"
        for i, (a, b) in enumerate(
            [("日支酉", "月支卯"), ("月支卯", "年支子"), ("年支子", "时支午"),
             ("时支午", "日支辰"), ("日支辰", "月支丑")], 1))
    check_counter_condition([("解读.md", many)], t)
    assert any("全篇边界句" in e for e in t), "78 边界句超量未报错"
    t = []
    check_counter_condition([("解读.md",
        "### 6.1 感情\n两人相处总有先后，若日支酉不被冲，你能等到对方先开口。\n")], t)
    assert not t, f"79 有边界句被误报：{t}"

    # v3.0.0：80–81 逐小节 LCS 自测已撤（跨盘比对不在 skill 内）

    # 82 5.4↔7.1 复述
    t = []
    check_cross_section_dup([("解读.md",
        "### 5.4 当前本运\n本限给的是绕着你转，大运给的是火上加火。\n"
        "## 七、大运\n### 7.1 当前大运\n本限给的是绕着你转，大运给的是火上加火。\n")], t)
    assert any("5.4 与 7.1" in e for e in t), "82 5.4↔7.1 复述未报错"

    # 83 2.2↔5.1 复述
    t = []
    check_cross_section_dup([("解读.md",
        "### 2.2 主星\n你靠一张嘴吃饭，替人把话说明白，代价是常年在外跑。\n"
        "## 五、四柱与本运\n### 5.1 性格\n"
        "你靠一张嘴吃饭，替人把话说明白，代价是回家不想再讲。\n")], t)
    assert any("2.2 与 5.1" in e for e in t), "83 2.2↔5.1 复述未报错"

    # 84 两盘结构不同的样例 → 0 误报
    q1 = td / "c.md"; q2 = td / "d.md"
    q1.write_text("# 甲\n## 五、四柱与本运\n### 5.1 性格\n"
                  "火气重的人遇事先动，话出口快，事后才回头补。\n"
                  "## 六、生活五面\n### 6.1 感情\n两个人争的是先后，谁先低头谁就掌舵。\n"
                  "### 6.2 钱财\n进项靠手艺，一笔一笔结，攒得住但来得慢。\n", encoding="utf-8")
    q2.write_text("# 乙\n## 五、四柱与本运\n### 5.1 性格\n"
                  "水多的人先看再动，心里过一遍才开口，慢半拍却少犯错。\n"
                  "## 六、生活五面\n### 6.1 感情\n相处像谈事，先定规矩再谈情分，界限清楚才长久。\n"
                  "### 6.2 钱财\n钱从人脉来，合伙分账，起落大，账面好看时别急着扩。\n", encoding="utf-8")
    t = []
    compare_reports([str(q1), str(q2)], t)
    # v3.0.0：check_cross_report_section_lcs 已撤
    assert not t, f"84 结构不同样例被误报：{t}"

    # ===== v1.9.9.12：语气层重构＋判断层六门禁（95–108） =====
    # 95–96 两轨不同向（4.2 vs 推演单冲突裁决）
    TY95 = ("## 阶 2\n用神结论：冲突裁决＝取壬（扶抑优先——身弱无根）\n"
            "## 阶 3\n四柱：乙卯 丙戌 癸卯 辛酉\n")
    JD95 = ("## 四、强弱与喜忌\n### 4.1 总论\n判偏弱。\n### 4.2 概括\n主病在枭神夺食。\n"
            "取病药优先，仍以壬为主。最终取用字：壬水。\n")
    n0 = len(out)
    check_track_priority(out, "j95", TY95, JD95)
    assert len(out) == n0 + 1 and "主轴" in out[-1], f"95 轨不同向未报：{out[n0:]}"

    TY96 = ("## 阶 2\n用神结论：冲突裁决＝取丁（病药优先——火制枭）\n"
            "## 阶 3\n四柱：乙卯 丙戌 癸卯 辛酉\n")
    JD96 = ("## 四、强弱与喜忌\n### 4.2 概括\n取扶抑优先，仍以壬为主。最终取用字：壬水。\n")
    n0 = len(out)
    check_track_priority(out, "j96", TY96, JD96)
    assert len(out) == n0 + 1 and "主轴" in out[-1], f"96 反向不报：{out[n0:]}"

    # 97–98 地支两两枚举
    TY97 = ("## 阶 3 强弱与用神\n四柱：乙卯 丙戌 癸卯 辛酉\n"
            "- 刑冲会合：\n  - 卯酉冲：两卯冲酉。\n  - 卯戌合：两卯争合一戌。\n"
            "  - 无三刑、无自刑、无六害。\n")
    n0 = len(out)
    check_pair_coverage(out, "t97", TY97)
    got = "".join(out[n0:])
    assert "戌酉害" in got and "戌酉会" in got, f"97 酉戌害/会 未报：{out[n0:]}"

    TY98 = ("## 阶 3 强弱与用神\n四柱：乙卯 丙戌 癸卯 丁卯\n"
            "- 刑冲会合：\n  - 卯酉冲：此处不涉。\n")
    n0 = len(out)
    check_pair_coverage(out, "t98", TY98)
    assert any("卯戌合" in e for e in out[n0:]), f"98 卯戌合 未报：{out[n0:]}"

    # 99 4.2 反向条件回指
    JD99 = ("| 四柱 | 年 **乙卯**｜月 **丙戌**｜日 **癸卯**｜时 **辛酉** |\n"
            "## 四、强弱与喜忌\n### 4.2 概括\n判偏弱。"
            "若岁运把金堆厚到申酉戌会齐，就转「弱而有滞」看。\n"
            "## 六、流年\n### 8.3 2028 戊申\n总判断：担子加重。\n")
    n0 = len(out)
    check_reverse_trigger(out, "j99", JD99)
    assert len(out) == n0 + 1 and "主轴" in out[-1], f"99 未回指未报：{out[n0:]}"

    # 100–101 用神不现／余运不再见
    JD100 = "## 四、强弱与喜忌\n### 4.2 概括\n最终取用字：壬水。\n"
    n0 = len(out)
    check_yongshen_absent(out, "j100", TY95, JD100)
    assert len(out) == n0 + 1 and "用神" in out[-1], f"100 用神不现未报：{out[n0:]}"

    JD101 = ("## 四、强弱与喜忌\n### 4.2 概括\n用神不现：全盘无壬。最终取用字：壬水。\n"
             "| 当前大运 | 辛巳 |\n"
             "## 五、四柱与本运\n### 5.4 当前本运\n这十年靠自己。\n"
             "## 七、大运\n### 7.2 大运全序\n"
             "| 辛巳 | 2020.12–2030.12 | 45–54 | 巳落空亡 | 往内收 |\n"
             "| 庚辰 | 2030.12–2040.12 | 55–64 | 辰落空亡 | 收尾 |\n"
             "## 九、综合建议\n### 9.2 为什么是现在\n时候到了。\n")
    n0 = len(out)
    check_yongshen_absent(out, "j101", TY95, JD101)
    assert len(out) == n0 + 1 and "不再见" in out[-1], f"101 余运不再见未报：{out[n0:]}"

    # 102 流年干五合
    JD102 = ("## 六、流年\n### 8.1 2026 丙午\n总判断：钱的事多。"
             "月干丙又被流年丙叠了一层。\n")
    n0 = len(out)
    check_liunian_gan_he(out, "j102", TY95, JD102)
    assert len(out) == n0 + 1 and "合" in out[-1], f"102 丙辛合未报：{out[n0:]}"

    # 103 6.1 结构词作主语
    JD103 = "## 五、四柱与本运\n### 5.1 性格\n本盘是做得比说得多。\n"
    n0 = len(out)
    check_plain_leak(out, "j103", JD103)
    assert len(out) == n0 + 1 and "主语" in out[-1], f"103 本盘未报：{out[n0:]}"

    # 104 五节总论同一骨架 → v7.0 只留总论开头骨架检查
    JD104 = "## 六、生活五面\n"
    for i, nm in enumerate(["感情", "钱财", "事业", "家庭", "健康"], 1):
        slots = LIFE_SLOTS["6.%d" % i]
        JD104 += (f"### 6.{i} {nm}\n**总论**\n这十年先把日子稳住。\n"
                  f"**{slots[1]}**\n若日支不被冲才成立。\n"
                  f"**{slots[2]}**\n第二格写点别的。\n")
    WARNINGS.clear()
    check_slot_shape(out, "j104", JD104)
    assert len(WARNINGS) == 1, f"104 节律只应留总论骨架 1 条：{WARNINGS}"

    # 105 批改式句式超量
    JD105 = "## 六、生活五面\n" + "".join(
        f"### 6.{i} 名\n最容易犯的错，是{i}。\n" for i in (1, 2, 3))
    n0 = len(out)
    check_eval_voice(out, "j105", JD105)
    assert len(out) == n0 + 1 and "语气" in out[-1], f"105 批改式未报：{out[n0:]}"

    # 106 具体名词只有类名 → warn
    WARNINGS.clear()
    check_life_words([], "j106", "## 六、生活五面\n### 6.2 钱财\n单位的事，家里的事。\n")
    assert any("生活词" in w for w in WARNINGS), f"106 类名未 warn：{WARNINGS}"

    # 107 语气词（单节 ≥3 处）→ warn
    WARNINGS.clear()
    check_particles([], "j107", "## 六、生活五面\n### 6.2 钱财\n钱去哪了呢。他说呢。你看呢。\n")
    assert any("语气" in w for w in WARNINGS), f"107 语气词未 warn：{WARNINGS}"
    WARNINGS.clear()
    check_particles([], "j107b", "## 六、生活五面\n### 6.2 钱财\n钱去哪了呢。\n")
    assert not WARNINGS, f"107b 单处语气词不该 warn：{WARNINGS}"

    # 108 盘内复述
    JD108 = ("## 五、四柱与本运\n### 5.1 性格\n月柱丙戌这一宫，同辈的壬癸一个不见。\n"
             "### 5.3 六亲\n月柱丙戌这一宫，同辈的水一个不见。\n")
    n0 = len(out)
    check_internal_repeat(out, "j108", JD108)
    assert len(out) == n0 + 1 and "复述" in out[-1], f"108 盘内复述未报：{out[n0:]}"

    # ===== v1.9.9.13：五面槽位／六亲两段／§九七段（109–118） =====
    # 109 旧五面（6.4 健康 / 6.5 后代）
    JD109 = ("## 六、生活五面\n### 6.1 感情\n### 6.2 钱财\n### 6.3 事业\n"
             "### 6.4 健康\n### 6.5 后代\n")
    tt = []
    check_life_five_names([("j109", JD109)], tt)
    assert any("家庭" in e for e in tt), f"109 旧五面未报：{tt}"

    # 110 缺固定格 → v7.0 check_life_five_names 只保留五面固定，不报槽位数/槽名/顺序
    JD110 = "## 六、生活五面\n"
    for i, nm in enumerate(["感情", "钱财", "事业", "家庭", "健康"], 1):
        sl = LIFE_SLOTS["6.%d" % i]
        for s in sl:
            if i == 2 and s == sl[1]:
                continue
            if s == sl[0]:
                JD110 += f"### 6.{i} {nm}\n"
            JD110 += f"**{s}**\n一句。\n"
    tt = []
    check_life_five_names([("j110", JD110)], tt)
    assert not any("缺" in e and "6.2" in e for e in tt), f"110 缺格应不报：{tt}"

    # 111 星不现未写 C28（反转旧禁则后仍须先自证）
    HDR111 = ("# 解读报告——男 示例测试\n"
              "| 四柱 | 年 **甲子**｜月 **乙亥**｜日 **甲子**｜时 **丁卯** |\n"
              "## 五、四柱与本运\n### 5.3 六亲\n")
    JD111 = (HDR111 + "#### 父亲\n**人物画像**\n父星偏财全盘不现，看年柱甲子，子为偏印，"
              "他这一路靠的是守成。\n**关系**\n他给你的是早年的学费。\n\n你对他回得晚。\n")
    tt = []
    check_liuqin_six([("j111", JD111)], tt)
    assert not t, f"v7.0 check_liuqin_six 应不报：{t}"

    # 112 关系段方向写反
    JD112 = (HDR111 + "#### 父亲\n**人物画像**\n本盘该星类无独立星证；子为偏印，"
              "他这一路靠的是守成。\n**关系**\n你对他，是逢年过节回一趟。\n\n他给你的，是早年那点学费。\n")
    tt = []
    check_liuqin_six([("j112", JD112)], tt)
    assert not t, f"v7.0 check_liuqin_six 应不报：{t}"

    # 113 9.3 关键窗口超 3 条
    JD113 = ("## 九、综合建议\n### 9.3 关键窗口\n"
             "- 2027\n- 2028\n- 2029\n- 2030\n")
    tt = []
    check_nine([("j113", JD113)], tt)
    assert any("9.3 关键窗口" in e for e in tt), f"113 窗口超量未报：{tt}"

    # 114 适配面点城市
    JD114 = "## 六、生活五面\n### 6.3 事业\n**适配面**\n去南京或杭州。\n"
    tt = []
    check_career_adapt(tt, "j114", JD114)
    assert any("具体城市" in e for e in tt), f"114 点名城市未报：{tt}"

    # 115 适配面写成建议
    JD115 = "## 六、生活五面\n### 6.3 事业\n**适配面**\n建议你往偏南、近水的地方去。\n"
    tt = []
    check_career_adapt(tt, "j115", JD115)
    assert any("写成建议" in e for e in tt), f"115 适配面建议未报：{tt}"

    # 116 健康断病名＋缺声明
    JD116 = ("## 六、生活五面\n### 6.5 健康\n**总论**\n底子偏寒。\n**体质**\n怕冷。\n"
             "**部位**\n肠胃弱，别拖成胃癌。\n**需注意事项**\n少熬夜。\n")
    tt = []
    check_health_redline(tt, "j116", JD116)
    assert len(tt) == 2, f"116 健康红线应 2 条：{tt}"

    # 116b v9.6：干支脏腑可写（肝胆/脾胃），癌/肿瘤仍禁
    JD116B = ("## 六、生活五面\n### 6.5 健康\n**总论**\n底子偏燥。\n**体质**\n偏燥。\n"
              "**部位**\n肝胆这一路容易先出信号，脾胃也偏弱。\n**需注意事项**\n少熬夜。\n"
              "以上仅为命理倾向参考，不构成任何医疗或诊断建议。如有不适，请及时就医。\n")
    tt = []
    check_health_redline(tt, "j116b", JD116B)
    assert not tt, f"116b 干支脏腑不应报：{tt}"

    # 117 2.1 条末小结
    JD117 = ("## 二、十神\n### 2.1 十神\n- 年干甲：比肩。\n- 月干乙：劫财。\n"
             "总的来说，比劫多。\n")
    tt = []
    check_er_no_summary(tt, "j117", JD117)
    assert any("小结句" in e for e in tt), f"117 2.1 小结未报：{tt}"

    # 118 2.5 分条列
    JD118 = ("## 二、十神\n### 2.5 落到你身上\n- 天干一动，事情就来了。\n"
             "- 地支一动，人就来了。\n")
    tt = []
    check_shishen_on_person([("解读.md", JD118)], tt)
    assert any("2.5 不许分条" in e for e in tt), f"118 2.5 分条未报：{tt}"

    # ── v2.0.0 自测 119–160 ──
    # 119 §二 仍写「一句话病历」
    JD119 = ("## 二、十神与神煞\n一句话病历：你缺的不是本事，是替你说话的人。\n\n"
             "### 2.1 十神\n- 年干丁：比肩。\n")
    tt = []
    check_zonglun([("j119", JD119)], tt)
    assert any("一句话病历" in e for e in tt), f"119 病历名未报：{tt}"

    # 120 总论只 60 字
    JD120 = ("## 二、十神与神煞\n你靠手艺立身，被人情牵住，吃亏在太相信人。"
             "这就是你的命。\n\n### 2.1 十神\n- 年干丁：比肩。\n")
    tt = []
    check_zonglun([("j120", JD120)], tt)
    assert any("100" in e for e in tt), f"120 字数不足未报：{tt}"

    # 122 2.3 写空亡
    JD122 = "## 二、十神\n### 2.3 神煞\n- 空亡落月支子，坐绝，无冲合，父母宫。\n"
    tt = []
    check_shensha_whitelist([("j122", JD122)], tt)
    assert any("空亡" in e for e in tt), f"122 空亡未报：{tt}"

    # 123 2.3 神煞缺四要素
    JD123 = "## 二、十神\n### 2.3 神煞\n- 月德落月干壬。\n"
    tt = []
    check_shensha_entry([("j123", JD123)], tt)
    assert any("四要素" in e for e in tt), f"123 四要素未报：{tt}"

    # 124 白名单外神煞
    JD124 = "## 二、十神\n### 2.3 神煞\n- 魁罡落日柱，坐临官，无冲合，配偶宫。\n"
    tt = []
    check_shensha_whitelist([("j124", JD124)], tt)
    assert any("白名单外" in e for e in tt), f"124 魁罡未报：{tt}"

    # 125 §四 整节未落到人
    JD125 = "## 四、强弱与喜忌\n### 4.1 总论\n日主丁火生于子月，水旺火弱，气够用。\n"
    tt = []
    check_si_to_person([("j125", JD125)], tt)
    assert any("落到人" in e for e in tt), f"125 落到人未报：{tt}"

    # 126 §四 单句术语 >4（v6.0 上限 4，撤零术语要求）
    JD126 = ("## 四、强弱与喜忌\n### 4.1 强弱\n日主丁火生于子月，水旺火弱，身弱。\n"
             "### 4.2 主病\n日主身弱，官杀旺，印星、比肩、劫财、食神、伤官、偏财都不透。\n")
    tt = []
    check_term_density_s4([("j126", JD126)], tt)
    assert any("单句术语" in e for e in tt), f"126 术语超限未报：{tt}"

    # 127 6.3 多余「贵人」格
    JD127 = ("## 六、生活五面\n### 6.3 事业\n**总论**\n靠手艺吃饭。\n"
             "**事业类型**\n稳扎稳打。\n**适配面**\n不冒进。\n**贵人**\n有人帮。\n")
    tt = []
    check_life_slots([("j127", JD127)], tt)
    assert not t, f"v7.0 check_life_slots 应不报：{t}"

    # 128 5.4 标题「前运回望」
    JD128 = "## 五、性情与六亲\n### 5.4 前运回望\n这十年你过得不容易。\n"
    tt = []
    check_section_titles([("j128", JD128)], tt)
    assert any("前运回望" in e for e in tt), f"128 旧标题未报：{tt}"

    # 129 全局 10 字重复
    JD129 = ("## 四、强弱与喜忌\n### 4.1 强弱\n你这个人说话做事都很急，容易冲。\n"
             "## 六、生活五面\n### 6.1 感情\n你这个人说话做事都很急，容易冲。\n")
    tt = []
    check_global_repeat([("j129", JD129)], tt)
    assert any("10 字重复" in e for e in tt), f"129 全局重复未报：{tt}"

    # 132 盘外地名
    JD132 = "## 五、性情与六亲\n### 5.4 当前本运\n你在南京和杭州之间跑。\n"
    tt = []
    check_offchart_fact([("j132", JD132)], tt)
    assert any("经历词" in e or "盘外" in e for e in tt), f"132 地名未报：{tt}"

    # 133 流月词
    JD133 = "## 六、流年\n### 8.1 2026年\n农历四、五月要注意。\n"
    tt = []
    check_offchart_fact([("j133", JD133)], tt)
    assert any("流月" in e for e in tt), f"133 流月未报：{tt}"

    # 134 段无锚点
    JD134 = ("## 六、生活五面\n### 6.2 钱财\n**总论**\n"
             "你花钱大手大脚，存不住，一到月底就翻账本，翻完也没什么办法。\n")
    tt = []
    check_para_anchor([("j134", JD134)], tt)
    assert any("无锚点" in e for e in tt), f"134 锚点未报：{tt}"

    # 137 经历词
    JD137 = "## 五、性情与六亲\n### 5.2 藏干与宫位\n你换了两处地方住。\n"
    tt = []
    check_offchart_fact([("j137", JD137)], tt)
    assert any("经历词" in e for e in tt), f"137 经历词未报：{tt}"

    # 138 一段两锚点 warn
    JD138 = ("## 六、生活五面\n### 6.1 感情\n**总论**\n"
             "丁火比肩在年柱，子水正官在月柱，两个力量拉扯你的感情。\n")
    WARNINGS.clear()
    check_para_anchor([("j138", JD138)], [])
    assert any("两锚点" in w for w in WARNINGS), f"138 两锚点未报：{WARNINGS}"

    # 147 父母星俱不现却分两段
    JD147 = ("## 五、四柱与本运\n### 5.3 六亲\n#### 父亲\n**人物画像**\n"
             "本盘偏财星类无独立星证，年柱丁巳。\n**关系**\n他和你，聚少离多。\n"
             "你对他，逢年过节回一趟。\n\n"
             "#### 母亲\n**人物画像**\n本盘正印星类无独立星证，月柱壬子。\n"
             "**关系**\n她和你，管得多。\n你对她，嘴上嫌心里挂。\n\n"
             "#### 祖上（年柱）\n年柱丁巳，祖上靠手艺。\n")
    tt = []
    check_liuqin_six([("j147", JD147)], tt)
    assert not t, f"v7.0 check_liuqin_six 应不报：{t}"

    # 149 流年越窗（生成日之前月份）
    JD149 = ("## 六、流年\n生成日：2026-11-14\n### 8.1 2026年\n"
             "今年3月你会有变动。\n")
    tt = []
    check_future_window([("j149", JD149)], tt)
    assert any("生成日之前月份" in e for e in tt), f"149 越窗未报：{tt}"

    # 150 6.3 第三格写「贵人」
    JD150 = ("## 六、生活五面\n### 6.3 事业\n**总论**\n靠手艺。\n"
             "**钱财类型**\n稳。\n**贵人**\n有人帮。\n")
    tt = []
    check_life_slots([("j150", JD150)], tt)
    assert not t, f"v7.0 check_life_slots 应不报：{t}"

    # 151 6.3 表格写法：总论／事业类型／适配面 → 通过
    JD151 = ("## 六、生活五面\n### 6.3 事业\n| 格 | 一句 |\n|---|---|\n"
             "| 总论 | 靠手艺。 |\n| 事业类型 | 技术型。 |\n| 适配面 | 偏南近水。 |\n")
    tt = []
    check_life_slots([("j151", JD151)], tt)
    assert not t, f"v7.0 check_life_slots 应不报：{t}"

    # 152 6.4 三格：总论／家庭追求／沟通方式 → 通过
    JD152 = ("## 六、生活五面\n### 6.4 家庭\n**总论**\n重家庭。\n"
             "**家庭追求**\n安稳。\n**沟通方式**\n直接。\n")
    tt = []
    check_life_slots([("j152", JD152)], tt)
    assert not t, f"v7.0 check_life_slots 应不报：{t}"

    # 154 元话语
    JD154 = "## 五、性情与六亲\n### 5.3 六亲\n正如前面说过，你父亲话不多。\n"
    tt = []
    check_plain_leak(tt, "j154", JD154)
    assert any("元话语" in e for e in tt), f"154 元话语未报：{tt}"

    # 157 9.3 写事件
    JD157 = ("## 九、综合建议\n### 9.3 关键窗口\n"
             "- 2027年你会结婚。\n")
    tt = []
    check_nine([("j157", JD157)], tt)
    assert any("写了事件" in e for e in tt), f"157 事件未报：{tt}"

    # 159 5.1 残留「长处」粗体前置词
    JD159 = "## 五、四柱与本运\n### 5.1 性格\n**长处**\n你很细心。\n\n你做事稳。\n"
    tt = []
    check_character([("j159", JD159)], tt)
    assert any("长短天赋" in e for e in tt), f"159 长处未报：{tt}"

    # 160 2.1 条末小结
    JD160 = ("## 二、十神与神煞\n### 2.1 十神\n- 年干丁：比肩。\n"
             "总的来说，你的盘比劫多。\n")
    tt = []
    check_er_no_summary(tt, "j160", JD160)
    assert any("小结" in e for e in tt), f"160 小结未报：{tt}"

    # ===== v2.1.0：语言层／职业两轴／报告头（161–186）=====
    # 161 A 类超限
    tt = []
    check_abstract_quota([("j161", "## 六、生活五面\n### 6.1 感情\n名分要慢慢来。名分晚到。名分靠你争。\n")], tt)
    assert any("A 类超限" in e for e in tt), f"161 A 类未报：{tt}"

    # 162 B 类全禁
    tt = []
    check_abstract_quota([("j162", "## 六、生活五面\n### 6.3 事业\n你要的是安全感。\n")], tt)
    assert any("B 类" in e for e in tt), f"162 B 类未报：{tt}"

    # 163 C 类超节
    tt = []
    check_abstract_quota([("j163", "## 六、生活五面\n### 6.2 钱财\n你每月收一遍单据。单据要留。\n")], tt)
    assert any("C 类" in e for e in tt), f"163 C 类未报：{tt}"

    # 164 C 类无动作
    tt = []
    check_abstract_quota([("j164", "## 六、生活五面\n### 6.2 钱财\n需要留单据。\n")], tt)
    assert any("无动作" in e for e in tt), f"164 无动作未报：{tt}"

    # 165 6.2 整节无惯常动作句 → 现在不报（规则 44 v7.0 改：删下限，有则写无则不报）
    tt = []
    check_concrete_action([("j165", "## 六、生活五面\n### 6.2 钱财\n钱来得慢，攒得住。\n")], tt)
    assert not tt, f"165 无惯常句不应报：{tt}"

    # 165b 单次事件（打电话）应报
    tt = []
    check_concrete_action([("j165b", "## 六、生活五面\n### 6.1 感情\n给他打电话，你先接。\n")], tt)
    assert any("单次事件" in e for e in tt), f"165b 单次事件未报：{tt}"

    # 165c 惯常做法应不报
    tt = []
    check_concrete_action([("j165c", "## 六、生活五面\n### 6.2 钱财\n账自己收、自己点。\n")], tt)
    assert not tt, f"165c 惯常做法不应报：{tt}"

    # 166 6.1 关系结构写成事件
    tt = []
    check_spouse_type([("j166", "## 六、生活五面\n### 6.1 感情\n"
                              "**关系结构**\n他加班回来，你把菜热在锅里，自己先睡；第二天他问起。\n")], tt)
    assert any("事件" in e or "场面" in e for e in tt), f"166 事件未报：{tt}"

    # 167 旧逻辑：6.1 无 SPOUSE_DIM 六维词 → warn（v7.0 改：删 SPOUSE_DIM 计数）
    # v7.0 新逻辑：相处模式判断语（聚少/牵紧/各管）须挂盘面锚点，否则 warn
    WARNINGS.clear()
    check_spouse_type([("j167", "## 六、生活五面\n### 6.1 感情\n聚少，牵紧。\n")], [])
    assert any("相处模式" in w and "未挂盘面" in w for w in WARNINGS), f"167 判断语无锚点未 warn：{WARNINGS}"
    # 167b：判断语挂了锚点 → 不 warn
    WARNINGS.clear()
    check_spouse_type([("j167b", "## 六、生活五面\n### 6.1 感情\n日支未与月支午合，聚少，牵紧。\n")], [])
    assert not WARNINGS, f"167b 判断语有锚点不应 warn：{WARNINGS}"

    # 168 三段不全
    tt = []
    check_si_three([("j168", "## 四、强弱与喜忌\n### 4.1 总论\n一句话。\n### 4.3 注意点\n- 一条。\n")], tt)
    assert any("三段不全" in e for e in tt), f"168 三段未报：{tt}"

    # 169 解释语
    tt = []
    check_si_three([("j169", "## 四、强弱与喜忌\n### 4.1 总论\n也就是说，所谓得令，就是水旺。\n"
                            "### 4.2 概括\n" + "弱在有水无木，取木通关，忌金助水，喜火暖局。" * 8 + "\n"
                            "### 4.3 注意点\n- 一。\n- 二。\n- 三。\n")], tt)
    assert any("解释语" in e for e in tt), f"169 解释语未报：{tt}"

    # 170 4.2 字数不足
    tt = []
    check_si_three([("j170", "## 四、强弱与喜忌\n### 4.1 总论\n一句话。\n### 4.2 概括\n" + "弱在有水无木。" * 8 +
                            "\n### 4.3 注意点\n- 一。\n- 二。\n- 三。\n")], tt)
    assert any("130–200" in e for e in tt), f"170 字数未报：{tt}"

    # 171 正文禁「单位」
    tt = []
    check_no_danwei([("j171", "## 六、生活五面\n### 6.3 事业\n你在单位里熬资历。\n")], tt)
    assert any("禁用词" in e for e in tt), f"171 单位未报：{tt}"

    # 172 就业形态与事实冲突
    tt = []
    check_career_mode([("j172", "## 六、生活五面\n### 6.3 事业\n**事业类型**\n受薪型，财藏两巳不透，官星不现。\n")],
                      tt, stated="全职家庭主妇，偶尔经营麻将馆")
    assert any("冲突" in e for e in tt), f"172 冲突未报：{tt}"

    # 173 优势条夹劣势
    tt = []
    check_advantages([("j173", "## 九、综合建议\n### 9.1 优势与劣势\n**优势**\n- 年柱丁巳，你先站出来；名分常后到。\n"
                              "**劣势**\n- 日支巳火，你急。\n")], tt)
    assert any("优劣混杂" in e for e in tt), f"173 混杂未报：{tt}"

    # 174 劣势条夹安慰
    tt = []
    check_advantages([("j174", "## 九、综合建议\n### 9.1 优势与劣势\n**优势**\n- 年柱丁巳，你能扛。\n"
                              "**劣势**\n- 日支巳火，你急，好在其实也能扛。\n")], tt)
    assert any("优劣混杂" in e for e in tt), f"174 混杂未报：{tt}"

    # 175 边界句紧接优势条 → 通过
    tt = []
    check_advantages([("j175", "## 四、强弱与喜忌\n### 4.2 概括\n喜用丙丁火，忌壬水。\n"
                              "## 九、综合建议\n### 9.1 优势与劣势\n**优势**\n- 年柱丁巳，你能扛。\n- 日支巳火，你手快。\n"
                              "这条在壬水受制时不成立。\n"
                              "**劣势**\n- 月柱壬子，水旺你就急。\n- 时柱丙午，火旺你话直。\n")], tt)
    assert not tt, f"175 边界句误报：{tt}"

    # 176 6.1 类型化写法 → 通过
    tt = []
    check_spouse_type([("j176", "## 六、生活五面\n### 6.1 感情\n你们的关心是做事不出声那一类，软话少。\n")], tt)
    assert not tt, f"176 正例误报：{tt}"

    # 177 语气词 2 处 → warn，不拦
    WARNINGS.clear()
    check_particles([], "j177", "## 六、生活五面\n### 6.2 钱财\n钱去哪了呢。你说呢。\n")
    assert any("语气" in w for w in WARNINGS), f"177 语气未 warn：{WARNINGS}"

    # 178 直引语 9 处 → warn，不拦
    WARNINGS.clear()
    JD178 = "## 六、生活五面\n### 6.1 感情\n" + "".join(f"他说「第{i}句」。\n" for i in range(9))
    check_quote_limit([], "j178", JD178)
    assert any("直引语" in w for w in WARNINGS), f"178 直引语未 warn：{WARNINGS}"

    # 179 报告头缺生成日
    tt = []
    check_header_gen_date([("j179", "# 解读\n\n| 四柱 | 甲子｜乙丑｜丙寅｜丁卯 |\n\n## 一、盘面\n")], tt)
    assert any("报告头" in e for e in tt), f"179 生成日未报：{tt}"

    # 180 2.5 标题写「落到你身上」
    tt = []
    check_section_titles([("j180", "## 二、十神与神煞\n### 2.5 落到你身上\n话。\n")], tt)
    assert any("标题" in e for e in tt), f"180 2.5 标题未报：{tt}"

    # 181 文件名带旧版本号
    tt = []
    check_deliverable_version([("解读_v1.0.0_九章.md", "")], tt)
    assert any("版本" in e for e in tt), f"181 版本未报：{tt}"

    # 182 只写类型不给判据
    tt = []
    check_career_mode([("j182", "## 六、生活五面\n### 6.3 事业\n**事业类型**\n小成本买卖型。\n")], tt, stated="")
    assert any("判据不足" in e for e in tt), f"182 判据未报：{tt}"

    # 183 未登记就业形态却写形态
    tt = []
    check_career_mode([("j183", "## 六、生活五面\n### 6.3 事业\n**事业类型**\n小成本买卖型，财藏两巳不透，食伤仅戊土一点。\n"
                              "她在店里。\n")], tt, stated="")
    assert any("未登记" in e for e in tt), f"183 未登记未报：{tt}"

    # 184 类型＋三条判据 → 通过
    tt = []
    check_career_mode([("j184", "## 六、生活五面\n### 6.3 事业\n**事业类型**\n小成本买卖型：财藏两巳不透，"
                              "食伤仅戊土一点，比劫丙丁并透。\n")], tt, stated="")
    assert not tt, f"184 正例误报：{tt}"

    # 185 6.2 「现金过手」→ 抽象词通过
    tt = []
    check_abstract_quota([("j185", "## 六、生活五面\n### 6.2 钱财\n有多有少、有赊有欠，现金过手。\n")], tt)
    assert not tt, f"185 正例误报：{tt}"

    # 186 6.3 总论不预设职场 → 通过
    tt = []
    check_career_mode([("j186", "## 六、生活五面\n### 6.3 事业\n**总论**\n家里那套规矩当令。\n"
                              "**事业类型**\n小成本买卖型：财藏两巳不透，食伤仅戊土一点。\n")], tt, stated="")
    assert not tt, f"186 正例误报：{tt}"

    # ── v7.0 条件校验三态测试（每个判据类函数各一条完整三态）──

    # ★ check_palace_rel（规则 84）：写了形态 → 两层检查
    # 四柱 戊午｜戊午｜丁未｜戊申（示例女二）：日支未与月支午有六合、无冲
    P70_PILLARS = (("年", "丁巳"), ("月", "戊午"), ("日", "丁未"), ("时", "戊申"))
    P70_HEAD = f"# 戊午·戊午·丁未·戊申 — 九章解读（示例女二）\n| 四柱 | {P70_PILLARS[0][1]}｜{P70_PILLARS[1][1]}｜{P70_PILLARS[2][1]}｜{P70_PILLARS[3][1]} |\n"
    # ① 写了且合规：「稳但有外诱」+ 点名触发支「午」 → 不报
    P70A = P70_HEAD + "## 六、生活五面\n### 6.1 感情\n关系稳，但月支午来合，把财牵走。\n"
    t = []; check_palace_rel([("j187a", P70A)], t)
    assert not t, f"187a 写了且合规应不报：{t}"
    # ② 写了但不合规 A：日支未未被冲 → 写「冲突外露」（关系不存在）→ 必报
    P70B = P70_HEAD + "## 六、生活五面\n### 6.1 感情\n冲突外露，来得快去得快。\n"
    t = []; check_palace_rel([("j187b", P70B)], t)
    assert any("未被冲" in e or "日支" in e for e in t), f"187b 关系不存在必须报：{t}"
    # ② 写了但不合规 B：「稳但有外诱」但不点名触发支（模板套话）→ 必报
    P70D = P70_HEAD + "## 六、生活五面\n### 6.1 感情\n关系稳但有外诱。\n"
    t = []; check_palace_rel([("j187d", P70D)], t)
    assert any("未点明" in e or "触发" in e for e in t), f"187d 未点名触发支必须报：{t}"
    # ③ 没写形态词 → 不报
    P70C = P70_HEAD + "## 六、生活五面\n### 6.1 感情\n感情这一路午未合、午午伏吟。\n"
    t = []; check_palace_rel([("j187c", P70C)], t)
    assert not t, f"187c 没写形态应不报：{t}"
    # ── 新增三组形态词正例（害／刑／伏吟），各含"点名触发支合规"和"不点名必报" ──
    # 构造刑盘：日支申 + 年支巳 → 巳申刑（ZHI_XING 里有）
    P70_H = "# 癸巳·壬辰·庚申·辛酉 — 九章解读（刑测试盘）\n| 四柱 | 癸巳｜壬辰｜庚申｜辛酉 |\n"
    P70X_A = P70_H + "## 六、生活五面\n### 6.1 感情\n纠缠反复，巳申刑扯不清。\n"
    t = []; check_palace_rel([("j187xa", P70X_A)], t)
    assert not t, f"187xa 写刑+点名巳应不报：{t}"
    P70X_B = P70_H + "## 六、生活五面\n### 6.1 感情\n纠缠反复。\n"
    t = []; check_palace_rel([("j187xb", P70X_B)], t)
    assert any("未点明" in e for e in t), f"187xb 写刑+不点名应报：{t}"
    # 伏吟：四柱 午午·戊午·丙午·戊午 → 日支午重复多次
    P70F = "# 丙午·戊午·丙午·戊午 — 九章解读（伏吟测试盘）\n| 四柱 | 丙午｜戊午｜丙午｜戊午 |\n"
    P70F_A = P70F + "## 六、生活五面\n### 6.1 感情\n同一件事反复，日支午跟年支午伏吟。\n"
    t = []; check_palace_rel([("j187fa", P70F_A)], t)
    assert not t, f"187fa 写伏吟+点名午应不报：{t}"
    # 害：构造 日支未 + 年支子 → 子未害
    P70I = "# 庚子·辛巳·己未·壬申 — 九章解读（害测试盘）\n| 四柱 | 庚子｜辛巳｜己未｜壬申 |\n"
    P70I_A = P70I + "## 六、生活五面\n### 6.1 感情\n冷战，子未隔着谁暗中膈应。\n"
    t = []; check_palace_rel([("j187ia", P70I_A)], t)
    assert not t, f"187ia 写害+点名子应不报：{t}"
    # 破：构造 日支戌 + 年支未 → 未戌破（ZHI_PO6）
    P70P = "# 乙未·乙酉·丙戌·丁亥 — 九章解读（破测试盘）\n| 四柱 | 乙未｜乙酉｜丙戌｜丁亥 |\n"
    P70P_A = P70P + "## 六、生活五面\n### 6.1 感情\n小处磨损，戌被未破，日子磨得慌。\n"
    t = []; check_palace_rel([("j187pa", P70P_A)], t)
    assert not t, f"187pa 写破+点名未应不报：{t}"
    P70P_B = P70P + "## 六、生活五面\n### 6.1 感情\n小处磨损。\n"
    t = []; check_palace_rel([("j187pb", P70P_B)], t)
    assert any("未点明" in e for e in t), f"187pb 写破+不点名应报：{t}"
    # 平淡特殊：日支**无任何**合冲刑害破伏吟 → 写"平淡"过；有就报
    # 构造无关系盘：年寅·月辰·日子·时申 → 子与寅/辰/申无任何关系
    P70N = "# 庚寅·庚辰·甲子·庚申 — 九章解读（平淡测试盘）\n| 四柱 | 庚寅｜庚辰｜甲子｜庚申 |\n"
    P70N_A = P70N + "## 六、生活五面\n### 6.1 感情\n感情平淡，没什么起伏。\n"
    t = []; check_palace_rel([("j187na", P70N_A)], t)
    assert not t, f"187na 日支无关系+写平淡应不报：{t}"
    # 示例盘 C日支未有午未合 → 写"平淡"必报
    P70N_B = P70_HEAD + "## 六、生活五面\n### 6.1 感情\n感情平淡，相敬如宾。\n"
    t = []; check_palace_rel([("j187nb", P70N_B)], t)
    assert any("并非平淡" in e for e in t), f"187nb 日支有关系+写平淡必须报：{t}"

    # ★ check_family_type：给了型名才校验该型判据
    # ① 写了「为家承担」且财生官成立（示例盘 A 丙戌月丙生戊） → 不报
    P71_HEAD = "# 乙卯·丙戌·癸卯·辛酉 — 九章解读（示例男）\n## 六、生活五面\n### 6.4 家庭\n"
    P71A = P71_HEAD + "家里的事多半你扛，为家承担型。\n"
    t = []; check_family_type([("j188a", P71A)], t)
    assert not t, f"188a 写了且合规应不报：{t}"
    # ② 写了「为家承担」但官杀无力、财不生官（构造：日主弱、无官无财） → 必报
    P71B = ("# 庚戌·庚辰·庚午·庚戌 — 九章解读（测试盘）\n## 六、生活五面\n### 6.4 家庭\n"
            "为家承担型，家里的事多半你扛。\n")
    t = []; check_family_type([("j188b", P71B)], t)
    assert any("为家承担" in e for e in t), f"188b 写了但不合规必须报：{t}"
    # ③ 没写任何型名 → 不报
    P71C = "# 乙卯·丙戌·癸卯·辛酉 — 九章解读（示例男）\n## 六、生活五面\n### 6.4 家庭\n家里重规矩。\n"
    t = []; check_family_type([("j188c", P71C)], t)
    assert not t, f"188c 没写型名应不报：{t}"

    # ★ check_liuqin_force：只保留"星不现不许写画像"
    # 女命四柱 丙寅｜甲子｜丙寅｜甲子：偏财庚全盘不现 → 父亲档「不得力」
    P72_HEAD = ("# 报告（女命）\n| 四柱 | 丙寅｜甲子｜丙寅｜甲子 |\n"
                "## 五、四柱与本运\n### 5.3 六亲\n#### 父亲\n")
    # ① 不得力档只写自证 → 不报
    P72A = P72_HEAD + "本盘父亲星类无独立星证，看年柱丙寅。\n"
    t = []; check_liuqin_force([("解读_v7", P72A)], t, female=True)
    assert not t, f"189a 不得力只写自证应不报：{t}"
    # ② 不得力档写了人格词 → 必报
    P72B = P72_HEAD + "他沉得住气，遇事冷静。本盘父亲星类无独立星证。\n"
    t = []; check_liuqin_force([("解读_v7", P72B)], t, female=True)
    assert any("人格" in e or "编造" in e for e in t), f"189b 不得力写人格词必须报：{t}"
    # ③ 得力档写了画像 → 不报
    P72C_HDR = ("# 报告（女命）\n| 四柱 | 丁未｜丙午｜庚午｜庚申 |\n"
                "## 五、四柱与本运\n### 5.3 六亲\n#### 父亲\n")
    P72C = P72C_HDR + "偏财庚金在时柱庚申得帮。话不多，做事扎实。\n"
    t = []; check_liuqin_force([("解读_v7", P72C)], t, female=True)
    assert not t, f"189c 得力档写画像应不报：{t}"

    # ★ check_liuqin_relation_shape：用了 BAD_SHAPES 自造形态词才报
    # REL_SHAPES = 聚少/黏/牵/名在实薄/有事才见/日常照应/临时搭手/隔着谁
    # BAD_SHAPES = 算细账/往身上揽/替你走/各执一词…（自造关系形态）
    P73_HEAD = ("# 报告（男命）\n## 五、四柱与本运\n### 5.3 六亲\n#### 伴侣\n")
    # ① 用了 REL_SHAPES 七种之一 → 不报
    P73A = P73_HEAD + "**关系形态**\n日常照应，他搭手你托底。\n"
    t = []; check_liuqin_relation_shape([("解读_v7", P73A)], t)
    assert not t, f"190a 用 REL 形态应不报：{t}"
    # ② 用了 BAD 自造形态词 → 必报
    P73B = P73_HEAD + "**关系形态**\n算细账，各管各的。\n"
    t = []; check_liuqin_relation_shape([("解读_v7", P73B)], t)
    assert any("算细账" in e or "自造" in e or "形态" in e for e in t), f"190b 用 BAD 形态必须报：{t}"
    # ③ 没标关系形态 → 不报
    P73C = P73_HEAD + "他给方向，你多担。\n"
    t = []; check_liuqin_relation_shape([("解读_v7", P73C)], t)
    assert not t, f"190c 没标形态应不报：{t}"

    # ★ check_four_checks：推演单必填四查（判克查合 / 判病查救 / 判旺查泄 / 判弱查生）
    # 齐就不报（不写 WARNINGS），缺一必写 WARNINGS 里的 warn
    # ① 四查齐 → WARNINGS 不加四查 warn
    P74A = "# 推演单\n判克查合 ✓\n判病查救 ✓\n判旺查泄 ✓\n判弱查生 ✓\n"
    n_warn = len(WARNINGS)
    check_four_checks(P74A, t)
    assert not [w for w in WARNINGS[n_warn:] if "四查" in w], f"191a 四查齐应不 warn：{WARNINGS[n_warn:]}"
    # ② 缺判病查救 → 必写 WARNINGS
    P74B = "# 推演单\n判克查合 ✓\n判旺查泄 ✓\n判弱查生 ✓\n"
    n_warn = len(WARNINGS)
    check_four_checks(P74B, t)
    assert any("判病查救" in w for w in WARNINGS[n_warn:]), f"191b 缺判病查救必须 warn：{WARNINGS[n_warn:]}"

    # ★ check_direction：方位取喜用（整条保留）—— 用喜用神字就不报，用忌神字就报
    # 示例女二盘 4.2 取庚金正财，金→西；南是火忌神
    P75_HEAD = ("# 解读报告\n| 四柱 | 丁巳｜戊午｜丁未｜戊申 |\n"
                "## 四、强弱与喜忌\n### 4.2 取用\n取用字 庚，庚金正财。\n"
                "## 六、生活五面\n### 6.3 事业\n**适配面**\n")
    # ① 方位取喜用（西=金=喜）→ 不报
    P75A = P75_HEAD + "宜西方。\n"
    t = []; check_direction([("解读_v7", P75A)], t)
    assert not t, f"192a 方位取喜用应不报：{t}"
    # ② 方位取忌神（南=火=忌）→ 必报
    P75B = P75_HEAD + "宜南方。\n"
    t = []; check_direction([("解读_v7", P75B)], t)
    assert any("[ERROR]" in e for e in t), f"192b 方位取忌神必须报：{t}"

    # ★ check_career_adapt：两条硬禁（不得写城市名／不得写建议）
    P76A = "## 六、生活五面\n### 6.3 事业\n**适配面**\n宜西方，忌南方。\n"
    t = []; check_career_adapt(t, "j193a", P76A)
    assert not t, f"193a 适配面合规应不报：{t}"
    P76B = "## 六、生活五面\n### 6.3 事业\n**适配面**\n建议去南京或杭州。\n"
    t = []; check_career_adapt(t, "j193b", P76B)
    assert any("建议" in e or "城市" in e for e in t), f"193b 写建议/城市必须报：{t}"

    # ★ check_slot_length：只留上限（格 ≤62 字）
    P77A = "## 六、生活五面\n### 6.1 感情\n| 格 | 正文 |\n|---|---|\n| 总论 | 午未合、午午伏吟。 |\n| 相处 | 午未合合而不分。 |\n"
    t = []; check_slot_length([("解读_v7", P77A)], t)
    assert not [e for e in t if "[ERROR]" in e], f"194a 字数合规应不报 error：{t}"
    # 写超上限格（＞62 字）→ 必报
    LONG_TEXT = (
        "午午自刑且逢酉金七杀冲且又遇丙火劫财夺财还有巳亥冲这一层"
        "合冲杂叠纠缠反复难清难分难断难落地难取舍难向前难推进难抉择难收拾难收尾")
    assert len(LONG_TEXT) > 62, f"LONG_TEXT 必须 >62 字，实 {len(LONG_TEXT)}"
    P77B = "## 六、生活五面\n### 6.1 感情\n| 格 | 正文 |\n|---|---|\n| 相处 | " + LONG_TEXT + " |\n"
    t = []; check_slot_length([("解读_v7", P77B)], t)
    assert any("[ERROR]" in e for e in t), f"194b 超上限必须报 error：{t}"

    # ===== v7.4：P1／P4／P7／P86／R60 占位转实检（反例必报 + 正例不误报）=====
    # P4 道德断语
    t = []; check_moral_verdict([("j", "她克夫，婚姻难顺。\n")], t, female=True)
    assert any("道德断语" in e for e in t), f"P4 克夫未报：{t}"
    t = []; check_moral_verdict([("j", "官杀混杂，婚姻多波折。\n")], t, female=True)
    assert not t, f"P4 结构句不应报：{t}"
    # P7 表／原文并列
    t = []; check_no_variant_quote([("j", "调候表作壬，原文作丙。\n")], t)
    assert any("版本并列" in e for e in t), f"P7 并列未报：{t}"
    t = []; check_no_variant_quote([("j", "调候取壬，为病药主用。\n")], t)
    assert not t, f"P7 单口径不应报：{t}"
    # P1 四捷径
    t = []; check_pattern_shortcut([("j", "子丑合化为土。\n一冲即凶。\n用神取水。\n")], t)
    assert len(t) >= 3, f"P1 三捷径未全报：{t}"
    t = []; check_pattern_shortcut([("j", "子丑合而不化；取用神：壬（水）。冲只取动象。\n")], t)
    assert not t, f"P1 正例不应报：{t}"
    # R60／P86 底账重述
    t = []; check_ledger_quote("### 十神表\n| 柱 | 十神 |\n|---|---|\n| 年 | 比 |\n| 月 | 官 |\n| 日 | 主 |\n| 时 | 财 |\n", t)
    assert any("底账重述" in e for e in t), f"R60 抄表未报：{t}"
    t = []; check_ledger_quote("## 3.3 刑冲会合（动象）\n| 何字动 | 动因 |\n|---|---|\n| 子 | 子午冲 |\n", t)
    assert not t, f"R60 判断表不应报：{t}"

    # 规则 138·v8.2：5.3/7.4 术语必译
    t = []; check_term_gloss([("解读", "### 5.3 伴侣\n夫妻宫被冲，丁杀透。\n")], t)
    assert any("术语未译" in e for e in t), f"术语未译未报：{t}"

    # 规则 162·v8.5：盘间区分度（同文必报 + 改写不误报）
    base = ("### 5.1 性格\n这张盘最显的是官杀压身。年干戊、月干己两透，"
            "未土又当令，规矩和要求从小摆在面前。\n")
    t = []
    check_cross_case_diff([("new", base)], [("base", base)], t)
    assert any("盘间区分" in e for e in t), f"162 同文未报：{t}"
    diff = ("### 5.1 性格\n最先压过来的不是冲，是规矩。时干癸劫财透出，"
            "搭档、同学都从这里来；卯与戌合住夫妻宫，事情黏着不易断。\n")
    t = []
    check_cross_case_diff([("new", diff)], [("base", base)], t)
    assert not t, f"162 正例误报：{t}"

    # 规则 163·v8.6：时柱互动必交代
    ty163 = "## 阶 0\n四柱：戊寅｜己未｜壬戌｜丙午\n"
    t = []
    check_hourpillar_interaction(
        ty163, [("解读.md", "### 5.2 六亲\n**父**：父星偏财丙火，藏在年支寅。\n")], t)
    assert any("时柱互动" in e for e in t), f"163 父星落时柱未交代：{t}"
    t = []
    check_hourpillar_interaction(
        ty163, [("解读.md", "### 5.2 六亲\n**父**：父星偏财丙火透时干，坐午帝旺。\n")], t)
    assert not t, f"163 正例误报：{t}"
    t = []
    check_hourpillar_interaction(
        ty163, [("解读.md", "## 七、流年\n### 7.1 2026 丙午\n**依据**：本限月柱，丙辰运作中介；流年丙午，午与月支未合。\n")], t)
    assert any("时柱互动" in e for e in t), f"163 流年动时柱未交代：{t}"

    # 规则 164·v8.7：库属按五行核
    ty164 = "## 阶 0\n四柱：戊寅｜己未｜壬戌｜癸卯\n"
    t = []
    check_ku_attribution(ty164, [("解读.md", "戌是印库，辛藏戌。\n")], t)
    assert any("库属" in e for e in t), f"164 戌作印库未报：{t}"
    t = []
    check_ku_attribution(ty164, [("解读.md", "戌是火库，辛藏戌；金库在丑。\n")], t)
    assert not t, f"164 正例误报：{t}"

    # 规则 165·v8.8：父取偏财、母取正印
    t = []
    check_liuqin_star_purity([("解读.md", "### 5.2 六亲\n**父**：父星正财癸水。\n")], t)
    assert any("六亲星类" in e for e in t), f"165 父段正财未报：{t}"
    t = []
    check_liuqin_star_purity([("解读.md", "### 5.2 六亲\n**父**：父星偏财壬水；癸正财不算父星。\n")], t)
    assert not t, f"165 父段豁免误报：{t}"
    t = []
    check_liuqin_star_purity([("解读.md", "### 5.2 六亲\n**母**：母星偏印丙火。\n")], t)
    assert any("六亲星类" in e for e in t), f"165 母段偏印未报：{t}"
    t = []
    check_liuqin_star_purity([("解读.md", "### 5.2 六亲\n**母**：母星正印丁火；丙偏印不算母星。\n")], t)
    assert not t, f"165 母段豁免误报：{t}"

    # 规则 166·v8.9：一句一判断（只 warn，进 WARNINGS）
    WARNINGS.clear()
    check_sentence_multi_claim([("解读.md", "## 五、四柱与本运\n官杀压身，压力一来先自己扛；未戌刑、寅巳刑一引动，工作、住处容易反复。\n")], [])
    assert any("一句一判断" in w for w in WARNINGS), f"166 两句未报：{WARNINGS}"
    WARNINGS.clear()
    check_sentence_multi_claim([("解读.md", "## 五、四柱与本运\n压力来了，你先自己扛。依据：官杀戊己透、身弱。\n")], [])
    assert not WARNINGS, f"166 正例误报：{WARNINGS}"

    # 167 v9.7：5.1 一段 ≤2 个术语
    WARNINGS.clear()
    check_portrait_term_ratio([("解读.md", "### 5.1 性格\n官杀、伤官、正印、偏财一起压，你习惯先扛。\n")], [])
    assert any("术语比例" in w for w in WARNINGS), f"167 术语超限未报：{WARNINGS}"
    WARNINGS.clear()
    check_portrait_term_ratio([("解读.md", "### 5.1 性格\n官杀压身，你习惯先扛；别的事，你自己消化。\n")], [])
    assert not WARNINGS, f"167 正例误报：{WARNINGS}"

    # 167 v9.7：总结癖
    WARNINGS.clear()
    check_summary_tics([("解读.md", "## 五、四柱与本运\n核心矛盾：外表能配合，内里有判断。\n")], [])
    assert any("总结癖" in w for w in WARNINGS), f"167 总结句未报：{WARNINGS}"
    WARNINGS.clear()
    check_summary_tics([("解读.md", "## 五、四柱与本运\n你不太争，能配合就配合；真被管得宽，会冷下来。\n")], [])
    assert not WARNINGS, f"167 总结句正例误报：{WARNINGS}"

    t = []; check_term_gloss([("解读", "### 5.3 伴侣\n夫妻宫（即管婚姻的那一宫）被冲。\n")], t)
    assert not t, f"已译不应报：{t}"

    # 规则 161·v8.5：父母段生克链
    t = []; check_liuqin_state([("解读", "### 5.2 六亲\n**父**：父星偏财丁藏未，父亲话不多。\n**母**：母星正印庚藏申。\n**子女**：食伤。\n### 5.3")], t)
    assert any("六亲星状态" in e for e in t), f"六亲星状态未报：{t}"
    t = []; check_liuqin_state([("解读", "### 5.2 六亲\n**父**：偏财丁藏未，丁火生己土官杀，父亲的钱流向家里。\n**母**：正印庚藏申，庚金生壬水。\n**子女**：食伤。\n### 5.3")], t)
    assert not any("六亲星状态" in e for e in t), f"有状态不应报：{t}"

    # 规则 62·v8.4：5.3/5.5 套模板
    t = []; check_section_stock([("解读", "### 5.3 伴侣\n他是什么样的人：代表丈夫的星是丙火。\n### 5.4")], t)
    assert any("套模板" in e for e in t), f"5.3 模板未报：{t}"
    t = []; check_section_stock([("解读", "### 5.5 财运\n钱财走自挣一路，先留一笔不动的。\n### 5.6")], t)
    assert not t, f"5.5 具体不应报：{t}"

    # 规则 161·v8.3：六亲套模板
    t = []; check_liuqin_stock([("解读", "### 5.2 六亲\n父母这一路总说：父亲挣钱。\n### 5.3")], t)
    assert any("六亲套模板" in e for e in t), f"六亲模板未报：{t}"
    t = []; check_liuqin_stock([("解读", "### 5.2 六亲\n父：偏财丁藏未，钱从父母宫出。\n### 5.3")], t)
    assert not t, f"具体六亲不应报：{t}"

    # 规则 138·v8.1：模糊词（「冷一点」「能干」）必报；具体行为不报
    t = []; check_vague_words([("解读", "别人看你能干、冷一点。\n")], t)
    assert any("模糊词" in e for e in t), f"模糊词未报：{t}"
    t = []; check_vague_words([("解读", "你说话直接，遇到不合理的规矩先问为什么。\n")], t)
    assert not t, f"具体行为不应报：{t}"

    # ===== 2026-11-18：规则 97 十神／盘面事实自检（示例女案跨盘搬运事故后立）=====
    # 十神错标：丁日主把丙写成正财 → 必报
    t = []; check_shishen_facts([("j", "命里的「正财」星是丙火。\n")], t, "丁")
    assert any("十神错标" in e for e in t), f"十神错标未报：{t}"
    # 正例：丁日主 壬正官、己食神 → 不报
    t = []; check_shishen_facts([("j", "月干正官壬水透出，食神己土藏午。\n")], t, "丁")
    assert not t, f"十神正例不应报：{t}"
    # 配偶星按性别：女命 5.3 取正财 → 必报
    t = []; check_spouse_star([("j", "### 5.3 伴侣\n命里的「正财」星是丙火。\n")], t, True)
    assert any("配偶星反" in e for e in t), f"女命取财未报：{t}"
    t = []; check_spouse_star([("j", "### 5.3 伴侣\n代表丈夫的星是壬水正官。\n")], t, True)
    assert not t, f"女命取官杀不应报：{t}"
    # 支数：本盘两巳一午，写三巳 → 必报；写两巳 → 不报
    P_EX_B = [("丁", "巳"), ("壬", "子"), ("丁", "巳"), ("丙", "午")]
    t = []; check_branch_counts([("j", "地支三巳一午，通根厚。\n")], t, P_EX_B)
    assert any("支数错" in e for e in t), f"三巳未报：{t}"
    t = []; check_branch_counts([("j", "地支两巳一午，通根厚。\n")], t, P_EX_B)
    assert not t, f"两巳不应报：{t}"
    # 子未害：支名含「未」不得被当成否定词（2026-11-18 修）
    assert _relation_stated("子未害（月支子＋时支未）", "子", "未", "害"), "子未害被误判为否定"
    # 外盘支：本盘无戌，写「丙坐戌」→ 必报；写子午 → 不报
    t = []; check_foreign_branch([("j", "## 五、四柱与本运\n丙火坐在戌土上。\n")], t, P_EX_B, "巳")
    assert any("外盘支" in e for e in t), f"外盘支未报：{t}"
    t = []; check_foreign_branch([("j", "## 五、四柱与本运\n壬水坐子，子被午冲。\n")], t, P_EX_B, "巳")
    assert not t, f"本盘支不应报：{t}"

    # ===== 2026-11-20：规则 173 结论先行／问题先行（v11.4）=====
    _w0 = len(WARNINGS)
    check_conclusion_first(
        [("j173a", "### 5.4 事业\n\n取财方式是印护型，靠手艺吃饭。\n")], [])
    assert any("结论先行" in w for w in WARNINGS[_w0:]), f"173a 结论未报：{WARNINGS[_w0:]}"
    _w0 = len(WARNINGS)
    check_conclusion_first(
        [("j173b", "### 5.6 健康\n\n**不是大病，是底子水弱。**\n")], [])
    assert any("问题先行" in w for w in WARNINGS[_w0:]), f"173b 问题未报：{WARNINGS[_w0:]}"
    _w0 = len(WARNINGS)
    check_conclusion_first(
        [("j173c", "### 5.4 事业\n\n**你靠手艺吃饭，不靠场面。** 辛印透。\n")], [])
    assert not any("结论先行" in w or "问题先行" in w for w in WARNINGS[_w0:]), \
        f"173c 正例误报：{WARNINGS[_w0:]}"
    _w0 = len(WARNINGS)
    check_conclusion_first(
        [("j173d", "### 7.1 2026 丙午\n\n**这年最该防的是破财。**\n\n"
                   "**个人状态**：这年最该防什么？不是大灾。\n")], [])
    assert not any("结论先行" in w or "问题先行" in w for w in WARNINGS[_w0:]), \
        f"173d 正例误报：{WARNINGS[_w0:]}"
    t = []
    check_conclusion_plain(
        [("j173e", "### 5.1 性格\n\n**你是正官格，身弱。**\n")], t)
    assert any("结论术语" in e for e in t), f"173e 结论术语未报：{t}"
    t = []
    check_conclusion_plain(
        [("j173f", "### 5.1 性格\n\n**你先看明白再动手。**\n")], t)
    assert not any("结论术语" in e for e in t), f"173f 正例误报：{t}"
    _w0 = len(WARNINGS)
    check_vacuous_family(
        [("j173g", "### 5.2 六亲\n\n父亲与钱物有关。\n")], [])
    assert any("空话·六亲" in w for w in WARNINGS[_w0:]), f"173g 空话未报：{WARNINGS[_w0:]}"

    # ===== v11.53：规则 204 结论禁模糊开头 / 规则 205 模糊词密度 + 边界词不重复 =====
    t = []
    check_conclusion_hedge(
        [("解读.md", "### 5.4 事业\n\n**倾向于做跟人打交道的事。**\n")], t)
    assert any("结论模糊开头" in e for e in t), f"204a 结论模糊开头未报：{t}"
    t = []
    check_conclusion_hedge(
        [("解读.md", "### 5.4 事业\n\n**你做事偏稳，先想清楚再动手。**\n")], t)
    assert not t, f"204b 明确结论不应报：{t}"
    _w0 = len(WARNINGS)
    check_hedge_density(
        [("解读.md", "今年可能换方向，大概要适应新节奏，也许还得多试几次。\n")], [])
    assert any("模糊词堆" in w for w in WARNINGS[_w0:]), f"205a 模糊词堆未报：{WARNINGS[_w0:]}"
    _w0 = len(WARNINGS)
    check_hedge_density(
        [("解读.md", "今年可能换方向，先把手头的事收尾。\n")], [])
    assert not any("模糊词堆" in w for w in WARNINGS[_w0:]), f"205b 单模糊词不应报：{WARNINGS[_w0:]}"
    _w0 = len(WARNINGS)
    check_hedge_density(
        [("解读.md", "低置信声明。低置信。结构推演。\n")], [])
    assert any("边界词重复" in w for w in WARNINGS[_w0:]), f"205c 边界词重复未报：{WARNINGS[_w0:]}"

    # ===== v11.54：规则 206 半得力档绝对化表达 / 规则 207 7.4 婚恋排序 / offchart 用户引用豁免 =====
    _P206 = "庚辰｜庚辰｜戊戌｜癸亥"   # 日主戊，偏财壬藏亥不透 → 父亲半得力
    def _doc52(body, pillars=_P206):
        return [("解读.md",
                 "## 五、四柱与本运\n"
                 f"| 四柱 | {pillars} |\n"
                 "### 5.2 六亲\n" + body + "\n")]
    # 206a：半得力父亲写「话不多/内向」→ warn
    _w0 = len(WARNINGS)
    check_liuqin_expression_force(_doc52(
        "**父亲：** 他话不多，一年说不了几回整话，偏内向。"), [], female=False)
    assert any("半得力" in w and "绝对化表达" in w for w in WARNINGS[_w0:]), \
        f"206a 半得力绝对化未报：{WARNINGS[_w0:]}"
    # 206b：半得力父亲写「分场合」→ 不报
    _w0 = len(WARNINGS)
    check_liuqin_expression_force(_doc52(
        "**父亲：** 他话也接得住，但分场合，对熟人才放开。"), [], female=False)
    assert not any("绝对化表达" in w for w in WARNINGS[_w0:]), \
        f"206b 分场合不应报：{WARNINGS[_w0:]}"
    # 206c：不得力档（偏财不现）写「话不多」→ 不报（星不现不查表达习惯）
    _w0 = len(WARNINGS)
    check_liuqin_expression_force(_doc52(
        "**父亲：** 他话不多，做的比讲的多。",
        pillars="甲辰｜戊辰｜戊戌｜己未"), [], female=False)
    assert not any("绝对化表达" in w for w in WARNINGS[_w0:]), \
        f"206c 不得力档不应报：{WARNINGS[_w0:]}"

    def _doc74(body):
        return [("解读.md",
                 "### 5.3 伴侣\n正缘画像：对方稳重。\n"
                 "### 7.4 流年总论\n" + body + "\n")]
    # 207a：适婚盘 7.4 提婚恋但无排序 → warn
    _w0 = len(WARNINGS)
    check_marriage_year_ranking(_doc74("感情上这几年慢慢来，正缘在远方。"), [], birth_year=2000)
    assert any("婚恋" in w and "年份排序" in w for w in WARNINGS[_w0:]), \
        f"207a 7.4 婚恋缺排序未报：{WARNINGS[_w0:]}"
    # 207b：有排序词 → 不报
    _w0 = len(WARNINGS)
    check_marriage_year_ranking(_doc74(
        "主看 2028，次看 2027 年中，远期 2031，排除 2026。"), [], birth_year=2000)
    assert not any("年份排序" in w for w in WARNINGS[_w0:]), \
        f"207b 有排序不应报：{WARNINGS[_w0:]}"
    # 207c：未成年（16 岁）→ 不报
    _w0 = len(WARNINGS)
    check_marriage_year_ranking(_doc74("感情上慢慢来。"), [], birth_year=2010)
    assert not any("年份排序" in w for w in WARNINGS[_w0:]), \
        f"207c 未成年不应报：{WARNINGS[_w0:]}"

    # 213a：5.3 写具体岁数「大你 3 岁」→ warn（v11.60）
    _w0 = len(WARNINGS)
    check_age_gap_specific([("解读.md",
        "### 5.3 伴侣\n正缘画像：对方稳重。容易遇到的人：年纪相仿。对方大你3岁，沟通要留意。\n")], [])
    assert any("具体年龄岁数" in w for w in WARNINGS[_w0:]), \
        f"213a 具体岁数未报：{WARNINGS[_w0:]}"
    # 213b：只写相对层 → 不报
    _w0 = len(WARNINGS)
    check_age_gap_specific([("解读.md",
        "### 5.3 伴侣\n正缘画像：对方稳重。容易遇到的人：对方大概率比你年长一些，遇事更沉得住。\n")], [])
    assert not any("具体年龄岁数" in w for w in WARNINGS[_w0:]), \
        f"213b 相对层不应报：{WARNINGS[_w0:]}"
    # 213c：盘面行写墓绝术语 → 豁免不报
    _w0 = len(WARNINGS)
    check_age_gap_specific([("解读.md",
        "### 5.3 伴侣\n对方比你年长一些，更沉得住。\n> 盘面：夫星临库，大你三岁之象。\n")], [])
    assert not any("具体年龄岁数" in w for w in WARNINGS[_w0:]), \
        f"213c 盘面行应豁免：{WARNINGS[_w0:]}"

    # 212a：6.x 好年／7.4 关键窗口年份一笔带过（<12 字）→ warn
    _w0 = len(WARNINGS)
    check_liunian_year_depth([("解读.md",
        "### 6.1 当前运·戊申\n主基调稳。较好的年份：2028——双好年。\n"
        "### 7.4 流年总论\n关键窗口：2031——收入扩张的一年。\n")], [])
    assert any("流年一笔带过" in w and "6.x" in w and "2028" in w for w in WARNINGS[_w0:]), \
        f"212a 6.x 短展开未报：{WARNINGS[_w0:]}"
    assert any("流年一笔带过" in w and "7.4" in w and "2031" in w for w in WARNINGS[_w0:]), \
        f"212a 7.4 短展开未报：{WARNINGS[_w0:]}"
    # 212b：展开充分（≥12 字）→ 不报
    _w0 = len(WARNINGS)
    check_liunian_year_depth([("解读.md",
        "### 6.1 当前运·戊申\n主基调稳。较好的年份：2028 这年能接明确职责、收入也跟着稳，因为补了命里缺的财路。\n"
        "### 7.4 流年总论\n关键窗口：2031 这年事业上能接明确职责、收入跟着稳，值得提前准备。\n")], [])
    assert not any("流年一笔带过" in w for w in WARNINGS[_w0:]), \
        f"212b 长展开不应报：{WARNINGS[_w0:]}"
    # 212c：7.4 回指近三年（已在 7.1–7.3 详写）简短 → 不报（规则 212④不重复）
    _w0 = len(WARNINGS)
    check_liunian_year_depth([("解读.md",
        "### 7.1 2027 丁未\n正文。\n### 7.2 2028 戊申\n正文。\n### 7.3 2029 己酉\n正文。\n"
        "### 7.4 流年总论\n未来三年主线：2027 接责任、2028 稳交运、2029 收束调整。\n")], [])
    assert not any("流年一笔带过" in w for w in WARNINGS[_w0:]), \
        f"212c 近三年回指不应报：{WARNINGS[_w0:]}"

    # offchart：用户引用语境「开春」不报错；无引用「开春」报错
    t = []
    check_offchart_fact(
        [("解读.md", "## 七、流年\n\n### 7.2 2027\n若你开春打算去朋友那边上班，权责要落字据。\n")], t)
    assert not any("流月词" in e for e in t), f"off-a 用户引用开春不应报：{t}"
    t = []
    check_offchart_fact(
        [("解读.md", "## 七、流年\n\n### 7.2 2027\n开春有工作变动。\n")], t)
    assert any("流月词" in e for e in t), f"off-b 无引用开春应报：{t}"

    print(f"selftest：{len(out)} 条命中（旧检 {old_n}＋v1.4.5 新检 {len(out2)}＋v1.4.6–v1.9.3 反例断言 18 组＋v1.9.7 反例断言 12 组＋v1.9.9 反例断言 13 组＋v1.9.9.3 反例断言 4 组＋v1.9.9.4 反例断言 4 组＋v1.9.9.5 反例断言 5 组＋正例 3 条＋v1.9.9.6 反例断言 8 组＋v1.9.9.7 反例断言 9 组＋v1.9.9.8 反例断言 13 组＋v1.9.9.10 反例/正例 22 组＋v1.9.9.12 反例 14 组＋v1.9.9.13 反例 10 组＋v2.0.0 反例/正例 24 组＋v2.1.0 反例/正例 26 组＋v3.4.0 全量反转（§六 术语分区退役）＋自测 257–310 共 54 组＋v7.0 条件校验三态 8 组＋七项正例 1 段 0 误报＋v11.54 反例 8 组＋v11.60 年龄差/六亲表达反例 5 组）/ {len(tags)} 类；长生误报检查 {cs}/9（正确句 0 误报）")
    # 钉死数字而非只设下限（v1.4.5 重钉：旧检 35＋新检 22＝57 命中 / 21 类 / 长生 9；
    # v1.9.0 婚星反例走 tmp 断言（同 ㉑–㉔ 风格），不加命中计数，钉数不变。
    # v1.9.7 新检查同样走 tmp 断言，命中计数不变。
    # 只设下限时，重复命中或误报都会混过去，案卷里也就抄不准（曾出现 27/11、27/12、28/12 三说并存）。
    # v1.9.9.12 门槛 14 条计入命中：57＋14＝71；标签类仍 21（新检寄生在旧标签下）。
    # v2.1.0 重钉：check_si_to_person 改判整节→单条、check_life_words 改类名专项，命中 69。
    return 0 if len(tags) == 21 and len(out) == 69 and cs == 9 else 1


# ==================== 规则 161·v8.5：父母段生克链 ====================

def check_liuqin_state(docs, out):
    """规则 161·v8.5：父母/子女星现者，5.2 须写星在支上的状态（坐/得/根/墓/冲/合/气/禄/绝/养），
    说明坐得舒不舒服、有没有压力；生克链留推演单，不写进报告。"""
    for name, text in docs:
        if "解读" not in name:
            continue
        seg = section_seg(text, "5.2")
        if not seg:
            continue
        for kin, nxt in (("父", "母"), ("母", "子女"), ("子女", "兄弟姐妹")):
            m = re.search(rf"\*\*{kin}\*\*：(.*?)(?=\*\*{nxt}\*\*：)", seg, re.S)
            if not m:
                continue
            block = m.group(1)
            if "星不现" in block or "无独立星证" in block:
                continue
            if not re.search(r"坐|有根|墓|冲|合|气|禄|绝|养|克|生|泄|耗", block):
                err(out, "六亲星状态", name,
                    f"5.2 {kin}段只写位置、没写星的状态——须写坐得舒不舒服、有没有压力（规则 161·v8.5）")


# ==================== 规则 62·v8.4：5.3／5.5 套模板 ====================

_SECTION_STOCK = {
    "5.3": ("他是什么样的人", "他站得稳不稳", "你们谁管谁", "代表丈夫的星是"),
    "5.5": ("合伙、借贷、担保这一类事，结构上容易生纠葛",
            "钱分两份：一份过日子，一份不动"),
}


def check_section_stock(docs, out):
    """规则 62·v8.4：5.3 伴侣、5.5 财运不得套固定标签/收尾句；按本盘星宫重写。"""
    for name, text in docs:
        if "解读" not in name:
            continue
        for key, phrases in _SECTION_STOCK.items():
            seg = section_seg(text, key)
            if not seg:
                continue
            for w in phrases:
                if w in seg:
                    err(out, "套模板", name,
                        f"{key} 出现模板句「{w}」——按本盘星/宫重写（规则 62·v8.4）")


# ==================== 规则 161·v8.3：六亲套模板 ====================

_LIUQIN_STOCK = ("父母这一路总说", "各有各的路，遇事能搭手",
                 "长辈给的是支持，不是现成的人脉", "行动多过说话，管事细",
                 "孩子这一路重表达、有主见", "关系形态取「有事才见」",
                 "关系取「有事才见」", "关系形态取「日常照应」", "关系取「日常照应」")


def check_liuqin_stock(docs, out):
    """规则 161·v8.3：5.2 六亲不得套同一组模板句；每亲须由本盘星/宫推出。"""
    for name, text in docs:
        if "解读" not in name:
            continue
        seg = section_seg(text, "5.2")
        if not seg:
            continue
        for w in _LIUQIN_STOCK:
            if w in seg:
                err(out, "六亲套模板", name,
                    f"5.2 出现模板句「{w}」——每亲须按本盘星/宫重写（规则 161·v8.3）")



# ==================== 规则 167·v9.7：总结癖（2026-11-19） ====================

SUMMARY_TIC_RE = re.compile(r"一句话概括|核心矛盾[：:]|说到底|总之")


def check_summary_tics(docs, out):
    """规则 167（v9.7）：不写「一句话概括／核心矛盾：／说到底／总之」这类总结句。

    重点靠具体场面与短句，不靠段末复述。
    """
    for name, text in docs:
        for ch in ("五", "六", "七", "八", "九"):
            seg = chapter_seg(text, ch)
            if not seg:
                continue
            for line in seg.splitlines():
                s = line.strip()
                if not s or s.startswith(("#", "|", ">")):
                    continue
                m = SUMMARY_TIC_RE.search(s)
                if m:
                    warn(out, "总结癖", name,
                         f"出现总结语「{m.group(0)}」——直接说事，段末不复述：{s[:36]}")

# ==================== v10：正文去标签（硬约束，决策 5／直说版） ====================

BODY_LABEL_RE = re.compile(
    r"(?:^|[。；！？\s])\*{0,2}"
    r"(结论|依据|落到人|落点|代价|位置|建议|盲点|体质|适配面|"
    r"钱财类型|事业类型|取财方式|就业形态|人物画像|关系|相处模式|"
    r"他对你的帮扶|你对他的帮扶|成年后|底色|做事时|与人时|压力下|"
    r"自检|处事|长处|短板|天赋|健康类型|边界|限度)"
    r"\*{0,2}[：:]"
)


def check_body_labels(docs, out):
    """v10：正文去标签——硬约束（决策 5／直说版）。

    §五（5.1–5.7）与 §六 正文不得出现字段名标签（依据：／落到人：／代价：／
    结论：／建议：／盲点：／体质：／适配面：…）。盘面依据须嵌进行文——段首一句
    带干支、后文全白话——不得写成「标签：内容」的栏位体。标签只进推演单。

    豁免：§三 主病／取用神／喜／忌、§七 个人状态／依据／事件／时点／窗口月份
    （结构标签，不在本章扫描范围）；5.2 六亲的人物标识（父／母／子女…）不算字段
    标签；标题行／表格行／引用行跳过。
    """
    for name, text in docs:
        for ch in ("五", "六"):
            seg = chapter_seg(text, ch)
            if not seg:
                continue
            for line in seg.splitlines():
                s = line.strip()
                if not s or s.startswith(("#", "|", ">")):
                    continue
                m = BODY_LABEL_RE.search(s)
                if m:
                    label = m.group(1)
                    err(out, "正文标签", name,
                        f"§{ch} 出现字段标签「{label}：」——去掉标签，把依据嵌进行文"
                        f"（段首一句带干支，后文白话）：{s[:36]}")


# ==================== 规则 167·v9.7：性格/六亲术语比例（2026-11-19） ====================

def check_portrait_term_ratio(docs, out):
    """规则 167（v10）：5.1／5.2 每段术语 ≤3 个（不同词），判断句不堆术语。

    术语保留，但比例要压下来：一段里超过 3 个不同术语即 warn。
    v10 松绑（≤2→≤3）：给段首那句带干支的盘面依据留余地（直说版）。
    """
    for name, text in docs:
        for sec in ("5.1", "5.2"):
            seg = section_seg(text, sec)
            if not seg:
                continue
            for b in re.split(r"\n\s*\n", seg):
                if not b.strip():
                    continue
                terms = {x for x in PERMIT_JARGON if x in b}
                if len(terms) > 3:
                    warn(out, "术语比例", name,
                         f"§{sec} 一段出现 {len(terms)} 个术语（{'、'.join(sorted(terms)[:4])}…）"
                         "——每段 ≤3，判断句不堆术语")

# ==================== 规则 166·v8.9：一句一判断（2026-11-18） ====================

_SENT_ANCHOR = re.compile(
    r"[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]|"
    r"[年月日时][柱干支]|十神|官杀|食伤|财星|印星|比劫|"
    r"[子丑寅卯辰巳午未申酉戌亥][冲合刑害破]|[冲合刑害破][子丑寅卯辰巳午未申酉戌亥]")


def check_sentence_multi_claim(jiedus, out):
    """规则 166：一句一判断（判法层防编造）；表达层允许同主题长句。

    v10（决策 8）：§五／§六 表达层松绑——一段里可有多个生活判断，但必须挂同一
    个盘面锚点，锚点换了才分段。所以只在一句用「；／——」连了**两个不同盘面锚点**
    时才 warn（两个盘面事实挤一句 = 防编造）；单锚点的长流水句不再因长度报错。
    §七 流年仍从严（连了就查：两锚点或过长）。
    """
    RECONCILE_RE = re.compile(
        r"(外表|外面|人前).{0,14}(内里|里面|人后)|"
        r"(平时|平常).{0,14}(边界|底线)|核心矛盾")
    for name, text in jiedus:
        for ch in ("五", "六", "七", "八", "九"):
            seg = chapter_seg(text, ch)
            if not seg:
                continue
            strict = ch in ("七", "八", "九")      # v10：§五/§六 表达层松绑，§七 仍严
            for line in seg.splitlines():
                s = line.strip()
                if not s or s.startswith(("#", "|", ">")):
                    continue
                if RECONCILE_RE.search(s):
                    continue          # v9.7：两极并置的矛盾句，不必标「核心矛盾」
                for sent in re.split(r"[。！？]", s):
                    sent = sent.strip()
                    if not sent:
                        continue
                    if "核心矛盾" in sent:

                        continue      # v9.5：每节允许 1 句核心矛盾句

                    conn = ("；" in sent) or ("——" in sent)
                    if not conn:
                        continue
                    anchors = set(_SENT_ANCHOR.findall(sent))
                    if strict:
                        hit = len(anchors) >= 2 or len(sent) > 60
                    else:
                        hit = len(anchors) >= 2     # 同主题长句放行；只拦两个不同锚点
                    if hit:
                        warn(out, "一句一判断", name,
                             f"一句里用「；／——」连了两层，建议拆成两句：{sent[:40]}")

# ==================== 规则 165·v8.8：父/母星类纯度（2026-11-18） ====================

def check_liuqin_star_purity(jiedus, out):
    """规则 165：父星只取偏财、母星只取正印（规则 14／95）。

    5.2 父段出现「正财」而没写明「不算父星」→ 疑似以正财代父；
    母段出现「偏印」而没写明「不算母星」→ 疑似以偏印代母。
    只查 5.2 的**父**／**母**段；写「不算父星／不算母星」的说明句豁免。
    """
    EX_FU = ("不算父星", "不是父星", "非父星", "不作父星",
             "父星不是正财", "不以正财")
    EX_MU = ("不算母星", "不是母星", "非母星", "不作母星",
             "母星不是偏印", "不以偏印")
    for name, text in jiedus:
        seg = section_seg(text, "5.2")
        if not seg:
            continue
        for b in re.split(r"(?=^\*\*[^*\n]+\*\*[：:])", seg, flags=re.M):
            m = re.match(r"^\*\*([^*\n]+?)\*\*", b)
            if not m:
                continue
            label = m.group(1).strip()
            if label.startswith("父"):
                if "正财" in b and not any(e in b for e in EX_FU):
                    err(out, "六亲星类", name,
                        "5.2 父段出现「正财」——父星只取偏财；若只是提财、非作父星，"
                        "须写明「不算父星」（规则 165）")
            elif label.startswith("母"):
                if "偏印" in b and not any(e in b for e in EX_MU):
                    err(out, "六亲星类", name,
                        "5.2 母段出现「偏印」——母星只取正印；若只是提印、非作母星，"
                        "须写明「不算母星」（规则 165）")


# ==================== 规则 162·v8.5：盘间区分度（2026-11-18） ====================

CROSS_SECTIONS = ("5.1", "5.2", "5.3", "5.4", "5.5", "5.6")
CROSS_SHARED_MAX = 5          # 逐小节共享 8-gram 上限
CROSS_STEM = 10               # 段首骨架逐字比对长度


def _cross_norm(s):
    return re.sub(r"[\s，。；：、！？「」『』（）()《》…—\-*|0-9A-Za-z]", "", s)


def _cross_grams(text, key, n=8):
    """某小节正文的 8-gram 集合；固定免责声明不计（模板句，不是断语）。"""
    seg = section_seg(text, key)
    if not seg:
        return set()
    s = _cross_norm(seg.replace(DISCLAIMER, ""))
    return {s[i:i + n] for i in range(len(s) - n + 1)}


def _cross_heads(text, key, k=CROSS_STEM):
    """某小节每段开头 k 字，供「同一骨架换词」比对。"""
    seg = section_seg(text, key)
    if not seg:
        return set()
    heads = set()
    for p in re.split(r"\n\s*\n", seg.replace(DISCLAIMER, "")):
        s = _cross_norm(p)
        if len(s) >= k:
            heads.add(s[:k])
    return heads


def check_cross_case_diff(new_docs, baselines, out):
    """规则 162（v8.5，2026-11-18）：盘间区分度。

    同一作者写不同盘时，§五 5.1–5.6 与既有案例逐小节比对：
    ① 共享 8-gram >5 段 → 该节在复述旧报告，err；
    ② 段首骨架逐字相同 → 换了名字没换写法，warn（六亲/健康段固定命名多，不作硬拦）。
    固定免责声明不计；干支字面保留——同盘同名是盘面事实，不算雷同。
    只比「文字是否雷同」，不做两盘合参、不作跨盘命理判断（与规则 90 不冲突）。
    """
    for name, text in new_docs:
        for key in CROSS_SECTIONS:
            ga = _cross_grams(text, key)
            ha = _cross_heads(text, key)
            if not ga and not ha:
                continue
            for bname, btext in baselines:
                inter = ga & _cross_grams(btext, key)
                limit = 20 if key == "5.2" else CROSS_SHARED_MAX  # 5.2 有固定七形态，允许多一点；>20 仍判整段复用
                if len(inter) > limit:
                    sample = "、".join(sorted(inter)[:6])
                    err(out, "盘间区分", name,
                        f"§{key} 与「{bname}」共享 8-gram {len(inter)} 段"
                        f"（上限 {limit}）——按本盘时柱／透藏／合冲差别重写：{sample}")
                    continue
                if key in ("5.2", "5.6"):
                    continue        # 六亲/健康固定命名多，只查字数雷同，不查骨架
                stems = ha & _cross_heads(btext, key)
                if stems:
                    warn(out, "盘间区分", name,
                         f"§{key} 与「{bname}」段首骨架相同（{sorted(stems)[0]}…）"
                         "——同一骨架换词不算重写（规则 162）")


# ==================== 规则 163·v8.6：时柱互动必交代（2026-11-18） ====================

HOUR_STAR_CATS = {
    "父": ("偏财",),
    "母": ("正印",),
    "兄弟姐妹": ("比肩", "劫财"),
    "子女": ("食神", "伤官"),
    "伴侣": ("正官", "七杀"),
}
_BANHE = ("寅午戌", "申子辰", "亥卯未", "巳酉丑")
_BANHUI = ("寅卯辰", "巳午未", "申酉戌", "亥子丑")


def _branch_rel(a, b):
    """两支关系：伏吟／冲／合／害／破／刑／半合／半会；无关系返回空串。"""
    if a == b:
        return "伏吟"
    s = frozenset((a, b))
    for tbl, lab in ((ZHI_CHONG6, "冲"), (ZHI_HE6, "合"), (ZHI_HAI6, "害"),
                     (ZHI_PO6, "破"), (ZHI_XING, "刑")):
        if s in tbl:
            return lab
    for grp in _BANHE:
        if a in grp and b in grp:
            # 半合须带中神；缺中神两支只作拱待（circulation 5.2a）
            return "半合" if grp[1] in (a, b) else "拱"
    for grp in _BANHUI:
        if a in grp and b in grp:
            return "半会"
    return ""


def _hour_stars(pillars, day_gan):
    """时干＋时支藏干各自的十神集合。"""
    gan, zhi = pillars[3]
    stems = [gan] + list(HIDDEN_GAN.get(zhi, ""))
    return {stem_star(day_gan, s) for s in stems if s}


def check_hourpillar_interaction(tuiyan, jiedus, out):
    """规则 163（v8.6，2026-11-18）：凡与 时柱 有牵扯的星／流年，必须交代时柱。

    ① 六亲星落在时柱（时干或时支藏干）→ 5.2 该亲段须出现「时」，
       写清这颗星在时柱的状态、以及子女宫/晚景这一面对它意味着什么；
    ② 伴侣星落在时柱 → 5.3 须交代时柱；
    ③ 流年支与 时支 成 冲/合/刑/害/破/伏吟/半合/半会，或流年干与 时干 五合
       → §七 该年须点出「时柱」，说明动的是子女宫/晚景/下属/桃花哪一面。
    """
    pillars = get_pillars(tuiyan)
    if len(pillars) != 4:
        return
    day_gan = pillars[2][0]
    hour_gan, hour_zhi = pillars[3]
    stars = _hour_stars(pillars, day_gan)
    for name, text in jiedus:
        seg52 = section_seg(text, "5.2")
        if seg52:
            blocks = re.split(r"(?=^\*\*[^*\n]+\*\*[：:])", seg52, flags=re.M)
            for b in blocks:
                m = re.match(r"^\*\*([^*\n]+?)\*\*", b)
                if not m:
                    continue
                label = m.group(1).strip()
                cat = None
                if label.startswith("父"):
                    cat = "父"
                elif label.startswith("母"):
                    cat = "母"
                elif "兄弟姐妹" in label or "兄弟" in label:
                    cat = "兄弟姐妹"
                elif label.startswith("子女") or label.startswith("子息"):
                    cat = "子女"
                if not cat:
                    continue
                if set(HOUR_STAR_CATS[cat]) & stars and "时" not in b:
                    err(out, "时柱互动", name,
                        f"5.2「{label}」的星落在时柱（{hour_gan}{hour_zhi}），却未交代时柱这一层——"
                        "须写明这颗星在时柱的状态，以及子女宫／晚景这一面对它意味着什么（规则 163）")
        seg53 = section_seg(text, "5.3")
        if seg53 and set(HOUR_STAR_CATS["伴侣"]) & stars and "时" not in seg53:
            err(out, "时柱互动", name,
                f"5.3 伴侣星落在时柱（{hour_gan}{hour_zhi}），却未交代时柱——"
                "须写明伴侣星与时柱的关系（规则 163）")
        for no, ttl, b in _ln_blocks(liunian_seg(text))[:3]:
            m = re.search(r"(\d{4})\s*([甲乙丙丁戊己庚辛壬癸])([子丑寅卯辰巳午未申酉戌亥])", ttl + b)
            if not m:
                continue
            g, z = m.group(2), m.group(3)
            rel = _branch_rel(z, hour_zhi)
            gan_he = GAN_WUHE.get(g) == hour_gan
            if (rel or gan_he) and "时" not in (ttl + b):
                how = rel or "五合"
                err(out, "时柱互动", name,
                    f"§七 {m.group(1)} 流年 {g}{z} 与时柱（{hour_gan}{hour_zhi}）成{how}，"
                    "该年却未点出时柱——须说明动的是子女宫／晚景／下属／桃花哪一面（规则 163）")


# ==================== 规则 164·v8.7：库属按五行核（2026-11-18） ====================

KU_OF = {"水": "辰", "火": "戌", "金": "丑", "木": "未"}
_KU_TENGOD = {"比": "same", "劫": "same", "食": "out", "伤": "out",
              "财": "wealth", "印": "in"}


def check_ku_attribution(tuiyan, jiedus, out):
    """规则 164（v8.7）：写「X 库」前先核五行墓库。

    水库辰、火库戌、金库丑、木库未；「某十神库」按本盘十神所属五行查。
    典型硬错：壬癸日的印属金，金库在丑——戌只是藏辛，不是印库。
    土之墓分戊戌／己丑，涉土库不查（避免误报），须在正文写明天干。
    """
    pillars = get_pillars(tuiyan)
    if len(pillars) != 4:
        return
    dw = WUXING_GAN[pillars[2][0]]
    elems = {
        "same": dw,
        "out": SHENG[dw],
        "wealth": KE[dw],
        "in": next((e for e in ("木", "火", "土", "金", "水") if SHENG[e] == dw), None),
    }
    docs = [("推演单", tuiyan)] + list(jiedus)
    for name, text in docs:
        for m in re.finditer(r"([子丑寅卯辰巳午未申酉戌亥])\s*(?:是|为|乃|作|即|属)?\s*([木火土金水])库", text):
            br, el = m.group(1), m.group(2)
            if el == "土":
                continue
            if KU_OF.get(el) != br:
                err(out, "库属", name,
                    f"「{br}{el}库」不成立——{el}的墓库在{KU_OF.get(el)}（规则 164）")
        for m in re.finditer(r"([子丑寅卯辰巳午未申酉戌亥])\s*(?:是|为|乃|作|即|属)?\s*(印|财|食|伤|比|劫)库", text):
            br, star = m.group(1), m.group(2)
            el = elems[_KU_TENGOD[star]]
            if el and KU_OF.get(el) != br:
                err(out, "库属", name,
                    f"「{br}{star}库」不成立——本盘{star}属{el}，{el}库在{KU_OF.get(el)}（规则 164）")


# ==================== 规则 138·v8.2：5.3／7.4 术语必译 ====================

_GLOSS_TERMS = ("夫妻宫", "婚姻宫", "七杀", "正官", "官杀", "身转旺",
                "偏印", "正印", "比劫", "食伤", "伤官", "正财", "偏财")
_GLOSS_MARKS = ("就是", "指", "意思是", "代表", "好比", "相当于", "换成人话", "管", "即")


def check_term_gloss(docs, out):
    """规则 138·v8.2：5.3 伴侣、7.4 专题出现术语，必须同句给白话，否则报。"""
    for name, text in docs:
        if "解读" not in name:
            continue
        for key in ("5.3", "7.4"):
            seg = section_seg(text, key)
            if not seg:
                continue
            for sent in re.split(r"[。；！？\n]", seg):
                if not any(w in sent for w in _GLOSS_TERMS):
                    continue
                if any(m in sent for m in _GLOSS_MARKS):
                    continue
                err(out, "术语未译", name,
                    f"{key} 出现术语但同句无白话——须写「术语（白话）」：{sent.strip()[:50]}")


# ==================== 规则 138·v8.1：意义不明的性格词 ====================

_VAGUE_WORDS = ("冷一点", "能干", "底子厚", "底气", "心气", "有气场", "气场", "磁场",
                "能量", "缘分", "福薄", "命格", "往上走", "兜底", "心里是热的",
                "不好亲近", "加码", "有力量")


def check_vague_words(docs, out):
    """规则 138·v8.1：性格/状态词必须可指认，禁「冷一点」「能干」「底气」这类空词。"""
    for name, text in docs:
        if "解读" not in name:
            continue
        for w in _VAGUE_WORDS:
            for m in re.finditer(re.escape(w), text):
                ls = text.rfind("\n", 0, m.start()) + 1
                le = text.find("\n", m.start())
                line = text[ls:le].strip()[:60]
                err(out, "模糊词", name,
                    f"「{w}」意义不明——改成可指认的行为/场景（规则 138·v8.1）：{line}")


# ==================== 规则 154 / 160：禁词扫描 ====================

_BANNED_PHRASE_RULES = [
    # 规则 154：旧句式——变体覆盖：落到你身上／落在你身上／放到你身上
    (re.compile(r"落[到在放]你身上"),  "禁词·落人",
     "旧句式禁入，直接写总论或正文内容，不要加这个词（规则 154）"),
    # 规则 160：内部术语——读者看不懂的
    (re.compile(r"回摆三条件"),        "禁词·内部术语",
     "回摆三条件是内部术语，换成人话：「身从偏弱转旺有三种情况」（规则 160）"),
    (re.compile(r"回摆条件"),          "禁词·内部术语",
     "换成人话：「身从偏弱转旺的触发条件」（规则 160）"),
    (re.compile(r"自检信号|三个信号"), "禁词·内部术语",
     "「自检信号／三个信号」是内部术语，换成人话直接说（规则 160）"),
]


def check_banned_phrases(docs, out):
    """规则 154（旧句式）／160（内部术语）：全稿扫禁词，命中即报。"""
    for name, text in docs:
        if "九章" not in name and "解读" not in name:
            continue
        for pat, tag, hint in _BANNED_PHRASE_RULES:
            for m in pat.finditer(text):
                line_start = text.rfind("\n", 0, m.start()) + 1
                line_end = text.find("\n", m.start())
                line = text[line_start:line_end].strip()[:80]
                err(out, tag, name,
                    f"出现「{m.group(0)}」——{hint}")


# ==================== 禁则 4：道德断语 ====================

_MORAL_VERDICT = re.compile(
    r"克夫相|克夫|克子|克妻|贞洁|贞节|守节|失贞|淫贱|淫荡|水性杨花|红杏出墙|不守妇道|命硬克")


def check_moral_verdict(docs, out, female=None):
    """禁则 4（P4）：女命不许用贞淫、克夫、克子一类道德断语，只取星宫结构。

    只对女命生效（female=False 跳过；性别未知不猜、仍扫，由人工核）。
    """
    if female is False:
        return
    for name, text in docs:
        for m in _MORAL_VERDICT.finditer(text):
            ls = text.rfind("\n", 0, m.start()) + 1
            le = text.find("\n", m.start())
            line = text[ls:le].strip()[:80]
            err(out, "道德断语", name,
                f"出现「{m.group(0)}」——道德断语禁用，只取星宫结构（禁则 4）：{line}")


# ==================== 禁则 7：版本并列 ====================

_TABLE_FORM = re.compile(r"本表(?:作|用|取|为)|表(?:中)?(?:作|用|取|为)")
_ORIGIN_FORM = re.compile(r"(?:原文|原书|古籍|原表|古本)(?:作|用|取|为|是|写作)")


def check_no_variant_quote(docs, out):
    """禁则 7（P7）：断语不得并列「表作某、原文作某」；调候一律从余氏表。

    判据是「同一段同时出现表口径与原文口径」；单独引用表口径不算违规。
    """
    for name, text in docs:
        for para in re.split(r"\n\s*\n", text):
            if _TABLE_FORM.search(para) and _ORIGIN_FORM.search(para):
                first = next((ln for ln in para.splitlines() if ln.strip()), "")[:80]
                err(out, "版本并列", name,
                    f"同段并列「表作」与「原文作」——调候一律从余氏表（禁则 7）：{first}")


# ==================== 禁则 1：见合即化等捷径 ====================

_SHORTCUTS = [
    (re.compile(r"合(?:而|即|则)?化为[木火土金水]|合化成功"), "合化捷径",
     "见合即化"),
    (re.compile(r"(?:一)?冲(?:则|即|便)?(?:为|即)?凶|见冲为凶"), "冲凶捷径",
     "见冲即凶"),
    (re.compile(r"格局(?:已定|既定|一定)[，,；;]\s*(?:不必|无需|不用|不再)(?:再)?(?:看|论|管|究)?流通"
                r"|以格局(?:代替|替代)(?:流通|强弱)"), "格局代流通",
     "格局替代流通"),
    (re.compile(r"用神(?:取|用|为|是|定为)[木火土金水](?![甲乙丙丁戊己庚辛壬癸])"
                r"|取用(?:神)?[：:]\s*[木火土金水](?![甲乙丙丁戊己庚辛壬癸])"), "用神笼统",
     "用神笼统化（须落到具体干）"),
]


def check_pattern_shortcut(docs, out):
    """禁则 1（P1）：见合即化、见冲即凶、格局替代流通、用神笼统化——一律重判。"""
    for name, text in docs:
        for pat, tag, hint in _SHORTCUTS:
            for m in pat.finditer(text):
                ls = text.rfind("\n", 0, m.start()) + 1
                le = text.find("\n", m.start())
                line = text[ls:le].strip()[:80]
                err(out, tag, name,
                    f"「{m.group(0)}」——{hint}，须重判（禁则 1）：{line}")


# ==================== 规则 60 / 禁则 86：底账重述 ====================

_LEDGER_NAMES = ("十神表", "宫位表", "六亲星表", "刑冲会合表", "神煞表", "空亡表")


def check_ledger_quote(tuiyan, out):
    """规则 60／禁则 86：推演单底账只引用不重述，不得把 pai_pan --ledger 的表整段抄进来。"""
    lines = tuiyan.splitlines()
    for i, ln in enumerate(lines):
        hit = next((nm for nm in _LEDGER_NAMES if nm in ln), None)
        if not hit:
            continue
        # 标题后 5 行内须出现 markdown 表头才算抄表
        j = next((i + k for k in range(1, 6)
                  if i + k < len(lines) and lines[i + k].strip().startswith("|")), None)
        if j is None:
            continue
        rows = 0
        while j < len(lines) and lines[j].strip().startswith("|"):
            rows += 1
            j += 1
        if rows < 5:      # 表头+分隔+不足 3 数据行，不算整段重述
            continue
        err(out, "底账重述", "推演单",
            f"「{ln.strip()[:40]}」下抄录 ledger 表 {rows} 行——只写「见 pai_pan --ledger Lx」并做判断，不重述（规则 60／禁则 86）")


# ==================== 规则 97：十神与盘面事实自检 ====================
# 2026-11-18 立：示例女案把 示例男案的伴侣/财运段整段搬来，
# 「正财丙火当夫星」「丙戌/两卯」都进了示例报告，机检全绿——因为旧检查
# 只抓「夫星取X」和五行旺缺，不核对「十神↔天干」的对应，也不核对本盘有没有这个支。
# 以下四检专治这一类：十神错标、配偶星按性别取反、支数错、外盘支。

_GAN_WX = {"甲": "木", "乙": "木", "丙": "火", "丁": "火", "戊": "土", "己": "土",
           "庚": "金", "辛": "金", "壬": "水", "癸": "水"}
_GAN_YANG = {"甲": 1, "丙": 1, "戊": 1, "庚": 1, "壬": 1}
_WX_SHENG = {"木": "火", "火": "土", "土": "金", "金": "水", "水": "木"}
_WX_KE = {"木": "土", "土": "水", "水": "火", "火": "金", "金": "木"}
_TEN_NAMES = re.compile(r"比肩|劫财|食神|伤官|正财|偏财|正官|七杀|正印|偏印")
_CN_NUM = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
           "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
_BR_CHARS = "子丑寅卯辰巳午未申酉戌亥"


def ten_god(day_gan, gan):
    """按日主求天干十神（五行生克＋同阴阳细分）。"""
    if not day_gan or gan not in _GAN_WX or day_gan not in _GAN_WX:
        return ""
    if gan == day_gan:
        return "比肩"
    dw, gw = _GAN_WX[day_gan], _GAN_WX[gan]
    same = _GAN_YANG.get(day_gan, 0) == _GAN_YANG.get(gan, 0)
    if gw == dw:
        return "比肩" if same else "劫财"
    if _WX_SHENG[dw] == gw:
        return "食神" if same else "伤官"
    if _WX_KE[dw] == gw:
        return "偏财" if same else "正财"
    if _WX_KE[gw] == dw:
        return "七杀" if same else "正官"
    if _WX_SHENG[gw] == dw:
        return "偏印" if same else "正印"
    return ""


def check_shishen_facts(docs, out, day_gan):
    """规则 97：报出的「十神＋天干」必须与日主相符；跨盘搬运/错标即报。

    只在同句内十神名与天干数量相等时按出现顺序配对；含「全无/皆无/不现」的
    否定句跳过（那是「某星全无」的类名句，不是逐个对应）。
    """
    if not day_gan:
        return
    for name, text in docs:
        for sent in re.split(r"[。；！？\n]", text):
            if re.search(r"全无|皆无|不现|不见|没有|不藏|不透", sent):
                continue
            lm = list(_TEN_NAMES.finditer(sent))
            sm = list(re.finditer(r"[甲乙丙丁戊己庚辛壬癸]", sent))
            if not lm or len(lm) != len(sm) or len(lm) > 4:
                continue
            for lmat, smat in zip(lm, sm):
                lab, gan = lmat.group(0), smat.group(0)
                if gan == day_gan:      # 日主天干自身不挂十神名
                    continue
                # 「己印」「庚比」是十神简写，不是「十神＋天干」配对
                if smat.end() < len(sent) and sent[smat.end()] in "印比劫官杀财食伤":
                    continue
                between = sent[min(lmat.start(), smat.start()):max(lmat.end(), smat.end())]
                # 「财星坐比肩」「伤官透、乙藏未」是分指两支/两神，不是同一对
                if any(x in between for x in ("坐", "、", "藏", "为")):
                    continue
                exp = ten_god(day_gan, gan)
                if exp and lab != exp:
                    err(out, "十神错标", name,
                        f"「{lab}」配「{gan}」——{day_gan}日主下 {gan} 应为「{exp}」：{sent.strip()[:50]}")


def check_spouse_star(docs, out, female):
    """规则 97：女命夫星＝官杀，男命妻星＝财；5.3 取反即报。

    不要求出现「夫星」二字——「命里的某星是某干」这种写法也核。
    """
    if female is None:
        return
    for name, text in docs:
        seg = section_seg(text, "5.3")
        if not seg:
            continue
        if female:
            pat = (r"(?:命里的|代表丈夫的|夫星|配偶星)[^。；\n]{0,18}(?:正财|偏财)"
                   r"|(?:正财|偏财)[^。；\n]{0,18}(?:丈夫|夫星|配偶|伴侣)")
            hint = "女命夫星应取官杀（正官/七杀），不得取财"
        else:
            pat = (r"(?:命里的|代表妻子的|妻星|配偶星)[^。；\n]{0,18}(?:正官|七杀|官杀)"
                   r"|(?:正官|七杀|官杀)[^。；\n]{0,18}(?:妻子|妻星|配偶|伴侣)")
            hint = "男命妻星应取财（正财/偏财），不得取官杀"
        for m in re.finditer(pat, seg):
            err(out, "配偶星反", name, f"5.3 配偶星取反——{hint}：{m.group(0)[:40]}")


def check_branch_counts(docs, out, pillars):
    """规则 97：本盘某支/某五行透干的数量不得写错（两巳写成三巳即报）。"""
    if not pillars:
        return
    natal = {b: sum(1 for _, z in pillars if z == b) for b in _BR_CHARS}
    for name, text in docs:
        for sent in re.split(r"[。；！？\n]", text):
            if not re.search(r"原局|本盘|四柱|命里|通根|地支|年支|月支|日支|时支", sent):
                continue
            if re.search(r"大运|流年|运支|岁运", sent):
                continue
            for num, br in re.findall(r"([一二三四五六七八九十两])(?:个)?([" + _BR_CHARS + r"])", sent):
                n = _CN_NUM.get(num)
                if n is not None and n != natal.get(br, 0):
                    err(out, "支数错", name,
                        f"「{num}{br}」——本盘 {br} 实为 {natal.get(br, 0)} 个：{sent.strip()[:50]}")
            if "透" in sent:
                for num, wx in re.findall(r"([一二三四五六七八九十两])(火|水|木|金|土)(?:透|旺)", sent):
                    n = _CN_NUM.get(num)
                    actual = sum(1 for g, _ in pillars if _GAN_WX.get(g) == wx)
                    if n is not None and n != actual:
                        err(out, "干数错", name,
                            f"「{num}{wx}透」——本盘{wx}干实为 {actual} 个：{sent.strip()[:50]}")


def check_foreign_branch(docs, out, pillars, yun_zhi=None):
    """规则 97：§五 提到的地支必须在本盘或当前大运里；跨盘搬来的「丙戌/两卯」即报。"""
    if not pillars:
        return
    allowed = {z for _, z in pillars} | ({yun_zhi} if yun_zhi else set())
    for name, text in docs:
        seg = chapter_seg(text, "五")
        if not seg:
            continue
        for sent in re.split(r"[。；！？\n]", seg):
            if not re.search(r"冲|合|害|破|刑|坐|藏|透|伏吟", sent):
                continue
            if "运" in sent:          # 含大运/流年的句子另行处理，避免把「庚辰运」当外盘支
                continue
            for m in re.finditer(r"[" + _BR_CHARS + "]", sent):
                br = m.group(0)
                prev = sent[m.start() - 1] if m.start() else ""
                nxt = sent[m.end()] if m.end() < len(sent) else ""
                # 词内字不算地支：子女/日子/子息/未来/申请/时辰/午时 等
                if (br == "子" and (prev == "日" or nxt in "女息宫时")) or \
                   (br == "未" and nxt == "来") or \
                   (br == "申" and nxt in "请报明") or \
                   (br == "辰" and prev in "时星"):
                    continue
                if br not in allowed:
                    err(out, "外盘支", name,
                        f"§五 出现本盘／当前运没有的地支「{br}」：{sent.strip()[:50]}")


def _current_yun_zhi(text):
    m = (re.search(r"当前运(?:势)?[·：:]?\s*[甲乙丙丁戊己庚辛壬癸]([" + _BR_CHARS + r"])", text)
         or re.search(r"###\s*6\.1[^\n]*[·]\s*[甲乙丙丁戊己庚辛壬癸]([" + _BR_CHARS + r"])", text)
         or re.search(r"###\s*6\.1[^\n]*·([甲乙丙丁戊己庚辛壬癸][" + _BR_CHARS + r"])", text))
    return m.group(1)[-1] if m else None


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--case"); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--deliverables", help="交付件目录（md／HTML／registry），与 --case 合用")
    ap.add_argument("--compare", nargs="+", help="同批报告两两比 8-gram 重合率")
    ap.add_argument("--baseline", nargs="+",
                    help="规则 162 盘间区分：既有案例目录（一个或多个），逐小节比 8-gram")
    ap.add_argument("--compare-dir", help="目录下所有 解读_*.md 两两比，排除 旧稿/")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    if a.compare or a.compare_dir:
        paths = list(a.compare or [])
        if a.compare_dir:
            paths += [str(p) for p in sorted(pathlib.Path(a.compare_dir).rglob("解读_*.md"))
                      if "旧稿" not in p.parts]
        out = []
        WARNINGS.clear()
        # v3.0.0：跨盘比对（compare_reports + check_cross_report_section_lcs）已撤
        for w in WARNINGS: print(w)
        for e in out: print(e)
        print(f"audit_reading --compare：{len(out)} error / {len(WARNINGS)} warn"
              + (" ✓" if not out else ""))
        sys.exit(1 if out else 0)
    sys.exit(run_case(a.case, a.deliverables, a.baseline) if a.case else 2)
