# ziping 八字命理 skill

当前版本：v11.61（2026-12-13）

## 安装

Trae 读取的技能目录为 `~/.trae-cn/skills/`；WorkBuddy 等其他环境常见为 `~/.workbuddy-ai/skills/` 或 `~/.workbuddy/skills/`。先清旧版，再放入实际读取的目录（目录名 `ziping`）：

```bash
# 方式一：git clone（私有仓库需已登录）
git clone <仓库地址> ~/.workbuddy-ai/skills/ziping

# 方式二：从压缩包安装
rm -rf ~/.trae-cn/skills/ziping
unzip ziping.zip -d ~/.trae-cn/skills/
```

安装后确认 `<技能目录>/ziping/SKILL.md` 存在，并重启宿主应用。旧会话里已加载的 skill 不会自动换。

## 自检

```bash
SKILL=~/.trae-cn/skills/ziping   # 改成你的实际安装目录
python3 $SKILL/scripts/audit_reading.py --selftest
python3 $SKILL/scripts/check_expression.py --selftest
```

两个 selftest 都应 PASS；`rule_coverage.py` 跑一遍确认 JP 0（规则／禁则／映射全接线）。

## 样例案卷（回归基准）

案卷存放在本地 `~/ziping-cases/`（不进本仓库）。案卷分两类：

- **现行口径基准样例**：按 v7.3 七章＋v11.42+ 口径生成，`audit_reading` 0 error、`check_expression` exit 0，双检全绿；跑 `--case` 回归时以它为准。
- **历史底稿**：生成于 v11.41／v11.42 口径反转前，字数下限（旧 350–480）与流年字段（无独立「可能发生」段）已过期，过不了现行门禁属正常；**不作回归基准**，仅作同盘查档复用底稿。用户要重出时，按现行口径从底稿改写正文，不直接交付旧稿。

`golden/`（黄金回归集清单、反馈登记台账）仅本地保留，**不随本仓库分发**，以避免泄露真实用户反馈与生辰信息；如需跑 `scripts/regression.py`，请在本地自备案卷与 `golden/` 数据。

判法层无硬错（无库属／星类／强弱判错的 error），过期项均为结构与字数口径。

## 报告模式

用户明确说「出报告／全盘／PDF」才进报告模式；只问一个问题先走问事快答。

用户要 PDF 时，先跑：

```bash
python3 ~/.trae-cn/skills/ziping/scripts/render_report.py --case <案卷目录>
```

默认同时生成 HTML 和 PDF；只有实际报错（如 Chrome 缺失）才改交付格式。`--no-pdf` 只用于用户明确只要 HTML。
