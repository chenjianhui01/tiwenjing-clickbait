# 题文镜 · 设计与检测规范

**v0.4.0** · [版本验证](validation.md#v040) · [检测步骤](#一页判定要点)

先看[安装与排错](release.md)、[使用示例](examples/try.md)和[版本记录](../CHANGELOG.md)。

验证资料包括[品牌定稿与分发复核](validation.md#phase-13)、[技能发现与分发检查](validation.md#phase-12)、[Phase 11 工程验收](validation.md#phase-11)、[独立盲测与分发验证](validation.md#phase-10)、[判读稳定性](validation.md#phase-91)、[Phase 8 合并评测](phase8x.md)、[Phase 7.x 复验](phase7x.md)、[独立验收](acceptance.md)、[Agent 使用指南](agent-experience.md)、[误导专项](field-evaluation.md#phase-5-9)、[首轮真实作品试评](field-evaluation.md)、[跨模态补测](field-evaluation.md#phase-5-1)、[绑定与纠错实测](field-evaluation.md#phase-5-2b)与[分发验证](validation.md)。真实试评、合成答卷和测试代码使用不同分母。

从 [Skill](../skills/tiwenjing-clickbait/SKILL.md)、[交接记录](../skills/tiwenjing-clickbait/references/format.md) 或 [检测示例](../skills/tiwenjing-clickbait/references/examples.json) 开始。当前工具只执行已标注事实的确定性部分。设计规范还包括由宿主完成的任务和后续规划。

用户让 Agent 判断一篇内容是否值得点开时，首先需要一个能复查的答案。标题和封面许诺了什么？内容在哪里给出了答案，或与哪项承诺相冲突？哪些材料仍然没看到？本规范把这些问题拆成同一套人工与 Agent 都能执行的评审步骤。

**建议阅读顺序**　先读[产品设计](design.md)，用[六组案例](examples/reviews.md)检查预期，再根据下表查具体规则。[决策记录](decisions.md)区分已确认共识、候选数值、冲突口径和后续阶段。需要直接试评时可复制[单条评审表](examples/review-sheet.md)。

## 一页判定要点

| 步骤 | 要做的事 | 关键边界 |
|---|---|---|
| 1 确定范围 | 记录原作、入口、版本、决策点、实际可用模态和模式 | 当前卡片不能代替完整作品 |
| 2 冻结预期 | 先看展示层，分清明示、强隐含、核心和可选项 | 看过正文后不得为了匹配而降低原承诺 |
| 3 查证 | 每项同时找支持和反证，定位到段落、图片区域或画面时间 | 看到部分材料不等于核查完成 |
| 4 判断 | 检查展示是否过度诱导，偏差是否改变使用结果或决策 | 内容价值、观看时长诱导、作者名气不抵消也不放大核心误导 |
| 5 归并 | 同一缺陷只计一次。分别看问题、证据质量与覆盖 | 一项已证实的核心冲突足以成立，大量普通交付不能稀释它 |
| 6 报告 | 先给真实答案和位置，再给分类、状态、范围与未决项 | 缺证、未见和不存在分别表述。分数不是真实概率 |

| 已充分判断时 | 无实质性误导 | 有实质性误导 |
|---|---|---|
| 无过度诱导 | 未构成标题党 | 误导型标题党 |
| 有过度诱导 | 诱导型标题党 | 复合型标题党 |

任一轴未决，查[九种组合](specification/14-decision-rules.md)。只给标题时能识别诱导，但不能据此确认内容已兑现。

## 规范索引

| 章 | 文档 | 用来解决的问题 |
|---|---|---|
| 01 | [术语与原则](specification/01-terminology.md) | 标题党、合理预期、作用域、状态 |
| 02 | [一级分类与行为标签](specification/02-clickbait-taxonomy.md) | I01～I13、M01～M15、E01～E06、披露子类 |
| 03 | [流程与六维诊断](specification/03-detection-dimensions.md) | 处理顺序、D1～D6 等级、相邻维度边界 |
| 04 | [中性对照](specification/04-neutral-rewriting.md) | 保真改写、最小信息、五项诱导强度 |
| 05 | [原子主张](specification/05-atomic-claims.md) | 主观表达、修辞、隐含承诺与核心性 |
| 06 | [用户预期兑现度](specification/06-expectation-fulfillment.md) | 部分交付、未知区间、技术偏差与实质影响 |
| 07 | [数字语义与容差](specification/07-numeric-tolerance.md) | 七类数字、限定词、单位、关键边界 |
| 08 | [多模态一致性](specification/08-multimodal-consistency.md) | 图片与视频取证、作用域、六种关系 |
| 09 | [决策点与披露](specification/09-disclosure-assessment.md) | E₀、E₁、R，入口、时序、显著性、传播偏差 |
| 10 | [证据承诺与可信度](specification/10-evidence-assessment.md) | EC01～EC08、证据义务、Q1～Q6、反证 |
| 11 | [来源可信度](specification/11-source-credibility.md) | 信息角色、独立来源、利益、历史记录 |
| 12 | [预测与未来事件](specification/12-forecast-assessment.md) | 语气放大、原始依据、当时与事后评价 |
| 13 | [评分与去重候选](specification/13-scoring-engine.md) | I、M、F、E、CBI 和权重保护 |
| 14 | [最终决策与报告](specification/14-decision-rules.md) | 三值状态、覆盖、把握、双份评价 |
| 15 | [核查深度与 Auto](specification/15-verification-modes.md) | 各模式材料、升级、停止、授权 |
| 16 | [评测和校准](specification/16-evaluation-methodology.md) | 盲评、标注共识、T01～T22、跨宿主一致性 |

## 如何使用本稿

**确认原则**见[共识追溯表](decisions.md)，包括长期不训练自有模型、优先 Skill。**候选方法**包括评分表、等级、权重、阈值、时间窗口、公式和示例，供复核及将来评测，均非验证过的性能结论。**工程边界**见[产品设计](design.md)。本版提供本地 Skill、Python CLI 与 MCP。读取平台内容与语音理解依赖获得授权且有相应能力的宿主。未内置自动转写或持续监控服务。

[项目进度](../README.md) · [安装与发布](release.md) · [验证报告](validation.md) · [评测材料](../evaluation/README.md) · [原始四条样例](../research/cases.json)
