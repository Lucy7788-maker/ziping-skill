#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""定盘卡：按用户 2026-11-18 定的版式，把四柱排成一张可嵌入报告的卡片。

版式（照用户截图）：
  四列：年柱 / 月柱 / 命主 / 时柱
  每列：天干＋十神（右上小标）；地支＋藏干十神（右侧竖排）
  四行：空亡（每柱自身旬空）/ 星运（日主在各地支的十二长生）/
        自坐（本柱天干在本柱地支的十二长生）/ 纳音
  脚注：起运 / 司令 / 命宫 / 胎元 / 身宫 / 虚岁
  卡下小注：空亡按每柱自身旬空显示；断法取日柱旬空。

数据一律从 pai_pan 的表算，不手写。用法：
  python3 dingpan_card.py --case ~/ziping-cases/1990女长沙_19900101
  python3 dingpan_card.py --case <dir> --out /tmp/card.html
"""
import argparse
import pathlib
import re
import sys
import ziping_theme

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pai_pan as pp  # noqa: E402

GAN, ZHI = pp.GAN, pp.ZHI
SHISHEN_SAME, SHISHEN_DIFF = pp.SHISHEN_SAME, pp.SHISHEN_DIFF

# 十二长生（长生→养）
CS_NAMES = ["长生", "沐浴", "冠带", "临官", "帝旺", "衰", "病", "死", "墓", "绝", "胎", "养"]
CS_TABLE = {
    "甲": "亥子丑寅卯辰巳午未申酉戌",
    "乙": "午巳辰卯寅丑子亥戌酉申未",
    "丙": "寅卯辰巳午未申酉戌亥子丑",
    "丁": "酉申未午巳辰卯寅丑子亥戌",
    "戊": "寅卯辰巳午未申酉戌亥子丑",
    "己": "酉申未午巳辰卯寅丑子亥戌",
    "庚": "巳午未申酉戌亥子丑寅卯辰",
    "辛": "子亥戌酉申未午巳辰卯寅丑",
    "壬": "申酉戌亥子丑寅卯辰巳午未",
    "癸": "卯寅丑子亥戌酉申未午巳辰",
}
# 节气月序：寅=1…丑=12
MONTH_SEQ = {"寅": 1, "卯": 2, "辰": 3, "巳": 4, "午": 5, "未": 6,
             "申": 7, "酉": 8, "戌": 9, "亥": 10, "子": 11, "丑": 12}
WX_COLOR = {"木": "mu", "火": "huo", "土": "tu", "金": "jin", "水": "shui"}
ZHI_WX = {"子": "水", "丑": "土", "寅": "木", "卯": "木", "辰": "土", "巳": "火",
          "午": "火", "未": "土", "申": "金", "酉": "金", "戌": "土", "亥": "水"}
# 规则 192：盘面颜色一律按“字本身五行”。十神简标随所在天干/藏干五行上色，
# 禁止按十神类别配色（例如“印”在未藏丁，丁属火→dp-huo，不是木绿）。
SS_SHORT = {"比肩": "比", "劫财": "劫", "食神": "食", "伤官": "伤",
            "正财": "财", "偏财": "才", "正官": "官", "七杀": "杀",
            "正印": "印", "偏印": "卩"}


def changsheng(gan, zhi):
    seq = CS_TABLE.get(gan, "")
    if zhi not in seq:
        return ""
    return CS_NAMES[seq.index(zhi)]


def shishen(day_gan, gan):
    i, j = GAN.index(day_gan), GAN.index(gan)
    rel = (j // 2 - i // 2) % 5
    name = SHISHEN_SAME[rel] if (i % 2) == (j % 2) else SHISHEN_DIFF[rel]
    return {"偏官": "七杀"}.get(name, name)


def wuhu_dun(year_gan, zhi):
    """五虎遁：由年干求某支的天干（寅月干起例）。"""
    start = {"甲": "丙", "己": "丙", "乙": "戊", "庚": "戊",
             "丙": "庚", "辛": "庚", "丁": "壬", "壬": "壬",
             "戊": "甲", "癸": "甲"}[year_gan]
    offset = (ZHI.index(zhi) - ZHI.index("寅")) % 12
    return GAN[(GAN.index(start) + offset) % 10]


def ming_gong(year_gan, month_zhi, hour_zhi):
    mseq = MONTH_SEQ[month_zhi]
    hidx = ZHI.index(hour_zhi)
    zhi = ZHI[(4 - mseq - hidx) % 12]
    return wuhu_dun(year_gan, zhi) + zhi


def shen_gong(year_gan, month_zhi, hour_zhi):
    """身宫支＝月支序＋时支序（子=1）；天干五虎遁。照排盘软件口径。"""
    mord = ZHI.index(month_zhi) + 1
    hord = ZHI.index(hour_zhi) + 1
    zhi = ZHI[(mord + hord - 1) % 12]
    return wuhu_dun(year_gan, zhi) + zhi


def tai_yuan(month_gan, month_zhi):
    return GAN[(GAN.index(month_gan) + 1) % 10] + ZHI[(ZHI.index(month_zhi) + 3) % 12]


def kongwang(gan, zhi):
    return pp.kongwang_zhi(gan, zhi)


LN_MONTH = {"正": "正月", "一": "正月", "二": "二月", "三": "三月", "四": "四月",
            "五": "五月", "六": "六月", "七": "七月", "八": "八月", "九": "九月",
            "十": "十月", "十一": "冬月", "十二": "腊月"}


def parse_case(case_dir):
    """从案卷.md 取四柱、性别、阳历、农历、起运、钟表时。"""
    juan = case_dir / "案卷.md"
    text = juan.read_text(encoding="utf-8") if juan.exists() else ""
    m = re.search(r"四柱[：:]\s*([^\n]+)", text)
    gz = re.findall(r"([甲乙丙丁戊己庚辛壬癸])([子丑寅卯辰巳午未申酉戌亥])", m.group(1)) if m else []
    if len(gz) < 4:
        return None
    sex = re.search(r"性别\**\s*[：:]\s*([男女])", text)
    solar = re.search(r"(?:出生数据（阳历）|阳历)[：:]\s*(\d{4})-(\d{2})-(\d{2})", text)
    lunar = re.search(r"(?:出生数据（农历）|农历)[：:]\s*([^\n]+)", text)
    qiyun = (re.search(r"起运[：:]\s*([^\n]+)", text)
             or re.search(r"大运[方向]*[：:]\s*([^\n]+)", text))
    clock = re.search(r"钟表时[：:]\s*(\d{1,2}):(\d{2})", text)
    if not clock:
        clock = re.search(r"阳历[：:]\s*\d{4}-\d{2}-\d{2}\s+(\d{1,2}):(\d{2})", text)
    tsolar = re.search(r"真太阳时[：:]?\s*(\d{1,2}):(\d{2})", text)
    gen = re.search(r"生成日[：:]\s*(\d{4})", text)
    return {
        "pillars": [(g, z) for g, z in gz[:4]],
        "sex": sex.group(1) if sex else "",
        "solar": (int(solar.group(1)), int(solar.group(2)), int(solar.group(3))) if solar else None,
        "lunar": lunar.group(1).strip() if lunar else "",
        "qiyun": re.sub(r"起运$", "", qiyun.group(1).strip()) if qiyun else "",
        "clock": (int(clock.group(1)), int(clock.group(2))) if clock else None,
        "true_solar": (int(tsolar.group(1)), int(tsolar.group(2))) if tsolar else None,
        "gen_year": int(gen.group(1)) if gen else None,
    }


def from_report(md_text):
    """无案卷时，从报告 §一 的四柱表取数据。"""
    rows = re.findall(r"^\|\s*(年|月|日|时)\s*\|[^\n|]*\|\s*([子丑寅卯辰巳午未申酉戌亥])\s*\|",
                      md_text, re.M)
    gz = []
    for role, zhi in rows:
        line = next((ln for ln in md_text.splitlines()
                     if re.match(r"^\|\s*" + role + r"\s*\|", ln)), "")
        m = re.search(r"([甲乙丙丁戊己庚辛壬癸])", line)
        if m:
            gz.append((m.group(1), zhi))
    if len(gz) < 4:
        return None
    sex = re.search(r"性别[：:]\s*([男女])", md_text)
    gen = re.search(r"生成日[：:]\s*(\d{4})", md_text)
    return {"pillars": gz, "sex": sex.group(1) if sex else "",
            "solar": None, "lunar": "", "qiyun": "", "clock": None,
            "gen_year": int(gen.group(1)) if gen else None}


def lunar_month_day(s):
    """「1990年十一月十六」→（冬月, 十六）。"""
    m = re.search(r"年(闰?十[一二]?月|[正一二三四五六七八九]月)([初廿卅]?[一二三四五六七八九十]+)", s or "")
    if not m:
        return "", ""
    mm = {"一月": "正月", "十一月": "冬月", "十二月": "腊月"}.get(m.group(1), m.group(1))
    return mm, m.group(2)


def build(data, md_text=""):
    pillars = data["pillars"]
    gans = [g for g, _ in pillars]
    zhis = [z for _, z in pillars]
    day_gan = gans[2]
    year_gan, month_gan = gans[0], gans[1]
    month_zhi, hour_zhi = zhis[1], zhis[3]
    day_zhi = zhis[2]
    gen_year = data.get("gen_year")
    if not gen_year:
        m = re.search(r"生成日[：:]\s*(\d{4})", md_text)
        gen_year = int(m.group(1)) if m else None
    birth_year = data["solar"][0] if data.get("solar") else None
    lm, ld = lunar_month_day(data.get("lunar", ""))
    return {
        "pillars": pillars,
        "day_gan": day_gan,
        "shishen": [shishen(day_gan, g) for g in gans],
        "canggan": [
            [(g, shishen(day_gan, g), pp.GAN_WUXING[GAN.index(g)] if False else _wx(g))
             for g, _ in pp.CANGGAN.get(z, [])]
            for z in zhis
        ],
        "kongwang": [kongwang(g, z) for g, z in pillars],
        "xingyun": [changsheng(day_gan, z) for z in zhis],
        "zizuo": [changsheng(g, z) for g, z in pillars],
        "nayin": [pp.nayin_of(g + z) for g, z in pillars],
        "minggong": ming_gong(year_gan, month_zhi, hour_zhi),
        "shengong": shen_gong(year_gan, month_zhi, hour_zhi),
        "taiyuan": tai_yuan(month_gan, month_zhi),
        "siling": pp.CANGGAN.get(month_zhi, [("", "")])[0][0] + "水"
        if False else _siling(month_zhi),
        "xu_sui": (gen_year - birth_year + 1) if (gen_year and birth_year) else None,
        "qiyun": data.get("qiyun", ""),
        "solar": data.get("solar"),
        "lunar": data.get("lunar", ""),
        "lunar_month": lm, "lunar_day": ld,
        "clock": data.get("clock"),
        "true_solar": data.get("true_solar"),
        "sex": data.get("sex", ""),
        "hour_zhi": hour_zhi,
    }


def _wx(gan):
    return pp.GAN_WUXING[GAN.index(gan)]


def _siling(month_zhi):
    g = pp.CANGGAN.get(month_zhi, [("", "")])[0][0]
    return g + _wx(g) if g else ""


def _nayin_with_wx(gz):
    return pp.nayin_of(gz)


def render_html(d):
    def wx_span(ch):
        wx = _wx(ch) if ch in GAN else ZHI_WX.get(ch, "")
        return f'<span class="dp-{WX_COLOR[wx]}">{ch}</span>' if wx else ch

    def gan_html(ch, ss, show_ss=True, badge=""):
        # 十神简标按“所在天干”的五行上色，不按十神类别
        tag = (f'<span class="dp-ss dp-{WX_COLOR.get(_wx(ch), "jin")}">{SS_SHORT.get(ss, "")}</span>'
               if show_ss else "")
        return f'<div class="dp-gan">{wx_span(ch)}{tag}{badge}</div>'

    def zhi_html(ch, cg):
        # 藏干十神简标按“该藏干本身”的五行上色，不按十神类别
        stack = "".join(
            f'<i class="dp-{WX_COLOR.get(wx, "jin")}">{SS_SHORT.get(s, "")}</i>'
            for _, s, wx in cg)
        return f'<div class="dp-zhi">{wx_span(ch)}<span class="dp-cg">{stack}</span></div>'

    def head(i):
        if i == 0:
            return f"年柱<span>{d['solar'][0]}年</span>" if d.get("solar") else "年柱"
        if i == 1:
            sub = f"{d['solar'][1]}月" if d.get("solar") else ""
            if d.get("lunar_month"):
                sub = (sub + " · " if sub else "") + d["lunar_month"]
            return f"月柱<span>{sub}</span>" if sub else "月柱"
        if i == 2:
            sub = f"{d['solar'][2]}日" if d.get("solar") else ""
            if d.get("lunar_day"):
                sub = (sub + " · " if sub else "") + d["lunar_day"]
            return f"命主<span>{sub}</span>" if sub else "命主"
        sub = (f"{d['clock'][0]}:{d['clock'][1]:02d} · {d['hour_zhi']}时"
               if d.get("clock") else f"{d['hour_zhi']}时")
        return f"时柱<span>{sub}</span>"

    heads = "".join(f'<div class="dp-head">{head(i)}</div>' for i in range(4))
    cols = []
    for i, (g, z) in enumerate(d["pillars"]):
        badge = (f'<span class="dp-sex">{d["sex"]}</span>'
                 if i == 2 and d.get("sex") else "")
        cols.append(
            f'<div class="dp-col">{gan_html(g, d["shishen"][i], show_ss=(i != 2), badge=badge)}'
            f'{zhi_html(z, d["canggan"][i])}</div>')

    def row(label, vals, alt=False):
        cls = "dp-cell alt" if alt else "dp-cell"
        return (f'<div class="dp-rowlab">{label}</div>'
                + "".join(f'<div class="{cls}">{v}</div>' for v in vals))

    rows = "".join([
        row("空亡", ["".join(k) for k in d["kongwang"]]),
        row("星运", d["xingyun"], alt=True),
        row("自坐", d["zizuo"]),
        row("纳音", d["nayin"], alt=True),
    ])
    foot = " ｜ ".join(x for x in [
        f"起运：{d['qiyun']}" if d.get("qiyun") else "",
        f"真太阳：{d['true_solar'][0]}:{d['true_solar'][1]:02d}"
        if d.get("true_solar") else "",
        f"司令：{d['siling']}" if d.get("siling") else "",
        f"命宫：{d['minggong']}【{_nayin_with_wx(d['minggong'])}】",
        f"胎元：{d['taiyuan']}【{_nayin_with_wx(d['taiyuan'])}】",
        f"身宫：{d['shengong']}【{_nayin_with_wx(d['shengong'])}】",
        f"虚岁：{d['xu_sui']}" if d.get("xu_sui") else "",
    ] if x)
    return ziping_theme.apply(f"""<div class="dp-card">
<style>
@font-face{{font-family:"ZPHei";src:url("file:///System/Library/Fonts/STHeiti%20Medium.ttc") format("truetype");font-weight:100 900;}}
.dp-card{{--huo:#b3261e;--shui:#1f5fa8;--tu:#9a6a00;--jin:#5c6470;--mu:#1f6b45;
  border:1px solid @@hairline@@;border-radius:12px;padding:18px 20px 14px;margin:14px 0 18px;
  background:#ffffff;box-shadow:0 1px 3px @@shadow_hi@@;
  font-family:"ZPHei","Hiragino Sans GB","STHeiti","PingFang SC","Songti SC",serif;}}
.dp-grid{{display:grid;grid-template-columns:4.8em repeat(4,1fr);align-items:stretch;}}
.dp-head{{font-size:13px;color:@@slot_ink@@;letter-spacing:.08em;text-align:center;
  padding:0 0 8px;}}
.dp-head span{{display:block;font-size:11px;color:@@muted@@;letter-spacing:0;margin-top:2px;}}
.dp-col{{text-align:center;padding:0 4px 10px;}}
.dp-gan{{font-size:38px;line-height:1.15;font-weight:600;position:relative;}}
.dp-zhi{{font-size:38px;line-height:1.15;font-weight:600;position:relative;margin-top:2px;}}
.dp-ss{{position:absolute;font-size:12px;font-weight:400;right:12%;top:2px;}}
.dp-cg{{position:absolute;right:10%;top:4px;display:flex;flex-direction:column;
  font-size:11px;line-height:1.35;font-style:normal;}}
.dp-cg i{{font-style:normal;}}
.dp-sex{{position:absolute;right:8%;top:-4px;background:@@chip@@;color:#fff;
  border-radius:10px;font-size:11px;padding:1px 6px;}}
.dp-rowlab{{border:1px solid @@hairline@@;background:@@tint@@;padding:6px 8px;
  text-align:left;color:@@th_ink@@;font-weight:600;font-size:13px;}}
.dp-cell{{border:1px solid @@hairline@@;padding:6px 8px;text-align:center;font-size:13px;}}
.dp-cell.alt{{background:@@zebra@@;}}
.dp-foot{{margin-top:12px;font-size:12.5px;color:@@quote_ink@@;line-height:1.9;}}
.dp-note{{margin-top:6px;font-size:11.5px;color:@@muted@@;}}
.dp-huo{{color:var(--huo);}} .dp-shui{{color:var(--shui);}} .dp-tu{{color:var(--tu);}}
.dp-jin{{color:var(--jin);}} .dp-mu{{color:var(--mu);}}
</style>
<div class="dp-grid"><div></div>{heads}<div></div>{''.join(cols)}{rows}</div>
<div class="dp-foot">{foot}</div>
<div class="dp-note">空亡按每柱自身旬空显示；断法取日柱旬空（{'、'.join(d['kongwang'][2])}）。</div>
</div>""")


def render_text(d):
    """固定文本定盘卡（Markdown 报告 §一 用；不是 Markdown 表格）。
    版式与用户 2026-11-18 截图一致：四列 + 天干/地支/藏干/空亡/星运/自坐/纳音 + 脚注。"""
    def head(i):
        if i == 0:
            return f"年柱 {d['solar'][0]}年" if d.get("solar") else "年柱"
        if i == 1:
            sub = f"{d['solar'][1]}月" if d.get("solar") else ""
            if d.get("lunar_month"):
                sub += f"·{d['lunar_month']}"
            return f"月柱 {sub}".strip()
        if i == 2:
            sub = f"{d['solar'][2]}日" if d.get("solar") else ""
            if d.get("lunar_day"):
                sub += f"·{d['lunar_day']}"
            return f"命主 {sub}".strip()
        if d.get("clock"):
            return f"时柱 {d['clock'][0]}:{d['clock'][1]:02d} · {d['hour_zhi']}时"
        return f"时柱 {d['hour_zhi']}时"

    gans, zhis, cang = [], [], []
    for i, (g, z) in enumerate(d["pillars"]):
        ss = d["sex"] if i == 2 else SS_SHORT.get(d["shishen"][i], "")
        gans.append(f"{g} {ss}".strip())
        zhis.append(z)
        cang.append("".join(g + SS_SHORT.get(s, "") for g, s, _ in d["canggan"][i]))
    rows = [
        ("天干", gans),
        ("地支", zhis),
        ("藏干", cang),
        ("空亡", ["".join(k) for k in d["kongwang"]]),
        ("星运", d["xingyun"]),
        ("自坐", d["zizuo"]),
        ("纳音", d["nayin"]),
    ]
    foot = " ｜ ".join(x for x in [
        f"起运：{d['qiyun']}" if d.get("qiyun") else "",
        f"真太阳：{d['true_solar'][0]}:{d['true_solar'][1]:02d}"
        if d.get("true_solar") else "",
        f"司令：{d['siling']}" if d.get("siling") else "",
        f"命宫：{d['minggong']}【{_nayin_with_wx(d['minggong'])}】",
        f"胎元：{d['taiyuan']}【{_nayin_with_wx(d['taiyuan'])}】",
        f"身宫：{d['shengong']}【{_nayin_with_wx(d['shengong'])}】",
        f"虚岁：{d['xu_sui']}" if d.get("xu_sui") else "",
    ] if x)
    line = " | ".join(head(i) for i in range(4))
    body = "\n".join(f"{lab} {' | '.join(vals)}" for lab, vals in rows)
    note = f"空亡按每柱自身旬空显示；断法取日柱旬空（{'、'.join(d['kongwang'][2])}）。"
    return "\n".join([
        "```",
        line,
        body,
        "<!-- ZP-DINGPAN v11.9 由 dingpan_card.py 生成，勿手写 -->",
        "```",
        foot,
        note,
    ])


def from_case(case_dir, md_text=""):
    data = parse_case(pathlib.Path(case_dir))
    if not data:
        data = from_report(md_text)
    if not data:
        return None
    return render_html(build(data, md_text))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", required=True)
    ap.add_argument("--out", help="输出 HTML 路径（默认打印到 stdout）")
    ap.add_argument("--text", action="store_true", help="输出 Markdown 文本定盘卡（不是 HTML）")
    a = ap.parse_args()
    case = pathlib.Path(a.case).expanduser()
    md = ""
    cands = sorted(case.glob("解读*.md"))
    if cands:
        md = cands[-1].read_text(encoding="utf-8")
    data = parse_case(case)
    if not data:
        data = from_report(md)
    if not data:
        print("[ERROR] 案卷与报告里都取不到四柱", file=sys.stderr)
        return 2
    d = build(data, md)
    if a.text:
        print(render_text(d))
        return 0
    html_cards = render_html(d)
    if a.out:
        pathlib.Path(a.out).write_text(html_cards, encoding="utf-8")
        print(f"定盘卡 → {a.out}")
    else:
        print(html_cards)
    return 0


if __name__ == "__main__":
    sys.exit(main())
