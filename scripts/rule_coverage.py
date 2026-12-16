#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""规则 ↔ 门禁 对照检查。任一规则落空即非零退出。"""
import re, sys
from pathlib import Path
HERE, ROOT = Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent
SKILL, AUDIT = ROOT / "SKILL.md", HERE / "audit_reading.py"
# v3.1.0：表达层机检另立脚本，其判项函数同样算「已实现的执行者」
# v11.60 P1：独立机检脚本（check_*.py）统一纳入扫描，新增独立机检不必再改本文件
EXPR = HERE / "check_expression.py"
EXTRA_SCRIPTS = sorted(HERE.glob("check_*.py"))
from rule_gate_table import RULE_GATE, CASE_CHECKS, RETIRED
ITEM = re.compile(r"^(\d+)\.\s+(?:\*\*(.+?)\*\*|(.+))")
# v7.4：规则也会以「**规则 N（标题）**：正文」的段落形式写在流程节里（147/148/153–161），
# 编号行解析不到这些，需单独扫描全文件；否则覆盖面有洞，规则漏归类也不报。
BOLD_RULE = re.compile(r"^\*\*规则\s*(\d+)（(.+?)）\*\*", re.M)


def _title(m):
    return m.group(2) or m.group(3)


def parse_bold_rules(text):
    return {int(m.group(1)): m.group(2) for m in BOLD_RULE.finditer(text)}


def parse_items(text, start_pat, end_pat):
    on, out = False, {}
    for ln in text.splitlines():
        if not on and re.search(start_pat, ln):
            on = True
            continue
        if on and re.search(end_pat, ln):
            break
        if on:
            m = ITEM.match(ln.strip())
            if m:
                out[int(m.group(1))] = _title(m)
    return out


def main():
    errs, warns = [], []
    skill = SKILL.read_text(encoding="utf-8")
    rules = parse_items(skill, r"^###\s*3\.4", r"^###\s*3\.5")
    rules.update(parse_bold_rules(skill))
    bans = parse_items(skill, r"^##\s*四、禁止事项", r"^##\s*五、")
    defs = set()
    for src in (AUDIT,) + tuple(EXTRA_SCRIPTS):
        if src.exists():
            defs |= set(re.findall(r"^def (check_\w+)",
                                   src.read_text(encoding="utf-8"), re.M))

    for kind, items in (("R", rules), ("P", bans)):
        for n, title in items.items():
            if (kind, n) in RETIRED:
                continue  # 已撤规则，跳过未归类检查
            if (kind, n) not in RULE_GATE:
                errs.append(f"[未归类] {kind}{n} 「{title}」无执行者")

    used = set()
    for key, (tag, payload) in RULE_GATE.items():
        label = f"{key[0]}{key[1]}"
        if tag == "J":
            for fn in payload:
                if fn not in defs:
                    errs.append(f"[函数不存在] {label} → {fn}()")
                used.add(fn)
        elif tag == "JP":
            for fn in payload:
                if fn in defs:
                    errs.append(f"[占位过期] {label} → {fn}() 已实现，改 J")
                else:
                    warns.append(f"[待补检] {label} → {fn}()")
        elif tag == "T":
            if not (ROOT / payload).exists():
                errs.append(f"[模板缺失] {label} → {payload}")
        elif tag == "M":
            if len(payload) < 8:
                errs.append(f"[判据空转] {label}")
        else:
            errs.append(f"[类别非法] {label} = {tag}")

    for fn in sorted(defs - used - set(CASE_CHECKS)):
        errs.append(f"[孤儿函数] {fn}() 无规则绑定，也未登记案卷层")

    m_cnt = sum(1 for v in RULE_GATE.values() if v[0] == "M")
    jp_cnt = sum(1 for v in RULE_GATE.values() if v[0] == "JP")
    if m_cnt > 0.2 * len(RULE_GATE):
        warns.append(f"[M 占比] {m_cnt}/{len(RULE_GATE)} 超 20%")
    # JP 硬约束：过渡态，不能长期挂着
    if jp_cnt > 20:
        errs.append(f"[JP 超红线] {jp_cnt} > 20，需实现或降级 M")
    elif jp_cnt > 12:
        warns.append(f"[JP 过多] {jp_cnt} > 12，建议分批实现")

    for w in warns:
        print("warn ", w)
    for e in errs:
        print("error", e)
    print(f"\n规则 {len(rules)} / 禁则 {len(bans)} / 映射 {len(RULE_GATE)}"
          f" / J {sum(v[0]=='J' for v in RULE_GATE.values())}"
          f" / JP {sum(v[0]=='JP' for v in RULE_GATE.values())}"
          f" / T {sum(v[0]=='T' for v in RULE_GATE.values())} / M {m_cnt}")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
