# 版本记录

## 0.4.1

- 新增[使用前检查更新](docs/release.md#检查与确认更新)。有更新时提示版本与链接，由用户决定。支持关闭联网，失败时继续检测。
- 明确同意具体版本后才下载、验证并更新当前安装副本。保留项目或全局范围，检查本地修改及锁文件冲突。v0.4.0 用户需先按[一次性迁移指南](docs/release.md#从-v040-首次升级)升级。
- 同步首页与安装说明。评分、证据规则、七个 MCP 工具和检测记录格式不变。

## 0.4.0

- 题文镜支持文章、图文、视频和消费条件核对。分别判断过度诱导与实质误导，列出证据与待核项。支持单条阅读、批量筛选和创作者自检。
- 解压后打开 [START.html](START.html) 体验合成案例。使用自己的材料时，可[安装 Skill 或连接本地 MCP](docs/release.md)，由宿主 Agent 理解内容。
- 仓库、Skill 和 MCP 服务名为 `tiwenjing-clickbait`。相比 rc.8，更新版本说明、使用示例和安全反馈指引，按版本隔离构建产物。评分规则、输入协议和七个 MCP 工具保持不变。

以下为历史开发记录。早期版本的名称和安装路径仅适用于当时的版本。

## 0.4.0-rc.8

- 使用「放大题文」图标，署名为 chenjianhui。新增研究材料的公开边界及分发复核要求。
- **调用名变更**。仓库名、Skill、MCP 服务键和安装目录统一为 `tiwenjing-clickbait`。请按[迁移说明](docs/release.md#更新与移除)更新快捷提问与配置。安装器不会移动旧目录。
- 保留原有 7 个 MCP 工具名、输入协议、评测样本和评分规则。

## 0.4.0-rc.7

- 使用中文名“题文镜”。Skill 调用名、MCP 工具名、安装位置和文件名前缀仍为原有标识，无需改写现有提问。
- 更新仓库首页、离线页、技能图标和项目内的显示名称。原有检测与评分程序只更新版本号，判定样例和预期未改。
- 项目级安装遇到旧副本会停止。先按[升级步骤](docs/release.md#更新与移除)备份再安装。若只想试用，打开 START.html 即可。

## 0.4.0-rc.6

- 便携包和源码包共用 [START.html](START.html) 和同一安装器，支持只演示、项目安装、重复核验。原有 --dest 与 --check 继续输出 JSON。
- [安装与排错](docs/release.md)、[三场景示例](docs/examples/try.md)和贡献模板随源码提供。历次实验移至[历史进度](docs/history.md)。
- 与 rc.5 使用同一套判据、协议、权重和分值。要回退时保留新副本，在另外的目录核验旧包后切换。旧版安装器无法核验新版新增文件。

## 以前的候选与开发版

历史 0.3.0-rc.2 相比 0.3.0-rc.1，修正 `review --jsonl -` 和带路径的批量命令，优化部分未知时的清单摘要。有内容的 Standard 内部核查若不能取得准确发布时间，可按[核查条件](skills/tiwenjing-clickbait/references/workflow.md)显式填写 `published: null`。这类记录至少需要 0.3.0-rc.2，已知时间和不含 verification 的旧记录接口不变。定性和评分仍按同一基线复算。

0.4.0-rc.5 汇入[独立验收](docs/validation.md#phase-10)和[批量输出说明](docs/agent-experience.md#批量筛选)。便携包更新版本号，并在标注指南中说明兑现未知时如何引用已有音画，沿用 rc.4 的判据、协议、程序逻辑和评分，可按原记录直接回放。没有接入外部服务或全局安装。需要回退时重新选择已校验的 rc.4 目录。

0.4.0-rc.4 为严格记录增加可选的[专项缺项核查](skills/tiwenjing-clickbait/references/format.md#专项缺项核查)，补充普通手续与必要支出的区分。旧输入和评分不变。旧工具不接受新字段，请保留原记录并用 rc.4 或兼容版本复算。不能通过删除字段或宣称完整覆盖来回退。

0.4.0-rc.3 补充[归因和否定范围](skills/tiwenjing-clickbait/references/decision.md#引述与立场)及[部分证据示例](docs/agent-experience.md#只有部分材料时怎样回答)。与 rc.2 共用输入格式、校验器、评分和输出，可直接切换对应目录。

0.4.0-rc.1 增加[必要条件和单项缺口判据](docs/phase7x.md)。0.4.0-rc.2 细化语境和视听证据边界，增加[短答、带提示分流及按节读取](docs/agent-experience.md)。评分、旧输入与原五种视图沿用。回退前用 rc.2 对精简终稿省略 view，取回 result.evidence 作为完整 record，连同 plan、routes、可选 findings 交给 rc.1，去掉 inherit、view 及指南 sections 参数。

历史版本 alpha.2 是本地开源演练包。相对 alpha.1，运行目录仅改版本标识。更新验收记录、资料边界和源码打包检查。人工专项未通过，不建议将自动判定作为消费决策或内容处罚的唯一依据。见[验收记录](docs/acceptance.md)和[隐私与安全](SECURITY.md)。

alpha.1 包含 dev.6 的免费条件、影响归属与消费终点规则。新增 [Agent 三种使用方式](docs/agent-experience.md)，review 默认仍为 full。可选择 reader、creator，旧版调用方可继续使用 compact、audit。回退时去掉新增视图参数并使用旧版指南，同一记录的默认复算不变。

dev.2 增加可选 bind 草稿、compact 和 audit 视图以及严格记录的 rechecks。旧调用无需改参数。回退到 dev.1 时使用旧工具支持的输入，保留含新字段的复核原件。各开发版分别保存，不在现有安装上覆盖文件。

dev.3 新增 [annotate](skills/tiwenjing-clickbait/references/annotation.md) 和同名 MCP 工具。原有 review 仍接受旧记录。需要用 dev.2 重放时仅提交 record，保留外层计划与路径记录以供复核。开发包不含真实评测材料。

dev.5 更新[受众与材料充分性判据](skills/tiwenjing-clickbait/references/annotation.md#先锁定谁向谁交付)。协议与评分兼容 dev.4。源码包另提供[离线成对统计](evaluation/README.md#phase-58-同批对照)和[专项练习](evaluation/boundaries58.md)，无需为 Skill 安装额外运行依赖。

dev.4 在 annotate 中支持可选的 plan.details 和外层 findings。详见[分层协议](skills/tiwenjing-clickbait/references/annotation.md)和[多路径样例](skills/tiwenjing-clickbait/references/hierarchy.json)。给旧客户端保留原始 record 即可跨版本复算，另存子项以供审计。旧版不能验证子项。
