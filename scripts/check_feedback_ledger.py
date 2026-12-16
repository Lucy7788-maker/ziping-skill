#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_feedback_ledger.py — 规则194 验前事登记的结构完整性机检（v11.60 P1）。

用法：
    python3 scripts/check_feedback_ledger.py            # 校验 golden/feedback-ledger.json
    python3 scripts/check_feedback_ledger.py --selftest # 自测

只做**形式检查**（能结构化判定的部分），语义真伪仍人工终检：
  - 每条 entry 须含规则194 五件：原判/实际/失效点/修订/复验
  - 状态与复验数一致：verified 要求 replications ≥2；candidate 时不得声称已升定则
  - 规则号须能在 SKILL.md 找到（防写错号）
  - 反馈原话不得为空（防空洞登记）
  - id 唯一、source_case 目录存在（防指向不存在的案卷）
语义项（失效点分析对不对、修订是否通用、复验是否真通过）列人工终检。
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "golden" / "feedback-ledger.json"
SKILL = ROOT / "SKILL.md"
CASES = Path.home() / "ziping-cases"
REQUIRED = ("original", "actual", "failure_point", "revision", "replications")


def check_feedback_ledger(data, skill_text, cases_root):
    errs, warns = [], []
    entries = data.get("entries", [])
    if not isinstance(entries, list) or not entries:
        return ["[规则194] ledger 无 entries"], []
    seen = set()
    skill_rules = set(re.findall(r"^\*\*规则\s*(\d+)（", skill_text, re.M))
    for i, e in enumerate(entries):
        tag = e.get("id", f"#{i}")
        if tag in seen:
            errs.append(f"[规则194] id 重复：{tag}")
        seen.add(tag)
        # 五件齐全
        for f in REQUIRED:
            if f not in e or (isinstance(e[f], str) and not e[f].strip()):
                errs.append(f"[规则194] {tag} 缺五件字段：{f}")
        # 反馈原话非空
        if not str(e.get("feedback_raw", "")).strip():
            errs.append(f"[规则194] {tag} feedback_raw 为空")
        # 状态与复验数一致
        st = e.get("status", "")
        reps = e.get("replications", [])
        if st == "verified" and len(reps) < 2:
            errs.append(f"[规则194] {tag} 状态 verified 但复验盘仅 {len(reps)} 个（须≥2）")
        if st not in ("candidate", "verified", "anchor"):
            errs.append(f"[规则194] {tag} 状态非法：{st}")
        if st == "candidate" and "定则" in str(e.get("verify_note", "")) and "不得" not in str(e.get("verify_note", "")):
            warns.append(f"[规则194] {tag} candidate 状态的备注含「定则」字样，核对是否误升")
        # 规则号可解析
        for r in e.get("rules_touched", []):
            if str(r) not in skill_rules:
                errs.append(f"[规则194] {tag} 规则号 {r} 在 SKILL.md 不存在")
        # source_case 目录存在（anchor/candidate 都查）
        sc = e.get("source_case", "")
        if sc and not (cases_root / sc).exists():
            warns.append(f"[规则194] {tag} source_case 目录不存在：{sc}")
    return errs, warns


def selftest():
    base = {
        "id": "T1", "source_case": "样例案卷_20000101",
        "feedback_raw": "测试反馈", "original": "原判", "actual": "实际",
        "failure_point": "失效点", "revision": "修订", "replications": [],
        "rules_touched": ["194"], "status": "candidate", "verify_note": "候选"
    }
    import copy
    # 正例
    e, w = check_feedback_ledger({"entries": [base]}, "**规则 194（x）**：", Path("/tmp/no_cases"))
    assert not e, f"正例误报：{e}"
    # verified 但复验<2 → err
    b = copy.deepcopy(base); b["status"] = "verified"
    e, _ = check_feedback_ledger({"entries": [b]}, "**规则 194（x）**：", Path("/tmp/no_cases"))
    assert any("复验盘" in x for x in e), f"verified 复验不足未报：{e}"
    # 缺字段 → err
    b = copy.deepcopy(base); del b["failure_point"]
    e, _ = check_feedback_ledger({"entries": [b]}, "**规则 194（x）**：", Path("/tmp/no_cases"))
    assert any("failure_point" in x for x in e), f"缺字段未报：{e}"
    # 规则号不存在 → err
    b = copy.deepcopy(base); b["rules_touched"] = ["999"]
    e, _ = check_feedback_ledger({"entries": [b]}, "**规则 194（x）**：", Path("/tmp/no_cases"))
    assert any("规则号 999" in x for x in e), f"错误规则号未报：{e}"
    # id 重复 → err
    b = copy.deepcopy(base); b["id"] = "T1"
    e, _ = check_feedback_ledger({"entries": [base, b]}, "**规则 194（x）**：", Path("/tmp/no_cases"))
    assert any("id 重复" in x for x in e), f"重复 id 未报：{e}"
    print("check_feedback_ledger selftest：PASS")
    return 0


def main():
    if "--selftest" in sys.argv:
        return selftest()
    if not LEDGER.exists():
        print(f"[规则194] ledger 缺失：{LEDGER}")
        return 1
    data = json.loads(LEDGER.read_text(encoding="utf-8"))
    skill = SKILL.read_text(encoding="utf-8") if SKILL.exists() else ""
    errs, warns = check_feedback_ledger(data, skill, CASES)
    for w in warns:
        print("warn ", w)
    for e in errs:
        print("error", e)
    n = len(data.get("entries", []))
    cand = sum(1 for e in data.get("entries", []) if e.get("status") == "candidate")
    ver = sum(1 for e in data.get("entries", []) if e.get("status") == "verified")
    print(f"\n反馈登记：{n} 条（候选 {cand} / 已验证 {ver}）")
    if errs:
        print(f"校验 FAIL：{len(errs)} error")
        return 1
    print("校验 PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
