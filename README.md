# ziping 八字命理 skill

English summary ↓ ・ [中文说明](#中文说明) ・ MIT License

> **ZIPING** — a verifiable BaZi (Chinese Four Pillars astrology) skill for AI agents.
> Not another "let the LLM improvise your fortune" prompt: **161 rules + 142 prohibitions + 299 gate mappings**, enforced by **215 automated audit checks** and **14 expression checks**. Every claim in a report must trace back to the chart; if the audit fails, no report is produced.
>
> - **Rules-first, not vibe-first.** Ten-gods positioning before pattern; evidence chain required for every statement.
> - **Machine-checkable.** `audit_reading.py`, `check_expression.py`, `rule_coverage.py` catch hallucination, hedging, and template reuse.
> - **Pure Python stdlib.** No dependencies; runs offline.
> - **Install:** clone this repo into your agent's skill directory as `ziping/`, then say "算个八字" (or "run a full BaZi report").
>
> Repository: `https://github.com/Lucy7788-maker/ziping-skill`

当前版本：v11.61（2026-12-13）

![demo](docs/demo-screenshot.png)

---

<a id="中文说明"></a>

## 中文说明

## 解盘方式

**以十神定位入式，不以格局入式。** 绝大多数命盘落在普通格局，格局是升级项，未触发不得套用。从日主出发看十神落位，其次看调候、再看强弱，最后才看格局。

- 任何断语须能回指「**势 → 流 → 象**」三级证据链，不可跳级；「象」指星、宫落到十神与状态类型，四要素（星、宫、势、流）是取材清单，不是另一套写作链。
- 对外表达白话优先：术语只进节末的「盘面」依据行，一句只说一层意思；同样的意思全稿只说一次。
- 对外描述要回指本盘专属的干支／十神／宫位，落成**可观察的行为或生活场面**；把这句话换到别的盘或陌生人身上仍成立，就删或重写。
- 古籍引文只取白名单，清单外一律作大意表述。

## 依据

依据来自九本经典命理典籍的系统化整理，与逐条校勘的规则库：

- `references/` 收录 46 份判法规则、参考文档与校勘资料，覆盖十神定位、调候取用、强弱判定、格局成败、六亲、婚姻、健康、流年大运推演等。
- 规则不是拍脑袋凑的：每条修订都可溯源到 `CHANGELOG.md`，歧义回查 `references/conflicts.md`，不临场自行调和。
- 条目之间有三类约束：**规则**（必须遵守）／**禁则**（不得触碰）／**门禁映射**（由哪个脚本哪项检查兜底），三者全接线，空挂即报「JP 0」。
- 与同类项目最大的不同：这里不靠模型自觉，靠**可执行的检查**。`audit_reading.py` 有 215 项检查，`check_expression.py` 有 14 项，另配 69 组自测。

## 流程

报告模式固定走六阶六 GATE，先收证据再落断语：

1. **§〇 入口路由**：确认出生数据与时间精度；用户口述确认的按流程走，不反复追问。
2. **排盘与验盘前置**：`pai_pan.py` 排四柱、大运、流年；验盘结论出具前不得进入任何断语。
3. **六亲取证**：父母星、父母门户分别核验，星证不现的只登记状态与位置关系，不补画像。
4. **大运流年**：落到可观察的事务类型（报价、交付、续约、结算、维护成本……），保留条件与可能性语气，不写必然事件。
5. **对外解读**：按报告模板写作，白话优先，术语入节末盘面行。
6. **双检门禁与渲染**：
   ```bash
   python3 scripts/audit_reading.py --case <案卷目录>    # 0 error
   python3 scripts/check_expression.py --case <案卷目录>  # exit 0
   python3 scripts/render_report.py --case <案卷目录>     # 先跑双检，不过拒绝渲染
   ```

用户只问一件事 → 走**问事快答**；用户说「报告／全盘／详细／PDF」→ 走**报告模式**。安装后本仓库自带自检：

```bash
python3 scripts/audit_reading.py --selftest
python3 scripts/check_expression.py --selftest
python3 scripts/rule_coverage.py
```

两个 selftest 都应 PASS；`rule_coverage.py` 确认 JP 0（规则／禁则／映射全接线）。

## 边界

这套流程刻意划了四条红线，用来防止把命理推演写成江湖断言：

- **证据不足不写**。没有星、没有宫、没有流，就不补故事。父母星全盘不现，只登记「父＝偏财辛金无独立星证、母＝正印甲木无独立星证」与门户位置关系，明确不据此推亲疏、相处、照料、到场。
- **结构趋势不等于事件**。大运流年的结构只给倾向与议题类型，保留「可能／容易／不等于」等条件语气，不把趋势写成必然发生。
- **位置关系只登记不转写**。冲合刑害破只记录引用关系，不由此推现实亲疏或是否到场。
- **不给性格贴标签**。性格底色要落到具体的说话、做事场面；换成陌生人仍成立的抽象标签算没写到位，须重写。

## 隐私

隐私是接单即生效的硬规则（见 `references/privacy.md`），不是一句承诺：

- **最小必要**：只收阳历生日、出生钟点区间、出生地（到经度）、性别、现居地（到市）、4–6 件带年份的事实；不主动索取身份证号、手机号、详细住址、病历原文。
- **代号化落盘**：目录与正文一律用代号，真实姓名不落盘；必要时单独存 `_id_map.tsv`，且该文件不进任何导出物。
- **本地闭环**：数据只存本机 `~/ziping-cases/`；禁止联网工具携带姓名、生日、住址；不外发，除非用户明确要求且已脱敏。
- **不写全局记忆**：第三方命主的生日、健康、六亲事件只存案卷，不写入跨会话长期记忆。
- **导出必过检**：HTML／PDF／分享前必过 `scripts/check_privacy.py`，命中硬错误即不导出。
- **删除权与告知**：用户可随时要求删除案卷与相关记录；首单告知一次「收什么、存哪、给谁看、怎么删」。

---

## 安装

各 AI agent 读取 skill 的目录不同；把本仓库放入你的 agent 实际读取的 skill 目录，并保证目录名为 `ziping`。

```bash
# 方式一：git clone（把 <技能目录> 换成你的 agent 实际读取的目录）
git clone https://github.com/Lucy7788-maker/ziping-skill.git <技能目录>/ziping

# 方式二：从 Release 下载 zip 解压
unzip ziping-skill-v11.61.zip -d <技能目录>/
```

安装后确认 `<技能目录>/ziping/SKILL.md` 存在，并重启你的 agent。旧会话里已加载的 skill 不会自动换。

## 快速上手

在 agent 里直接说「帮我算八字」或「出一份全盘报告」即可触发：

1. **排盘**：`python3 scripts/pai_pan.py --solar 1990-05-15 --shichen 午 --sex 男`
2. **填推演单**：按 `SKILL.md` 逐阶落依据
3. **写解读**：按报告模板写作，白话优先、术语入节末盘面行
4. **过门禁**：`audit_reading.py --case <案卷> ` 0 error ＋ `check_expression.py --case <案卷>` exit 0
5. **渲染**：`render_report.py --case <案卷>`（先跑双检，不过即拒绝）

> 说明：本仓库不含报告模板（模板属保密内容）。运行完整报告流水线前，按 `SKILL.md` 的规则自行准备案卷与推演单，并按报告模板的写法出解读稿。

## 仓库内容范围

本仓库包含：

- `SKILL.md`：skill 入口与总纲；
- `references/`：判法规则、参考文档与校勘资料；
- `scripts/`：排盘、解读审计、表达检查、PDF 渲染等工具脚本；
- `CHANGELOG.md`/`README.md`：版本说明与安装文档。

## 报告模式

用户明确说「出报告／全盘／PDF」才进报告模式；只问一个问题先走问事快答。

用户要 PDF 时，先跑：

```bash
python3 <技能目录>/ziping/scripts/render_report.py --case <案卷目录>
```

默认同时生成 HTML 和 PDF；只有实际报错（如 Chrome 缺失）才改交付格式。`--no-pdf` 只用于用户明确只要 HTML。

## 参与与反馈

欢迎提 Issue 或发起 Discussion：

- 报错／误判：说明是哪条规则、哪个机检函数、输入了什么样的盘；
- 规则修订建议：附古籍依据或实盘反例更好；
- 提交新的 `references/` 条目或脚本改进，直接开 PR。

仓库不含真实案例数据与报告模板（模板属保密内容），请不要在 Issue 里粘贴真实命主的生日与家庭信息。

## 许可

MIT License，详见 [LICENSE](LICENSE)。
