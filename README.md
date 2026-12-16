# ziping 八字命理 skill

> **不是又一个"赛博算命 prompt"。** 这套 skill 把八字分析做成了一条**带门禁的流水线**：每条断语都要过规则、过证据、过机检——`audit_reading.py` 不通过 0 error，报告就不许交付。

当前版本：v11.61（2026-12-13）

## 为什么它和别的八字 skill 不一样

大多数命理 skill 是「排盘脚本 + 九本典籍摘要 + 让 AI 自由发挥」。ziping 的做法相反：**先立规矩，再谈断语**。

| | 常见八字 skill | ziping |
|---|---|---|
| 产出方式 | AI 读典籍后自由分析 | 161 条规则 + 142 条禁则 + 299 条门禁映射，逐条对照 |
| 防胡说 | 靠模型自觉 | `audit_reading.py`（200+ 项检查）＋ `check_expression.py`，机检不过不许出报告 |
| 证据边界 | 常把倾向写成事实 | 强制「势 → 流 → 象」三级证据链；无依据不写、弱证只写倾向 |
| 隐私 | 常带真实案例 | 不含任何案例数据；导出前有 `check_privacy.py` 扫个人标识 |
| 可验证 | 宣称"准确率 93%" | 提供 `--selftest` 自测，全绿可复现 |

举几个它**会拦下**的典型问题（同类 skill 常见）：

- 父母星全盘不现，却写出"父亲如何如何"的画像 → 拦下；只登记星证状态与父母门户的位置关系，明确不推现实亲疏、照料、到场。
- 把大门、流年的结构趋势写成"必然发生某事" → 拦下；强制给出可观察的事务类型，保留条件与可能性语气。
- 正文泄露十神、格局、调候术语 → 拦下；术语只进节末的盘面依据行。
- 同盘不同季节重复同一套话 → 拦下；要求回到本盘专属的干支、十神、宫位。

## 安装

各 AI agent 读取 skill 的目录不同；把本仓库放入你的 agent 实际读取的 skill 目录，并保证目录名为 `ziping`。

```bash
# 方式一：git clone（把 <技能目录> 换成你的 agent 实际读取的目录）
git clone https://github.com/Lucy7788-maker/ziping-skill.git <技能目录>/ziping

# 方式二：从压缩包安装
rm -rf <技能目录>/ziping
unzip ziping.zip -d <技能目录>/
```

安装后确认 `<技能目录>/ziping/SKILL.md` 存在，并重启你的 agent。旧会话里已加载的 skill 不会自动换。

## 快速上手

在 agent 里直接说「帮我算八字」或「出一份全盘报告」，触发后按 `SKILL.md` 的 §〇 流程执行：

1. **排盘**：`python3 scripts/pai_pan.py --solar 1990-05-15 --shichen 午 --sex 男`
2. **填推演单**：按 `SKILL.md` 六阶六 GATE 逐阶落依据
3. **写解读**：七章骨架，白话优先、术语入节末盘面行
4. **过门禁**：
   ```bash
   python3 scripts/audit_reading.py --case <案卷目录>    # 0 error
   python3 scripts/check_expression.py --case <案卷目录>  # exit 0
   ```
5. **渲染**：`python3 scripts/render_report.py --case <案卷目录>`（脚本会先跑双检，不过直接拒绝）

> 说明：本仓库不含报告模板（模板属保密内容）。运行完整报告流水线前，按 `SKILL.md` 的模板结构自行准备 `案卷.md`、`推演单.md`、`解读_v7.3_七章.md`。

## 仓库内容范围

本仓库包含：

- `SKILL.md`：skill 入口与总纲；
- `references/`：判法规则、参考文档与校勘资料；
- `scripts/`：排盘、解读审计、表达检查、PDF 渲染等工具脚本；
- `CHANGELOG.md`/`README.md`：版本说明与安装文档。

## 自检

```bash
python3 scripts/audit_reading.py --selftest
python3 scripts/check_expression.py --selftest
python3 scripts/rule_coverage.py
```

两个 selftest 都应 PASS；`rule_coverage.py` 跑一遍确认 JP 0（规则／禁则／映射全接线）。这些自测用来验证规则与映射没有断线，改任何规则后都应先跑一遍。

## 报告模式

用户明确说「出报告／全盘／PDF」才进报告模式；只问一个问题先走问事快答。

用户要 PDF 时，先跑：

```bash
python3 <技能目录>/ziping/scripts/render_report.py --case <案卷目录>
```

默认同时生成 HTML 和 PDF；只有实际报错（如 Chrome 缺失）才改交付格式。`--no-pdf` 只用于用户明确只要 HTML。

## 许可

MIT License，详见 [LICENSE](LICENSE)。
