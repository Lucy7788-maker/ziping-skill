#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_privacy.py — 导出前隐私检查（references/privacy.md §0.3）。

用法：
    python3 scripts/check_privacy.py <文件或目录> [更多路径] [--strict] [--id-map <_id_map.tsv>]

- 硬错误（命中即退出码 1，不生成导出）：身份证号、手机号、银行卡号、邮箱、
  _id_map.tsv 中登记的真实姓名。
- 警告（打印但不阻断，须人工确认「确属必要」）：精确到分钟的出生时刻、
  医院／学校／单位全称、小区级地名。--strict 将警告升级为硬错误。
"""
import os
import re
import sys

HARD_PATTERNS = [
    ("身份证号", re.compile(r"\d{17}[\dXx]")),
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("银行卡号", re.compile(r"(?<!\d)\d{16,19}(?!\d)")),
    ("邮箱", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
]

WARN_PATTERNS = [
    ("精确到分钟的时刻", re.compile(r"(?:出生|钟表|生时|校正前|校正后)[^\n]{0,12}\d{1,2}:\d{2}")),
    ("医院/学校/单位全称", re.compile(r"[\u4e00-\u9fff]{2,12}(医院|卫生院|中学|小学|大学|有限公司|集团)")),
    ("小区级地名", re.compile(r"[\u4e00-\u9fff]{2,10}(小区|花园|大厦|公寓|路\d+号|栋|单元)")),
]

TEXT_EXT = {".html", ".htm", ".md", ".txt", ".csv", ".json"}


def load_names(id_map_path):
    names = []
    if id_map_path and os.path.isfile(id_map_path):
        with open(id_map_path, encoding="utf-8") as f:
            for line in f:
                for cell in line.rstrip("\n").split("\t"):
                    cell = cell.strip()
                    # 真实姓名：2–4 个汉字，且不含代号常用字
                    if re.fullmatch(r"[\u4e00-\u9fff]{2,4}", cell) and not any(
                        k in cell for k in ("代号", "命主", "姐姐", "妹妹", "哥哥", "弟弟")
                    ):
                        names.append(cell)
    return names


def iter_files(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, _, files in os.walk(p):
                for fn in files:
                    if os.path.splitext(fn)[1].lower() in TEXT_EXT and fn != "_id_map.tsv":
                        yield os.path.join(root, fn)
        elif os.path.isfile(p):
            yield p
        else:
            print(f"[skip] 不存在：{p}", file=sys.stderr)


def scan(path, names, strict):
    errors, warnings = [], []
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for lineno, line in enumerate(f, 1):
                for label, pat in HARD_PATTERNS:
                    if pat.search(line):
                        errors.append(f"{path}:{lineno} [{label}] {line.strip()[:80]}")
                for nm in names:
                    if nm and nm in line:
                        errors.append(f"{path}:{lineno} [真实姓名:{nm}] {line.strip()[:80]}")
                for label, pat in WARN_PATTERNS:
                    if pat.search(line):
                        warnings.append(f"{path}:{lineno} [{label}] {line.strip()[:80]}")
    except OSError as e:
        errors.append(f"{path}: 读取失败 {e}")
    if strict:
        errors.extend(warnings)
        warnings = []
    return errors, warnings


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    strict = "--strict" in argv
    id_map = None
    if "--id-map" in argv:
        i = argv.index("--id-map")
        id_map = argv[i + 1]
        args = [a for j, a in enumerate(args) if j != args.index(id_map)]
    if not args:
        print(__doc__)
        return 2
    names = load_names(id_map)
    all_errors, all_warnings, nfiles = [], [], 0
    for path in iter_files(args):
        nfiles += 1
        errs, warns = scan(path, names, strict)
        all_errors.extend(errs)
        all_warnings.extend(warns)
    for w in all_warnings:
        print(f"[警告] {w}")
    for e in all_errors:
        print(f"[硬错误] {e}")
    print(f"\n检查 {nfiles} 个文件：硬错误 {len(all_errors)}，警告 {len(all_warnings)}")
    if all_errors:
        print("存在硬错误：按 privacy.md §0.3，不得导出。")
        return 1
    if all_warnings:
        print("仅警告：确认「确属必要」（如生时校正案的时辰边界）后可放行。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
