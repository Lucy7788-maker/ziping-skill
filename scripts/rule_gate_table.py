# -*- coding: utf-8 -*-
"""规则 ↔ 门禁 对照映射表。
值：("J",[函数名…]) | ("JP",[函数名…]) | ("T",路径) | ("M",判据)
维护四步（见 SKILL.md 3.4 末尾）：
1. 改规则→同步改本表→跑 rule_coverage.py→绿了才算改完
2. 加规则先想好执行者；想不出只能 M，M 超 20% 即打回
3. 写新 check 先占 JP，实现后转 J；JP 挂两版未实现→删或降 M
4. 禁则与规则共用函数允许，但表里必须逐条写出
"""
R, P = "R", "P"
_J, _JP, _T, _M = {}, {}, {}, {}     # 末尾合并为 RULE_GATE

# ── 规则 ───────────────────────────────────────────────
_M[(R, 1)]  = "取格名为升级项：核对断语是否先有十神定位"
_M[(R, 2)]  = "抽 3 条断语回指 势→流→象，跳级即不合格"
_M[(R, 3)]  = "抽 5 条关键断语，须各有依据句与置信档"
_M[(R, 4)]  = "交付前把存疑处逐条对 conflicts.md"
_J[(R, 5)] = ["check_citation_whitelist"]   # v3.4.1 已实现：伪引文拦下＋未入白名单者不得加引号
_J[(R, 6)]  = ["check_gates", "check_prereg"]
_T[(R, 7)]  = "scripts/pai_pan.py"
_M[(R, 8)]  = "五域各查末句是否有一句可删不影响结论的白话"
_J[(R, 9)]  = ["check_plain_language"]
_J[(R, 10)] = ["check_benxian_age"]
_J[(R, 11)] = ["check_report_order", "check_section_titles"]
_J[(R, 12)] = ["check_plain_language", "check_term_density_s4",
               "check_liunian_plain"]  # v3.4.0 全量反转：配额制＋§八 两处豁免
_J[(R, 13)] = ["check_shishen_on_person", "check_si_to_person"]
_J[(R, 14)] = ["check_liuqin_six"]
_J[(R, 15)] = ["check_generic", "check_specific_anchor"]
_J[(R, 16)] = ["check_dayun_human"]
_J[(R, 17)] = ["check_no_appendix"]
_J[(R, 18)] = ["check_dayun_all"]
_J[(R, 19)] = ["check_dayun_no_advice", "check_liuqin_no_advice"]
_J[(R, 20)] = ["check_liunian_fields", "check_liunian_plain",
              "check_future_window", "check_liunian_exec",
              "check_liunian_basis", "check_no_domain_fields",
              "check_liunian_state", "check_liunian_events",
              "check_liunian_timing"]  # v7.0 整撤 check_domain_enum，换反向锁定
_J[(R, 21)] = ["check_character"]
_J[(R, 22)] = ["check_zonglun", "check_er_section_stake"]
_J[(R, 23)] = ["check_no_appendix"]
_J[(R, 24)] = ["check_nine"]
_J[(R, 25)] = ["check_benxian_table", "check_benyun_rich"]
_J[(R, 26)] = ["check_life_five_names"]
_J[(R, 27)] = ["check_life_five_names", "check_life_slots", "check_slot_shape"]
_J[(R, 28)] = ["check_liuqin_six", "check_c28_gongwei", "check_liuqin_c44_g1g2g3"]
_J[(R, 29)] = ["check_stock_phrases"]
# v3.0.0：规则30/36已撤（skill不管跨盘），RETIRED集合单列不进RULE_GATE
# v3.4.0 全量反转：P121–P123（v3.2.0 术语分区三条）已撤，原位标「已撤」不重号；
# 与 R30/R36/P55/P62 同处置——不进 RULE_GATE、不计 M、不列人工终检单、不留旧绑定。
RETIRED = {(R, 30), (R, 36), (P, 55), (P, 62), (P, 121), (P, 122), (P, 123)}
# 规则层
_J[(R, 31)] = ["check_template_no_example"]
# v3.0.0：规则32改写为「当权者＋过多者一对贯穿」，但执行者check_axis_echo不变（扩展即好）
_J[(R, 32)] = ["check_axis_echo"]
_J[(R, 33)] = ["check_boundary_shape"]
_J[(R, 34)] = ["check_polarity"]
_J[(R, 35)] = ["check_c28_gongwei"]
# v3.0.0：规则36已撤
# _J[(R, 36)] = ["check_cross_report_section_lcs", "check_section_titles"]
_J[(R, 37)] = ["check_advantages"]
_J[(R, 38)] = ["check_advantages", "check_career_adapt"]
_J[(R, 39)] = ["check_boundary_shape"]
_J[(R, 40)] = ["check_polarity", "check_counter_condition"]
_J[(R, 41)] = ["check_64_not_restate"]
_J[(R, 42)] = ["check_plain_leak"]
_J[(R, 43)] = ["check_eval_voice"]
_J[(R, 44)] = ["check_concrete_action"]
_J[(R, 45)] = ["check_particles"]
_J[(R, 46)] = ["check_slot_shape"]
_J[(R, 47)] = ["check_plain_leak", "check_yin_layer"]   # v3.4.0 追加印三层，保留原绑定
_J[(R, 48)] = ["check_track_priority", "check_pair_coverage", "check_reverse_trigger",
              "check_yongshen_absent", "check_liunian_gan_he", "check_dayun_kongwang"]
_J[(R, 49)] = ["check_er_no_summary"]
_J[(R, 50)] = ["check_er_no_summary"]
_J[(R, 51)] = ["check_character"]
_J[(R, 52)] = ["check_liuqin_six", "check_liuqin_relation_shape"]  # v3.4.0 星不现一句式
_J[(R, 53)] = ["check_life_five_names", "check_life_slots"]
_J[(R, 54)] = ["check_career_adapt"]
_J[(R, 55)] = ["check_character"]
_J[(R, 56)] = ["check_para_anchor"]
_J[(R, 57)] = ["check_fact_home", "check_summary_slots", "check_global_repeat"]
_J[(R, 58)] = ["check_offchart_fact"]
_J[(R, 59)] = ["check_offchart_fact"]
_J[(R, 60)] = ["check_ledger_quote"]
_J[(R, 61)] = ["check_fact_home"]

# ── v2.1.0 语言层三级／职业两轴（62–67）──
_J[(R, 62)] = ["check_abstract_quota", "check_concrete_action", "check_vague_words", "check_term_gloss", "check_section_stock"]
_J[(R, 63)] = ["check_si_three"]
_J[(R, 64)] = ["check_spouse_type"]
_J[(R, 65)] = ["check_no_danwei", "check_career_mode"]
_J[(R, 66)] = ["check_advantages"]
_M[(R, 67)] = "语言层三级：内容硬拦、语感只提醒、句式撤销——人工确认无越级"

# ── 禁则 ───────────────────────────────────────────────
_J[(P, 1)]  = ["check_pattern_shortcut"]
_J[(P, 2)]   = ["check_health_redline"]
_J[(P, 3)]   = ["check_health_redline"]
_J[(P, 4)]  = ["check_moral_verdict"]
_J[(P, 5)]   = ["check_shensha_whitelist"]
_J[(P, 6)]   = ["check_shishen_on_person"]
_J[(P, 7)]  = ["check_no_variant_quote"]
_M[(P, 8)]   = "双胞胎/同盘：确认已走 calendar-and-chart.md 5.3–5.5"
_J[(P, 9)]  = ["check_citation_whitelist"]   # v3.4.1 已实现
_M[(P, 10)]  = "跨时辰边界：确认已列候选盘或已取精确时刻"
_M[(P, 11)]  = "断迁移/婚动/职务变动前，确认推演单有动象清单"
_J[(P, 12)]  = ["check_xiji_section"]
_J[(P, 13)] = ["check_xiji_no_score"]
_J[(P, 14)] = ["check_chong_no_judge"]
_J[(P, 15)]  = ["check_health_redline"]
_J[(P, 16)] = ["check_kongwang_no_strength"]
_J[(P, 17)]  = ["check_gates"]
_J[(P, 18)]  = ["check_reverse_proof"]
_M[(P, 19)]  = "盘外身份：确认未由命局反推身份，只改称谓与应事路径"
_M[(P, 20)]  = "确认无「盘先预测、用户后确认」表述；盲测已入 H 账"
_J[(P, 21)]  = ["check_plain_language", "check_plain_leak"]
_J[(P, 22)]  = ["check_reverse_proof"]
_J[(P, 23)]  = ["check_5b"]
_J[(P, 24)]  = ["check_plain_language"]
_J[(P, 25)]  = ["check_liuqin_six"]
_J[(P, 26)]  = ["check_stock_phrases"]
_J[(P, 27)]  = ["check_dayun_all"]
_J[(P, 28)]  = ["check_dayun_all"]
_J[(P, 29)]  = ["check_advice_targeted"]
_J[(P, 30)]  = ["check_report_order"]
_J[(P, 31)]  = ["check_no_verify_in_liunian"]
_J[(P, 32)]  = ["check_dingpan_no_sizhu_table"]
_J[(P, 33)]  = ["check_shishen_on_person", "check_er_no_summary"]
_J[(P, 34)]  = ["check_chapter4_length"]
_J[(P, 35)]  = ["check_no_history_in_header", "check_header_gen_date"]
_J[(P, 36)]  = ["check_liuqin_star_mapping"]
_J[(P, 37)] = ["check_no_canggan_section"]
_J[(P, 38)]  = ["check_liunian_exec", "check_liunian_basis"]  # v3.4.0 三段不齐
_J[(P, 39)]  = ["check_er_section_stake"]
_J[(P, 40)]  = ["check_shensha_section", "check_shensha_entry", "check_shensha_enum"]
_J[(P, 41)]  = ["check_no_appendix"]
_J[(P, 42)]  = ["check_liunian_basis", "check_liunian_exec"]  # v3.4.0 依据句／状态句
_J[(P, 43)]  = ["check_dayun_no_advice"]
_J[(P, 44)]  = ["check_liuqin_no_advice"]
_J[(P, 45)]  = ["check_nine"]
_J[(P, 46)]  = ["check_liuqin_six", "check_liuqin_relation_shape"]
_J[(P, 47)]  = ["check_liuqin_six"]
_J[(P, 48)]  = ["check_benxian_table"]
_J[(P, 49)]  = ["check_benyun_rich"]
_J[(P, 50)]  = ["check_life_five_names", "check_life_slots"]
_J[(P, 51)]  = ["check_liuqin_six", "check_c28_gongwei", "check_liuqin_relation_shape"]
_J[(P, 52)]  = ["check_liuqin_star_mapping"]
_J[(P, 53)]  = ["check_generic"]
_J[(P, 54)]  = ["check_cross_section_dup"]
# P55 已撤，见顶部 RETIRED
_J[(P, 56)]  = ["check_character"]
_J[(P, 57)]  = ["check_er_no_summary"]
_J[(P, 58)]  = ["check_career_adapt"]
_J[(P, 59)]  = ["check_health_redline"]
_J[(P, 60)]  = ["check_nine"]
_J[(P, 61)]  = ["check_template_no_example"]
# P62 已撤，见顶部 RETIRED
_J[(P, 63)]  = ["check_axis_echo"]
_J[(P, 64)]  = ["check_polarity"]
_J[(P, 65)]  = ["check_boundary_shape"]
_J[(P, 66)]  = ["check_c28_gongwei"]
_J[(P, 67)]  = ["check_advantages"]
_J[(P, 68)]  = ["check_advantages"]
_J[(P, 69)]  = ["check_boundary_shape"]
_J[(P, 70)]  = ["check_polarity", "check_counter_condition"]
_J[(P, 71)]  = ["check_64_not_restate"]
_J[(P, 72)]  = ["check_plain_leak"]
_J[(P, 73)]  = ["check_eval_voice"]
_J[(P, 74)]  = ["check_life_words"]
_J[(P, 75)]  = ["check_particles"]
_J[(P, 76)]  = ["check_quote_limit"]
_J[(P, 77)]  = ["check_slot_shape"]
_J[(P, 78)]  = ["check_internal_repeat"]
_J[(P, 79)]  = ["check_para_anchor"]
_J[(P, 80)]  = ["check_fact_home"]
_J[(P, 81)]  = ["check_offchart_fact"]
_J[(P, 82)]  = ["check_fact_home"]
_J[(P, 83)]  = ["check_future_window"]
_J[(P, 84)]  = ["check_plain_leak"]
_J[(P, 85)]  = ["check_life_slots", "check_liuqin_six"]
_J[(P, 86)] = ["check_ledger_quote"]

# ── v2.1.0 禁则 87–91 ──
_J[(P, 87)]  = ["check_abstract_quota"]
_J[(P, 88)]  = ["check_si_three"]
_J[(P, 89)]  = ["check_spouse_type", "check_expression_detail"]  # v3.1.1 收窄：禁成段事件／带时点情节，保留规则 44 一句动作句
_J[(P, 90)]  = ["check_no_danwei", "check_career_mode"]
_J[(P, 91)]  = ["check_advantages"]

# ── v3.0.0 新增规则 68–90（2026-11-14，2026-11-15 JP→J/M 分类）──
_J[(R, 68)] = ["check_axis_pair"]              # 主轴＝当权者＋过多者（对）——已实现
_M[(R, 69)] = "合能解克须量化：「减到几成」是语义判断，正则判不了真假（人工核对）"  # 真判不了
_J[(R, 70)] = ["check_no_literal_shishen"]      # 禁字面十神象——已实现
_J[(R, 71)] = ["check_stem_pairs"]              # 原局天干六对枚举——已实现
_J[(R, 72)] = ["check_dayun_enum"]              # 流年大运逐项枚举——已实现
_J[(R, 73)] = ["check_four_checks"]             # 四查（推演单）——已实现
_M[(R, 74)] = "三方力量账与判法链：「回指得上」是语义判断（人工核对推演单）"  # 真判不了
_J[(R, 75)] = ["check_ref_condition"]           # 每条主结论带反证条件——已实现
_J[(R, 76)] = ["check_axis_echo"]                # 主轴贯穿（一对）——扩展现有
_M[(R, 77)] = "事实冲突改判协议：走 C70 流程——先判失效点、撤机制不换说法、登记可验点、改通用规则、记入 conflicts.md"
_M[(R, 78)] = "交付自陈：交付消息须列三条核心判断及各自反证条件（人工核对）"
_J[(R, 79)] = ["check_tail_note"]               # 报告尾注两行固定——已实现
_J[(R, 80)] = ["check_overall_person"]            # 整体人——已实现（不再假降级）
_J[(R, 81)] = ["check_character", "check_five_layout"]  # 5.1 四点四段；5.x 470–530
_J[(R, 82)] = ["check_section_budget", "check_slot_length", "check_five_ranges"]  # v3.4.1 补子区间 5.2／5.3／5.4
_J[(R, 83)] = ["check_climate"]                  # 寒热燥湿四维——已实现
_J[(R, 84)] = ["check_palace_rel"]              # 6.1 日支状态——已实现
_J[(R, 85)] = ["check_family_type"]             # 家庭三型合冲皆排除——已实现
_J[(R, 86)] = ["check_direction"]               # 适配面方位取喜用——已实现
_J[(R, 87)] = ["check_dependency"]               # 章节依赖序（弱版：喜用/忌字 vs 方位/顺滞）——已实现
_J[(R, 88)] = ["check_consistency"]             # 一事实一说法——已实现
_J[(R, 89)] = ["check_three_sources"]            # §六 每格判据三取合冲必取——已实现
_M[(R, 90)] = "作用域：skill 只出单份报告，跨盘比对不在 skill 内（元规则，不映射函数）"

# ── v3.0.0 新增禁则 92–115（2026-11-14，2026-11-15 JP→J/M 分类）──
_J[(P, 92)]  = ["check_axis_pair"]               # 主轴只提其一——已实现
_J[(P, 93)]  = ["check_no_literal_shishen"]      # 字面十神象——已实现
_J[(P, 94)]  = ["check_axis_pair"]               # §四 4.2 只回指其一（主轴对检查覆盖）——已实现
_J[(P, 95)]  = ["check_ref_condition"]           # 主结论无反证条件——已实现
_J[(P, 96)] = ["check_overall_person"]             # 无整体人——已实现
_M[(P, 97)] = "5.1 六段式已废止（规则 81 改为四点四段），结构/字数由 check_character 与 check_five_layout 覆盖（v11.46）"
_J[(P, 98)]   = ["check_section_budget", "check_slot_length"]  # 篇幅配比超限（不再假绿）
_J[(P, 99)]  = ["check_climate"]                 # 寒热燥湿无月令依据——已实现
_J[(P, 100)] = ["check_palace_rel"]              # 6.1 关系挑战无日支依据——已实现
_J[(P, 101)] = ["check_family_type"]             # 家庭三型判据不足——已实现
_J[(P, 102)] = ["check_direction"]               # 方位取非喜用——已实现
_J[(P, 103)] = ["check_dependency"]               # 下游未回指上游指纹——已实现（弱版）
_J[(P, 104)] = ["check_consistency"]             # 一事实两说法——已实现
_J[(P, 105)] = ["check_three_sources"]            # §六 格缺必取面——已实现
_J[(P, 106)] = ["check_three_sources"]            # §六 格判据不足——已实现
_J[(P, 107)] = ["check_tail_note"]               # 报告尾注缺失——已实现
_M[(P, 108)]  = "上游改未回流下游（人工核对上游指纹链）"
_M[(P, 109)]  = "交付缺自陈（人工核对交付消息）"
_J[(P, 110)] = ["check_stem_pairs"]              # 原局天干六对未枚举——已实现
_J[(P, 111)] = ["check_axis_pair"]               # 被制者进主轴——已实现
_M[(P, 112)]  = "合能解克未量化：「减到几成」是语义判断（人工核对）"  # 真判不了
_J[(P, 113)] = ["check_dayun_enum"]              # 流年大运未逐项枚举——已实现
_J[(P, 114)] = ["check_four_checks"]             # 推演单四查缺项——已实现
_M[(P, 115)]  = "无判法链：「回指得上」是语义判断（人工核对）"  # 真判不了
# v3.1.0 表达层五条（执行者在 check_expression.py，判据在 references/expression-restraint.md）
# v3.1.3：(P,116) 收口——归一 key 已补「章属＋柱位＋运年」，升回 error 执行者 check_expression_kernel
_J[(P, 116)] = ["check_expression_kernel"]      # 判断核跨节复述（v3.1.3 升回 error）
_J[(P, 117)] = ["check_expression_layers"]      # 流年三层（大运为中介）
_J[(P, 118)] = ["check_expression_domain"]      # 主域／次域锁死五面枚举（v3.1.2）
_J[(P, 119)] = ["check_expression_liuqin"]     # 六亲套话／星不现写画像
_J[(P, 120)] = ["check_expression_detail",
                "check_expression_layers", "check_expression_domain",
                "check_expression_liuqin"]      # 出件前表达层总门禁（判项1挂账暂不入）

# ── v3.4.0 流年粒度（定稿 §3.3；2026-11-16 第 4 步绑齐）──
_J[(R, 91)] = ["check_liunian_exec",
              "check_liunian_fields", "check_liunian_state",
              "check_liunian_events", "check_liunian_timing"]  # v7.0 整撤 check_domain_enum
_J[(R, 92)] = ["check_liunian_basis"]
_J[(R, 93)] = ["check_opposite_unmarked"]
_J[(R, 94)] = ["check_liunian_basis", "check_future_window"]  # v3.6.0 逐项枚举已撤
# v3.4.1 六亲档位（2026-11-16）
_J[(R, 95)] = ["check_liuqin_force"]
_J[(P, 129)] = ["check_liuqin_force"]
# v3.6.0 判法（97／98）与配套禁则（131／132）——2026-11-16
_J[(R, 97)] = ["check_exclusive_combo", "check_star_state",
                "check_shishen_facts", "check_spouse_star",
                "check_branch_counts", "check_foreign_branch"]
_J[(P, 131)] = ["check_exclusive_combo", "check_star_state", "check_three_face"]
_J[(R, 98)] = ["check_life_basis"]
_J[(P, 132)] = ["check_life_basis"]
# v3.6.0.1 规则 99（2026-11-16）：砍字数不得伤证据——压字后回跑三处证据判法，
# 新增告警即回改该句；篇幅只按上限 6900 判（下限 5400 仅提示），由 check_section_budget 承载
_J[(R, 99)] = ["check_star_state", "check_three_face", "check_exclusive_combo",
               "check_section_budget"]
# R47／R52 已在上方按定稿追加绑定（见规则区），此处不重复登记

# ── v6.1 增补规则（2026-11-17，禁则区 P133-P138） ──
# 136：纯正则，零歧义，今天从 JP 转 J
_J[(P, 136)] = ["check_no_rule_leak"]       # 正文不得出现书名号/页码/§编号/文件名/"…作…论"句式
# 134/135/137/138/139 — v6.1 实现全转 J（全是结构正则匹配，无语义理解）
_J[(P, 134)] = ["check_no_congenital_window_confusion"]  # 「本限」与「婚动/应期/结婚」同句 → err
_J[(P, 135)] = ["check_dayun_relief_years"]              # 每步大运须含年份 + 理由词
_J[(P, 137)] = ["check_parent_star_weak_range"]          # 「取…根」与「弱/不显/话少」同句 → err
_J[(P, 138)] = ["check_hard_tone_words"]                 # 禁词表（不含单字克）
_J[(P, 139)] = ["check_partner_portrait_structure"]      # 适配段通用词禁表；画像段结构正则
# 133 条文读法三查是读规则的方法，机检读不了，保持 M（执行者是写稿的人）
_M[(P, 133)] = "条文读法三查：条件查+范围查+体系查——机检读不了条文的括注条件和体系自洽，靠写稿者逐条核对"
# 140 新规则落地闸门——管理类规则，机检无意义（规则存在性覆盖已由 coverage 完成）
_M[(P, 140)] = "落地闸门：写规则必须同时选 ①机检/②人工判据/③不写——coverage 已能发现规则有无绑定函数，本条是人工流程约束"
# 141 每条判断须标层——元规则，管的是"判法的逻辑结构"，机检做不了语义层拆分，靠写稿者逐条核
_M[(P, 141)] = "判断分五层（宫/星/运/年/时），跨层不得合并成一句——机检做不了语义层拆分，靠写稿者核"
# 142 格局章——当天写机检：§三后须有"格"字样或"不显"
_J[(P, 142)] = ["check_ge_chapter_after_x3"]
# 143 §四预算——当天写机检：§四字数 + 禁含大运/应期关键词
_J[(P, 143)] = ["check_section4_budget_no_time_content"]
# 144 不得压缩成短语——判据是"用户问这是什么意思"，只能人判，挂 M（不破 140，选②明确人工判据）
_M[(P, 144)] = '判断须能展开成完整句子；判据=用户问「这是什么意思」——机检做不了语义理解，靠通读核'
# 112/113 婚姻专用规则，marriage.md 定义，不属于 SKILL.md 规则区映射——不进 RULE_GATE，机检由 marriage.md 独立脚本承载
# 145 §五禁写具体年份（20xx）——规则 145：§五只讲人、本限分段，年份一律归 §七
#   JP→J（2026-11-17 落地当天实现，check_no_year_in_section_five 纯正则，无语义）
_J[(P, 145)] = ["check_no_year_in_section_five"]

# 147 婚育状态不承认时禁未婚视角词——规则 147：前提三行婚姻状态≠未婚时，禁止"会遇到/感情窗口/感情推进/感情动起来/感情稳下来/会结婚/什么时候成"等未婚视角词
_J[(R, 147)] = ["check_marital_view"]

_J[(P, 125)] = ["check_liunian_exec",
                "check_liunian_fields", "check_liunian_state",
                "check_liunian_events", "check_liunian_timing"]  # v7.0 整撤 check_domain_enum
_J[(P, 126)] = ["check_liunian_basis"]
_J[(P, 127)] = ["check_opposite_unmarked"]
_J[(P, 128)] = ["check_liunian_basis"]  # v3.6.0 逐项枚举已撤
# P121–P123 已撤 → RETIRED；124 号保留不重号
# 148／154／160：v7.3 规则以「**规则 N」段落写在 §3.4 尾部，编号行解析不到，绑定在此
_J[(R, 148)] = ["check_dingpan_table", "check_early_budget", "check_reader_note", "check_short_chapters", "check_five_layout"]
_J[(R, 154)] = ["check_banned_phrases"]
_J[(R, 160)] = ["check_banned_phrases"]

# v7.4：规则 147–161 以「**规则 N（标题）**」段落写在流程节（rule_coverage 已补扫）。
# 其中机检可做的三条已接执行者；语义判断/写机检规范类挂 M，不硬造假机检。
_J[(R, 155)] = ["check_plain_leak"]          # §五–§七 段首零术语，函数内已是规则 155 口径
_J[(R, 161)] = ["check_stock_phrases", "check_generic", "check_liuqin_stock", "check_liuqin_state"]   # 六亲段套话＝无本盘锚点的通用句
_J[(R, 162)] = ["check_cross_case_diff"]   # v8.5：盘间区分度——逐小节 8-gram >5 即重写；v11.56 扩骨架层（人工 M，规则 209）
_J[(R, 163)] = ["check_hourpillar_interaction"]   # v8.6：星/流年 与 时柱互动必交代
_J[(R, 164)] = ["check_ku_attribution"]   # v8.7：库属按五行核（戌不是印库）
_J[(R, 165)] = ["check_liuqin_star_purity"]   # v8.8：父取偏财、母取正印；正财/偏印须写「不算」
_J[(R, 166)] = ["check_sentence_multi_claim"]   # v8.9：一句一判断（warn）；v10：§五／§六 只拦两锚点挤一句
_J[(R, 167)] = ["check_portrait_term_ratio", "check_summary_tics"]   # v9.7：术语 ≤2/段；v10 上限 ≤3/段；禁总结句
_J[(R, 172)] = ["check_body_labels"]   # v10：正文去标签硬约束（§五／§六 字段标签，err）
_J[(R, 173)] = ["check_conclusion_first", "check_conclusion_plain", "check_vacuous_family"]  # v11.6：结论先行＋结论零术语＋六亲空话
_M[(R, 168)] = "人工：流月/流年官星透时，逐条查原局合神（乙庚/甲己/丙辛/丁壬/戊癸）；被合不得写清透"
_M[(R, 169)] = "人工：趋势解读是否有声明、现实感句、结论先行、逐年体感、分级排序、分年动作、三条判断+反证"
_M[(R, 170)] = "人工：六亲星不现是否只写关系形态+边界；财运动是否机制→三类风险→概括；藏干十神是否按日主核"
_M[(R, 171)] = "人工：体感层是否被写成用神（不得）；星不现是否写「借不到」；伴侣层级/子女成就是否越界（正文去标签见 规则 172／check_body_labels）"
_M[(R, 153)] = "改章节数/序/小节号须同批把硬编码改为按内容定位，并跑完所有已交付稿三份全绿"
_M[(R, 156)] = "每条判断须可拆出结论+依据(哪个字)+落点(对你意味着什么)三件；缺依据=编造，缺落点=带过，靠通读"
_M[(R, 157)] = "伴侣画像第一层写夫/妻星五行本性(木直火明土厚金刚水藏)，不得只写十神名；跨盘复用同组形容词须人判"
_M[(R, 158)] = "伴侣段四件齐：性质、力量(透藏/坐禄绝墓/被冲合刑)、对日主作用(给了什么拿走什么)、落到关系(强弱稳不稳聚黏)"
_M[(R, 159)] = "禁词用字符类覆盖变体、枚举用包含判、每条禁词附变体清单——写机检的规范，人判"
_M[(R, 174)] = "人工：格局触发后是否按 zhenquan-method.md 补成败/相神/变化/杂气墓库/生克先后/逐格取运；是否越过 C79 边界改动 C10/C11/C14/C28 硬规则"
_M[(R, 175)] = "人工：接单是否只问一次、有无复问或排盘后反问四柱；首答是否给盘+三条本盘判断+下一步；三条是否过锚点/换盘/来源三查"
_J[(R, 177)] = ["check_no_counter_evidence"]  # v11.7：对外件不写反证（warn）
_J[(R, 178)] = ["check_short_chapters", "check_five_layout", "check_reader_note", "check_conclusion_plain", "check_liuqin_concrete", "check_partner_profile", "check_focus_year"]  # v11.11：报告可读性＋六亲/伴侣/重点年
_M[(R, 180)] = "人工：用户要 PDF 时，确认先跑 render_report.py（不带 --no-pdf）并实际尝试；只有真实报错才改格式"
_J[(R, 181)] = ["check_focus_scope"]  # v11.15：重点年只加厚流年，不改写 5.1-5.6
_M[(R, 182)] = "人工：用户说出实际性格与初判冲突时，是否以用户为准重写 §二/5.1，而非用盘面反驳"
_J[(R, 183)] = ["check_stated_temperament"]  # v11.19：用户反馈性格优先
_J[(R, 184)] = ["check_character_signal", "check_character_evidence"]  # v11.20：先取盘面最强信号
_J[(R, 185)] = ["check_conclusion_distinct"]  # v11.21：§二结构 vs 5.1性格
_J[(R, 186)] = ["check_liuqin_no_rule"]  # v11.23：六亲段不写规则/术语
_J[(R, 187)] = ["check_strength_conclusion", "check_section2_shensha"]  # v11.25：§三直说强弱喜忌；§二带神煞
_J[(R, 188)] = ["check_dayun_good_years", "check_liunian_pan_bottom", "check_time_direction"]  # v11.26-27：大运好年/流年盘面置底/主基调+动作
_J[(R, 189)] = ["check_liunian_month_date"]  # v11.30：流月标公历时间
_J[(R, 190)] = ["check_biz_chart_anchor"]  # v11.32：5.4-5.6 盘面为本
_M[(R, 191)] = "人工：强弱是否按月令/得地/得势/克泄耗四维并看；三合局成局后支性是否计入；不得只凭失令或土多判强弱"
_J[(R, 192)] = ["check_card_element_colors"]  # v11.37：盘面简标按字本身五行上色
_M[(R, 193)] = "人工：婚姻三查是否列全配偶星落点；破/害/暗合/六合是否计入星动；藏配偶星之支是否计入宫动；身任是否看印星"
_J[(R, 194)] = ["check_feedback_ledger"]  # v11.60 P1：验前事登记五件结构完整性（字段齐/verified需≥2复验/规则号存在/id唯一）机检；语义真伪（失效点分析对不对、修订是否通用）留人工终检清单
_M[(R, 195)] = "人工：5.2 是否只写有盘面锚点的六亲位；无星证的位是否整段不写、未用「空着/暂不写」占位句凑数（标签数与字数下限由 check_five_layout 机检）"
_J[(R, 196)] = ["check_staccato"]  # v11.40：规则 196 §6/§7 不堆砌四字八字碎句
_M[(R, 197)] = "人工：5.4/5.5/5.6 每段首句是否给抓手；同段同节及跨节是否有语义改写式重复（逐字重复由 check_cross_section_dup 机检）"
_M[(R, 198)] = "人工：每步大运十年主题是否具体（反复遇到的事＋靠什么＋往哪走）；是否用了责任/工作/家庭/成长等宽泛短词（主基调长度由 check_time_direction 机检）"
_J[(R, 199)] = ["check_liunian_events"]  # v11.41：规则 199 流年事件须落到具体场景，空话族＋无场景名词 warn（是否本盘专属由人工终检）
_J[(R, 200)] = ["check_liunian_fields"]  # v11.41：规则 200 v7.3 每年须有独立「可能发生」事件段，缺段 err
_J[(R, 201)] = ["check_liunian_state"]   # v11.41：规则 201 个人状态否定词同段 >1 warn（正面指向由人工终检）
_J[(R, 202)] = ["check_liunian_year_dup"]  # v11.41：规则 202 同年主基调与各段首句换词复述 warn
_M[(R, 203)] = "人工终检：5.3 伴侣段是否三块齐全（正缘画像／容易遇到的人／关系模式）；每块是否有本盘锚点；三块是否串位（画像写缘分落点、关系模式写性格词即串块）；锚点与星状态由 check_exclusive_combo／check_star_state 机检，三块结构与不串块由人工把关（v11.52）"
_J[(R, 204)] = ["check_conclusion_hedge"]   # v11.53：5.x/6.x/7.x 结论首句禁模糊词开头（倾向/结构上/一般来说/可能/大概…）
_J[(R, 205)] = ["check_hedge_density"]      # v11.53：段内模糊词密度 ≥3 warn；边界词（低置信/未验盘/结构推演）重复 warn
_J[(R, 206)] = ["check_liuqin_expression_force"]   # v11.54：半得力档六亲段出现绝对化表达词（话不多/内向/不往外跑…）warn
_J[(R, 207)] = ["check_marriage_year_ranking"]     # v11.54：适婚盘 7.4 提婚恋但无年份排序（主看/次看/远期/排除）warn
_J[(R, 211)] = ["check_stated_family", "check_liuqin_direction"]  # v11.57/58：用户反馈六亲优先；疏远不得翻成爱、亲星不现不写照应
_J[(R, 212)] = ["check_liunian_year_depth"]   # v11.59：6.x 好年／7.4 重要年份须展开（会怎样＋为什么），展开不足 12 字 warn；真讲透两层由人工终检把关（空标签『双好年／最旺的一年』不算展开）；注：_M 会覆盖 _J，同一规则号不得双占
_J[(R, 213)] = ["check_age_gap_specific"]     # v11.60：5.3 伴侣年龄相对层禁写具体岁数（大你3岁）；相对层与判据真假由人工终检把关
_M[(R, 214)] = "人工自律（机检观测不了会话行为）：一会话一交付目标不得切旁支；报告期只加载当前段白名单参考；正文+双检0error即强制交付禁止再美化循环；违反①由执行预算12次调用兜底"
_J[(R, 215)] = ["check_parent_palace_audit", "check_liuqin_concrete", "check_five_layout"]  # v11.61：星俱不现父母的门户核查、不得升格成人象、证据限量篇幅豁免
_T[(R, 208)] = "scripts/render_report.py"          # v11.55：交付件统一命名 ziping--报告.html/.pdf＋「ziping skill」45° 对角水印＋PDF title（脚本硬编码）
_M[(R, 209)] = "人工终检：盘面驱动铁律——逐段自查『换个八字还成立吗』，成立即模板句须删或重写；论证骨架／建议清单结构／生活意象不得沿用他盘，改词保骨架与照抄同判（扩规则 162）（v11.56）"
_M[(R, 210)] = "人工终检：大众语言与句义明确——一句一层意思、比喻须本盘可推且自解释、禁不明指代与文艺腔、通读无猜句（v11.56）"

_M[(R, 179)] = "人工：月令失令、通根仅余气/库、天干比劫多时，确认未直接判偏强；须写判身偏弱/中和＋回摆条件"
_M[(R, 176)] = "人工：接单是否先查 ~/ziping-cases 同盘案卷并续用；是否弹 Word 版式/字数档；隐私声明是否只一次；同一 reference 是否重复读；工具失败两次是否改 Markdown；12 次调用未落案卷是否先出正文"

RULE_GATE = {}
for _d, _tag in ((_J, "J"), (_JP, "JP"), (_T, "T"), (_M, "M")):
    for _k, _v in _d.items():
        RULE_GATE[_k] = (_tag, _v)

# 案卷层：不要求映射，值＝所服务之阶（0 为立盘/流程层）
CASE_CHECKS = {
 "check_stars": 1, "check_changshsheng": 3, "check_flevels": 3, "check_kongchi": 3,
 "check_dayun": 5, "check_jiaoyun_month": 5, "check_insample": 0, "check_dup": 0,
 "check_marriage_star": 4, "check_deferral_words": 4, "check_private_speculation": 4,
 "check_spouse_palace": 3, "check_chong_level": 3, "check_light_overreach": 3,
 "check_outward": 4, "check_yongshen_translated": 4, "check_yongshen": 3,
 "check_jixing_source": 3, "check_c17": 0, "check_jie4": 3, "check_scope": 1,
 "check_events": 5, "check_mainbing": 3, "check_report_codes": 4, "check_axes": 4,
 "check_deliverables": 0, "check_liuqin": 4, "check_wuxing_claims": 3,
 "check_natal_vs_suiyun": 5, "check_bijie_count": 3, "check_liunian_relation": 5,
 # check_report_liunian v7.0 整撤（主域/次域字段冗余）
 "check_wucai_zilu_shou": 3,
 "check_health": 4, "check_no_panwai_in_liuqin": 4, "check_prose_anchor": 4,
 "check_star_substitution": 4, "check_yongshen_contradiction": 3,
 "check_deliverable_version": 0,
 "check_expression_kernel": 0,   # v3.1.2 挂账：判断核 warn-only 记账，(P,116) 占位 JP
}
# 第 4 步（2026-11-16）：§八 七项函数一律进 RULE_GATE，不再挂案卷层——
#   check_liunian_fields → _J[(R,20)]（原本就在此，从未进 CASE_CHECKS）
#   check_liunian_pairs  → _J[(R,94)]／_J[(P,128)]（本步新绑，临时登记已删）
# 两处都不留双份登记，孤儿函数检查才查得出真正的孤儿。
