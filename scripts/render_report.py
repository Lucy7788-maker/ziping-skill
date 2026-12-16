#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""render_report.py —— 解读稿 md → HTML → PDF。

设计底线：**只用标准库**。本机没有 pandoc / wkhtmltopdf，也没有 python-markdown 与
weasyprint，且沙箱里 pip 安装必失败（shim 拦 os.mkdir，目录已存在即抛 EEXIST）。
PDF 走浏览器 headless 打印——两份合格案例的 PDF 元数据本来就是 Creator: Mozilla /
Producer: Skia，同一路径。

用法：
  python3 render_report.py --case ~/ziping-cases/1990男长沙_19900101
  python3 render_report.py --case <dir> --md 解读_v3.0.0_九章.md --no-pdf
  python3 render_report.py --file 路径/解读_v3.0.0_九章.md --no-pdf

行为：
  --case  自动挑该目录下版本号最高的 解读*.md（跳过 .bak）
  产物统一命名（规则 208，v11.55）：交付件固定写 <案卷>/ziping--报告.html 与
  ziping--报告.pdf——不用稿件同名产物；每页带「ziping skill」45° 浅灰对角水印，
  PDF title 元数据设为 ziping--报告（Chrome 从 <title> 写入）。
  源稿 解读_v7.3_七章.md 不改名（机检按文件名过滤）。
  已有同名交付件会覆盖（原件请自己留档）
"""
import argparse
import html
import os
import pathlib
import re
import shutil
import subprocess
import sys
import dingpan_card
import ziping_theme

# 样式取自合格案例的内联 CSS，A4 打印已在真机上验证。
# v3.2.0 重做（用户：PDF 样式太丑、缺细节、要有颜色、命盘五行要着色）：
#   · 章标题左侧色条，小节色点，表头斑马纹
#   · 命盘（四柱表／本限表／大运表）干支按五行上色：木青／火赤／土黄／金白／水黑
#   · print-color-adjust: exact，保证打印不被浏览器抽掉底色与字色
# v1.5.0（用户：要清透、高级感；配色两处漏同步）：共享色全部抽到 ziping_theme.PALETTE，
#   本文件只留 @@token@@ 占位；五行五色是命理语义色，不进主题、仍写死在此。
#   改配色只改 PALETTE，正文与定盘卡（dingpan_card）自动同步。
CSS = ziping_theme.apply("""
  @page { size: A4; margin: 18mm 16mm 20mm; }
  * { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  /* 规则 208（v11.55）：45° 浅灰对角水印。fixed 定位使 Chrome 打印时每页重复；
     opacity 0.18 不压阅读。HTML 与 PDF 同源生效。 */
  .zp-wm { position: fixed; top: 42%; left: 50%;
           transform: translate(-50%, -50%) rotate(-45deg);
           font: 700 44px/1 Helvetica, Arial, sans-serif;
           color: rgba(158, 158, 158, 0.18);
           white-space: nowrap; pointer-events: none; z-index: 9999; }
  body { font-family: "PingFang SC", "Songti SC", "Noto Serif CJK SC", serif;
         max-width: 720px; margin: 28px auto; padding: 0 22px;
         line-height: 2.0; color: @@ink@@; font-size: 15px;
         background: @@page_bg@@; }
  /* 打印/PDF 字体：PingFang、Songti 的嵌入许可受限，Chrome 会退成 Type3（部分阅读器打不开）。
     打印时改用可嵌入的 Hiragino Sans GB / STHeiti；屏幕显示仍用 PingFang。 */
  @font-face { font-family: "ZPHei";
               src: url("file:///System/Library/Fonts/STHeiti%20Medium.ttc") format("truetype");
               font-weight: normal; }
  @media print {
    body, table, blockquote, code, pre {
      font-family: "ZPHei", "Hiragino Sans GB", "STHeiti", "PingFang SC", serif;
    }
  }
  /* ── 报告头 ── */
  h1 { font-size: 24px; letter-spacing: .08em; color: @@head_ink@@; margin: 0 0 6px;
       padding-bottom: 12px; border-bottom: 1px solid @@head_rule@@; page-break-after: avoid; }
  h1 + p, h1 + table { margin-top: 10px; }
  /* ── 章标题：左侧细青条＋极浅淡染 ── */
  h2 { font-size: 18px; color: @@h2_ink@@; margin: 36px 0 12px; padding: 7px 0 7px 14px;
       border-left: 3px solid @@h2_bar@@; background: linear-gradient(90deg,@@h2_tint@@ 0%,@@page_bg@@ 75%);
       page-break-after: avoid; }
  /* ── 小节标题：浅色点引导 ── */
  h3 { font-size: 15.5px; color: @@h3_ink@@; margin: 24px 0 8px; padding-left: 15px;
       position: relative; page-break-after: avoid; }
  h3::before { content: ""; position: absolute; left: 2px; top: .72em; width: 5px; height: 5px;
               border-radius: 50%; background: @@h3_dot@@; }
  h4 { font-size: 14px; color: @@h4_ink@@; margin: 16px 0 6px; padding-left: 10px;
       border-left: 2px solid @@h4_bar@@; page-break-after: avoid; }
  blockquote { color: @@quote_ink@@; background: @@quote_bg@@; border-left: 3px solid @@quote_bar@@;
               padding: 10px 14px; margin: 14px 0; font-size: 13.5px; border-radius: 0 4px 4px 0; }
  /* ── 表格：浅底深字＋细线，清透无重块 ── */
  table { border-collapse: collapse; width: 100%; margin: 14px 0; font-size: 13.5px;
          page-break-inside: auto; box-shadow: 0 1px 2px @@shadow@@; }
  th, td { border: 1px solid @@hairline@@; padding: 7px 10px; text-align: left; vertical-align: top; }
  th { background: @@th_bg@@; color: @@th_ink@@; font-weight: 600; letter-spacing: .05em; }
  tbody tr:nth-child(even) { background: @@zebra@@; }
  tbody tr:nth-child(odd) { background: #ffffff; }
  td:first-child { font-weight: 600; color: @@td_ink@@; }
  tr { page-break-inside: avoid; }
  p { margin: 8px 0; page-break-inside: avoid; }
  p.slot { font-weight: 800; color: #1d1d1f; font-size: 15.5px; line-height: 1.8;
           margin: 10px 0 10px; padding-left: 10px; border-left: 3px solid #0071e3;
           page-break-after: avoid; }
  p.reader-note { font-weight: 800; color: #1d1d1f; font-size: 14.5px; letter-spacing: 0;
                  margin: 14px 0 4px; padding: 10px 12px; background: #f5f5f7;
                  border-radius: 8px; }
  ul, ol { padding-left: 1.4em; }
  li { margin: 4px 0; page-break-inside: avoid; }
  strong { color: @@strong@@; font-weight: 700; -webkit-text-stroke: 0.35px currentColor; }
  code { background: @@tint@@; padding: 0 4px; border-radius: 3px; font-size: 13px; }
  hr { border: 0; border-top: 1px solid @@hairline@@; margin: 22px 0; }
  /* ── 五行字色（命盘干支按五行；语义色，不进 ziping_theme）── */
  .wx-mu  { color: #1f6b45; }   /* 木 青 */
  .wx-huo { color: #b3261e; }   /* 火 赤 */
  .wx-tu  { color: #9a6a00; }   /* 土 黄 */
  .wx-jin { color: #5c6470; }   /* 金 白（纸白难显，取银灰）*/
  .wx-shui{ color: #1b4a75; }   /* 水 黑（取黛蓝，纯黑与正文混）*/
  .wx-gan { font-weight: 600; }
  .wx-zhi { }
  /* ── 高端阅读版式（v11.29）：暖白纸感、宋体标题、金铜细线 ── */
  body { font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Hiragino Sans GB", sans-serif;
         max-width: 760px; margin: 0 auto; padding: 54px 34px 70px; line-height: 2.05;
         color: #24231f; background: #fdfcf8; font-size: 15.5px; }
  h1 { font-family: "Songti SC", "STSong", "Noto Serif CJK SC", serif;
       font-size: 38px; font-weight: 700; letter-spacing: .02em; color: #171612;
       border: none; padding: 0 0 8px; margin: 0 0 6px; line-height: 1.25; }
  h1::before { content: "ZIPING · PRIVATE READING"; display: block;
       font-family: -apple-system, "PingFang SC", sans-serif; font-size: 10.5px;
       font-weight: 600; letter-spacing: .28em; color: #9a7a45; margin-bottom: 14px; }
  h1::after { content: "八字全盘 · 传统命理参考"; display: block;
       font-family: "Songti SC", "STSong", serif; font-size: 14px; font-weight: 400;
       letter-spacing: .14em; color: #8b8375; margin-top: 10px; }
  h1 + blockquote { background: #f4efe4; border: 1px solid #e8dfcd; border-radius: 18px;
       padding: 20px 24px; margin: 26px 0 8px; color: #57534a; font-size: 13px;
       line-height: 2.0; box-shadow: 0 10px 30px rgba(80, 60, 20, .05); }
  h1 + blockquote strong { color: #24231f; }
  h2 { font-family: "Songti SC", "STSong", "Noto Serif CJK SC", serif;
       font-size: 27px; font-weight: 700; color: #171612; margin: 58px 0 18px;
       padding: 24px 0 0; border: none; border-top: 1px solid #d9cfbd;
       background: none; letter-spacing: .04em; }
  h3 { font-size: 18px; font-weight: 700; color: #24231f; margin: 34px 0 12px;
       padding: 0 0 0 12px; border-left: 3px solid #b08b52; line-height: 1.5; }
  h3::before { display: none; }
  h4 { font-size: 14px; color: #7d7669; border: none; padding: 0; letter-spacing: .06em; }
  p { margin: 12px 0; page-break-inside: avoid; }
  p.slot { font-weight: 700; color: #171612; font-size: 17px; line-height: 1.9;
       margin: 18px 0 16px; padding: 14px 18px 14px 20px;
       border-left: 4px solid #b08b52; background: #f8f4ea; border-radius: 4px 12px 12px 4px;
       page-break-after: avoid; }
  p.reader-note { font-weight: 700; color: #3a3428; font-size: 14px; letter-spacing: .02em;
       margin: 20px 0 8px; padding: 12px 16px; background: #f4efe4;
       border: 1px solid #e8dfcd; border-radius: 10px; }
  blockquote { background: #f6f3ec; border: none; border-left: 2px solid #d9cfbd;
       border-radius: 0 10px 10px 0; padding: 12px 16px; margin: 18px 0;
       color: #726b5e; font-size: 12.8px; line-height: 1.9; }
  table { border: 1px solid #e6ddcd; border-radius: 14px; overflow: hidden;
       box-shadow: 0 4px 18px rgba(80, 60, 20, .05); border-collapse: separate; border-spacing: 0; }
  th, td { border: none; border-bottom: 1px solid #eee7da; padding: 10px 13px; }
  th { background: #f4efe4; color: #24231f; font-weight: 600; letter-spacing: .04em; }
  tbody tr:nth-child(even) { background: #fbf8f2; }
  tbody tr:nth-child(odd) { background: #ffffff; }
  td:first-child { color: #24231f; font-weight: 600; }
  strong { color: #171612; font-weight: 700; -webkit-text-stroke: .2px currentColor; }
  hr { border: 0; border-top: 1px solid #ddd3c1; margin: 32px 0; }
  code { background: #f4efe4; border-radius: 6px; padding: 1px 5px; }
  ul, ol { padding-left: 1.45em; }
  li { margin: 6px 0; page-break-inside: avoid; }
  li::marker { color: #b08b52; }
  @media print {
    body { background: #fdfcf8; padding: 0 6mm; max-width: none; }
    h2 { page-break-after: avoid; }
  }
""")

# ── 干支五行映射（着色用；与 pai_pan.py 同一张表）──
GAN_WX = {"甲": "mu", "乙": "mu", "丙": "huo", "丁": "huo", "戊": "tu",
          "己": "tu", "庚": "jin", "辛": "jin", "壬": "shui", "癸": "shui"}
ZHI_WX = {"寅": "mu", "卯": "mu", "巳": "huo", "午": "huo",
          "辰": "tu", "戌": "tu", "丑": "tu", "未": "tu",
          "申": "jin", "酉": "jin", "亥": "shui", "子": "shui"}
WX_WORD = {"木": "mu", "火": "huo", "土": "tu", "金": "jin", "水": "shui"}

# 保护词：单字地支落在常用词里，不能染色（孩子／中午／未来／申请…）
PROTECT_WORDS = ["孩子", "房子", "桌子", "日子", "位子", "影子", "句子", "刀子", "一下子",
                 "中午", "下午", "上午", "未来", "申请", "仔细", "早就", "晚上", "半夜",
                 "儿子", "女子", "男子", "妻子", "身子", "脑子", "院子", "样子", "面子",
                 "金子", "银子", "木土", "水泥", "火车", "冷静", "热水", "土地", "金色"]

GAN_CHARS = "甲乙丙丁戊己庚辛壬癸"
ZHI_CHARS = "子丑寅卯辰巳午未申酉戌亥"
TAG_SPLIT_RE = re.compile(r"(<[^>]+>)")


PROTECT_RE = re.compile("|".join(sorted((re.escape(w) for w in PROTECT_WORDS),
                                         key=len, reverse=True)))
PH_RE = re.compile("\x00(\\d+)\x00")


def _tint_plain(seg, mode):
    """一段不含保护词的纯文本：逐字上色。"""
    out, i = [], 0
    while i < len(seg):
        ch = seg[i]
        nxt = seg[i + 1] if i + 1 < len(seg) else ""
        if ch in GAN_CHARS:
            if mode == "text":
                if nxt and nxt in ZHI_CHARS:         # 正文只认「干＋支」两字组（空串须排除："" in str 恒真）
                    out.append(f'<span class="wx-gan wx-{GAN_WX[ch]}">{ch}</span>')
                    out.append(f'<span class="wx-zhi wx-{ZHI_WX[nxt]}">{nxt}</span>')
                    i += 2
                    continue
                out.append(ch)
            else:
                out.append(f'<span class="wx-gan wx-{GAN_WX[ch]}">{ch}</span>')
            i += 1
            continue
        if ch in ZHI_CHARS:
            out.append(ch if mode == "text"
                       else f'<span class="wx-zhi wx-{ZHI_WX[ch]}">{ch}</span>')
            i += 1
            continue
        if ch in WX_WORD and mode != "text":
            out.append(f'<span class="wx-{WX_WORD[ch]}">{ch}</span>')
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _tint_segment(seg, mode):
    """给一段纯文本里的干支／五行上色。

    mode="table" 表格：干支单字与五行单字都染（命盘表就该满色）
    mode="title" 标题：干支单字与五行单字都染（标题短，安全）
    mode="text"  正文：只染「干＋支」两字组，避免把「月支子」「火气」染花
    常用词（孩子／中午／未来／金子…）先占位保护，染完原样还原，不带色。
    """
    if not seg:
        return seg
    slots = []

    def _ph(m):
        slots.append(m.group(0))
        return "\x00%d\x00" % (len(slots) - 1)

    guarded = PROTECT_RE.sub(_ph, seg)
    pieces, last = [], 0
    for m in PH_RE.finditer(guarded):
        pieces.append(_tint_plain(guarded[last:m.start()], mode))
        pieces.append(slots[int(m.group(1))])
        last = m.end()
    pieces.append(_tint_plain(guarded[last:], mode))
    return "".join(pieces)


def tint(text, mode="text"):
    """在已转成 HTML 的行内文本上着色：只处理标签外的文本段，不碰标签。"""
    parts = TAG_SPLIT_RE.split(text)
    for k, p in enumerate(parts):
        if p.startswith("<") and p.endswith(">"):
            continue
        parts[k] = _tint_segment(p, mode)
    return "".join(parts)

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]

ORDERED_RE = re.compile(r"^(\d+)\.\s+(.*)$")
BULLET_RE = re.compile(r"^[-*]\s+(.*)$")
TABLE_SEP_RE = re.compile(r"^\|[\s:\-|]+\|$")


def inline(text):
    """行内：转义 → 加粗 → 行内码 → 全角空格保留。"""
    out = html.escape(text, quote=False)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    return out


def split_row(line):
    cells = line.strip().strip("|").split("|")
    return [c.strip() for c in cells]


def convert(md_text, card_html=None):
    """极简 markdown → HTML。覆盖报告实际用到的语法，不做通用解析。"""
    lines = md_text.replace("\r\n", "\n").split("\n")
    out, i, n = [], 0, len(lines)

    def flush_list(tag, items):
        if items:
            out.append(f"<{tag}>")
            for it in items:
                out.append(f"  <li>{tint(inline(it))}</li>")
            out.append(f"</{tag}>")

    while i < n:
        raw = lines[i]
        line = raw.rstrip()
        s = line.strip()

        if not s:
            i += 1
            continue

        if s == "@@DINGPAN@@" and card_html:
            out.append(card_html)
            i += 1
            continue

        # 分隔线
        if re.fullmatch(r"-{3,}|\*{3,}", s):
            out.append("<hr>")
            i += 1
            continue

        # 标题
        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{tint(inline(m.group(2)), 'title')}</h{lvl}>")
            i += 1
            continue

        # 表格：当前行以 | 开头且下一行是分隔行
        if s.startswith("|") and i + 1 < n and TABLE_SEP_RE.match(lines[i + 1].strip()):
            header = split_row(s)
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            out.append("<table>")
            out.append("  <thead><tr>"
                       + "".join(f"<th>{tint(inline(c), 'title')}</th>" for c in header)
                       + "</tr></thead>")
            out.append("  <tbody>")
            for r in rows:
                out.append("    <tr>"
                           + "".join(f"<td>{tint(inline(c), 'table')}</td>" for c in r)
                           + "</tr>")
            out.append("  </tbody>")
            out.append("</table>")
            continue

        # 引用块：连续 > 行合并
        if s.startswith(">"):
            buf = []
            while i < n and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip().lstrip(">").strip())
                i += 1
            body = "<br>".join(tint(inline(x)) for x in buf if x)
            if body:
                out.append(f"<blockquote>{body}</blockquote>")
            continue

        # 有序列表
        if ORDERED_RE.match(s):
            items = []
            while i < n:
                mm = ORDERED_RE.match(lines[i].strip())
                if not mm:
                    break
                items.append(mm.group(2))
                i += 1
            flush_list("ol", items)
            continue

        # 无序列表
        if BULLET_RE.match(s):
            items = []
            while i < n:
                mm = BULLET_RE.match(lines[i].strip())
                if not mm:
                    break
                items.append(mm.group(1))
                i += 1
            flush_list("ul", items)
            continue

        # 普通段落：连续非空行合并
        buf = []
        while i < n:
            t = lines[i].strip()
            if (not t or t.startswith("#") or t.startswith("|") or t.startswith(">")
                    or ORDERED_RE.match(t) or BULLET_RE.match(t)
                    or re.fullmatch(r"-{3,}", t)):
                break
            buf.append(t)
            i += 1
        if buf:
            only = "".join(buf)
            lbl = re.fullmatch(r"\*\*(.+?)\*\*", only.strip())
            if lbl and len(buf) == 1:
                content = lbl.group(1)
                cls = "reader-note" if content.startswith("所有看不懂之处") else "slot"
                out.append(f'<p class="{cls}">{inline(content)}</p>')
            else:
                out.append("<p>" + "<br>".join(tint(inline(x)) for x in buf) + "</p>")

    return "\n".join(out)


def inject_card(md_text):
    """把 §一 的定盘卡换成图形卡占位符（md 原稿不动，审计不受影响）。
    v11.5：先认固定文本卡（``` 代码块），旧稿的四柱表仍兼容。"""
    m = re.search(r"(^##\s*一、定盘\s*$)(.*?)(?=^##\s)", md_text, re.M | re.S)
    if not m:
        return md_text
    body = m.group(2)
    new_body, n = re.subn(r"```[^\n]*\n.*?```", "\n@@DINGPAN@@", body, count=1, flags=re.S)
    if n:
        # v11.7：固定文本卡的脚注在代码块外，图卡已含同样内容，渲染前去掉重复行
        keep = []
        for ln in new_body.splitlines():
            t = ln.strip()
            if t.startswith("起运：") or t.startswith("空亡按每柱自身旬空显示") or "ZP-DINGPAN" in t:
                continue
            keep.append(ln)
        new_body = "\n".join(keep)
        return md_text[:m.start(2)] + new_body + md_text[m.end(2):]
    lines, out, replaced = body.splitlines(), [], False
    for ln in lines:
        if ln.strip().startswith("|"):
            if not replaced:
                out.append("\n@@DINGPAN@@")
                replaced = True
            continue
        out.append(ln)
    if not replaced:
        return md_text
    return md_text[:m.start(2)] + "\n".join(out) + md_text[m.end(2):]


def build_html(title, body):
    return (
        "<!DOCTYPE html>\n<html lang=\"zh-CN\">\n<head>\n<meta charset=\"utf-8\">\n"
        f"<title>{html.escape(title)}</title>\n<style>{CSS}</style>\n</head>\n<body>\n"
        "<div class=\"zp-wm\">ziping skill</div>\n"
        f"{body}\n</body>\n</html>\n"
    )


def pick_md(case_dir, explicit=None):
    if explicit:
        p = pathlib.Path(explicit)
        return p if p.is_absolute() else case_dir / p
    cands = [p for p in case_dir.glob("解读*.md") if ".bak" not in p.name]
    if not cands:
        return None

    def ver(p):
        # v1.5.0：允许无点版本号（解读_v10_…），与 audit 的 _ver_key 口径一致。
        # 旧正则 (?:\.\d+)+ 会把 v10 解析成 (0,)，导致默认渲染错选旧版 v7.3。
        m = re.search(r"_v(\d+(?:\.\d+)*)_", p.name)
        return tuple(int(x) for x in m.group(1).split(".")) if m else (0,)

    return sorted(cands, key=ver)[-1]


def find_chrome():
    for c in CHROME_CANDIDATES:
        if pathlib.Path(c).exists():
            return c
    return shutil.which("google-chrome") or shutil.which("chrome")


def to_pdf(chrome, html_path, pdf_path):
    cmd = [chrome, "--headless", "--disable-gpu", "--no-sandbox",
           "--no-pdf-header-footer",
           f"--print-to-pdf={pdf_path}", html_path.as_uri()]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if not pdf_path.exists():
        print("  PDF 失败：", (r.stderr or r.stdout)[-400:])
        return False
    # Chrome 写出的 PDF 会带 com.apple.quarantine，双击时被 Gatekeeper 拦下（“无法打开”）。
    try:
        os.removexattr(pdf_path, "com.apple.quarantine")
    except (OSError, AttributeError):
        pass
    return True


def _audit_report(case_dir):
    """v11.7：渲染前强制跑 audit_reading.py --case；未过 0 error 拒绝渲染。"""
    script = pathlib.Path(__file__).resolve().parent / "audit_reading.py"
    if not (case_dir / "案卷.md").exists():
        return False, "[FATAL] 缺 案卷.md——报告模式必须先建案卷（规则 175／176）"
    parts = []
    r = subprocess.run([sys.executable, str(script), "--case", str(case_dir)],
                       capture_output=True, text=True)
    out = (r.stdout or "") + (r.stderr or "")
    parts.append(out)
    if r.returncode != 0 or "0 error" not in out:
        return False, "\n".join(parts)[-2400:]
    expr = pathlib.Path(__file__).resolve().parent / "check_expression.py"
    if expr.exists():
        r2 = subprocess.run([sys.executable, str(expr), "--case", str(case_dir)],
                            capture_output=True, text=True)
        out2 = (r2.stdout or "") + (r2.stderr or "")
        parts.append(out2)
        if r2.returncode != 0 or "error 0" not in out2:
            return False, "\n".join(parts)[-2400:]
    return True, "\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case", help="案件目录（自动挑版本最高的 解读*.md）")
    ap.add_argument("--md", help="指定 md 文件名（需配合 --case）")
    ap.add_argument("--file", help="直接指定 md 路径")
    ap.add_argument("--no-pdf", action="store_true", help="只出 HTML")
    a = ap.parse_args()

    if a.file:
        md = pathlib.Path(a.file).expanduser().resolve()
        case_dir = md.parent
    elif a.case:
        case_dir = pathlib.Path(a.case).expanduser().resolve()
        md = pick_md(case_dir, a.md)
    else:
        ap.error("给 --case 或 --file 之一")
        return 2

    if not md or not md.exists():
        print(f"[FATAL] 找不到解读稿：{md}")
        return 1

    # v11.7：定盘卡必须由 dingpan_card.py --text 生成（卡内有 ZP-DINGPAN 标记）
    if "ZP-DINGPAN" not in md.read_text(encoding="utf-8"):
        print("[FATAL] §一 定盘卡不是 dingpan_card.py 生成的（缺 ZP-DINGPAN 标记）。")
        print("  先跑：python3 scripts/dingpan_card.py --case <案卷> --text，整段替换 §一 的卡与脚注。")
        return 2

    ok, audit_out = _audit_report(case_dir)
    if not ok:
        print("[FATAL] 报告未过 ziping 机检，拒绝渲染。")
        print("  先按 templates/解读报告.md 改写成 解读_v7.3_七章.md，再跑：")
        print(f"  python3 {pathlib.Path(__file__).resolve().parent / 'audit_reading.py'} --case {case_dir}")
        print(f"  python3 {pathlib.Path(__file__).resolve().parent / 'check_expression.py'} --case {case_dir}")
        print(audit_out)
        return 2

    text = md.read_text(encoding="utf-8")

    card = dingpan_card.from_case(case_dir, text)
    body = convert(inject_card(text) if card else text, card)
    # 规则 208（v11.55）：交付件统一命名 ziping--报告；<title> 同步（Chrome 打印时
    # 把 <title> 写进 PDF 元数据 Title）。页面可见标题仍是正文 H1，不受影响。
    html_path = case_dir / "ziping--报告.html"
    html_path.write_text(build_html("ziping--报告", body), encoding="utf-8")
    print(f"  HTML  {html_path}  ({html_path.stat().st_size} bytes)")

    # v1.5.0：渲染成功后自动归档——案卷根目录里版本号低于本次渲染版本的
    # 解读三件（md/html/pdf）移入 归档/ 子目录，当前版本三件留在根目录。
    def _vnum(s):
        m = re.search(r"_v(\d+(?:\.\d+)*)_", s)
        return tuple(int(x) for x in m.group(1).split(".")) if m else (0,)

    my_v = _vnum(md.name)
    old_files = [p for p in case_dir.glob("解读*")
                 if p.suffix in (".md", ".html", ".pdf") and _vnum(p.name) < my_v]
    if old_files:
        arch = case_dir / "归档"
        arch.mkdir(exist_ok=True)
        for p in old_files:
            p.rename(arch / p.name)
        print(f"  归档  {len(old_files)} 件旧版 → {arch}")

    if a.no_pdf:
        return 0

    chrome = find_chrome()
    if not chrome:
        print("  跳过 PDF：未找到 Chrome/Edge/Chromium")
        return 0
    pdf_path = case_dir / "ziping--报告.pdf"
    if to_pdf(chrome, html_path, pdf_path):
        print(f"  PDF   {pdf_path}  ({pdf_path.stat().st_size} bytes)")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
