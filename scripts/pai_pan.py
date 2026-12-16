#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""四柱八字排盘（零第三方依赖，仅标准库）。

时区一律按北京时间 UTC+8，不用本机本地时区。
节气用太阳视黄经定气（立春=315°），农历用定气定朔
（冬至所在月为十一月，无中气之月为闰月）。

算法锚点（供 QA 对照）
---------------------
1. 日柱：公历儒略日（JDN）→ 六十甲子。
   锚点：1990-05-15 = 庚辰（序号 16：庚=6，辰=4）。
   公式：gz_index = (JDN + 49) % 60。
   日界按早晚子时：23:00 前用当日日柱；23:00 起（含）用次日日柱。

2. 年柱：以该年立春的精确时刻分界，不是正月初一，也不是 2 月 4 日零点。
   年份干支：(year - 4) % 60（1984=甲子）；若时刻 < 该年立春，用 year-1。
   锚点：1990-02-03 10:00 年柱必须是己巳，不是庚午。

3. 月柱：以十二「节」（不是中气）时刻分界：
   立春寅、惊蛰卯、清明辰、立夏巳、芒种午、小暑未、
   立秋申、白露酉、寒露戌、立冬亥、大雪子、小寒丑。
   天干：年上起月。甲己丙作首、乙庚戊为头、丙辛庚上、丁壬壬寅、戊癸甲寅。
   锚点：1990-05-15（立夏后、芒种前）= 辛巳月。

4. 时柱：子 23:00-01:00，丑 01-03，寅 03-05，卯 05-07，辰 07-09，巳 09-11，
   午 11-13，未 13-15，申 15-17，酉 17-19，戌 19-21，亥 21-23。
   五鼠遁元：甲己甲子、乙庚丙子、丙辛戊子、丁壬庚子、戊癸壬子。
   锚点：庚日午时 = 壬午。

5. 十神 / 藏干：与 references/basics.md 同一张表，以日干为基准。
   日干那一格十神为「—」。

6. 大运：年干甲丙戊庚壬为阳年；乙丁己辛癸为阴年。
   阳年男/阴年女顺排；阴年男/阳年女逆排。
   从月柱的下一柱（顺）或上一柱（逆）开始，不要把月柱本身当作第一步大运。
   起运年龄 = 出生日到最近「节」的天数 ÷ 3（顺数下一节，逆数上一节）。
   余 1 天 ≈ 4 个月，余 2 天 ≈ 8 个月。起运前用月柱作小运。
   锚点：1990-05-15 男（阳年）必须顺排。
   公历起讫的月份取「整月数 + 1」而非 round()：小数年 2009.768 对应 10 月，
   round(9.216)=9 会整体早一月。锚点：某示例日期 + 8岁8个月 = 2009-10-07 → 2009.10。

7. 节气时刻：1891–2100 用核验节气表（寿星天文历口径，calendar_table.py），
   范围外回退太阳视黄经推算（Meeus 简式）。立春=黄经 315°。
   禁止写死「立春大约 2 月 3-5 日」。

8. 农历：核验年表（1891–2100，寿星天文历口径，见 calendar_table.py）。
   年表含正月初一公历日、闰月号、各月天数；范围外不推算、直接报错。
   非闰月锚点：1990 农历四月廿一 = 1990-05-15。

9. 神煞：与 references/shensha.md 同一张表。只输出命局命中的条目；
   时柱未知则不参与。

真太阳时：给 --place（内置城市经度表）或 --lon 即真算，不猜。
  校正量 = 经度差 + 均时差 − 夏令时
    经度差 = (lon - 120) × 4 分钟
    均时差 = NOAA 近似式，误差约 ±0.5 分钟
    夏令时 = 1986–1991 中国夏令时，生效则钟表时扣 60 分钟
  四柱一律以真太阳时定，钟表时只作展示；未给经度者标「未校正，不得定盘」。
  真太阳时与钟表时落入不同时辰者，报告并列两侧时柱，标「须确认后定盘」。
"""

import argparse
import math
import re
import sys
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache

try:
    from calendar_table import LUNAR_YEAR_TABLE, TERM_ORDER, TERM_TABLE
except ImportError:  # 表文件缺失时：农历报超范围，节气回退天文推算
    LUNAR_YEAR_TABLE = {}
    TERM_ORDER = ()
    TERM_TABLE = {}

# ---------------------------------------------------------------------------
# 常量
# ---------------------------------------------------------------------------

BJ = timezone(timedelta(hours=8))
J2000 = 2451545.0
UNIX_JD = 2440587.5  # 1970-01-01 00:00 UTC

GAN = "甲乙丙丁戊己庚辛壬癸"
ZHI = "子丑寅卯辰巳午未申酉戌亥"
GAN_WUXING = "木木火火土土金金水水"
ZHI_LIST = list(ZHI)
SHICHEN_SET = set(ZHI_LIST)

# 十二节：黄经、名称、月支下标（寅=2 … 丑=1）
JIE_DEFS = (
    (315, "立春", 2),
    (345, "惊蛰", 3),
    (15, "清明", 4),
    (45, "立夏", 5),
    (75, "芒种", 6),
    (105, "小暑", 7),
    (135, "立秋", 8),
    (165, "白露", 9),
    (195, "寒露", 10),
    (225, "立冬", 11),
    (255, "大雪", 0),
    (285, "小寒", 1),
)
JIE_LONGS = tuple(item[0] for item in JIE_DEFS)

# 年上起月：寅月天干。甲己丙、乙庚戊、丙辛庚、丁壬壬、戊癸甲
YUE_GAN_YIN = {
    0: 2,
    5: 2,
    1: 4,
    6: 4,
    2: 6,
    7: 6,
    3: 8,
    8: 8,
    4: 0,
    9: 0,
}

# 五鼠遁元：日干 -> 子时天干
ZI_SHI_GAN = {
    0: 0,
    5: 0,
    1: 2,
    6: 2,
    2: 4,
    7: 4,
    3: 6,
    8: 6,
    4: 8,
    9: 8,
}

# 地支藏干：与 references/basics.md 地支藏干表同一张表（本气、中气、余气，次序不可换）
CANGGAN = {
    "子": [("癸", "水")],
    "丑": [("己", "土"), ("癸", "水"), ("辛", "金")],
    "寅": [("甲", "木"), ("丙", "火"), ("戊", "土")],
    "卯": [("乙", "木")],
    "辰": [("戊", "土"), ("乙", "木"), ("癸", "水")],
    "巳": [("丙", "火"), ("戊", "土"), ("庚", "金")],
    "午": [("丁", "火"), ("己", "土")],
    "未": [("己", "土"), ("丁", "火"), ("乙", "木")],
    "申": [("庚", "金"), ("壬", "水"), ("戊", "土")],
    "酉": [("辛", "金")],
    "戌": [("戊", "土"), ("辛", "金"), ("丁", "火")],
    "亥": [("壬", "水"), ("甲", "木")],
}

# 十神：rel = (他干五行 - 日干五行) % 5
# 0 同我 / 1 我生 / 2 我克 / 3 克我 / 4 生我
SHISHEN_SAME = ("比肩", "食神", "偏财", "偏官", "偏印")
SHISHEN_DIFF = ("劫财", "伤官", "正财", "正官", "正印")

# 神煞：与 references/shensha.md 同一张表
TIANYI = {
    "甲": ("丑", "未"),
    "戊": ("丑", "未"),
    "乙": ("子", "申"),
    "己": ("子", "申"),
    "丙": ("亥", "酉"),
    "丁": ("亥", "酉"),
    "壬": ("卯", "巳"),
    "癸": ("卯", "巳"),
    "庚": ("丑", "未", "寅", "午"),
    "辛": ("寅", "午"),
}
# 天德：("gan", 干) 查天干；("zhi", 支) 查地支
TIANDE = {
    "寅": ("gan", "丁"),
    "卯": ("zhi", "申"),
    "辰": ("gan", "壬"),
    "巳": ("gan", "辛"),
    "午": ("zhi", "亥"),
    "未": ("gan", "甲"),
    "申": ("gan", "癸"),
    "酉": ("zhi", "寅"),
    "戌": ("gan", "丙"),
    "亥": ("gan", "乙"),
    "子": ("gan", "己"),
    "丑": ("gan", "庚"),
}
YUEDE = {
    "寅": "丙",
    "午": "丙",
    "戌": "丙",
    "申": "壬",
    "子": "壬",
    "辰": "壬",
    "亥": "甲",
    "卯": "甲",
    "未": "甲",
    "巳": "庚",
    "酉": "庚",
    "丑": "庚",
}
WENCHANG = {
    "甲": "巳",
    "乙": "午",
    "丙": "申",
    "丁": "酉",
    "戊": "申",
    "己": "酉",
    "庚": "亥",
    "辛": "子",
    "壬": "寅",
    "癸": "卯",
}
XUETANG = {
    "甲": "亥",
    "乙": "午",
    "丙": "寅",
    "丁": "酉",
    "戊": "寅",
    "己": "酉",
    "庚": "巳",
    "辛": "子",
    "壬": "申",
    "癸": "卯",
}
CIGUAN = {
    "甲": "寅",
    "乙": "卯",
    "丙": "巳",
    "丁": "午",
    "戊": "巳",
    "己": "午",
    "庚": "申",
    "辛": "酉",
    "壬": "亥",
    "癸": "子",
}
SANHE = {
    "寅": "火",
    "午": "火",
    "戌": "火",
    "申": "水",
    "子": "水",
    "辰": "水",
    "巳": "金",
    "酉": "金",
    "丑": "金",
    "亥": "木",
    "卯": "木",
    "未": "木",
}
JIANGXING = {"火": "午", "水": "子", "金": "酉", "木": "卯"}
HUAGAI = {"火": "戌", "水": "辰", "金": "丑", "木": "未"}
YIMA = {"火": "申", "水": "寅", "金": "亥", "木": "巳"}
JIESHA = {"水": "巳", "火": "亥", "金": "寅", "木": "申"}
ZAISHA = {"水": "午", "火": "子", "金": "卯", "木": "酉"}
WANGSHEN = {"水": "亥", "火": "巳", "金": "申", "木": "寅"}
TAOHUA = {"火": "卯", "水": "酉", "金": "午", "木": "子"}
GUCHEN = {
    "亥": "寅",
    "子": "寅",
    "丑": "寅",
    "寅": "巳",
    "卯": "巳",
    "辰": "巳",
    "巳": "申",
    "午": "申",
    "未": "申",
    "申": "亥",
    "酉": "亥",
    "戌": "亥",
}
GUASU = {
    "亥": "戌",
    "子": "戌",
    "丑": "戌",
    "寅": "丑",
    "卯": "丑",
    "辰": "丑",
    "巳": "辰",
    "午": "辰",
    "未": "辰",
    "申": "未",
    "酉": "未",
    "戌": "未",
}
JINYU = {
    "甲": "辰",
    "乙": "巳",
    "丙": "未",
    "丁": "申",
    "戊": "未",
    "己": "申",
    "庚": "戌",
    "辛": "亥",
    "壬": "丑",
    "癸": "寅",
}
YANGBLADE = {
    "甲": "卯",
    "丙": "午",
    "戊": "午",
    "庚": "酉",
    "壬": "子",
}
# 只配五阳干羊刃（甲卯、丙午、戊午、庚酉、壬子），与 bage.md 183、conflicts C6 一致；
# 阴干不论羊刃格，脚本不输出"羊刃"神煞标记，避免与帝旺/承托口径混淆。
# 2026-11-14 C50 定案：神煞层照《子平教材讲义·第一级次》p45 十干全列——阴干禄前一位
# （乙辰、丁未、己未、辛戌、癸丑）输出"阴刃"标记；羊刃"格"仍只五阳干立格，格层口径不变。
YINBLADE = {
    "乙": "辰",
    "丁": "未",
    "己": "未",
    "辛": "戌",
    "癸": "丑",
}
YUANCHEN_FORWARD = {
    "子": "未",
    "丑": "申",
    "寅": "酉",
    "卯": "戌",
    "辰": "亥",
    "巳": "子",
    "午": "丑",
    "未": "寅",
    "申": "卯",
    "酉": "辰",
    "戌": "巳",
    "亥": "午",
}
YUANCHEN_REVERSE = {
    "子": "巳",
    "丑": "午",
    "寅": "未",
    "卯": "申",
    "辰": "酉",
    "巳": "戌",
    "午": "亥",
    "未": "子",
    "申": "丑",
    "酉": "寅",
    "戌": "卯",
    "亥": "辰",
}
XUEREN = {
    "寅": "午",
    "卯": "未",
    "辰": "申",
    "巳": "酉",
    "午": "戌",
    "未": "亥",
    "申": "子",
    "酉": "丑",
    "戌": "寅",
    "亥": "卯",
    "子": "辰",
    "丑": "巳",
}
GAN_LABELS = ("年干", "月干", "日干", "时干")
ZHI_LABELS = ("年支", "月支", "日支", "时支")
MDH_ZHI_LABELS = ("月支", "日支", "时支")

# 时辰中点（仅 shichen、无 clock 时用于节气比较与起运）
SHICHEN_MID = {
    "子": (0, 0),
    "丑": (2, 0),
    "寅": (4, 0),
    "卯": (6, 0),
    "辰": (8, 0),
    "巳": (10, 0),
    "午": (12, 0),
    "未": (14, 0),
    "申": (16, 0),
    "酉": (18, 0),
    "戌": (20, 0),
    "亥": (22, 0),
}

# 时辰整点边界（北京钟表，不含 00:00，因子时跨日在 23:00 / 01:00 换支）
SHICHEN_BOUNDARIES_MIN = (60, 180, 300, 420, 540, 660, 780, 900, 1020, 1140, 1260, 1380)

LUNAR_DAY_NAMES = {
    1: "初一",
    2: "初二",
    3: "初三",
    4: "初四",
    5: "初五",
    6: "初六",
    7: "初七",
    8: "初八",
    9: "初九",
    10: "初十",
    11: "十一",
    12: "十二",
    13: "十三",
    14: "十四",
    15: "十五",
    16: "十六",
    17: "十七",
    18: "十八",
    19: "十九",
    20: "二十",
    21: "廿一",
    22: "廿二",
    23: "廿三",
    24: "廿四",
    25: "廿五",
    26: "廿六",
    27: "廿七",
    28: "廿八",
    29: "廿九",
    30: "三十",
}
LUNAR_MONTH_NAMES = {
    1: "正月",
    2: "二月",
    3: "三月",
    4: "四月",
    5: "五月",
    6: "六月",
    7: "七月",
    8: "八月",
    9: "九月",
    10: "十月",
    11: "十一月",
    12: "十二月",
}


# ---------------------------------------------------------------------------
# 时间 / 儒略日（北京 UTC+8）
# ---------------------------------------------------------------------------

def delta_t_seconds(year):
    """TT−UTC 近似秒，Espenak/Meeus 分段多项式，1900–2100 足够到分钟级。"""
    y = float(year)
    t = y - 2000.0
    if y < 1920:
        t1 = y - 1900.0
        return -2.79 + 1.494119 * t1 - 0.0598939 * t1**2 + 0.0061966 * t1**3 - 0.000197 * t1**4
    if y < 1941:
        t1 = y - 1920.0
        return 21.20 + 0.84493 * t1 - 0.076100 * t1**2 + 0.0020936 * t1**3
    if y < 1961:
        t1 = y - 1950.0
        return 29.07 + 0.407 * t1 - t1**2 / 233.0 + t1**3 / 2547.0
    if y < 1986:
        t1 = y - 1975.0
        return 45.45 + 1.067 * t1 - t1**2 / 260.0 - t1**3 / 718.0
    if y < 2005:
        t1 = y - 2000.0
        return (
            63.86
            + 0.3345 * t1
            - 0.060374 * t1**2
            + 0.0017275 * t1**3
            + 0.000651814 * t1**4
            + 0.00002373599 * t1**5
        )
    if y < 2050:
        return 62.92 + 0.32217 * t + 0.005589 * t * t
    return -20.0 + 32.0 * ((y - 1820.0) / 100.0) ** 2 - 0.5628 * (2150.0 - y)


def jd_from_datetime_utc(dt):
    """datetime（带时区）→ 儒略日（UTC）。"""
    utc = dt.astimezone(timezone.utc)
    unix = (utc - datetime(1970, 1, 1, tzinfo=timezone.utc)).total_seconds()
    return UNIX_JD + unix / 86400.0


def datetime_utc_from_jd(jd):
    seconds = (jd - UNIX_JD) * 86400.0
    return datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=seconds)


def jd_tt_to_beijing(jd_tt):
    """力学时 JD → 北京时间 datetime。"""
    year = 2000.0 + (jd_tt - J2000) / 365.242189
    utc_jd = jd_tt - delta_t_seconds(year) / 86400.0
    return datetime_utc_from_jd(utc_jd).astimezone(BJ)


def beijing(year, month, day, hour=0, minute=0, second=0):
    return datetime(year, month, day, hour, minute, second, tzinfo=BJ)


def jdn(year, month, day):
    """格里历儒略日数（中午，整数）。用于日柱。"""
    a = (14 - month) // 12
    y = year + 4800 - a
    m = month + 12 * a - 3
    return day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045


# ---------------------------------------------------------------------------
# 太阳视黄经 / 二十四节气
# ---------------------------------------------------------------------------

def sun_apparent_longitude(jd_tt):
    """太阳视黄经（度）。Meeus AA 第 25 章简式，1900–2100 约 0.01°（十余分钟）以内。"""
    T = (jd_tt - J2000) / 36525.0
    L0 = 280.46646 + 36000.76983 * T + 0.0003032 * T * T
    M = 357.52911 + 35999.05029 * T - 0.0001537 * T * T
    mr = math.radians(M)
    C = (
        (1.914602 - 0.004817 * T - 0.000014 * T * T) * math.sin(mr)
        + (0.019993 - 0.000101 * T) * math.sin(2.0 * mr)
        + 0.000289 * math.sin(3.0 * mr)
    )
    omega = 125.04 - 1934.136 * T
    lam = L0 + C - 0.00569 - 0.00478 * math.sin(math.radians(omega))
    return lam % 360.0


def _lon_delta(actual, target):
    """actual − target，归一到 (−180, 180]。"""
    return (actual - target + 180.0) % 360.0 - 180.0


@lru_cache(maxsize=4096)
def solar_term_jd(year, longitude):
    """给定公历年、目标黄经，返回该年对应定气的 TT 儒略日。

    当年 1 月 1 日太阳黄经约 280°，沿黄道正向走到 target（可跨 360°）。
    立春 = 315°。禁止用「大约 2 月 3–5 日」这种写死日期。
    """
    year = int(year)
    longitude = float(longitude) % 360.0
    delta_lon = (longitude - 280.46646) % 360.0
    jd0 = J2000 + (year - 2000) * 365.242189 + delta_lon / 0.98564736
    lo, hi = jd0 - 8.0, jd0 + 8.0
    for _ in range(52):
        mid = (lo + hi) / 2.0
        if _lon_delta(sun_apparent_longitude(mid), longitude) < 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def solar_term_beijing(year, longitude):
    """定气北京时间；1891–2100 走核验节气表（calendar_table），范围外回退天文推算。"""
    y = int(year)
    lon = int(longitude) % 360
    packed = TERM_TABLE.get(y)
    if packed is not None and lon in _TERM_LON_INDEX:
        i = _TERM_LON_INDEX[lon]
        s = packed[i * 12:(i + 1) * 12]
        return datetime(
            int(s[0:4]), int(s[4:6]), int(s[6:8]), int(s[8:10]), int(s[10:12]), tzinfo=BJ
        )
    return jd_tt_to_beijing(solar_term_jd(y, longitude))


def jie_events_around(year):
    """year-1 … year+1 的十二节，按北京时间排序。每项 (dt, name, zhi_index, lon, year)。"""
    events = []
    for y in (year - 1, year, year + 1):
        for lon, name, zhi_i in JIE_DEFS:
            dt = solar_term_beijing(y, lon)
            events.append((dt, name, zhi_i, lon, y))
    events.sort(key=lambda x: x[0])
    return events


# ---------------------------------------------------------------------------
# 农历（核验年表 1891–2100，寿星天文历口径，见 calendar_table.py）
# ---------------------------------------------------------------------------

_TERM_LON_INDEX = {lon: i for i, (lon, _name) in enumerate(TERM_ORDER)}


def _lunar_year_months(ly):
    """农历年 ly 正月起各月（含闰月），来自核验年表。

    返回 list of dict: year, month, leap, start (date), days。
    超出年表范围（1891–2100）返回 None。
    """
    row = LUNAR_YEAR_TABLE.get(int(ly))
    if row is None:
        return None
    start_s, leap, days = row
    months = []
    cur = date.fromisoformat(start_s)
    reg = 1
    for idx, c in enumerate(days):
        n = 30 if c == "1" else 29
        if leap and idx == leap:
            months.append({"year": ly, "month": leap, "leap": True, "start": cur, "days": n})
        else:
            months.append({"year": ly, "month": reg, "leap": False, "start": cur, "days": n})
            reg += 1
        cur += timedelta(days=n)
    return months


def solar_to_lunar(y, m, d):
    """公历日 → (农历年, 月, 日, 是否闰月)。"""
    target = date(y, m, d)
    for ly in (y - 1, y, y + 1):
        months = _lunar_year_months(ly)
        if not months:
            continue
        for info in months:
            start = info["start"]
            end = start + timedelta(days=info["days"])
            if start <= target < end:
                return info["year"], info["month"], (target - start).days + 1, info["leap"]
    raise ValueError("无法把 %04d-%02d-%02d 换成农历（超出推算范围 1891–2100）" % (y, m, d))


def lunar_to_solar(ly, lm, ld, leap=False):
    """农历日 → 公历 date。闰月必须 leap=True。"""
    months = _lunar_year_months(int(ly))
    if months is None:
        raise ValueError("农历 %d 年超出推算范围 1891–2100" % ly)
    found = None
    for info in months:
        if info["month"] == lm and bool(info["leap"]) == bool(leap):
            found = info
            break
    if found is None:
        if leap:
            raise ValueError("农历 %d年没有闰%s" % (ly, LUNAR_MONTH_NAMES.get(lm, str(lm) + "月")))
        raise ValueError("找不到农历 %d年%s" % (ly, LUNAR_MONTH_NAMES.get(lm, str(lm) + "月")))
    if ld < 1 or ld > found["days"]:
        raise ValueError(
            "农历 %d年%s%s只有 %d 天"
            % (
                ly,
                "闰" if leap else "",
                LUNAR_MONTH_NAMES.get(lm, str(lm) + "月"),
                found["days"],
            )
        )
    return found["start"] + timedelta(days=ld - 1)


def format_lunar(ly, lm, ld, leap):
    return "%d年%s%s%s" % (
        ly,
        "闰" if leap else "",
        LUNAR_MONTH_NAMES.get(lm, str(lm) + "月"),
        LUNAR_DAY_NAMES.get(ld, str(ld)),
    )


# ---------------------------------------------------------------------------
# 干支 / 十神 / 藏干
# ---------------------------------------------------------------------------

def gz_from_index(idx):
    idx = int(idx) % 60
    return GAN[idx % 10], ZHI[idx % 12]


# 六十甲子纳音：每两个相邻干支共享一个纳音，共 30 个
NAYIN_NAMES = [
    "海中金", "炉中火", "大林木", "路旁土", "剑锋金",
    "山头火", "涧下水", "城头土", "白蜡金", "杨柳木",
    "泉中水", "屋上土", "霹雳火", "松柏木", "长流水",
    "沙中金", "山下火", "平地木", "壁上土", "金箔金",
    "覆灯火", "天河水", "大驿土", "钗钏金", "桑柘木",
    "大溪水", "沙中土", "天上火", "石榴木", "大海水",
]


def nayin_of(ganzhi):
    """返回干支的纳音五行（如「大驿土」）。"""
    gan, zhi = ganzhi[0], ganzhi[1]
    for idx in range(60):
        if GAN[idx % 10] == gan and ZHI[idx % 12] == zhi:
            return NAYIN_NAMES[idx // 2]
    return "—"


def year_gz_index(year):
    """立春后的年干支序号。1984=甲子=0。"""
    return (int(year) - 4) % 60


def day_gz_index(year, month, day):
    """日柱序号。锚点 1990-05-15 = 16 庚辰。"""
    return (jdn(year, month, day) + 49) % 60


def shishen_of(day_gan, other_gan):
    if other_gan is None:
        return "—"
    rel = (other_gan // 2 - day_gan // 2) % 5
    if (day_gan % 2) == (other_gan % 2):
        return SHISHEN_SAME[rel]
    return SHISHEN_DIFF[rel]


def format_canggan(zhi, day_gan_i=None):
    parts = CANGGAN.get(zhi, [])
    out = []
    for g, wx in parts:
        label = "%s%s" % (g, wx)
        if day_gan_i is not None:
            sg = shishen_of(day_gan_i, GAN.index(g))
            label += "·%s" % sg
        out.append(label)
    return "、".join(out)


def _shensha_positions(needles, values, labels):
    if isinstance(needles, str):
        needles = (needles,)
    need = set(needles)
    out = []
    for val, lab in zip(values, labels):
        if val is not None and val in need:
            out.append(lab)
    return out


def _sanhe_needles(year_zhi, day_zhi, table):
    return {table[SANHE[year_zhi]], table[SANHE[day_zhi]]}


def kongwang_zhi(day_gan, day_zhi):
    """日柱所在旬的两个空亡地支。甲子旬戌亥，余旬依次前移。"""
    start = (ZHI.index(day_zhi) - GAN.index(day_gan)) % 12
    return ZHI[(start - 2) % 12], ZHI[(start - 1) % 12]


def compute_shensha(
    year_gan,
    year_zhi,
    month_gan,
    month_zhi,
    day_gan,
    day_zhi,
    hour_gan,
    hour_zhi,
    sex,
):
    """命中的神煞行。口径同 references/shensha.md；时柱未知则 hour_* 为 None。"""
    gans = (year_gan, month_gan, day_gan, hour_gan)
    zhis = (year_zhi, month_zhi, day_zhi, hour_zhi)
    mdh_zhis = (month_zhi, day_zhi, hour_zhi)
    lines = []

    def add(name, positions, method):
        if positions:
            lines.append("- %s — 见于%s — %s" % (name, "、".join(positions), method))

    tianyi_need = set(TIANYI[year_gan])
    tianyi_need.update(TIANYI[day_gan])
    add("天乙贵人", _shensha_positions(tianyi_need, zhis, ZHI_LABELS), "年干/日干查地支")

    td_kind, td_word = TIANDE[month_zhi]
    if td_kind == "gan":
        add("天德", _shensha_positions(td_word, gans, GAN_LABELS), "月支查天干")
    else:
        add("天德", _shensha_positions(td_word, zhis, ZHI_LABELS), "月支查地支")

    add("月德", _shensha_positions(YUEDE[month_zhi], gans, GAN_LABELS), "月支三合")

    wenchang_need = {WENCHANG[year_gan], WENCHANG[day_gan]}
    add("文昌", _shensha_positions(wenchang_need, zhis, ZHI_LABELS), "年干/日干查地支")
    add("学堂", _shensha_positions(XUETANG[day_gan], zhis, ZHI_LABELS), "日干长生")
    add("词馆", _shensha_positions(CIGUAN[day_gan], zhis, ZHI_LABELS), "日干临官")

    add(
        "将星",
        _shensha_positions(_sanhe_needles(year_zhi, day_zhi, JIANGXING), zhis, ZHI_LABELS),
        "年支/日支三合",
    )
    add(
        "华盖",
        _shensha_positions(_sanhe_needles(year_zhi, day_zhi, HUAGAI), zhis, ZHI_LABELS),
        "年支/日支",
    )
    add(
        "驿马",
        _shensha_positions(_sanhe_needles(year_zhi, day_zhi, YIMA), zhis, ZHI_LABELS),
        "年支/日支",
    )

    tianyi_prev = ZHI[(ZHI.index(month_zhi) - 1) % 12]
    add("天医", _shensha_positions(tianyi_prev, zhis, ZHI_LABELS), "月支前一位")
    add("禄神", _shensha_positions(CIGUAN[day_gan], zhis, ZHI_LABELS), "日干")
    add("金舆", _shensha_positions(JINYU[day_gan], zhis, ZHI_LABELS), "日干")
    if day_gan in YANGBLADE:
        add("羊刃", _shensha_positions(YANGBLADE[day_gan], zhis, ZHI_LABELS), "日干")
    if day_gan in YINBLADE:
        add("阴刃", _shensha_positions(YINBLADE[day_gan], zhis, ZHI_LABELS), "日干")
    add(
        "劫煞",
        _shensha_positions(_sanhe_needles(year_zhi, day_zhi, JIESHA), zhis, ZHI_LABELS),
        "年支/日支",
    )
    add(
        "灾煞",
        _shensha_positions(_sanhe_needles(year_zhi, day_zhi, ZAISHA), zhis, ZHI_LABELS),
        "年支/日支",
    )
    add(
        "亡神",
        _shensha_positions(_sanhe_needles(year_zhi, day_zhi, WANGSHEN), zhis, ZHI_LABELS),
        "年支/日支",
    )
    add(
        "桃花/咸池",
        _shensha_positions(_sanhe_needles(year_zhi, day_zhi, TAOHUA), zhis, ZHI_LABELS),
        "年支/日支",
    )
    add("孤辰", _shensha_positions(GUCHEN[year_zhi], zhis, ZHI_LABELS), "年支")
    add("寡宿", _shensha_positions(GUASU[year_zhi], zhis, ZHI_LABELS), "年支")
    add("空亡/旬空", _shensha_positions(kongwang_zhi(day_gan, day_zhi), zhis, ZHI_LABELS), "日柱旬空")

    yang_year = GAN.index(year_gan) % 2 == 0
    yuan_map = YUANCHEN_FORWARD if (yang_year == (sex == "男")) else YUANCHEN_REVERSE
    add("元辰", _shensha_positions(yuan_map[year_zhi], mdh_zhis, MDH_ZHI_LABELS), "年支阴阳男女")
    add("血刃", _shensha_positions(XUEREN[month_zhi], zhis, ZHI_LABELS), "月支")
    return lines


def hour_to_shichen(hour, minute):
    """钟点 → 时支。23:00–01:00 子，其后每两小时一支。"""
    total = hour * 60 + minute
    if total >= 23 * 60 or total < 60:
        return "子"
    # 01:00 起：丑=1 … 亥=11
    idx = ((hour + 1) // 2) % 12
    return ZHI[idx]


def near_shichen_boundary(hour, minute):
    total = hour * 60 + minute
    for b in SHICHEN_BOUNDARIES_MIN:
        if abs(total - b) <= 15:
            return True
    return False


# ---------------------------------------------------------------------------
# 真太阳时（经度差 + 均时差 + 1986–1991 夏令时）
# ---------------------------------------------------------------------------

# 经度（东经为正，度）。未收录者用 --lon 直接给经度。
CITY_LON = {
    "北京": 116.41, "天津": 117.20, "上海": 121.47, "重庆": 106.55,
    "广州": 113.26, "深圳": 114.06, "珠海": 113.55, "东莞": 113.75, "佛山": 113.12,
    "汕头": 116.68, "湛江": 110.36,
    "杭州": 120.15, "宁波": 121.55, "温州": 120.70, "绍兴": 120.58, "苏州": 120.59,
    "无锡": 120.31, "常州": 119.95, "南京": 118.80, "徐州": 117.18,
    "武汉": 114.30, "宜昌": 111.29, "襄阳": 112.14, "荆州": 112.24, "十堰": 110.79,
    "长沙": 112.94, "株洲": 113.13, "湘潭": 112.94, "衡阳": 112.57, "邵阳": 111.47,
    "新化": 111.30,
    "岳阳": 113.13, "常德": 111.69, "益阳": 112.36, "娄底": 112.00, "怀化": 109.98,
    "郴州": 113.03, "永州": 111.61, "张家界": 110.48, "吉首": 109.73,
    "成都": 104.07, "绵阳": 104.68, "宜宾": 104.63, "南充": 106.08,
    "贵阳": 106.63, "遵义": 106.93, "昆明": 102.71, "大理": 100.23, "丽江": 100.23,
    "南宁": 108.37, "桂林": 110.29, "柳州": 109.41, "海口": 110.20, "三亚": 109.51,
    "福州": 119.30, "厦门": 118.09, "泉州": 118.67,
    "南昌": 115.89, "赣州": 114.94, "九江": 115.99, "景德镇": 117.18,
    "合肥": 117.28, "芜湖": 118.38, "蚌埠": 117.36,
    "济南": 117.00, "青岛": 120.38, "烟台": 121.39, "潍坊": 119.16, "淄博": 118.05,
    "郑州": 113.62, "洛阳": 112.45, "开封": 114.31, "南阳": 112.53,
    "石家庄": 114.51, "保定": 115.46, "唐山": 118.18, "太原": 112.55, "大同": 113.30,
    "西安": 108.95, "宝鸡": 107.14, "延安": 109.49, "天水": 105.72,
    "兰州": 103.83, "西宁": 101.78, "银川": 106.23, "呼和浩特": 111.75, "包头": 109.84,
    "乌鲁木齐": 87.62, "拉萨": 91.13,
    "沈阳": 123.43, "大连": 121.61, "鞍山": 122.99, "长春": 125.32, "吉林": 126.55,
    "哈尔滨": 126.53, "齐齐哈尔": 123.97, "大庆": 125.11,
}

# 中国夏令时（1986–1991），以标准时 02:00 切换，日期取夏令时生效区间
DST_WINDOWS = {
    1986: ((5, 4), (9, 14)),
    1987: ((4, 12), (9, 13)),
    1988: ((4, 10), (9, 11)),
    1989: ((4, 16), (9, 17)),
    1990: ((4, 15), (9, 16)),
    1991: ((4, 14), (9, 15)),
}


def city_longitude(name):
    """按城市名查经度；省略「市」字亦可。"""
    if not name:
        return None
    raw = name.strip()
    cands = [raw, raw + "市", raw.rstrip("市")]
    # 用户常写「湖南娄底」「湖南省娄底市」：剥省名再查，避免误报未收录
    for prov in ("北京", "天津", "上海", "重庆", "河北", "山西", "辽宁", "吉林",
                 "黑龙江", "江苏", "浙江", "安徽", "福建", "江西", "山东", "河南",
                 "湖北", "湖南", "广东", "广西", "海南", "四川", "贵州", "云南",
                 "西藏", "陕西", "甘肃", "青海", "宁夏", "新疆", "内蒙古",
                 "香港", "澳门", "台湾"):
        if raw.startswith(prov) and len(raw) > len(prov):
            rest = raw[len(prov):].lstrip("省市")
            cands += [rest, rest + "市", rest.rstrip("市")]
    for key in cands:
        if key in CITY_LON:
            return CITY_LON[key]
    return None


def dst_active(d, hour=0, minute=0):
    """中国 1986–1991 夏令时是否生效。切换日以 02:00 为界：
    起始日 02:00 起生效，结束日 02:00 起失效。"""
    win = DST_WINDOWS.get(d.year)
    if not win:
        return False
    start, end = win
    day = (d.month, d.day)
    if day < start or day > end:
        return False
    t = hour * 60 + minute
    if day == start:
        return t >= 120
    if day == end:
        return t < 120
    return True


def equation_of_time_minutes(d):
    """均时差（分钟）。NOAA 近似式，误差约 ±0.5 分钟。
    正值表示真太阳时快于平太阳时。"""
    n = d.timetuple().tm_yday
    w = 2.0 * math.pi * (n - 1) / 365.0
    return 229.18 * (
        0.000075
        + 0.001868 * math.cos(w)
        - 0.032077 * math.sin(w)
        - 0.014615 * math.cos(2 * w)
        - 0.040849 * math.sin(2 * w)
    )


def solar_correction(d, lon, use_dst=False):
    """真太阳时相对钟表时的总偏移（分钟）及明细。

    三项分开记账：
      经度差 = (lon - 120) × 4
      均时差 = NOAA 近似式
      夏令时 = 生效则钟表时提前 60 分钟，须扣回
    """
    lon_min = (lon - 120.0) * 4.0 if lon is not None else 0.0
    eot_min = equation_of_time_minutes(d)
    dst_min = -60.0 if use_dst else 0.0
    detail = {"lon_min": lon_min, "eot_min": eot_min, "dst_min": dst_min}
    return lon_min + eot_min + dst_min, detail


def shift_clock(d, hour, minute, offset_min):
    """按偏移量平移时刻，返回（日期，时，分，是否跨日）。"""
    total = hour * 60 + minute + offset_min
    day_shift = int(math.floor(total / 1440.0))
    rest = total - day_shift * 1440.0
    hh = int(rest // 60)
    mm = int(round(rest - hh * 60))
    if mm == 60:
        hh += 1
        mm = 0
    if hh == 24:
        hh = 0
        day_shift += 1
    return d + timedelta(days=day_shift), hh, mm, day_shift != 0


# ---------------------------------------------------------------------------
# 排盘
# ---------------------------------------------------------------------------

def resolve_year_pillar(birth_dt):
    """立春时刻分年。1990-02-03 10:00 → 己巳。"""
    cal_year = birth_dt.year
    lichun = solar_term_beijing(cal_year, 315)
    year_num = cal_year if birth_dt >= lichun else cal_year - 1
    gan, zhi = gz_from_index(year_gz_index(year_num))
    return year_num, gan, zhi, lichun


def resolve_month_pillar(birth_dt, year_gan):
    """十二节分月 + 年上起月。1990-05-15 → 辛巳。"""
    events = jie_events_around(birth_dt.year)
    current = None
    next_jie = None
    prev_jie = None
    for i, ev in enumerate(events):
        if ev[0] <= birth_dt:
            current = ev
        elif next_jie is None:
            next_jie = ev
            if i >= 1:
                prev_jie = events[i - 1]
            break
    if current is None:
        raise ValueError("找不到出生时刻之前的节气")
    if prev_jie is None:
        # birth 落在列表最后一节之后
        prev_jie = current
        # next 取更后面一年
        later = jie_events_around(birth_dt.year + 1)
        for ev in later:
            if ev[0] > birth_dt:
                next_jie = ev
                break
    _dt, name, zhi_i, lon, _y = current
    yue_zhi = ZHI[zhi_i]
    # 寅=2 对应年上起月的第 0 步
    step = (zhi_i - 2) % 12
    yue_gan = GAN[(YUE_GAN_YIN[year_gan] + step) % 10]
    return yue_gan, yue_zhi, name, lon, prev_jie[0], next_jie[0] if next_jie else None


def resolve_day_pillar(solar_date, hour, minute):
    """早晚子时日界。返回 (gan, zhi, index, used_date, zishi_label)。"""
    used = date(solar_date.year, solar_date.month, solar_date.day)
    zishi = "无"
    if hour is not None:
        if hour >= 23:
            used = used + timedelta(days=1)
            zishi = "夜子时"
        elif hour == 0:
            zishi = "早子时"
    idx = day_gz_index(used.year, used.month, used.day)
    gan, zhi = gz_from_index(idx)
    return gan, zhi, idx, used, zishi


def resolve_hour_pillar(day_gan, shichen):
    if not shichen:
        return None, None
    zhi_i = ZHI.index(shichen)
    gan_i = (ZI_SHI_GAN[day_gan] + zhi_i) % 10
    return GAN[gan_i], ZHI[zhi_i]


def qiyun_from_days(days):
    """天数 ÷ 3 = 岁；余 1 天≈4 个月，余 2 天≈8 个月。不足一天按比例折月。"""
    days = abs(float(days))
    whole = int(days)
    frac = days - whole
    years, rem = divmod(whole, 3)
    months = rem * 4 + int(round(frac * 4))
    if months >= 12:
        years += months // 12
        months = months % 12
    return years, months


def build_dayun(month_gan, month_zhi, forward, qiyun_years, qiyun_months,
                birth_year_decimal=1970.0, steps=8):
    """从月柱下一柱（顺）或上一柱（逆）起排。月柱本身是起运前小运。

    返回每行四元组：(seq_label, age_range, calendar_range, ganzhi)
    calendar_range = "YYYY.M–YYYY.M" 含起运年的小数精度。
    birth_year_decimal: 出生日小数年（出生日转为小数年），
      用于准确锚定起运公历日期；12 月生不会整体早算一年。
    """
    gi = GAN.index(month_gan)
    zi = ZHI.index(month_zhi)
    delta = 1 if forward else -1
    rows = []
    # 起运精准公历年：出生日小数年 + 年 + 月/12
    qiyun_year_decimal = birth_year_decimal + qiyun_years + qiyun_months / 12.0
    start_age = qiyun_years

    def _fmt_year(y_dec):
        """小数年 → "YYYY.M"。月份取「整月数 + 1」而非四舍五入。

        month_frac 是从 1 月 1 日起算的月偏移（0 基）：偏移 9.2 → 落在 10 月，
        偏移 5.8 → 落在 6 月。用 round() 时 9.2 会被舍成 9，整体早一个月
        （起运月取整曾有早一月的病根，示例见 test）。
        """
        year = int(y_dec)
        month_frac = (y_dec - year) * 12
        month = min(12, int(month_frac) + 1)
        return "%d.%d" % (year, month)

    if qiyun_years > 0 or qiyun_months > 0:
        if qiyun_months == 0:
            pre_end = "%d岁" % qiyun_years
        else:
            pre_end = "%d岁%d个月" % (qiyun_years, qiyun_months)
        rows.append((
            "起运前",
            "0岁-" + pre_end,
            "%s–%s" % (_fmt_year(birth_year_decimal), _fmt_year(qiyun_year_decimal)),
            month_gan + month_zhi + "（小运）",
        ))
    for n in range(1, steps + 1):
        gi = (gi + delta) % 10
        zi = (zi + delta) % 12
        a0 = start_age + (n - 1) * 10
        a1 = a0 + 9
        cal_start = qiyun_year_decimal + (n - 1) * 10
        cal_end = qiyun_year_decimal + n * 10
        rows.append((
            str(n),
            "%d-%d岁" % (a0, a1),
            "%s–%s" % (_fmt_year(cal_start), _fmt_year(cal_end)),
            GAN[gi] + ZHI[zi],
        ))
    return rows


def liunian_gz(year):
    g, z = gz_from_index(year_gz_index(year))
    return g + z


def compute(
    solar_date,
    hour=None,
    minute=None,
    shichen=None,
    sex="男",
    place=None,
    lon=None,
    dst="auto",
    deceased_year=None,
    lunar_display=None,
    now=None,
):
    """核心排盘。solar_date 为公历 date；hour/minute 为北京钟表，可空。
    四柱一律以真太阳时定；钟表时只作展示。"""
    warnings = []
    clock_known = hour is not None
    shichen_known = bool(shichen)

    if clock_known:
        shichen = hour_to_shichen(hour, minute)
    elif shichen_known:
        hour, minute = SHICHEN_MID[shichen]
    else:
        hour, minute = 12, 0
        warnings.append("时辰未知")

    pillar_date = solar_date
    ts_info = None
    # 有钟表时 OR 有时辰且经度可解，都做真太阳时校正；后者用时辰中点试算
    do_solar = clock_known or (shichen_known and (lon is not None or place))
    if do_solar:
        clock_hour, clock_minute = hour, minute
        clock_shichen = hour_to_shichen(hour, minute)
        midnote = ""
        if not clock_known and shichen_known:
            midnote = "（按时辰中点试算；跨时辰则须补钟点）"
        eff_lon = lon
        if eff_lon is None and place:
            eff_lon = city_longitude(place)
            if eff_lon is None:
                warnings.append("未收录该地经度，未做真太阳时校正——请补 --lon")
        if eff_lon is not None:
            use_dst = (
                dst_active(solar_date, clock_hour, clock_minute) if dst == "auto" else (dst == "on")
            )
            offset, detail = solar_correction(solar_date, eff_lon, use_dst)
            pillar_date, hour, minute, crossed_day = shift_clock(
                solar_date, clock_hour, clock_minute, offset
            )
            shichen = hour_to_shichen(hour, minute)
            ts_info = {
                "lon": eff_lon,
                "clock": "%02d:%02d" % (clock_hour, clock_minute),
                "clock_shichen": clock_shichen,
                "lon_min": detail["lon_min"],
                "eot_min": detail["eot_min"],
                "dst_min": detail["dst_min"],
                "offset_min": offset,
                "solar": "%02d:%02d" % (hour, minute),
                "solar_shichen": shichen,
                "crossed_shichen": clock_shichen != shichen,
                "crossed_day": crossed_day,
                "alt_pillar": None,
                "midnote": midnote,
                "clock_known": clock_known,
            }
            if crossed_day:
                warnings.append("真太阳时跨日，日柱按校正后日期定")
            if clock_shichen != shichen:
                warnings.append(
                    "真太阳时跨时辰：钟表%s时 → 真太阳%s时，须确认后定盘"
                    % (clock_shichen, shichen)
                )
        else:
            warnings.append("未给经度，未做真太阳时校正——不得定盘")

    birth_dt = beijing(pillar_date.year, pillar_date.month, pillar_date.day, hour, minute)

    year_num, year_gan, year_zhi, lichun = resolve_year_pillar(birth_dt)
    month_gan, month_zhi, jie_name, jie_lon, prev_jie_dt, next_jie_dt = resolve_month_pillar(
        birth_dt, GAN.index(year_gan)
    )

    if clock_known:
        d_gan, d_zhi, d_idx, day_used, zishi = resolve_day_pillar(pillar_date, hour, minute)
    elif shichen_known and shichen == "子":
        d_gan, d_zhi, d_idx, day_used, zishi = resolve_day_pillar(solar_date, 0, 0)
        warnings.append("未提供具体时刻，子时按早子时（当日日柱）处理")
    else:
        d_gan, d_zhi, d_idx, day_used, zishi = resolve_day_pillar(solar_date, None, None)

    if clock_known or shichen_known:
        h_gan, h_zhi = resolve_hour_pillar(GAN.index(d_gan), shichen)
        hour_unknown = False
    else:
        h_gan, h_zhi = None, None
        hour_unknown = True
        zishi = "无"

    day_gan_i = GAN.index(d_gan)
    pillars = {
        "year": (year_gan, year_zhi, shishen_of(day_gan_i, GAN.index(year_gan)), format_canggan(year_zhi, day_gan_i)),
        "month": (month_gan, month_zhi, shishen_of(day_gan_i, GAN.index(month_gan)), format_canggan(month_zhi, day_gan_i)),
        "day": (d_gan, d_zhi, "—", format_canggan(d_zhi, day_gan_i)),
        "hour": (
            "未知" if hour_unknown else h_gan,
            "未知" if hour_unknown else h_zhi,
            "未知" if hour_unknown else shishen_of(day_gan_i, GAN.index(h_gan)),
            "未知" if hour_unknown else format_canggan(h_zhi, day_gan_i),
        ),
    }

    # 跨时辰时并列给出钟表时的候选时柱，供定盘二选一
    if ts_info and ts_info["crossed_shichen"]:
        alt_gan, alt_zhi = resolve_hour_pillar(day_gan_i, ts_info["clock_shichen"])
        ts_info["alt_pillar"] = (
            alt_gan,
            alt_zhi,
            shishen_of(day_gan_i, GAN.index(alt_gan)),
            format_canggan(alt_zhi, day_gan_i),
        )

    year_gan_i = GAN.index(year_gan)
    yang_year = year_gan_i % 2 == 0
    if sex == "男":
        forward = yang_year
    else:
        forward = not yang_year
    # 1990-05-15 男（庚午阳年）必须顺排

    if forward:
        jie_for_qiyun = next_jie_dt
    else:
        jie_for_qiyun = prev_jie_dt
    if jie_for_qiyun is None:
        raise ValueError("无法定位起运所用的节")
    delta_sec = (jie_for_qiyun - birth_dt).total_seconds()
    qiyun_days = abs(delta_sec) / 86400.0
    qy, qm = qiyun_from_days(qiyun_days)
    # 出生日小数年：12 月生不会整体早算一年
    birth_year_decimal = solar_date.year + (solar_date.timetuple().tm_yday - 1) / 365.25
    dayun_rows = build_dayun(month_gan, month_zhi, forward, qy, qm,
                             birth_year_decimal=birth_year_decimal)

    # 节气交界 / 立春前后：距节或立春 24 小时内
    if next_jie_dt is not None and abs((birth_dt - next_jie_dt).total_seconds()) <= 86400:
        warnings.append("节气交界")
    if abs((birth_dt - prev_jie_dt).total_seconds()) <= 86400:
        if "节气交界" not in warnings:
            warnings.append("节气交界")
    if abs((birth_dt - lichun).total_seconds()) <= 86400:
        warnings.append("立春前后")
    else:
        # 邻近上一年或下一年立春
        for y in (birth_dt.year - 1, birth_dt.year + 1):
            lc = solar_term_beijing(y, 315)
            if abs((birth_dt - lc).total_seconds()) <= 86400:
                warnings.append("立春前后")
                break

    if place and clock_known and near_shichen_boundary(hour, minute):
        warnings.append("校正后可能跨时辰")

    if now is None:
        now = datetime.now(BJ)
    current_year = now.year
    if deceased_year is not None:
        end_year = int(deceased_year)
        show_current_year = end_year
    else:
        end_year = current_year
        show_current_year = current_year
    birth_year = solar_date.year
    if end_year < birth_year:
        end_year = birth_year

    liunian_years = list(range(birth_year, end_year + 1))

    if lunar_display is None:
        try:
            ly, lm, ld, leap = solar_to_lunar(solar_date.year, solar_date.month, solar_date.day)
            lunar_display = format_lunar(ly, lm, ld, leap)
        except ValueError as exc:
            lunar_display = "未知"
            warnings.append(str(exc))

    if clock_known:
        # 阳历一栏记钟表时（民用时刻）；真太阳时另列，不混记
        clock_h = ts_info["clock"] if ts_info else "%02d:%02d" % (hour, minute)
        solar_text = "%04d-%02d-%02d %s" % (
            solar_date.year,
            solar_date.month,
            solar_date.day,
            clock_h,
        )
        shichen_text = "%s / %02d:%02d" % (shichen, hour, minute)
    elif shichen_known:
        solar_text = "%04d-%02d-%02d" % (solar_date.year, solar_date.month, solar_date.day)
        shichen_text = shichen
    else:
        solar_text = "%04d-%02d-%02d" % (solar_date.year, solar_date.month, solar_date.day)
        shichen_text = "未知"

    if qm:
        qiyun_text = "%d岁%d个月" % (qy, qm)
    else:
        qiyun_text = "%d岁" % qy

    shensha_lines = compute_shensha(
        year_gan,
        year_zhi,
        month_gan,
        month_zhi,
        d_gan,
        d_zhi,
        h_gan,
        h_zhi,
        sex,
    )

    return {
        "solar_text": solar_text,
        "lunar_text": lunar_display,
        "shichen_text": shichen_text,
        "sex": sex,
        "place": place,
        "shichen_known": shichen_known,
        "clock_known": clock_known,
        "true_solar": ts_info,
        "zishi": zishi,
        "pillars": pillars,
        "forward": forward,
        "qiyun_text": qiyun_text,
        "qiyun_years": qy,
        "qiyun_months": qm,
        "dayun_rows": dayun_rows,
        "liunian_years": liunian_years,
        "current_year": show_current_year,
        "current_gz": liunian_gz(show_current_year),
        "warnings": warnings,
        "hour_unknown": hour_unknown,
        "year_num": year_num,
        "jie_name": jie_name,
        "birth_dt": birth_dt,
        "shensha_lines": shensha_lines,
    }


def format_report(result):
    p = result["pillars"]
    lines = []
    lines.append("## 输入")
    lines.append("- 阳历：%s" % result["solar_text"])
    lines.append("- 农历：%s" % result["lunar_text"])
    lines.append("- 时辰：%s" % result["shichen_text"])
    lines.append("- 性别：%s" % result["sex"])
    if result["place"]:
        lines.append("- 出生地：%s" % result["place"])
    ts = result.get("true_solar")
    if ts:
        midnote = ts.get("midnote", "")
        lines.append("- 钟表时：%s（%s时）" % (ts["clock"], ts["clock_shichen"]))
        lines.append(
            "- 真太阳时：%s（%s时，东经 %.2f°）%s"
            % (ts["solar"], ts["solar_shichen"], ts["lon"], midnote)
        )
        parts = ["经度差 %+.1f 分" % ts["lon_min"], "均时差 %+.1f 分" % ts["eot_min"]]
        if ts["dst_min"]:
            parts.append("夏令时 %+.0f 分" % ts["dst_min"])
        lines.append("- 校正量：%+.1f 分（%s）" % (ts["offset_min"], "，".join(parts)))
        # 距最近时辰边界的分钟数：生时校正的裕度指标。
        # 边界落在奇数整点（子 23–01、丑 01–03…），故以 120 分为步长枚举。
        hh, mm = (int(x) for x in ts["solar"].split(":"))
        tmin = hh * 60 + mm
        edge = min(range(60, 24 * 60, 120), key=lambda b: abs(tmin - b))
        lines.append(
            "- 距时辰边界：%d 分（最近边界 %02d:00，真太阳时侧）" % (abs(tmin - edge), edge // 60)
        )
        if ts["crossed_shichen"]:
            alt = ts["alt_pillar"]
            note = "须确认后定盘" if ts["clock_known"] else "须补钟点后再定盘"
            lines.append(
                "- **跨时辰**：真太阳时与钟表时不同支。钟表侧时柱 %s%s（%s）；%s"
                % (alt[0], alt[1], alt[2], note)
            )
    else:
        sk = result.get("shichen_known")
        ph = result.get("place")
        if sk and not ph:
            lines.append("- 真太阳时：未校正（缺出生地经度），不得定盘")
        elif not sk:
            lines.append("- 真太阳时：未校正（时辰未知），不得定盘")
        else:
            lines.append("- 真太阳时：未校正（缺经度），不得定盘")
    lines.append("- 子时：%s" % result["zishi"])
    lines.append("")
    lines.append("## 四柱")
    lines.append("| | 年柱 | 月柱 | 日柱 | 时柱 |")
    lines.append("|---|---|---|---|---|")
    lines.append(
        "| 天干 | %s | %s | %s | %s |" % (p["year"][0], p["month"][0], p["day"][0], p["hour"][0])
    )
    lines.append(
        "| 地支 | %s | %s | %s | %s |" % (p["year"][1], p["month"][1], p["day"][1], p["hour"][1])
    )
    lines.append(
        "| 十神 | %s | %s | %s | %s |" % (p["year"][2], p["month"][2], p["day"][2], p["hour"][2])
    )
    lines.append(
        "| 藏干 | %s | %s | %s | %s |" % (p["year"][3], p["month"][3], p["day"][3], p["hour"][3])
    )
    lines.append(
        "| 纳音 | %s | %s | %s | %s |"
        % tuple(
            nayin_of(p[key][0] + p[key][1])
            for key in ("year", "month", "day", "hour")
        )
    )
    lines.append("")
    lines.append("## 大运")
    lines.append("- 方向：%s" % ("顺排" if result["forward"] else "逆排"))
    lines.append("- 起运：%s" % result["qiyun_text"])
    lines.append("| 大运序 | 年龄范围 | 公历起讫（约） | 干支 |")
    lines.append("|---|---|---|---|")
    for seq, ages, cal, gz in result["dayun_rows"]:
        lines.append("| %s | %s | %s | %s |" % (seq, ages, cal, gz))
    lines.append("")
    lines.append("## 流年")
    lines.append("- 当前：%d年%s" % (result["current_year"], result["current_gz"]))
    for y in result["liunian_years"]:
        lines.append("- %d年%s" % (y, liunian_gz(y)))
    lines.append("")
    lines.append("## 神煞")
    lines.extend(result["shensha_lines"])
    lines.append("")
    lines.append("## 警告")
    if result["warnings"]:
        # 去重且保持顺序
        seen = set()
        for w in result["warnings"]:
            if w in seen:
                continue
            seen.add(w)
            lines.append("- %s" % w)
    else:
        lines.append("- 无")
    lines.append("")
    return "\n".join(lines)


# ── 刑冲会合表（供 --ledger） ────────────────────────────
CHONG_PAIRS = [("子", "午"), ("丑", "未"), ("寅", "申"), ("卯", "酉"),
               ("辰", "戌"), ("巳", "亥")]
LIUHE_PAIRS = [("子", "丑"), ("寅", "亥"), ("卯", "戌"), ("辰", "酉"),
               ("巳", "申"), ("午", "未")]
SANHE_GROUPS = [("申", "子", "辰"), ("亥", "卯", "未"),
                ("寅", "午", "戌"), ("巳", "酉", "丑")]
XING_GROUPS = [("寅", "巳", "申"), ("丑", "戌", "未"),
               ("子", "卯"), ("辰", "辰"), ("午", "午"),
               ("酉", "酉"), ("亥", "亥")]
HAI_PAIRS = [("子", "未"), ("丑", "午"), ("寅", "巳"), ("卯", "辰"),
             ("申", "亥"), ("酉", "戌")]


def format_ledger(result):
    """结构底账六块：十神表／宫位表／六亲星表／刑冲会合表／神煞表(16)／空亡表。
    推演单只引用（见 pai_pan --ledger），不重述。"""
    p = result["pillars"]
    zhis = [p["year"][1], p["month"][1], p["day"][1], p["hour"][1]]
    zhi_labels = ["年支", "月支", "日支", "时支"]
    day_gan = p["day"][0]
    lines = []

    # 1. 十神表（含藏干）
    lines.append("## 1. 十神表（含藏干）")
    lines.append("| 柱 | 天干 | 十神 | 地支 | 藏干 |")
    lines.append("|---|---|---|---|---|")
    for key in ("year", "month", "day", "hour"):
        g, z, ss, cg = p[key]
        lines.append(f"| {key}柱 | {g} | {ss} | {z} | {cg} |")
    lines.append("")

    # 2. 宫位表
    lines.append("## 2. 宫位表")
    lines.append("| 柱 | 宫位 | 六亲 | 时段 |")
    lines.append("|---|---|---|---|")
    lines.append(f"| 年柱 | 祖上宫 | 祖上／父母 | 1–16 岁 |")
    lines.append(f"| 月柱 | 父母宫 | 父母／兄弟 | 17–32 岁 |")
    lines.append(f"| 日柱 | 配偶宫 | 自己／配偶 | 33–48 岁 |")
    lines.append(f"| 时柱 | 子女宫 | 子女／下属 | 49 岁后 |")
    lines.append("")

    # 3. 六亲星表
    lines.append("## 3. 六亲星表")
    day_i = GAN.index(day_gan)
    def shishen_name(gi):
        return shishen_of(day_gan, GAN[gi])
    # 找各六亲星落柱
    def find_star(target):
        found = []
        for key in ("year", "month", "day", "hour"):
            g, z, ss, _ = p[key]
            if ss == target:
                found.append(f"{key}干{g}")
            # 藏干：格式「丙火·劫财、戊土·伤官、庚金·正财」
            cg = format_canggan(z, day_i)
            for part in cg.split("、"):
                part = part.strip()
                if "·" in part:
                    stem, hidden_ss = part.split("·", 1)
                    stem = stem.strip()
                    hidden_ss = hidden_ss.strip()
                    if hidden_ss == target:
                        found.append(f"{key}支{z}藏{stem}")
        return found
    relatives = [
        ("父", "偏财"), ("母", "正印"),
        ("妻／夫", "正财" if result["sex"] == "男" else "正官"),
        ("子／女", "七杀" if result["sex"] == "男" else "食神"),
        ("兄弟", "比肩"),
    ]
    lines.append("| 六亲 | 应取星类 | 落柱（透/藏） | 有无星证 |")
    lines.append("|---|---|---|---|")
    for rel, star in relatives:
        pos = find_star(star)
        has = "有" if pos else "无"
        lines.append(f"| {rel} | {star} | {'、'.join(pos) or '—'} | {has}星证 |")
    lines.append("")

    # 4. 刑冲会合表
    lines.append("## 4. 刑冲会合表")
    zhi_set = set(z for z in zhis if z != "未知")
    # 冲
    chongs = []
    for a, b in CHONG_PAIRS:
        if a in zhi_set and b in zhi_set:
            la = zhi_labels[zhis.index(a)]
            lb = zhi_labels[zhis.index(b)]
            chongs.append(f"{la}{a}冲{lb}{b}")
    lines.append(f"- **冲**：{'、'.join(chongs) if chongs else '无'}")
    # 合
    he = []
    for a, b in LIUHE_PAIRS:
        if a in zhi_set and b in zhi_set:
            he.append(f"{a}{b}合")
    for g in SANHE_GROUPS:
        if all(x in zhi_set for x in g):
            he.append(f"{''.join(g)}三合")
        elif sum(x in zhi_set for x in g) == 2:
            two = [x for x in g if x in zhi_set]
            # circulation.md 5.2a：半合只有八组，须带中神；缺中神两支只作拱待
            if g[1] in two:
                he.append(f"{''.join(two)}半合")
            else:
                he.append(f"{''.join(two)}拱{g[1]}")
    lines.append(f"- **合**：{'、'.join(he) if he else '无'}")
    # 刑
    xing = []
    for g in XING_GROUPS:
        if len(g) == 2 and g[0] == g[1]:
            if zhis.count(g[0]) >= 2:
                xing.append(f"{g[0]}自刑")
        elif all(x in zhi_set for x in g):
            xing.append(f"{''.join(g)}刑")
    lines.append(f"- **刑**：{'、'.join(xing) if xing else '无'}")
    # 害
    hai = []
    for a, b in HAI_PAIRS:
        if a in zhi_set and b in zhi_set:
            hai.append(f"{a}{b}害")
    lines.append(f"- **害**：{'、'.join(hai) if hai else '无'}")
    lines.append("")

    # 5. 神煞表（16 种逐一）
    lines.append("## 5. 神煞表（子平 16 种）")
    shensha_16 = ["天德", "月德", "天乙", "文昌", "桃花", "咸池", "驿马",
                  "华盖", "将星", "劫煞", "亡神", "孤辰", "寡宿",
                  "羊刃", "禄", "干禄", "红艳", "大耗"]
    # 从 shensha_lines 提取命中
    hit = {}
    for ln in result["shensha_lines"]:
        m = re.match(r"-\s+([^—]+?)\s*—\s*见于(.+?)\s*—", ln)
        if m:
            name = m.group(1).strip()
            pos = m.group(2).strip()
            if name in ("天乙贵人",):
                name = "天乙"
            if name in ("桃花/咸池",):
                hit["桃花"] = pos
                hit["咸池"] = pos
            elif name in ("禄神",):
                hit["禄"] = pos
                hit["干禄"] = pos
            else:
                hit[name] = pos
    # 坐旺绝：日干在各支的十二长生
    def changsheng_label(zhi):
        if zhi == "未知":
            return "未知"
        # 简化：用日干临官=禄、帝旺=刃
        lu_zhi = CIGUAN.get(day_gan, "?")
        yangblade = YANGBLADE.get(day_gan)
        if zhi == lu_zhi:
            return "临官(禄)"
        if yangblade and zhi == yangblade:
            return "帝旺(刃)"
        return ""
    lines.append("| 神煞 | 命中 | 落柱·坐旺绝·冲合 |")
    lines.append("|---|---|---|")
    for s in shensha_16:
        in_chart = s in hit
        pos = hit.get(s, "")
        extra = ""
        if pos:
            # 取第一支看坐旺绝
            zhi_m = re.search(r"([子丑寅卯辰巳午未申酉戌亥])", pos)
            if zhi_m:
                cj = changsheng_label(zhi_m.group(1))
                if cj:
                    extra = f"·{cj}"
        lines.append(f"| {s} | {'✓' if in_chart else '—'} | {pos}{extra} |")
    lines.append("")

    # 6. 空亡表
    lines.append("## 6. 空亡表（旬空层，只调力名，不入神煞）")
    kw = kongwang_zhi(day_gan, p["day"][1])
    in_chart = [z for z in kw if z in zhi_set]
    lines.append(f"- 日柱 {day_gan}{p['day'][1]} 所在旬，空亡：{kw[0]}、{kw[1]}")
    if in_chart:
        labels = [zhi_labels[zhis.index(z)] for z in in_chart]
        lines.append(f"- 命中空亡：{'、'.join(f'{l}{z}' for l, z in zip(labels, in_chart))}")
    else:
        lines.append("- 命中无空亡")
    lines.append("")

    return "\n".join(lines)

def parse_iso_date(text, flag):
    try:
        parts = text.split("-")
        if len(parts) != 3:
            raise ValueError
        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
        return date(y, m, d)
    except ValueError:
        raise argparse.ArgumentTypeError("%s 需要 YYYY-MM-DD，收到 %r" % (flag, text))


def parse_hour(text):
    try:
        hh, mm = text.split(":")
        h, m = int(hh), int(mm)
        if not (0 <= h <= 23 and 0 <= m <= 59):
            raise ValueError
        return h, m
    except ValueError:
        raise argparse.ArgumentTypeError("--hour 需要 HH:MM，收到 %r" % text)


def build_parser():
    p = argparse.ArgumentParser(description="四柱八字排盘（北京时间，无第三方依赖）")
    p.add_argument("--solar", help="阳历 YYYY-MM-DD")
    p.add_argument("--lunar", help="农历 YYYY-MM-DD（年-月-日数字）")
    p.add_argument("--leap", action="store_true", help="农历闰月")
    p.add_argument("--hour", help="出生钟点 HH:MM（北京时间），与 --shichen 互斥")
    p.add_argument("--shichen", choices=ZHI_LIST, help="时辰地支")
    p.add_argument("--sex", required=True, choices=("男", "女"), help="性别（必填）")
    p.add_argument("--place", help="出生地（查内置经度表，真算真太阳时）")
    p.add_argument("--lon", type=float, help="出生地经度（东经为正），未收录城市用此项")
    p.add_argument(
        "--dst",
        choices=("auto", "on", "off"),
        default="auto",
        help="夏令时口径：auto=按 1986–1991 区间自动判，on=强制扣 60 分，off=不扣",
    )
    p.add_argument("--deceased-year", type=int, dest="deceased_year", help="已故年份，流年只列到该年")
    p.add_argument("--ledger", action="store_true", help="输出结构底账六块（十神/宫位/六亲星/刑冲会合/神煞16/空亡）")
    return p


def run(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.solar and not args.lunar:
        parser.error("至少提供 --solar 或 --lunar")
    if args.hour and args.shichen:
        parser.error("--hour 与 --shichen 互斥")
    if args.leap and not args.lunar:
        parser.error("--leap 只能与 --lunar 同时使用")

    hour = minute = None
    if args.hour:
        hour, minute = parse_hour(args.hour)

    solar_date = None
    lunar_display = None
    if args.solar:
        solar_date = parse_iso_date(args.solar, "--solar")
    if args.lunar:
        lunar_date = parse_iso_date(args.lunar, "--lunar")
        try:
            converted = lunar_to_solar(lunar_date.year, lunar_date.month, lunar_date.day, leap=args.leap)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        lunar_display = format_lunar(lunar_date.year, lunar_date.month, lunar_date.day, args.leap)
        if solar_date is None:
            solar_date = converted
        # 两个都给：以阳历为准，农历仅展示（用用户给的农历字串）

    try:
        result = compute(
            solar_date=solar_date,
            hour=hour,
            minute=minute,
            shichen=args.shichen,
            sex=args.sex,
            place=args.place,
            lon=args.lon,
            dst=args.dst,
            deceased_year=args.deceased_year,
            lunar_display=lunar_display if args.lunar and args.solar else None,
        )
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    # 仅农历输入时，展示用户农历；同时用换算出的阳历
    if args.lunar and not args.solar:
        result["lunar_text"] = lunar_display

    report = format_report(result)
    if args.ledger:
        report = format_ledger(result)
    sys.stdout.write(report)
    if not report.endswith("\n"):
        sys.stdout.write("\n")
    return 0


def main():
    # 流月窗口：只列指定公历年的十二节（北京时间），供 timing-events 定月窗口
    if "--jie" in sys.argv:
        i = sys.argv.index("--jie")
        try:
            year = int(sys.argv[i + 1])
        except (IndexError, ValueError):
            sys.stderr.write("用法：pai_pan.py --jie YYYY\n"); sys.exit(2)
        for dt, name, zhi_i, _lon, y in jie_events_around(year):
            if y != year:
                continue
            print(f"{dt:%Y-%m-%d %H:%M}  {name}  {ZHI_LIST[zhi_i]}月")
        return
    sys.exit(run())


if __name__ == "__main__":
    main()
