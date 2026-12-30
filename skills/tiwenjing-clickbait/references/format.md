# 复算协议 0.3 / 0.4 绑定实验

支持 UTF-8 JSON 对象、对象数组或加 `--jsonl` 的逐行对象。默认每条输出一行 JSON，原顺序不变。失败项含位置、error 和可用的 id，任一失败退出码 2。禁止重复键。完整输出含输入的证据，提交前删除敏感资料。

稳定记录继续使用 version 0.3，继续支持 0.2 历史记录。0.3 可选 materials 和 verification，deep 必填 verification，字段详见[取证与复核](workflow.md)。0.2 记录仅含旧字段，不自动补写缺失的来源或时间。

0.4 是 Phase 5.2A/B 的证据绑定实验，新增 `binding`、`paths`，并要求每个来源填写 `origin`、`observed_at` 和 `path`。0.4 的 `readings`、`claims` 和 `consumption` 也要填写 `path`。父路径可以引用子路径证据，兄弟路径不能互相借证。0.4 仍沿用 0.3 的评分、阈值和双轴决策。

从技能目录运行以下命令可复算 [11 条示例](examples.json)。A～D 是同题异文，E/F/G 包含强胁迫，H 是 M2，J 是共同影响，V 和 P 分别是模拟视频与图文记录。

```sh
python3 -B scripts/detector.py review references/examples.json --brief
```

准备入口可选。把 `{"id":"x","title":"标题","body":"正文"}` 送入 `python3 -B scripts/detector.py prepare -`。body 可省。输出刻意留空中性标题、实际答案和语义判断，不能直接复算。按下列字段补全。只有 Skill 和宿主负责判断语义。

## 严格草稿

CLI 的 prepare 和 MCP 的 clickbait_prepare 默认生成 0.3。传入 bind 时生成严格绑定的 0.4，示例输入如下。

```text
{"id":"clip-1","title":"演示导出","body":"展示导出操作","bind":{"entry":"教程页","scope":"题名和导出步骤","observed_at":"2026-01-01T09:00:00+08:00"}}
```

bind 必填 entry、scope 与带时区的 observed_at。work 默认取 id，path 默认 main，origin 默认 page。标题 T 与可选正文 B 必须来自同一次观察，继承同一来源、路径和时点。多个来源须按实际分别补录。程序不代填当前时间，不替你确认音轨、语义或完整性。草稿的 readings 仍为空，neutral、answer 仍是 null。判读后补齐标注，核实 scope 与待核原因，再复算。仅给题名不能据此认为入口已看全。

## 最小完整样例

```json
{
  "version":"0.3","id":"news-1","entry":"原作","mode":"standard",
  "scope":{"display_complete":true,"content_complete":true,"sensory":"na","pending":[]},
  "sources":{
    "T":{"stage":"display","at":"标题","quote":"永久免费"},
    "B":{"stage":"content","at":"正文第一段","quote":"七天后必须付款"}
  },
  "neutral":"永久免费","answer":"只能试用七天。",
  "readings":[{"signals":{}}],
  "claims":{"c":{"text":"永久免单","importance":3,"basis":"explicit","display":["T"],"evidence":["B"],"f":0}},
  "issues":{"fee":{"claims":["c"],"refs":["B"],"kind":"conflict","deviation":4,"impact":{"J3":3},
      "reason":"七天后转强制付费","correction":"可试用七天","core_effect":"无法按承诺持续免费使用"}}
}
```

## 0.4 严格绑定与音画复核

[可直接复算的完整记录](binding.json)包含教学示意图、原声纠错、直接操作与领取资料两条路径。使用 `python3 -B -S scripts/detector.py review references/binding.json --brief`。MCP 将同一文件内容放入 clickbait_review 的 record。

- 新建记录将 `binding.strict` 设为 true，并在每个 source 复写当前版本的 `work` 和 `entry`。两者必须与 binding 相同。使用非空 `av_checks` 或 `path_consumption` 时强制严格绑定。旧记录可省略 strict，仍校验提供的标识。所有来源、解释、承诺、待核和过程路径都在 `binding.path` 子树内。外部核查链接、预测原话与到期材料也要属于其承诺路径或后代。同一记录的不同诱导解释必须在同一路径上。跨时点比较保持相同的绑定和路径定义。
- `window` 含同一剪辑版本的非空 `media`、整数毫秒 `start_ms` 和 `end_ms`，范围左闭右开。图像或视频抽帧的 observation 只允许 visual，字幕索引只允许 caption。audio 单独记录核听片段。来源声明、内容语义和材料真伪仍由宿主核对。
- `av_checks` 为以检查 ID 为键的对象。每项填 path、audio、picture、relation 和 reason。audio 引用实听原声，picture 引用画面或字幕。两者均为 content，须同路径、同媒体且时间窗有交集。宿主判断 aligned 或 conflict，程序报告 `overlap_ms`。未知或未听时不造配对，写入缺口。
- 发生冲突可同时填 `target` 和 `correction`，分别引用本次被更正的来源、给出修正的另一来源。可由比较中的另一方当场纠错，或用同媒体稍后的原声、画面、字幕。更正起点不得早于目标起点。更正来源自身填 `correction.at`（可空的带时区发布时间，不能晚于观察）及 `reachable`（此路径能否接触更正）。状态分别为 aligned、unresolved、reachable、unreachable。不可达更正可留作审计，禁止用于兑现、偏差、诱导、核查和 D6。作者简介单列，不充当在片纠错。
- 若某承诺的兑现依赖这次音画核对，在该项填 `depends_on` 为承诺 ID。已解决时承诺 evidence 要覆盖双方和必要更正。未解决或不可达时该承诺须保留 f=null、无 count 并在 M 标注待核。无关的局部口误不自动影响主题。一个问题牵涉多个承诺时按承诺分别绑定，偏差仍按根因归并。
- `path_consumption` 是可选数组，每项与 consumption 一样填 path、level、refs、reason。同一路径只报一次。给出数组后，输出 `D6_by_path` 包含它与原 consumption 的各路径，原 D6 仍只对应 consumption。没有总体评级时省略 consumption，不推算任何最大值、平均值或缺省零分。需要不同的 I、M 或 CBI 时，按入口与适用范围拆成独立记录。

## 0.4 基础绑定片段

在 0.3 记录上增加以下字段。`binding.entry` 必须与顶层 `entry` 一致，`binding.path` 必须是 `paths` 中的键。来源的 `observed_at` 是取证者实际看到该材料的带时区 ISO 时间；`at` 仍表示作品内位置或时间码。`origin` 取 `page`、`visual`、`audio`、`caption`、`author`、`third_party` 或 `case_file`。

```text
{
  "version":"0.4",
  "binding":{"work":"news-1","entry":"原作","path":"main"},
  "paths":{
    "main":{"label":"主入口","scope":"标题与正文"},
    "body":{"label":"正文路径","scope":"正文交付","parent":"main"}
  },
  "sources":{
    "T":{"stage":"display","at":"标题","quote":"永久免费","origin":"page","observed_at":"2026-02-02T09:00:00+08:00","path":"main"},
    "B":{"stage":"content","at":"正文第一段","quote":"七天后必须付款","origin":"page","observed_at":"2026-02-02T09:01:00+08:00","path":"body"}
  },
  "readings":[{"path":"main","signals":{}}],
  "claims":{"c":{"path":"main","text":"永久免单","importance":3,"basis":"explicit","display":["T"],"evidence":["B"],"f":0}},
  "consumption":{"path":"main","level":0,"refs":["B"],"reason":"正文直接交付"}
}
```

`correction` 可选，格式为 `{"at": ISO 时间或 null, "reachable": true}`。它用于标明作者更正发生时间和读者能否在材料中看到更正。`event_at` 可选，用于记录作品内事件时间或位置；没有可靠时间时不要补造。`pending` 可带 `path`。同一 `issues` 项引用的承诺必须属于同一路径，反证也必须位于该路径或其子路径。

## 字段

- id、entry 为非空文字。每个入口及版本单列，实际请求范围、采样区间、设备、时间及辅助诊断可放可选 notes。mode 取 quick、standard、deep。deep 至少有一条已读 external 外部证据，外部无法取得则报告实际模式。原始文本、图像局部和视频片段均以 sources 中的位置 at 及可复查摘录或画面描述 quote 表示。所有引用均为键名数组。
- scope 两项 complete 代表相应范围已充分核查，不表示必须看完无关材料。只有标题时 content_complete 必为 false。sensory 取 na（本来没有）、checked（已查）或 missing（材料缺失）。pending 为有待核查的缺口，每条形如 `{"axis":"M","state":"missing","reason":"缺少正文"}`，state 另有 suspected、disputed。展示不全必须记录 I 和 M，内容不全记录 M。未决风险不填进已确认 issues。额外缺口能推翻某证据时不把它列为确定证据。
- neutral 保留原意。answer 缺内容时直接说明无法判断。readings 为至少一种完整可行解释，各自含 signals。每个独立机制只留一个主项，已检查无刺激用空对象。例 `{"signals":{"IM08":{"anchor":"condemn","refs":["T"],"reason":"直接否定不转发者人格","standalone":true}}}`。只在第四档填写 standalone，理由同时说明资格。锚点名见 anchors.md。多解释须加 I 待核原因。可能被合理语境排除的行为应另列删除该行为的解释。
- 存在两个及以上独立中等机制时，在该解释内加 separation 说明逐对移除及因果关系，另填 `"combination":{"impact":"none","reason":"内容可识别，无共同压力"}`。成立时例如 `{"impact":"IA2","reason":"两类压力共同要求观看","remove":{"IM05":"去掉时间后可延后决定","IM06":"去掉比较后无身份损失"}}`。IA3/IA4 另填 control 写出等义对照或视听测量。多个解释不可跨版本拼分。
- claims 用唯一 ID 储存非重叠父项，importance 取 1/2/3，basis 为 explicit 或 strong_implicit（后者另填 why 写出来源、否定测试、反例及类型理由）。display 只引用展示，已核 f 在 0～1 之间且 evidence 只引用作品交付。同一展示证据上的重复承诺先合并。未知 f 为 null，至少 n 项的清单可另填 `"count":{"total":10,"valid":8,"unknown":1}` 且 f 为 null。无适用承诺且要结案须给出 no_claims_reason。
- issues 按独立根因和修复方式归并，每个键对应一个已确认偏差。claims 引用受影响承诺，refs 引用反证。kind 为 conflict（内容冲突）、missing（相应完整材料确认缺失）、entry（另一个独立展示片段反驳同范围承诺）或 citation（0.3 的证据承诺有原始材料直接反驳，另见 workflow.md）。仅有外部真假差异不能直接构成偏差。deviation 取 B1～B4 数字，impact 按 J1～J7 填已证实影响，reason 给依据，correction 给事实修正。最大影响为 3 必填 core_effect。无问题传空对象。
- 仅当[单项缺口 D](anchors.md#单项缺口)成立，在 IM01 的 hide_key 信号中加可选 decisive，完整展示且普通引用 refs 含该缺口的展示原文。hook 例 `{"kind":"hook","control":"写明停办服务的类别，保留城市名单，消除无差别紧迫感"}`。gate 例 `{"kind":"gate","control":"写出须预存且不能提现，低门槛奖励吸引力消失","evidence":["B"]}`，evidence 须为同路径内容，另在 reason 写明先后时点。缺上下文不能推定遮蔽。旧记录不补字段。程序核对结构，宿主核语义。四级仍用 standalone。
- joint 可选。每组含核心承诺 goal、组合偏差 deviation、共同后果 core_effect、移除记录 remove（各键为已确认轻中问题 ID）。见 J。重叠组合先人工归并或保留待核。consumption 可选，格式为 `{"level":2,"refs":["B"],"reason":"重复预告"}`，只报告 D6。
- 完整可行解释都否且展示充分时可排除 I。未穷尽解释时在 pending 申明缺口，保留未知。不要填模型给出的指数和分类。

## 复核记录

对已完成初判、可以复算的记录调用 `review --audit`。MCP 使用 `clickbait_review`，设置 `view="audit"` 并传入 record 对象。按编号回看原输入，优先 A3，再处理 A2，既看已引用材料也查未被采用的同范围证据。检查原承诺能否被相反证据推翻，必要时修订原始标注、范围与待核项，再复算。见[复核步骤](decision.md#核心承诺二次检查)。

0.4 且 binding.strict 为 true 时，可在顶层附加 rechecks。键为承诺 ID，下例可直接合并进 [binding.json](binding.json) 后复算。

```text
{"rechecks":{"export":{"finding":"explained","refs":["V","A","D"],"reason":"画面旧名称被同段口述纠正，实际操作展示了导出结果。"}}}
```

| finding | 宿主判断 | 结构约束 |
|---|---|---|
| clear | 查阅后未发现适用反证 | 全部兑现、无对应偏差，refs 包含该承诺的交付证据 |
| explained | 表面冲突已解释 | 同 clear。写明更正或例外及适用路径 |
| conflict | 有确认偏差 | refs 至少引用对应 issue 的一条反证，联合影响可引用成员偏差 |
| open | 兑现仍不能判断 | 仍有未知兑现或未核清单项，且同路径或覆盖它的上层路径有 M 待核 |

每条必填非空 reason 与非空、无重复的 refs。不能借用兄弟路径或不可达更正。复核标记不能替代 f、issues 和 pending，不参与计分。工具校验引用与记录的一致性，不能代替宿主发现遗漏。只提交部分复核也可，遗漏项会在索引提示。旧版工具不识别 rechecks，交给旧版时保留原件，另用移除此字段的副本。

## 输出视图

| CLI review 选项 | MCP view | 内容 |
|---|---|---|
| 默认 | full 或省略 | 完整结果含原始证据，供解释与复盘 |
| --summary | summary | 先看 answer 和 label，带位置、待核理由、偏差、清单计数、诱导修改线索 |
| --triage | triage | compact 字段加 label，区分总判待核、成立待分型和已确认 M2 |
| --reader | reader | 实际答案、判定理由、复核、清单、证据位置、过程及缺口 |
| --creator | creator | 读者字段加 neutral 中性对照与已记录的 issues.*.correction |
| --compact | compact | 分流字段，不回显正文、answer、reason 与原始证据 |
| --audit | audit | 精简字段加 A2/A3 承诺引用、全部来源位置键及各读法的等级与成立路径 |
| --brief | 不适用 | 面向人的说明，多种解释分别编号并列出总体 I |

选项互斥。分流时先看 clickbait、category、status、complete 和 I/M 三态布尔。任何轴已确认即可成立，类别仍可能为空。grade 是已确认偏差等级，2 需提示，null 无法定级。CBI 为 null 时只展示 CBI_bounds，不以均值代替。D6 是指定路径等级，D6_by_path 是各路径等级映射。未评级不填 0。pending 保留轴、状态及已给的路径。has_verification 为 true 仅表示有核查详情，需读完整结果。recheck_due 列出没有二次记录或兑现尚有未知的 A2/A3，和判定缺口分开。空表不保证人工已查过所有证据。

summary 的 locations 映射来源键到位置，多路径另有 source_paths。claim_refs 按承诺列交付证据键，空表不代表已确认缺失。位置清单包含全部来源，引用前核对支持方向。I 确认时 edit_targets 按读法列出 ≥2 级候选修改处，依据 refs 定位，仅作检查线索。control 可能含未核主张。先补主题或必要条件、移除额外施压，按已核事实改写。精确引用、音画纠错、争议或组合复查用 reader 或 full。triage 与 compact 都不返回解释，需读原因再取 summary。label 只供显示，程序继续按原字段分流。

audit 的 claims 列出展示、交付、问题及二次引用的键。sources 的 correction_reachable 为空表示无该更正标记。readings 中的 paths 只代表该读法。以上视图都应保留原记录供查证。服务不缓存记录，回查时携带对应输入重新调用，按批次行号和作品入口匹配。ID、入口、范围等元数据仍可能含敏感内容，精简输出不提供匿名化保证。

reader 与 creator 的 checks 按承诺编号关联 display、evidence 和可选 count，locations 给出来源位置。scores 保留未知值。readings 逐解释返回诱导等级和原理由，issues 与 rechecks 给出偏差和复核理由。即便没有偏差也应说明后续实际费用。无诱导项时回看入口解释为何排除。多路径看 path_consumption，音画更正需回看原证据。两种视图不返回原始 sources，宿主填写的答案和理由仍可能包含原文。创作者按证据撰写替换句，不将 neutral 当成已核修正版。

## 输出

`review --brief --jsonl -` 支持标准输入，文件路径也可以放在参数前。摘要按清单列出已核符合、已核不符和待核数量。已核不符为 `total − valid − unknown`。全数未知时没有已核兑现率。先读整体范围和承诺覆盖，再看已核比例，避免把少量已核项的 100% 当作整份作品的交付。仅有内部证据且发布时间未知的记录参见 [时间与核查要求](workflow.md)。

clickbait 和两轴 verdict 取 true/false/null。category 为 null 时类型未决，status 针对标题党是否成立。complete 表示记录无缺口。分数范围 bounds 只对已声明的作用域及稳定证据有效。M.fulfillment 的 checked_percent 和 coverage 均以百分数表示。完整核查时 d4 按整体兑现率从高到低取 0～4，分界值为 95%、80%、60%、30%（含下限）。核心项存在实质未兑现至少 3，全部核心交付落空为 4。evidence 回显原记录，M.issues 含吸收关系，I.readings 含逐解释等级、成立路径及保护值。展示不完整时，未确认的 D1 子项留 null，逐解释的基础分与分数仅以 *_lower_bound 输出。D6 独立输出。verification 返回发布时的内外部支持、同源归组、后续材料与预测结果，未提交核查时为 null。工具只验证结构、引用和规则，无法替代宿主对内容真实性、作用域和证据独立性的判断。

## 只有推荐卡片

完整看到下列纯文字卡片，但未拿到正文。展示范围已确认，只有 M 待核。若不知是否另有封面，改为 sensory=missing 和 display_complete=false，两轴都列缺口。单个解释另有 I 缺口时只提交不受缺口影响的证据。多个解释表示已穷尽当前合理解释，若没有穷尽则只提交单个稳定解释并申明缺口。

```json
{
  "version":"0.3","id":"Q","entry":"搜索推荐卡片","mode":"quick",
  "scope":{"display_complete":true,"content_complete":false,"sensory":"na",
    "pending":[{"axis":"M","state":"missing","reason":"正文不可访问"}]},
  "sources":{"T":{"stage":"display","at":"卡片标题","quote":"免费截图软件真的不限次吗？"}},
  "neutral":"免费截图软件是否不限次？","answer":"正文未取得，次数限制未知。",
  "readings":[{"signals":{}}],
  "claims":{"q":{"text":"回答次数限制","importance":3,"basis":"explicit","display":["T"],"f":null}},
  "issues":{}
}
```

## 专项缺项核查

rc.4 的可选字段，仅适用严格 0.4、全局 content_complete=false、具有独立完整核查依据的单项 missing。例：某报道由核查者通读，确认没有承诺的名单，另一项演示视频未取得。不能把通读正文延伸到未取得的视频。若名单也可能在未见附件中，仍然待核。

- 在对应 issue 内写 `"absence_check":{"claim":"list","complete":true,"scope":"已通读该报道名单应出现的正文及全部附件，含文末更正，无名单"}`。scope 按实际覆盖填写，须定位完整检查的边界。一个 issue 仅引用该承诺，f=0，不用于清单计数。其他未决保留原 M pending。
- issue.refs 只引用该项同一路径的 content，且须同时出现在该项 evidence、rechecks.refs 中。rechecks.finding 用 conflict 表示确认偏差，issue.kind 用 missing 表示未交付。绑定素材的观察须为 reviewed。宿主负责确认范围足够、版本正确，保留最强反证。程序不能判断文字说明真伪。
- 只有局部截图、稀疏抽样或笼统的“没看到”不够。未确认的缺口保持 open，不填写该字段。直接反驳、整篇已核和计数使用原流程。summary、reader、creator 及完整记录保留说明。旧版不识别新字段，原始记录需保留，不能删字段后假称全篇已查。
