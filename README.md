# ziping 八字命理 skill

当前版本：v11.61（2026-12-13）

## 安装

各 AI agent 读取 skill 的目录不同，常见为 `~/.workbuddy-ai/skills/`、`~/.trae-cn/skills/` 等；请放入实际读取目录，并保证目录名为 `ziping`。

```bash
# 方式一：git clone
git clone https://github.com/Lucy7788-maker/ziping-skill.git ~/.workbuddy-ai/skills/ziping

# 方式二：从压缩包安装
rm -rf ~/.workbuddy-ai/skills/ziping
unzip ziping.zip -d ~/.workbuddy-ai/skills/
```

安装后确认 `<技能目录>/ziping/SKILL.md` 存在，并重启你的 AI agent。旧会话里已加载的 skill 不会自动换。

## 仓库内容范围

本仓库只包含 **skill 的规则、参考文档与脚本**，以下内容属保密或隐私资产，**不随仓库分发**：

- `templates/`（案卷、推演单、解读报告模板）——报告模板属保密内容；
- `golden/`（黄金回归集、反馈登记台账）——含真实用户反馈与生辰信息；
- 本地案卷（`~/ziping-cases/`）与任何真实案例稿件。

因此 `render_report.py` 等脚本在无 `templates/` 时会跳过模板样式，仅按内置样式渲染；`audit_reading.py --selftest` 在无模板时跳过模板文件检查。需要完整报告流水线时，请在本地把模板放回 `templates/`。

## 自检

```bash
python3 scripts/audit_reading.py --selftest
python3 scripts/check_expression.py --selftest
python3 scripts/rule_coverage.py
```

两个 selftest 都应 PASS；`rule_coverage.py` 跑一遍确认 JP 0（规则／禁则／映射全接线）。

## 报告模式

用户明确说「出报告／全盘／PDF」才进报告模式；只问一个问题先走问事快答。

用户要 PDF 时，先跑：

```bash
python3 <技能目录>/ziping/scripts/render_report.py --case <案卷目录>
```

默认同时生成 HTML 和 PDF；只有实际报错（如 Chrome 缺失）才改交付格式。`--no-pdf` 只用于用户明确只要 HTML。
