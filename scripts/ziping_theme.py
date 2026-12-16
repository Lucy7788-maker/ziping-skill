# -*- coding: utf-8 -*-
"""ziping 渲染主题——全 skill 唯一配色来源（v1.5.0 新增）。

背景：主样式在 render_report.py、定盘卡片在 dingpan_card.py，各写一份 hex，
改主题必须两处同步，曾漏改一次（定盘卡片仍是暖红棕）。
现抽成本模块统一管理：
  · PALETTE：全部共享色 token。五行五色（木青/火赤/土黄/金灰/水蓝）是命理
    语义色，不进主题——分别留在两文件的 .wx-* / var(--huo) 里。
  · apply(css)：把 CSS 里的 @@token@@ 占位替换成 PALETTE 实值。
    用占位符而非 f-string，是因为主 CSS 是普通字符串（含大量大括号，
    不能转 f-string），占位符对两种嵌入方式都透明。

用法（两个渲染件一致，模板串内写 @@token@@ 占位）：
  render_report.py   CSS  = ziping_theme.apply(CSS_模板串)
  dingpan_card.py    return ziping_theme.apply(卡片_f串)

改配色只改 PALETTE，正文与定盘卡自动同步。
"""

PALETTE = {
    # 苹果风：白底、透明、圆角、轻阴影
    "page_bg":   "#ffffff",
    "ink":       "#1d1d1f",
    "head_ink":  "#1d1d1f",
    "head_rule": "#e5e5ea",
    "h2_ink":    "#1d1d1f",
    "h2_bar":    "#e5e5ea",
    "h2_tint":   "#ffffff",
    "h3_ink":    "#1d1d1f",
    "h3_dot":    "#d2d2d7",
    "h4_ink":    "#6e6e73",
    "h4_bar":    "#e5e5ea",
    "strong":    "#1d1d1f",
    "slot_ink":  "#6e6e73",
    "slot_bar":  "#e5e5ea",
    "muted":     "#8e8e93",
    # 引用块
    "quote_bg":  "rgba(245,245,247,.82)",
    "quote_bar": "#d2d2d7",
    "quote_ink": "#6e6e73",
    # 表格与细线
    "hairline":  "#e5e5ea",
    "th_bg":     "rgba(245,245,247,.9)",
    "th_ink":    "#1d1d1f",
    "zebra":     "rgba(250,250,252,.9)",
    "td_ink":    "#1d1d1f",
    "tint":      "rgba(245,245,247,.9)",
    "shadow":    "rgba(0,0,0,.04)",
    "shadow_hi": "rgba(0,0,0,.06)",
    # 徽章
    "chip":      "#0071e3",
}


def apply(css: str) -> str:
    """把 @@token@@ 占位替换为 PALETTE 实值；未知占位原样保留（便于发现拼错）。"""
    for k, v in PALETTE.items():
        css = css.replace(f"@@{k}@@", v)
    return css
