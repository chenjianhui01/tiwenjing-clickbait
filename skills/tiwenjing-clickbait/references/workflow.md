# 0.3 / 0.4 取证、调度和复核

## 调度

MCP 调用 clickbait_plan，CLI 使用 `python3 -B scripts/detector.py plan references/plan.json`。输入示例为只能读取字幕的宿主。

```json
{"requested":"auto","available":["display","captions","video"],"risks":["official","prediction"],"capabilities":{"vision":false,"audio":false,"web":false},"budget":{"max_mode":"deep","allow_network":false,"external_limit":0}}
```

- available 另可包含 body、cover、images、audio 和已取回的 external。视频可附布尔字段 video_has_audio，取自索引的 has_audio。确认无声时填 false，独立音轨仍可单独列入 audio。risks 为宿主已识别的信号。strong_hook、numeric、benefit、conflict、disclosure、prediction、key_claim 触发标准复核。source_dispute、official、research、current_policy、high_impact、unsupported 建议深核。不得用低诱导分放行重要事实。
- requested 取 auto、quick、standard、deep 或 continuous。desired 表示目标，actionable 为当前材料、能力和预算允许的深度。按 actions 执行并将 gaps、needs 带入报告。若授权允许，由宿主补齐需要的正文或原始材料并重新 plan，直到问题已解决或达到预算。工具不访问网页。actual mode 在 review 时按实填报，不能把计划当已执行。
- 仅在用户另行授权后为 continuous 提供 id、as_of 和 consent。consent 含匹配的 id、截止时点 until、限定的 sources 字符串列表、正整数 interval_hours、max_checks、停止条件 stop。单次调用仅返回供宿主检查的计划，不启动监控。过期、撤销或达到次数后停止。

## 网页与转刊

记录访问日、终端、入口、可读卡片、版本差异及至少一个能回到正文的定位。只留必要摘录或概述。链接去掉账户、会话和访问签名，无法稳定直达时保留公开题名或作品编号供定位。搜索命中、平台摘要和评论只提供线索。正文暂不可用时保留原记录和缺口。

- 转刊页的标题、来源说明中的原题、末尾引用的另一篇题名分开登记。同题文本补查先比对来源、时间、关键段落和上下文，同一作品归为一组。不得用转刊缺失的附件认定原稿漏附。只有报道摘例时，结论限定为“按报道所述”，与直接查阅作品的结果分列。
- 图文先按网页卡片原尺寸记可读字，打开后分别核对首图、后续图片与配文，注明图号、区域和未取得的页。不能把看大图时才发现的说明倒填回卡片。反过来，能够辨认的封面卖点不能因标题没写而丢失。
- 视频先写清需要看到的状态或单元。核对完整过程时分别找起始、变化和结束。快速清单要查标签位置切换、同名重复、组合以及同一秒内的多个动作。当每帧最多辨认 1 项，而采样数小于承诺数时，抽样方式本身无法验证全部数量。补看切换点或借助可核对的索引，仍有缺口只报下界。标明播放器秒数、帧时点或字幕时间的区别。

- 压缩原文前对照每项承诺，保留能落到正文的主体、适用对象、时间范围和反例。引述保留否定词、前提及紧邻转折，标清直接引语或转述。并列活动分别保留时间。没有原文可查就说明所缺位置，禁止把标题补入摘记。局部已判与剩余缺口可同报，见[给出完整指数前](annotation.md#给出完整指数前)。

## 0.4 证据绑定

0.4 记录在原有字段上增加 `binding` 和 `paths`。先为作品、入口和路径建立稳定标识，再让每个来源、承诺、解释、偏差和 D6 指向同一路径或其子路径。父路径可以汇总子路径证据，兄弟路径不能互相借证。`binding.entry` 必须与顶层 `entry` 一致。

- 每个来源填写 `origin`、`observed_at` 和 `path`。`origin` 区分页面文字、画面、原声、字幕、作者说明、第三方材料和案卷转述。`observed_at` 是取证者实际看到材料的带时区 ISO 时间，不能用作品发布时间代替。`at` 继续记录作品内位置或时间码。
- 作者更正使用可选 `correction`，写明发生时间 `at` 和材料中是否可达 `reachable`。不知道准确时间时写 `null`，不要补造。`event_at` 可记录作品内事件时间或位置。
- `readings`、`claims` 和 `consumption` 必须填写 `path`。`issues` 引用的承诺必须属于同一路径，反证必须位于该路径或其子路径。`pending` 可带 `path`，用于说明缺口属于哪条路径。
- 同一作品存在首集、正课、附加资料、站外领取或反复跳转等多条路径时，分别定义路径并分别输出 D6。不要用一条路径的缺失或交付替代另一条路径。

按[严格绑定协议](format.md)提交新样本。查看原声和静音路径时，不能把同一更正的可达性照搬过去。先锁定同媒体同时间段的口述与画面，再确定修正指向哪一方，检查更正在用户决策前还是之后可达。不要根据原声和画面不一致直接扣分。未核实可达性时保留冲突与缺口。不同分集即使时间码相同也不要共用媒体标识。

## 多模态材料

用 CLI 显式选定本地清单和新输出目录。MCP 仅接受直接给出的字幕和已核记录，不接受任意文件路径。

```sh
python3 -B scripts/collect.py media.json --out evidence
```

```json
{"id":"clip-1","entry":"视频卡片","title":"软件收费调整","assets":[
  {"id":"cover","kind":"image","stage":"display","path":"cover.png","region":[0,0,600,300],"ocr":"chi_sim"},
  {"id":"speech","kind":"captions","stage":"content","path":"clip.vtt"},
  {"id":"film","kind":"video","stage":"content","path":"clip.mp4","samples":5,"scenes":true,"times_ms":[2100,4200]}
]}
```

清单顶层可选 [bind](format.md#严格草稿)，与 prepare 规则相同，entry 可沿用清单入口。两处都给时必须一致。严格绑定只覆盖 T 和可选 B。媒体仍为 unseen，宿主复核后才可按实际时点建立 visual、caption、audio 来源及 observation。不要把标题的观察时间复制成视频核听时间。

只处理获准的本地文件。路径相对清单所在目录，不得向上越界。id 以英文字符开头、仅字母数字和下划线，最长 32。body 可选。输出目录必须不存在。成功退出 0，部分失败 1，清单错误 2。索引含原素材摘要和可能敏感的帧及文字，只存于指定目录，发布前排除。

- SRT/VTT 用 UTF-8，时间单位为毫秒，保留重复及重叠。含时间轴映射的流需先对齐。也可向 clickbait_captions 提交 text。默认严格拒绝空段。WebVTT 内有纯时间段时，在字幕素材项、CLI captions 输入对象或 MCP 参数中加 `"allow_empty_vtt":true`。保留原始段落序号 index（从 1 起，跳过注释与样式），不把原文件可选标签当作序号。timed 是时间段总数，cues 仅含有效文字，empty 列出空段序号与起止毫秒。check_tail 表示末段无文字，需确认文件是否截断。collect 在 index.json 中单列空段，相关素材为 partial，命令返回 1，空段不进入草稿的 locations。不能据此推断无声。全空、倒置、缺时间、仅标记无文字、未对齐的分段流和空 SRT 仍报错。只支持离线字幕子集。

```sh
printf '%s\n' '{"text":"WEBVTT\n\n00:00.000 --> 00:01.000\n\n00:01.000 --> 00:02.000\n演示","allow_empty_vtt":true}' | python3 -B -S scripts/detector.py captions -
```

- 静态 PNG、JPEG、WebP 需 Pillow。region 可选，按方向修正后给左、上、右、下像素，右和下不包含。裁剪副本去掉元信息。OCR 可选，用 Tesseract 及对应语言包。ocr 取 chi_sim、eng 或本机已安装的组合。通过 CLICKBAIT_TESSERACT 指定程序，TESSDATA_PREFIX 指定语言目录。
- 视频需 FFmpeg（可用 CLICKBAIT_FFMPEG 指定），接受 MP4、MOV、M4V、MKV、WebM。samples 为 0～12 次均匀采样，times_ms 最多 12 个指定时间。scenes 开启后额外取前三分钟最多六处变化，每段视频最多 24 个采样请求。引用实际 pts_ms，复核字幕、口播和画面是否同步。未做自动语音识别。无声视频也能交付步骤。
- 核对 index.json 的原图、帧或字幕。OCR candidate 可能错字。向 draft.json 的 sources 添加经核准的引文，用完全相同的 at 和 stage，另加 `"observation":{"asset":"film","key":"ms4200"}`，键取实际索引值。填写 materials 对应项的 coverage（unseen、partial、reviewed）及 note。每个复核过的素材至少绑定一条位置。已复核的素材必须将 note 改为实际核查范围。仅抽样的影片保留 partial，未取到资料不能证明缺失。确有其他完整核查时在视频素材上另填 review_basis，说明抽样之外核对的片段、音轨和依据，才可标 reviewed。展示素材不全须两轴均列缺口，内容不全须 M 列缺口。调用 review。正面反证可独立成立，但缺口仍须报告。

例如，先从取证索引确认 `film` 的 `ms4400` 实际对应 4.400 秒，再把核实过的付款页写入 sources。保留原来的 locations 映射和文件摘要。以下展示单个证据条目。

```json
{"stage":"content","at":"视频 film 00:00:04.400","quote":"到期后收费，每月 29 元","observation":{"asset":"film","key":"ms4400"}}
```

## 外部来源和时间

基础记录用 version 0.3，严格绑定用 0.4，旧 0.2 只用于兼容。verification 的最小对象包含作品 published、核查 as_of、外部 origins、主张 checks。时间为 ISO 8601 含时区。deep 需要实际已读的 external，无法查到时保留模式降级和未决项。

自 0.3.0-rc.2 起，平台只显示相对日期或月日且无法确定准确发布时间时，有实际内容的 standard 记录可显式写 `"published":null`，保留带时区的真实核查时点 as_of。只适用于非空内部 checks，origins 和各项 links 为空对象，不能有预测，外部结果保持 unverified。不要补造午夜、时区或用采集时间替代发布时间。跨时点比较、预测和 deep 仍需作品发布时间。旧版本可省略 verification，在 notes 保留内部判断。

- origins 按外部 source 键填写脱敏 URL url、publisher、source_type (S01 公共机构，02 企业，03 研究机构，04 新闻，05 专业机构，06 开源社区，07 专业个人，08 普通个人，09 匿名，10 自动生成，均带 S)、层次 layer（L0 原件、L1 亲历说明、L2 独立复核、L3 二次报道、L4 多轮转述、L5 不可追溯）、原始证据组 root、retrieved 和来源 published。未知时间或来源根可填 null。相同底层材料只给一组。L3、L4 若已知组名还要填 upstream 说明上游，L5 的 root 必须为 null。转述只作线索，另登记实际读过的原件。可选 quality 按身份、接近、专业、透明、独立、历史填 0～4、null（未知）或 N/A（不适用），历史固定 null。辅助得分不改变分类。
- checks 键须为承诺 ID。internal 用 A 充分、B 基本、C 有限、D 已查完仍缺依据、X 反证、U 未核、N/A 不适用。obligation 用 E0 偏好、E1 经历、E2 具体功能、E3 量化效果、E4 研究或普遍结论，另写 reason。links 按外部证据 ID 写 direction（support、refute、limited、irrelevant）、same_scope、sufficient 和 reason。其中两个布尔值必须基于版本、对象、时间、直接性、方法和范围。可选 links 中每条 quality 按可追溯、相关、直接、方法、范围、时效给 0～4、null 或 N/A。出现 0 时不能标充分。转载不能按条数表决，来源不明或证据不足不升级。external 只反映发布时已有依据，later 单列后续材料。support_status 只汇总发布时同一主张，有未决冲突记 U，证据明确支持或反驳取 A 或 X，证据有限时保留内部评级。原声明和是否如期发生须拆开。unchecked 列出未评级的承诺，不可默认为通过。
- 只有明确承诺并歪曲引用时使用 issues.kind=citation，在 checks 的对应项填 promise 并在偏差 refs 中同时标出同范围原始反证（L0、L1）及作品中的引用位置（content）。promise 取 EC01 亲历、EC02 实验、EC03 统计、EC04 研究、EC05 权威、EC06 比较、EC07 实物或 EC08 资源。仍须完成核心影响判断。外部事实错误或意见分歧单独记录。
- forecasts 按主张 ID 记录 kind（P01 个人预测、P02 趋势、P03 条件、P04 计划、P05 传闻、P06 确定预测）、due、condition、criterion、displayed 和 original。等级 0～4 表示开放疑问、或许、预计、很可能、必然。原始等级未知填 null，否则用 source 指向当时依据。delta 为展示与原始等级之差，amplification 取 none（≤0）、review（1）、clear（2）、severe（≥3），等级未知则留空。到期才可写 resolution，含 outcome（met、missed、partial、condition_unmet、unknown）、refs 和 reason。未实现或部分实现需要至少一份到期时或以后的直接材料。不足时留作 due_unverified。
- 比对同一 ID、发布时间和入口的两个已核记录，传 before、after 给 clickbait_compare 或执行 `python3 -B scripts/detector.py compare references/timeline.json`。示例全部为虚构材料。保留过去结论，不用事后成败重写当时预测的合理性。

### 核查记录示意

下例为 `verification` 字段，作品需另有承诺 `p` 和外部证据 `X`。假设承诺 p 是“项目组已经宣布过计划”，未来按期交付作为独立的预测结果跟踪。对应完整记录见[两次核查](timeline.json)。

```json
{
  "published":"2026-02-01T08:00:00+08:00",
  "as_of":"2026-02-02T10:00:00+08:00",
  "origins":{"X":{
    "url":"https://example.org/plan","publisher":"模拟项目组","source_type":"S02",
    "layer":"L0","root":"首份公告",
    "published":"2026-02-01T08:00:00+08:00","retrieved":"2026-02-02T09:00:00+08:00"
  }},
  "checks":{"p":{
    "internal":"A","obligation":"E2","promise":"EC05","reason":"报道保留了未定语气",
    "links":{"X":{"direction":"support","same_scope":true,"sufficient":true,"reason":"同一计划原文"}}
  }},
  "forecasts":{"p":{
    "kind":"P04","due":"2026-03-31T23:59:59+08:00","condition":"测试通过",
    "criterion":"截止前可下载预览版","displayed":2,"original":2,"source":"X"
  }}
}
```

## 减少重复调用

- 单条可直接给出展示和内容。已能确定范围时无需先调 plan。宿主先固定入口，再核内容。需要检索时先查最能改变结论的原始材料，达到预算或核查完成即止。存在缺口写进报告。
- 同批共用已读同版本指南。须分开冻结每个入口的预期，同名也不合并。已完成 annotate 时直接使用其 result，不重复 review。批量用 CLI --jsonl 一次提交多条，MCP 的 review 仍一次一条。排序或筛选可直接用宿主已有工具或 jq。不得静默丢弃失败项、未知或已确认的中等偏差。
- 读者答复可用“实际是……（位置）。……型。入口……，交付……。尚未核实……”。创作者给“原位置及问题 → 可直接替换的句子 → 需在点击前一并写清的条件”。仅有标题时先说明无法确认实际答案，指出最少需补什么。费用、适用对象、期限优先于分数。
