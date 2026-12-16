#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""regression.py — ziping skill 黄金回归集一键验证（v11.60 建立）。

用法：
    python3 scripts/regression.py            # 跑全套回归
    python3 scripts/regression.py --update   # 刷新基线指纹（确认 warn 变化合理后）

检查项：
  硬门禁（FAIL 即退出码 1）：
    1. audit_reading.py --selftest        0 断言失败
    2. check_expression.py --selftest     PASS
    3. rule_coverage.py                   零 error
    4. check_feedback_ledger.py   规则194 反馈登记结构完整
    5. 黄金集每案 audit 0 error + check_expression rc=0
    6. 规则194 事实锚点：本地锚点案 婚期 2026 仍在案卷
  软指纹（变化只提示、不 FAIL，因为收紧规则会合理增 warn）：
    - 每案 audit warn 数与 warn 分类分布
    - rule_coverage 的规则/映射计数

设计原则：回归脚本本身零第三方依赖，只调 skill 自己的脚本 + 标准库。
黄金集清单见 golden/cases.json；新增黄金案须先确认双检全绿再纳入。
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
GOLDEN = ROOT / "golden" / "cases.json"
CASES = Path.home() / "ziping-cases"


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def collect(case_name):
    """跑单案 audit，返回 (error, warn, warn_classes)。"""
    p = CASES / case_name
    _, audit = run(["python3", str(SCRIPTS / "audit_reading.py"), "--case", str(p)])
    m_err = re.search(r"(\d+) error", audit)
    m_warn = re.search(r"(\d+) warn", audit)
    err = int(m_err.group(1)) if m_err else audit.count("[ERROR]")
    warn = int(m_warn.group(1)) if m_warn else audit.count("[WARN]")
    wc = re.search(r"warn 分类[：:]\s*(.+)", audit)
    return err, warn, (wc.group(1).strip() if wc else "")


def collect_expr_rc(case_name):
    p = CASES / case_name
    rc, _ = run(["python3", str(SCRIPTS / "check_expression.py"), "--case", str(p)])
    return rc


def main():
    update = "--update" in sys.argv
    hard_fail = []
    soft_diff = []
    print("=== ziping skill 黄金回归集 ===")
    print(f"skill: {ROOT}")

    # 门禁 1-2: selftest
    for label, script in [("audit selftest", "audit_reading.py"),
                          ("check_expression selftest", "check_expression.py")]:
        rc, out = run(["python3", str(SCRIPTS / script), "--selftest"])
        ok = "Traceback" not in out and "AssertionError" not in out
        if script == "check_expression.py":
            ok = ok and "PASS" in out
        print(f"[{'PASS' if ok and rc == 0 else 'FAIL'}] {label}")
        if not (ok and rc == 0):
            hard_fail.append(label)

    # 门禁 3: rule_coverage
    rc, out = run(["python3", str(SCRIPTS / "rule_coverage.py")])
    nerr = len(re.findall(r"^error ", out, re.M))
    cov = re.search(r"规则 (\d+) / 禁则 (\d+) / 映射 (\d+)", out)
    cov_sig = cov.group(0) if cov else "(未解析)"
    print(f"[{'PASS' if nerr == 0 and rc == 0 else 'FAIL'}] rule_coverage  {cov_sig}")
    if nerr or rc:
        hard_fail.append("rule_coverage")
        print(out[-800:])

    # 门禁 3b: 规则194 反馈登记结构
    rc, out = run(["python3", str(SCRIPTS / "check_feedback_ledger.py")])
    ok = rc == 0 and "校验 PASS" in out
    nentry = re.search(r"反馈登记：(\d+) 条", out)
    print(f"[{'PASS' if ok else 'FAIL'}] feedback ledger  {nentry.group(0) if nentry else ''}")
    if not ok:
        hard_fail.append("feedback-ledger")
        print(out[-800:])

    # 门禁 4+5 + 软指纹
    if not GOLDEN.exists():
        print(f"[FAIL] 黄金集清单缺失: {GOLDEN}")
        return 1
    cases = json.loads(GOLDEN.read_text(encoding="utf-8"))
    updated = []
    for c in cases:
        name = c["case"]
        p = CASES / name
        if not (p / "案卷.md").exists():
            print(f"[FAIL] {name}: 案卷目录不存在")
            hard_fail.append(name)
            continue
        err, warn, warn_cls = collect(name)
        expr_rc = collect_expr_rc(name)
        ok = (err == c["audit_error"] == 0 and expr_rc == 0)
        print(f"[{'PASS' if ok else 'FAIL'}] {name}: audit {err}err/{warn}warn, expr rc={expr_rc}")
        if not ok:
            hard_fail.append(name)
        # 软指纹比对
        if warn != c["audit_warn"]:
            soft_diff.append(f"{name}: warn {c['audit_warn']} → {warn}")
        if warn_cls != c["warn_classes"]:
            soft_diff.append(f"{name}: warn 分类变化")
        rec = dict(c)
        rec["audit_warn"] = warn
        rec["warn_classes"] = warn_cls
        rec["check_expr_rc"] = expr_rc
        updated.append(rec)

        # 门禁 5: 规则194 事实锚点（本地锚点案婚期 2026）
        if c.get("anchor") or "锚点" in name:
            juan = (p / "案卷.md").read_text(encoding="utf-8", errors="ignore")
            anchor = bool(re.search(r"结婚年份[：:]\s*2026", juan))
            print(f"[{'PASS' if anchor else 'FAIL'}]   事实锚点: 婚期 2026 在案卷")
            if not anchor:
                hard_fail.append(name + " 事实锚点")

    if update and not hard_fail:
        GOLDEN.write_text(json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("\n[UPDATE] 基线指纹已刷新")

    if soft_diff and not update:
        print("\n--- 软指纹差异（提示，不判 FAIL；合理时用 --update 刷新）---")
        for d in soft_diff:
            print("  ~", d)

    print("\n" + "=" * 50)
    if hard_fail:
        print(f"回归 FAIL：{len(hard_fail)} 项 -> {hard_fail}")
        return 1
    print(f"回归全绿：{len(cases)} 黄金案 + 4 门禁 + 事实锚点")
    return 0


if __name__ == "__main__":
    sys.exit(main())
