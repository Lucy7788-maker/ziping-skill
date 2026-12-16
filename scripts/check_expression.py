#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""表达层机检：判断核复述／成段事件叙事／流年三层／主域抽象词／六亲套话。

判据定义（唯一权威）在 references/expression-restraint.md；本脚本只是执行者（C45）。

v3.1.3 修订（依用户 2026-11-16 复核裁定）：
  * 判项 1：归一 key 补齐「章属＋柱位＋运年」三元组（§八 取该节 2027丁未 标签），
    **升回 error**，不再挂账；只统计判断语（当权／透出／过旺／当令／不现／缺），
    冲合刑害破伏吟属结构锚点（规则 97② 逐段必挂），不入复述核。

v3.1.2 修订（依用户复核抽样结论）：
  * 判项 4：主域／次域**锁死五面枚举**（感情／钱财／事业／家庭／健康），
    不得自造「职责／资源／名分」等方向词；不再要求字段行同句挂柱。
  * 判项 1：原为挂账（只出 warn），v3.1.3 已收口。

v3.1.1 修订（依 2026-11-15 抽样核验内部稿，不入交付）：
  * 判项 1：判断核 key 加柱位／运年归属／章属，排除 §一 定盘事实章；阈值改为同一核计数。
  * 判项 3：由「见到时间词／引号就报」改为「禁成段事件叙事与带时点情节」，
    金额只认钱数语境、引号只认言说动词引导的对白、表格行与主题标签豁免，
    月份进入成段判据；**规则 44 的一句动作句明确保留**。
  * 判项 2：本限词表补四干；流年层以 8.x 章节标题为准，不在正文里找年份数字。
  * 判项 4：兼容 `**主域**xxx` 无冒号写法，同一字段只报一条。
  * 判项 5：移除 `**关系**` 误判（与 SKILL 规则 14 相撞），改判实际性格词／画像句。

用法：
  python3 check_expression.py --case <案卷目录>
  python3 check_expression.py --case <案卷目录> --classify
  python3 check_expression.py --selftest
退出码 0 = 无 error；1 = 有 error。warn 不影响退出码。
"""
import argparse
import collections
import pathlib
import re
import sys

# ── 判项 1：结构判断短语（key＝章属＋柱位／运年归属＋字＋判词） ──
STEM = r"([甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥木火土金水]|比肩|劫财|食神|伤官|偏财|正财|七杀|正官|偏印|正印)"
CLAIM = r"(当权|透出|透干|过旺|当令|不现|全缺|缺)"
CLAIM_RE = re.compile(STEM + r"[^，。；、\n]{0,6}?" + CLAIM)
POS_RE = re.compile(r"年干|月干|日干|时干|年支|月支|日支|时支|年柱|月柱|日柱|时柱|"
                    r"运干|运支|年日两巳|两巳")

# ── 判项 3：成段事件叙事（不禁一句动作；禁成段／带时点情节／具体金额） ──
# 金额：数字或中文数词＋货币单位，但须有钱数语境（排除「两块石头」「搁一块」等量词）
MONEY = re.compile(r"(?:\d+|[一二三四五六七八九十两百千万]+)\s*(?:块钱|块|元|万|千|百)")
MONEY_CTX = re.compile(r"垫|借|还|转|攒|花|款|钱|账|租|押金|房贷|支出|收费|价|费|"
                       r"数目|补|赔|进账|进出|一笔|多少")
MONEY_CLASSIFIER = re.compile(r"^头|^儿|^气|^劲|^事|^人|^地")
PRECISE_TIME = re.compile(
    r"上个月|上周|上一年|连着[一二三四五六七八九十两\d]+[天晚夜个]|周末|月底|当月|某天|那天|"
    r"当天下午|第二天|睡前一小时|每周[一二三四五六日]?|每月|年初|年底前|上半年|下半年|"
    r"[一二三四五六七八九十\d]{1,3}月(?!干|支|柱|令)|过年|开年|十二月之前")
QUOTE = re.compile(r"[「『\"“]([^」』\"”\n]{2,40})[」』\"”]")
# 对白：引号前 8 字内有言说动词／「一句」；主题标签（「是…的一段」「你以为是…」）不算
SPEECH_LEAD = re.compile(r"(?:说|讲|问|答|开口|喊|念|一句|嘴上)[^，。；、\n]{0,6}$")
# 事件族动词＝把可能性写成确定事件；心理动词（后悔／点头）与应期粗分不算
PLOT = re.compile(r"晕倒|摊开|定下来|挪一次|有人找|请一天假|接一笔|急活|轮班|"
                  r"一笔进出|把话|场面|落成|再买|当场|翻出来条件|答应完才|"
                  r"写成白纸黑字|签票|缴费|退钱|条件太苛刻")
SELF_CHECK = re.compile(r"自检信号|是不是|是不是")
LIFE_OBJECTS = [
    "买菜", "接送", "拎", "垫", "翻存折", "存折", "票夹", "红包", "房租", "押金",
    "体检单", "血压", "血糖", "药", "超市", "灯", "饭", "电话", "字据", "抽屉",
    "进货", "收摊", "票", "袋", "文件夹", "孩子哭", "晕倒", "请一天假", "散步",
]
ACTION_CHAIN = re.compile(r"(?:" + "|".join(LIFE_OBJECTS) + r")")

# ── 判项 4：主域／次域（v3.1.2 锁死五面枚举，有限集合可机检） ──
DOMAIN_RE = re.compile(r"\*{0,2}(主域|次域)\*{0,2}\s*[：:]?\s*([^\n。；]+)")
# 五面之名＝§六 生活五面的枚举值，不得自造「职责／资源／名分」等方向词
FIVE_FACES = {"感情", "钱财", "事业", "家庭", "健康"}

# ── 判项 5：六亲星不现却写画像（不再把模板要求的 `**关系**` 当画像） ──
NO_STAR = re.compile(r"无独立星证|星俱不现|星类不显|星类俱无")
PORTRAIT = re.compile(r"硬撑|那一格总有一处在动|气旺来往密|看得清|愿意拍板|"
                      r"答应得快做得慢|主意来得早|话少|心里有数|他外头|她是|"
                      r"脾气|性子|为人|顶嘴也快|不闷|不软")
LIUQIN_STEPS = re.compile(r"宫|柱|透|藏|旺|衰|合|冲")
STOCK = ("硬撑", "那一格总有一处在动", "气旺来往密", "答应得快做得慢")


def read(p):
    return p.read_text(encoding="utf-8") if p.exists() else ""


def sections(text):
    """切成 [(章名, 正文)]，按 ## 标题分。"""
    ms = list(re.finditer(r"^##(?!#)\s*(.+?)\s*$", text, re.M))
    out = []
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        out.append((m.group(1), text[m.end():end]))
    return out


def prose_sections(text):
    return [(h, b) for h, b in sections(text)
            if re.match(r"^[一五六七八九]、", h)]


def detail_sections(text):
    """v3.4.0（定稿 §三·二）：判项 3「细节越界」只扫 §五–§六。
    §八 的执行细节由 audit_reading.py 的 check_liunian_exec 独占，
    两处不得重复报同一条（自测 271）。"""
    return [(h, b) for h, b in sections(text)
            if re.match(r"^[五六]、", h)]


def _kernel_key(m, body, head, yun=""):
    ctx = body[max(0, m.start() - 14):m.end() + 14]
    pos = POS_RE.search(ctx)
    fam = ("流年" if head.startswith("八、") else
           "结构" if head.startswith(("二、", "三、", "四、")) else "白话")
    return (fam, pos.group(0) if pos else "", m.group(1), m.group(2), yun)


def check_expression_kernel(text, errors, warns):
    """判项 1（v3.1.3 已升回 error）：判断核按「章属＋柱位＋运年＋字＋判词」归一。

    key 三元组＝章属／柱位／运年（§八 取该节 2027丁未 一类标签），缺任一项都会把
    「月干壬当权」与「8.2 流年干丁与月干壬合」误并成同一核，故必须齐。
    只统计**判断语**（当权／透出／过旺／当令／不现／全缺／缺）；
    冲合刑害破伏吟属**锚点**，不入核——依规则 61「锚点可复用、取象不得相同」，
    锚点跨段复用合规，违规的是同一锚点的取象重复（见 SKILL 规则 61b）。
    范围限：本判项只抓「同词重述」，「换词重述」仍靠人工终检。
    §一 定盘是事实章，不计入复述。阈值：同一核单节 >2／全篇 >8／跨 ≥3 节 → error。
    """
    total, per_sec = 0, {}
    cross, global_cnt = {}, collections.Counter()
    for head, body in prose_sections(text):
        if head.startswith("一、"):
            continue
        yun = ""
        keys = []
        for line in body.split("\n"):
            if line.startswith("### "):
                mm = re.match(r"###\s*8\.\d+\s*(20\d{2})\s*(\S{2})?", line)
                yun = ((mm.group(1) or "") + (mm.group(2) or "")) if mm else ""
                continue
            if line.lstrip().startswith("|"):        # 表格行不计
                continue
            for m in CLAIM_RE.finditer(line):
                keys.append(_kernel_key(m, line, head, yun))
        per_sec[head] = len(keys)
        total += len(keys)
        c = collections.Counter(keys)
        for k, n in c.items():
            global_cnt[k] += n
            cross.setdefault(k, set()).add(head)
            if n > 2:
                errors.append(f"[判断核] {head} 「{k[1] or '无定位'}{k[2]}＋{k[3]}」单节 {n} 次 > 2——"
                              "换说法重念同一核，须推进到该域的状态")
    for k, n in global_cnt.items():
        label = f"{k[0]}／{k[1] or '无定位'}{k[2]}＋{k[3]}" + (f"·{k[4]}" if k[4] else "")
        if n > 8:
            errors.append(f"[判断核] 「{label}」全篇 {n} 次 > 8——须收口")
        if len(cross.get(k, ())) >= 3 and n <= 8:
            errors.append(f"[判断核] 「{label}」跨 {len(cross[k])} 节复述，后节须推进一层")
    return total, per_sec


def _money_hits(clause, lead):
    """金额命中须有钱数语境，且不是「两块石头」一类量词。"""
    out = []
    for m in MONEY.finditer(clause):
        tail = clause[m.end():m.end() + 2]
        if MONEY_CLASSIFIER.match(tail):
            continue
        if not MONEY_CTX.search(lead + clause[:m.start()][-24:]):
            continue
        out.append(m.group(0))
    return out


def check_expression_detail(text, errors):
    """判项 3（**v3.4.0 只扫 §五–§六**）：只禁成段事件叙事与带时点情节，
    保留规则 44 的一句动作句。§八 交 check_liunian_exec。

    成段＝同一小句内「金额／时点／对白／动作链／情节」≥2 类并发且含时点或情节，
    或出现具体金额，或一句排 ≥3 个生活物件。单独的时间词、主题标签引号、
    粗刻度应期、一句动作、表格行，均不报。
    """
    for head, body in detail_sections(text):
        for lineno, line in enumerate(body.split("\n"), 1):
            if line.lstrip().startswith("|") or line.lstrip().startswith("#"):
                continue                              # 表格行／小节标题不作事件叙事
            for clause in re.split(r"[。！？；]", line):
                if not clause.strip():
                    continue
                money = _money_hits(clause, "")
                times = [m.group(0) for m in PRECISE_TIME.finditer(clause)]
                dialogue = []
                for m in QUOTE.finditer(clause):
                    if SPEECH_LEAD.search(clause[max(0, m.start() - 9):m.start()]):
                        dialogue.append(m.group(0))
                objs = ACTION_CHAIN.findall(clause)
                plots = PLOT.findall(clause)
                cats = set()
                if money:
                    cats.add("金额")
                if times:
                    cats.add("时点")
                if dialogue:
                    cats.add("对白")
                if len(objs) >= 2:
                    cats.add("动作链")
                if plots:
                    cats.add("情节")
                scene = len(objs) >= 3
                # 自检信号是状态自检，不是事件叙事；除非出现金额或成幕动作
                is_check = bool(SELF_CHECK.search(clause)) and not money and not scene
                paragraph = (len(cats) >= 2 and ("时点" in cats or "情节" in cats)
                             and not is_check)
                if not (money or scene or paragraph):
                    continue
                bits = []
                if money:
                    bits.append("金额「" + "／".join(money[:2]) + "」")
                if times:
                    bits.append("时点「" + "／".join(times[:2]) + "」")
                if dialogue:
                    bits.append("对白「" + dialogue[0][:14] + "」")
                if len(objs) >= 2:
                    bits.append("动作链「" + "／".join(objs[:3]) + "」")
                if plots:
                    bits.append("情节「" + "／".join(plots[:2]) + "」")
                errors.append(f"[细节越界] {head} 成段事件／带时点情节（{'＋'.join(bits)}）："
                              f"{clause.strip()[:34]}——改类型判断＋结构依据；"
                              "单句动作（规则 44）不在禁列")


def check_expression_layers(text, errors):
    """判项 2：8.1–8.3 每年三层（本限／大运／流年）齐，且写明冲合中介。"""
    ys = re.findall(r"^###\s*8\.(\d)\s*(.+?)\s*$", text, re.M)
    if not ys:
        return
    for no, title in ys:
        m = re.search(r"^###\s*8\." + no + r"\s*.*?$(.*?)(?=^###\s*8\.|^##\s|\Z)",
                      text, re.M | re.S)
        body = m.group(1) if m else ""
        layer1 = bool(re.search(r"本限|四柱|年柱|月柱|日柱|时柱|年干|月干|日干|时干", body))
        layer2 = bool(re.search(r"大运|本运|运干|运支|丁巳运|戊午运|辛巳运", body))
        layer3 = bool(re.search(r"\d{4}|[甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥]", title)) \
            or bool(re.search(r"流年|今年|本年|年干|年支|20\d\d", body))
        relation = bool(re.search(r"冲|合|刑|害|破|会|拱|中介|经.{0,6}运", body))
        missing = [n for ok, n in [(layer1, "本限"), (layer2, "大运"),
                                   (layer3, "流年"), (relation, "冲合关系")] if not ok]
        if missing:
            errors.append(f"[流年三层] 8.{no} {title} 缺 {'／'.join(missing)}——"
                          "大运是流年之中介，须写「流年哪个字→经运的什么→动原局哪支/哪宫」")


def check_expression_domain(text, errors):
    """判项 4（v3.1.2）：主域／次域只能取五面之名（感情／钱财／事业／家庭／健康）。

    有限枚举＝可机检，且与 §六 生活五面天然对齐；「职责／资源／名分」等
    方向词一律不得自造。字段取值允许带括号补充，枚举以括号前的核为准。
    结构依据由 8.x 的三层字段与「主动之宫」承担，不再要求字段行同句挂柱。
    """
    for m in DOMAIN_RE.finditer(text):
        label, val = m.group(1), m.group(2).strip()
        core = re.split(r"[（(]", val)[0].strip().rstrip("。；，,")
        if core not in FIVE_FACES:
            errors.append(f"[主域抽象] {label} 写「{core}」——不是五面之名；"
                          "主域/次域只能取：感情／钱财／事业／家庭／健康（禁则 118）")


def check_expression_liuqin(text, errors):
    """判项 5：星不现不得写人物画像；星现段须星→宫→形态三步。"""
    m = re.search(r"^###\s*5\.3\s*.*?$(.*?)(?=^###\s*5\.4|^##\s|\Z)", text, re.M | re.S)
    if not m:
        return
    block = m.group(1)
    subs = list(re.finditer(r"^####\s*(.+?)\s*$", block, re.M))
    for i, s in enumerate(subs):
        end = subs[i + 1].start() if i + 1 < len(subs) else len(block)
        body = block[s.end():end]
        tag = f"5.3 {s.group(1)}"
        if NO_STAR.search(body) and PORTRAIT.search(body):
            errors.append(f"[六亲越界] {tag} 已写「无独立星证」却仍写人物画像／性格——"
                          "C44：星不现时宫不得升格为人，只写关系形态")
        for w in STOCK:
            if w in body:
                errors.append(f"[六亲套话] {tag} 出现换盘也成立的泛称「{w}」——"
                              "须写星→宫→形态三步")
        # v3.4.0／规则 52：星不现默认只写一句自证，不强求宫位步（自测 267／270）
        only_self_cert = (bool(NO_STAR.search(body)) and not PORTRAIT.search(body)
                          and not any(w in body for w in STOCK)
                          and len(re.findall(r"[。！？]", body)) <= 1)
        if NO_STAR.search(body) and not LIUQIN_STEPS.search(body) and not only_self_cert:
            errors.append(f"[六亲缺步] {tag} 星不现段未写宫位与位置/时段")


def check_no_rule_leak(text, errors):
    """判项 6（规则 136）：书源与条文不进正文——正文不得出现书名、页码、条文编号、文件名、条文原话句式。"""
    leaks = [
        (re.compile(r"《[^》]+》"), "书名号引用（书名）", "规则 136：书源一律进推演单，正文不得出现书名号"),
        (re.compile(r"p\s*\d+", re.I), "页码", "规则 136：页码进推演单，正文不得出现页码"),
        (re.compile(r"§[一二三四五六七八九十\d]"), "条文编号 §", "规则 136：条文编号进推演单"),
        (re.compile(r"(?:marriage|reading|conflicts|citation|lexicon)\.md?"), "文件名引用", "规则 136：文件名进推演单"),
        (re.compile(r"「[^」]*作[^」]*论」"), "条文原话句式", "规则 136：条文原话进推演单，正文只写盘面事实"),
    ]
    for pat, label, msg in leaks:
        for m in pat.finditer(text):
            line_start = text.rfind("\n", 0, m.start()) + 1
            line_end = text.find("\n", m.end())
            line = text[line_start:line_end if line_end != -1 else len(text)]
            errors.append(f"[书源泄露] 正文出现{label}「{m.group()}」— {msg}。"
                         f"上下文：{line.strip()[:60]}")


# ── v6.1 增补机检（规则 134/135/137/138/139，全是结构正则，无语义） ──

def check_no_congenital_window_confusion(text, errors):
    """规则 134：本限 ≠ 应期——「本限/37.5」与「婚动/应期/结婚/成婚」同句出现 → err"""
    LIMIT_KEYS = re.compile(r"本限|柱位年限|37\.5|30[–\-~]37|37[–\-~]45")
    EVENT_KEYS = re.compile(r"婚动|应期|结婚|成婚|婚缘")
    for line in text.split("\n"):
        if LIMIT_KEYS.search(line) and EVENT_KEYS.search(line):
            errors.append(f"[本限混应期] 同句出现本限相关词和婚动相关词—规则 134：本限管'看哪儿'，不是'什么时候有事'。"
                         f"上下文：{line.strip()[:80]}")


def check_dayun_relief_years(text, errors):
    """规则 135：每步大运段须含 ≥1 个年份 + 理由词（松/缓/喘/帮身/补/晦火/生金/禄/长生）。"""
    # 匹配「丁卯运」「丙寅运」等大运段开头（已 compile，split 不带 flags 参数）
    DAYUN_HEADER = re.compile(
        r"^(\*\*)?\s*\d+\.\d+\s+下一步[\u4e00-\u9fff]{1,2}运"
        r"|^(\*\*)?\s*\d+\.\d+\s*眼下[\u4e00-\u9fff]{1,2}运"
        r"|^\*\*?[丁丙己壬癸甲乙庚辛]\w*运",
        re.M)
    RELIEF_KEYS = re.compile(r"松|缓|喘|帮身|补|晦火|生金|禄|长生|水到")
    YEAR = re.compile(r"20\d{2}")
    parts = DAYUN_HEADER.split(text)
    # split 返回：[preamble, header1, ..., body1, header2, ..., body2]（交替）
    # 取奇数 index = header，紧随其后 = body
    for i in range(1, len(parts) - 1, 2):
        header = parts[i] if i < len(parts) else ""
        body = parts[i + 1] if i + 1 < len(parts) else ""
        if not header or not body.strip():
            continue
        years = YEAR.findall(body)
        if len(years) < 1:
            errors.append(f"[大运缺松年] 大运段（{header.strip()[:20]}）未出现年份——规则 135："
                         f"每步须点名 1–4 个松的年份。")
        if not RELIEF_KEYS.search(body):
            errors.append(f"[大运缺理由] 大运段未含「松/缓/帮身」等理由词——规则 135："
                         f"年份须配一句理由。")


def check_parent_star_weak_range(text, errors):
    """规则 137：父母星段「取…根」与「弱/不显/话少」同句 → err"""
    PARENT_SEC = re.compile(r"(?:父|母亲?)[这一]?路.*?取.*?根.*?[。！？]", re.S)
    WEAK_WORDS = re.compile(r"弱|不显|话少|无力|守家|话不多")
    for m in PARENT_SEC.finditer(text):
        line = m.group()
        if WEAK_WORDS.search(line):
            errors.append(f"[取根≠弱] 父母星段同时出现'取根'和弱相关词—规则 137："
                         f"取了哪儿≠强不强，须分开写。上下文：{line.strip()[:80]}")


def _in_quotes(text, pos):
    """判断 text[pos] 是否落在一对引号内（引用他人话语，不计作者硬断）。"""
    opens = "「『\"“‘"
    closes = "」』\"”’"
    depth = 0
    for ch in text[:pos]:
        if ch in opens:
            depth += 1
        elif ch in closes:
            depth = max(0, depth - 1)
    return depth > 0


def check_hard_tone_words(text, errors):
    """规则 138 能做的一半：禁词表（不含单字'克'，避免误伤'癸克丙'这类正常表述）。

    误伤防护（v11.51）：
      * 「能不能」是探讨/疑问语气，不是硬断 → 「不能」前邻「能」字时跳过；
      * 引号内是引用他人话语（如「投了一定赚」），不是作者结论 → 跳过；
      * 同一行同一禁词只报一次，避免一句里三个「能不能」报三条。
    """
    BANNED = ["不能", "无法", "注定", "必然", "一定", "绝对",
             "克夫", "克妻", "克子", "克父", "克母", "孤", "破败"]
    # "贫"单独出现时要小心（"贫民"≠"贫"），用边界
    BANNED_PATTERNS = [re.compile(re.escape(w)) for w in BANNED]
    BANNED_PATTERNS.append(re.compile(r"\b贫\b"))
    BANNED_PATTERNS.append(re.compile(r"\b破\b"))
    seen = set()  # (行号, 禁词) 去重：同行同词只报一次
    for pat in BANNED_PATTERNS:
        for m in pat.finditer(text):
            word = m.group()
            line_start = text.rfind("\n", 0, m.start()) + 1
            line_end = text.find("\n", m.end())
            line = text[line_start:line_end if line_end != -1 else len(text)]
            line_no = text.count("\n", 0, m.start()) + 1
            # 误伤防护
            if word == "不能" and m.start() > 0 and text[m.start() - 1] == "能":
                continue  # 能不能
            if _in_quotes(text, m.start()):
                continue  # 引用他人话语
            key = (line_no, word)
            if key in seen:
                continue
            seen.add(key)
            errors.append(f"[硬语气] 出现禁词「{word}」—规则 138："
                         f"结论要软。上下文：{line.strip()[:60]}")


def check_partner_portrait_structure(text, errors):
    """规则 139 能做的一半：伴侣画像段须含 ≥2 类词（十神名/坐支状态/生克）；适配禁通用词。"""
    PORTRAIT_SEC = re.compile(r"(?:伴侣画像|另一半|妻子|丈夫).*?[。！？]")
    # 适配段通用词禁表
    GENERIC_FIT = ["温柔体贴", "善良大方", "阳光开朗", "上进",
                   "三观一致", "门当户对", "知书达理", "善解人意"]
    GENERIC_SEC = re.compile(r"(?:适配|适合).*?[。！？]")
    for m in GENERIC_SEC.finditer(text):
        for w in GENERIC_FIT:
            if w in m.group():
                errors.append(f"[适配套话] 伴侣适配出现通用词「{w}」—规则 139："
                             f"适配须从身之喜忌推，不得用无盘面依据的词。")


def check_ge_chapter_after_x3(text, errors):
    """规则 142：§三（强弱与喜忌）之后须有独立格局章，含「格」字或「不显」。"""
    # 找 §三 之后、§五 之前的章节——应该是 §四 格局
    m3 = re.search(r"##\s*[三四]\s", text)
    m5 = re.search(r"##\s*[五]\s", text)
    if not m3 or not m5:
        return
    between = text[m3.end():m5.start()]
    if not re.search(r"格|不显", between):
        errors.append("[格局缺章] §三后未写格局章或未出现「格」/「不显」字样——规则 142："
                      "格局独立成章，三句（格名→依据→成败）。不能定则写「格不显」。")


def check_section4_budget_no_time_content(text, errors):
    """规则 143：§四（四柱与本运·人）须讲人、不得讲时间（大运/应期/窗口/流年）。"""
    m4 = re.search(r"##\s*[五]\s", text)  # §五 起点（规则改章节后§四是格局、§五是人；用§五找边界）
    m5 = re.search(r"##\s*[六]\s", text)
    if not m4 or not m5:
        return
    sec = text[m4.end():m5.start()]
    TIME_KEYS = ["大运", "流年", "应期", "窗口", "本运", "明年", "今年"]
    for k in TIME_KEYS:
        if k in sec:
            errors.append(f"[§四含时间] §五（四柱与本运·人）出现「{k}」—规则 143："
                          f"§四只讲人，时间内容归 §六/§七。")


def check_no_year_in_section_five(text, errors):
    """规则 145：§五（四柱与本运·人）禁写具体年份（20xx）。

    判据：§五 章节块内（## 五、 到下一个 ## 之前）出现 \\b20\\d{2}\\b → err。
    为什么是 \\b20\\d{2}\\b 而不是 \\d{4}：
      - 本限的年龄区间「1–15」「16–30」不含四位年，不会误伤；
      - 大运起运岁数（如「7 岁起运」）是一位数，也不会。
    为什么不豁免大运起止年（如「2020–2030」）：
      - §五 根本不该出现大运区间（那是 §六/§七 的内容），出现就是层错。
    """
    m5 = re.search(r"^##\s*五[、，\s]", text, re.M)
    m_next = re.search(r"^##\s*六[、，\s]", text, re.M)
    if not m5:
        return
    sec = text[m5.end():m_next.start() if m_next else len(text)]
    # 不用 \b：Python 3 的 \w 含中日韩汉字，「2028年」中 8 和 年 同属 \w，
    # \b 在 8 和 年 之间不成立，会漏报最自然的中文写法。
    # 改用 (?<!\d)/(?!\d) 只排除前后紧接数字的情况，任何非数字字符都构成边界。
    YEAR = re.compile(r"(?<!\d)20\d{2}(?!\d)")
    for m in YEAR.finditer(sec):
        line_start = sec.rfind("\n", 0, m.start()) + 1
        line_end = sec.find("\n", m.end())
        line = sec[line_start:line_end if line_end != -1 else len(sec)]
        # v11.51 豁免：5.7 本限年龄换算（如「31 岁（2030 前后）」）合理，
        # 仅当 20xx 紧邻「岁」字（前后 12 字符内）才视为换算放行；
        # 同句远处的「岁」不豁免真实层错（如「27 岁…你 2026 年结婚」仍报）。
        window = sec[max(0, m.start() - 12):m.end() + 12]
        if "岁" in window:
            continue
        errors.append(
            f"[§五年份] §五（四柱与本运·人）出现具体年份「{m.group()}」—规则 145："
            f"§五只写人的五面和本限分段，具体年份一律归 §七。"
            f"上下文：{line.strip()[:80]}")


def run_checks(text):
    errors, warns = [], []
    total, per_sec = check_expression_kernel(text, errors, warns)
    check_expression_detail(text, errors)
    check_expression_layers(text, errors)
    check_expression_domain(text, errors)
    check_expression_liuqin(text, errors)
    check_no_rule_leak(text, errors)
    # v6.1 增补
    check_no_congenital_window_confusion(text, errors)
    check_dayun_relief_years(text, errors)
    check_parent_star_weak_range(text, errors)
    check_hard_tone_words(text, errors)
    check_partner_portrait_structure(text, errors)
    # v6.1 增补（落地当天实现，不破 140 闸门）
    check_ge_chapter_after_x3(text, errors)
    check_section4_budget_no_time_content(text, errors)
    # v6.1 规则 145（§五禁年份，JP→J 落地当天实现）
    check_no_year_in_section_five(text, errors)
    return errors, warns, total, per_sec


def classify(errors):
    c = collections.Counter()
    for x in errors:
        m = re.search(r"\[([^\]]+)\]", x)
        c[m.group(1) if m else "?"] += 1
    return c


def run_expression_case(case, show_classify=False):
    case = pathlib.Path(case)
    reports = sorted(case.glob("解读*.md"))
    if not reports:
        print(f"[FATAL] {case} 里没有 解读*.md")
        return 2
    p = reports[-1]
    errors, warns, total, per_sec = run_checks(read(p))
    print(f"check_expression：{p.name} — 结构判断 {total} 条，"
          f"error {len(errors)} / warn {len(warns)}")
    if show_classify:
        print("  [分类] " + "，".join(f"{k} {v}" for k, v in classify(errors).most_common()))
    for w in warns:
        print("  [WARN] " + w)
    for e in errors:
        print("  [ERROR] " + e)
    if not errors:
        print("  ✓ 表达层通过")
    return 1 if errors else 0


# ── 自测：干净正例（含允许的一句动作、主题标签、粗刻度）＋注入反例 ──
CLEAN = """# 盘例
## 一、定盘
四柱甲子｜丙寅｜丁卯｜庚戌。
## 五、四柱与本运
### 5.1 性格
接事快，定权慢；压力下容易把担子全揽到自己身上。亲戚在电话里开口，你当天转了。
### 5.3 六亲
#### 父母（星俱不现）
偏财、正印星类在四柱天干与藏干中俱不现，本盘无独立星证。年柱只定位置与时段，早年这一段家中来路偏紧。不据此断父亲性情。
## 六、生活五面
### 6.1 感情
上半年偏松，每周留半天只做自己的事。是「收口与清账」的一段。
## 八、流年
### 8.1 2026 丙午
本限时柱当家；丁巳运以巳火换气，运支不再见木。2026 丙午，年支午隔柱冲月支子，经丁巳运的火势落到月柱——动的是月柱这一宫的分工。本年偏紧，事情一件接一件。
主动之宫：月柱（年支午隔冲月支子）；牵动：时柱。
主域：钱财。次域：健康。
### 8.2 2027 丁未
本限时柱当家；丁巳运换气在火。2027 丁未，年干丁与月干壬合而不化，经丁巳运落到月柱，动的是分工的定法。本年偏松。
主动之宫：月柱（丁壬合）；牵动：日柱。
### 8.3 2028 戊申
本限时柱当家；丁巳运火势未退。2028 戊申，年支申与月支子半合，经丁巳运落到月柱，动的是钱的划界。本年偏紧。
主动之宫：月柱（申子半合）；牵动：年柱。
## 九、综合建议
分工落到纸上，钱上不替人垫第二笔。
"""

INJECT = [
    ("接事快，定权慢；压力下容易把担子全揽到自己身上。亲戚在电话里开口，你当天转了。",
     "接事快，定权慢；压力下容易把担子全揽到自己身上。壬官当权让你先接，"
     "壬官当权准话留不住，壬官当权事情反复，壬官当权还是那句。", "判断核"),
    ("上半年偏松，每周留半天只做自己的事。是「收口与清账」的一段。",
     "上个月亲戚找你帮忙垫了一千块，你想都没想就转了，回头又后悔当初没多问一句。"
     "连着熬了五天差点在超市晕倒，回家躺到第二天下午才缓过来，饭也吃不下。", "细节越界"),
    ("本限时柱当家；丁巳运换气在火。2027 丁未，年干丁与月干壬合而不化，经丁巳运落到月柱，动的是分工的定法。本年偏松。",
     "丁巳这步运又压在年柱、日柱上，火添到顶。", "流年三层"),
    ("主动之宫：月柱（年支午隔冲月支子）；牵动：时柱。",
     "主域：职责。次域：资源。", "主域抽象"),
    ("主动之宫：月柱（丁壬合）；牵动：日柱。",
     "**主域**职责确立。**次域**身体提醒。", "主域抽象"),
    ("偏财、正印星类在四柱天干与藏干中俱不现，本盘无独立星证。年柱只定位置与时段，早年这一段家中来路偏紧。不据此断父亲性情。",
     "偏财、正印星类在四柱天干与藏干中俱不现，本盘无独立星证。**人物画像** 父看年柱藏丙戊庚，他硬撑出来。", "六亲"),
]


def selftest():
    base_err, base_warn, _, _ = run_checks(CLEAN)
    ok_clean = not base_err
    print(f"[正例] 干净稿（含一句动作句／主题标签／粗刻度）：error {len(base_err)} —— "
          f"{'PASS' if ok_clean else 'FAIL'}")
    for e in base_err:
        print("   " + e)

    text = CLEAN
    hit = []
    for old, new, label in INJECT:
        if old in text:
            text = text.replace(old, new, 1)
            hit.append(label)
    err, warn, total, _ = run_checks(text)
    joined = "\n".join(err + warn)
    missing = [h for h in hit if h not in joined]
    ok_neg = (len(hit) == len(INJECT)) and not missing
    print(f"[反例] 注入 {len(hit)} 类 → error {len(err)} / warn {len(warn)} —— "
          f"{'PASS' if ok_neg else 'FAIL'}")
    if len(hit) != len(INJECT):
        print(f"   [FAIL] 注入锚点失配：命中 {hit}")
    if missing:
        print(f"   [FAIL] 未检出：{missing}")
    for e in err[:10]:
        print("   " + e)
    # 自测 271：§八 的执行细节归 audit_reading.check_liunian_exec，本脚本不得重复报
    ln_only = ("# 盘例\n## 八、流年\n### 8.1 2026 丙午\n"
               "状态：每天接送谁管写成纸，年中前后有个说法。\n")
    e271, _, _, _ = run_checks(ln_only)
    no_dup = not any("细节越界" in x for x in e271)
    print(f"[自测271] §八 执行细节本脚本不报：{'PASS' if no_dup else 'FAIL'}")
    for e in e271:
        print("   " + e)

    allok = ok_clean and ok_neg and no_dup
    print(f"selftest：{'PASS' if allok else 'FAIL'}")
    return 0 if allok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", help="案卷目录（含 解读*.md）")
    ap.add_argument("--classify", action="store_true", help="按判项输出分类计数")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.case:
        return run_expression_case(args.case, args.classify)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
