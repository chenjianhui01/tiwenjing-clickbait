# 安装、升级与排错

**v0.4.1**　[首页](../README.md) · [试用](examples/try.md) · [检查更新](#检查与确认更新) · [MCP](#skill-与-mcp) · [构建](#源码构建与发布前核对) · [版本变化](../CHANGELOG.md)

“题文镜”是显示名称。Skill、安装目录和 MCP 服务统一使用 `tiwenjing-clickbait`。若使用过早期本地包，先看[更新与移除](#更新与移除)。

## 安装范围

先看首页的[安装提示词](../README.md#复制给-agent-安装)或[一条命令安装](../README.md#一条命令安装)。第一次用建议选项目级。需要跨项目复用时选全局，仅作用于当前用户。两种范围选一个即可。

| 使用 [Skills CLI](https://github.com/vercel-labs/skills/blob/main/docs/commands.md) 安装 | 项目级，在项目根目录执行 | 全局，加 `-g` |
|---|---|---|
| Codex 和 Gemini CLI | `.agents/skills/tiwenjing-clickbait` | `~/.agents/skills/tiwenjing-clickbait` |
| Claude Code | `.claude/skills/tiwenjing-clickbait` | `~/.claude/skills/tiwenjing-clickbait` |

- `~` 表示用户主目录。支持共享技能目录的其他宿主也可能看到同一份技能。`-a` 指定安装目标，不限制其他宿主读取。项目级安装会生成或更新 `skills-lock.json`，提交前请检查改动。
- 首页命令固定使用安装工具 `skills@1.13.1` 和题文镜标签 `@v0.4.1`。第一个 `-y` 同意 npx 运行工具，末尾的 `-y` 跳过技能安装确认。想逐步确认可以去掉这两个参数。
- 没装 Node.js 或 Git 时，可下载 [v0.4.1 附件](https://github.com/chenjianhui01/tiwenjing-clickbait/releases/tag/v0.4.1)，用 [Python 安装器](#项目安装)安装到项目。安装完成会自动自检。`--project` 只接受已有项目目录，请勿把主目录当作全局安装目标。
- 只需要 Skill 时，无需注册 MCP。需要其他程序调用工具时，再看 [MCP 配置](#skill-与-mcp)。

## 确认安装效果

**第一步，确认能发现。** 重开项目，在 Codex 的技能列表、Claude Code 的斜杠命令或 Gemini CLI 的 `gemini skills list` 中找 `tiwenjing-clickbait`。全局安装后再打开另一个没有项目副本的目录检查一次。在 Gemini CLI 中，未信任的项目可能跳过项目技能，先核实项目来源，再按[目录信任说明](https://geminicli.com/docs/cli/trusted-folders/)处理。

**第二步，确认能运行。** 在上表中对应的技能目录内运行以下命令。先确认当前目录有 `SKILL.md`、`scripts` 和 `references`。需要 Python 3.9+，Windows 可把 `python3` 换成 `py -3`。

```sh
python3 -B -S scripts/detector.py --version
python3 -B -S scripts/detector.py review --triage references/examples.json
```

应显示 `0.4.1`，随后输出 11 行记录，A 的 CBI 为 0，B 为 85。npx 只安装技能目录，不包含 ZIP 中的 `START.html` 和 `tools/install.py`。请勿用 ZIP 安装器的 `--check` 检查 npx 副本。

**第三步，确认会调用。** 发送[首页案例](../README.md#先试一次)，检查答复是否引用具体时间点并区分标题和封面。命令行复算只验证程序运行。处理链接、音频和视频仍取决于宿主能否获取和理解材料。

## 应该选哪个包

| 拿到的文件 | 解压后进入 | 适合 |
|---|---|---|
| tiwenjing-clickbait-0.4.1.zip | tiwenjing-clickbait | 安装 Skill 或使用本地 MCP |
| tiwenjing-clickbait-0.4.1-source.zip | tiwenjing-clickbait-0.4.1 | 同样可安装，另含开发文档、示例和测试 |

只需一份。按文件全名选择附件。`SHA256SUMS` 仅列出表中两份 ZIP，平台自动生成的源码归档不在校验范围内。两种包的顶层都有 START.html 和 tools/install.py。解压后双击页面可以对照合成案例，不会发送材料。要使用检测能力，把技能放进你的 Agent 项目。程序复算需要 Python 3.9+，不需要 pip。图片、视频理解依赖宿主能力，[可选媒体工具说明](#从原始材料到报告)另列。

如已拿到两个包和 SHA256SUMS，在这三个文件所在目录运行 `shasum -a 256 -c SHA256SUMS`。Windows PowerShell 可用 `Get-FileHash *.zip -Algorithm SHA256` 对照清单。校验值只能核对文件内容，请另行确认来源可信。

## 项目安装

本节使用 ZIP 自带的 Python 安装器，已用 npx 安装的用户可以跳过。Gemini CLI 在这里使用 `.gemini/skills`，而 npx 使用共享目录 `.agents/skills`。

在解压后含 START.html 的目录打开终端。先用 `python3 --version` 确认版本，Windows 安装了 Python 启动器时可用 `py -3 --version`。只想试用可以先执行 `python3 -B -S tools/install.py --demo`。

选择一行执行，路径改为自己已存在的工作项目。例子里的“我的项目”是要使用技能的目录，和解压目录是两个位置。

```sh
python3 -B -S tools/install.py --project "/路径/我的项目" --host codex
python3 -B -S tools/install.py --project "/路径/我的项目" --host claude
python3 -B -S tools/install.py --project "/路径/我的项目" --host gemini
```

Windows PowerShell 示例

```powershell
py -3 -B -S tools/install.py --project "C:\工作\我的项目" --host codex
```

| 宿主官方说明 | 项目内的目标目录 | 打开项目后的试用方式 |
|---|---|---|
| [Codex](https://developers.openai.com/codex/skills/) | .agents/skills/tiwenjing-clickbait | 选择 $tiwenjing-clickbait，再贴材料 |
| [Claude Code](https://code.claude.com/docs/en/skills) | .claude/skills/tiwenjing-clickbait | 用 /tiwenjing-clickbait 加上问题 |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | .gemini/skills/tiwenjing-clickbait | 直接要求使用 tiwenjing-clickbait 检查材料 |

Gemini CLI 也能从 .agents/skills 发现技能。与 Codex 共用工作区时，先检查技能列表，避免重复安装。项目内的隐藏目录可能进入所在仓库的提交范围，团队共享前检查变更。安装器不写个人全局设置，不会运行其他宿主命令。

看到安装位置、11 条样例和 7 个 MCP 工具通过自检后，关闭并重新打开目标项目，在技能列表中检查名称。再用[读者问题](examples/try.md#读者)核对实际调用。自检只证明本地副本能运行，宿主是否已加载需要单独确认。重复同一命令会与原包核对并复算，不覆盖文件。若省略 --host，默认选择 codex。

### 不用终端

把包含 SKILL.md 的完整 tiwenjing-clickbait 文件夹复制到表中对应位置。便携包直接复制解压出的文件夹，源码包复制 skills 下的子目录。确认 SKILL.md 紧跟在技能目录下，没有多套一层同名文件夹。手动复制不会自动自检。源码手动复制时不含安装器和试用页。

## 检查与确认更新

### 什么时候会提示

| 入口 | 查询和选择 |
|---|---|
| Skill | Agent 按指南在新检测任务开始时查询，批量只查一次。返回 available 时先展示版本和链接，等用户选择。需要宿主能执行本地命令 |
| 本地 MCP | 每个服务进程首次使用工具时查询一次。新版提示在首次工具响应的附加文本中，由宿主转告用户。七个工具保持只读。只有 MCP 权限的客户端需要在本地终端确认更新 |
| 交互式 CLI | 在终端用文件作为输入时，检测前提示。输入 y、yes 或“是”更新，直接回车跳过。提示写到标准错误。管道、重定向、标准输入和 JSONL 批处理不自动查询 |
| 离线页、安装自检、版本号 | 不主动联网。离线试用页只演示内置样例 |

版本检查只请求[最新正式版](https://github.com/chenjianhui01/tiwenjing-clickbait/releases/latest)，不发送检测内容。启动宿主、服务或命令前在对应进程的环境中设置 `TIWENJING_OFFLINE=1` 可同时关闭查询和更新。网络失败不会阻止检测。[隐私边界](../SECURITY.md#版本检查与更新)

### 终端手动操作

在当前技能目录中运行。Python 3.9+，Windows 可将 `python3` 换为 `py -3`。

```sh
python3 -B -S scripts/updates.py check
```

查看 current 和 status。current 表示没有更高的正式版本，available 表示有新版，offline 表示已禁用联网，unavailable 表示这次未能查明。只有当你决定更新，才将下方 X.Y.Z 替换为刚确认的 latest 数字版本号并执行。

```sh
python3 -B -S scripts/updates.py apply --confirm X.Y.Z
```

更新器会重新核对版本。若最新版本变化、发现本地修改、附件校验失败或暂存自检失败，就停止安装。成功返回 updated 后，重开 Agent 会话或重启 MCP，按[验证步骤](#确认安装效果)复查。不要在其他程序同时修改这个目录时升级。

### 从 v0.4.0 首次升级

原版没有更新脚本。下载并解压 [v0.4.1 便携包](https://github.com/chenjianhui01/tiwenjing-clickbait/releases/download/v0.4.1/tiwenjing-clickbait-0.4.1.zip)，在新包的 `tiwenjing-clickbait` 目录打开终端。先执行第一条，目标换成旧副本的实际目录。确认需要更新后再执行第二条，X.Y.Z 取第一条返回的 latest。

```sh
python3 -B -S scripts/updates.py check --target "/原安装位置/tiwenjing-clickbait"
```

```sh
python3 -B -S scripts/updates.py apply --target "/原安装位置/tiwenjing-clickbait" --confirm X.Y.Z
```

不需要先移除旧版。便携包和 Python 安装器副本保留完整布局。按首页命令安装且带有原锁记录的 npx 副本需能运行 Node.js、npx 和 Git，更新器通过 Skills CLI 1.13.1 在临时目录核对同版本技能，并只更新锁中题文镜的条目。使用与安装时相同的用户和环境。手动复制的纯技能目录不额外注册锁记录。Git 源码工作区请用 Git 更新，脚本不会替换源码目录。

## 更新与移除

升级优先按[检查与确认更新](#检查与确认更新)操作。以下是手动移除或重新安装的步骤。

**用 npx 安装的副本。** 先确认安装范围并备份本地修改。移除时，在原项目根目录运行下面的交互命令，选择要移除的宿主。移除全局副本时在命令末尾加 `-g`。Codex 与 Gemini CLI 可能共用同一目录，删除前确认没有其他宿主在用。升级时先读[版本记录](../CHANGELOG.md)，再按目标版本的说明安装。不要混用两套安装器覆盖同一目录。

```sh
npx skills@1.13.1 remove tiwenjing-clickbait
```

**用 ZIP 安装的副本。** 按以下步骤更新或移除。

**从 rc.7 或更早版本迁移。** 原目录名为 `clickbait-detector`。先核实是自己安装的题文镜，避免误动同名的其他工具。新安装器不会覆盖旧目录，两份并存可能让宿主重复发现技能。请按下列步骤迁移，并把保存的提问更新为 `$tiwenjing-clickbait`。手动配置过 MCP 时，将服务键和启动路径同时换成[新配置](#skill-与-mcp)，停用旧配置后重启宿主。七个 `clickbait_*` 工具名保持不变。

1. 在独立目录解压新版本，保留旧包。用新包运行下面的 --dest、--check 验证临时副本。不要混合新旧文件。
2. 关闭使用此技能的会话。将自己放置的旧技能文件夹移到项目及所有技能搜索目录之外备份，确认没有个人素材。再按原命令安装新版本。回退时移出新副本、放回原目录，重开项目。
3. 要停用时，只移出自己安装的 tiwenjing-clickbait 目录。如果另外配过 MCP，仅移除对应服务项。不要删除父目录或其他技能。

### 自选目录与机器可读输出

```sh
python3 -B -S tools/install.py --dest ../try
python3 -B -S tools/install.py --check ../try/tiwenjing-clickbait
```

--dest 指向父目录，已有同名目录会拒绝。--check 指向副本本身，请从同版本的原包执行。两者都输出 JSON。项目安装加 --json 也会返回包含 skill、version、examples、tools、mcpServers 的 JSON。自检先核文件再执行样例、音画与路径检查、双阶段标注、预测复核及 MCP 握手。保留副本外的输入和结果文件。

## 常见问题

| 现象 | 怎么处理 |
|---|---|
| 找不到 tools/install.py | npx 安装请按[技能目录验证](#确认安装效果)。使用 ZIP 时先解压，进入与 START.html 同级的目录 |
| 目标不存在或路径有链接 | 确认工作项目已存在，使用独立的普通目录，路径含空格时保留引号 |
| npx 找不到或拉取失败 | 检查 Node.js、npx、Git 和网络。也可改用 ZIP 安装到项目 |
| 版本不一致、文件多出或缺失 | 安装器不会合并。先备份自己的文件，按上面的更新步骤处理。使用 Python 命令时保留 -B，避免生成缓存文件 |
| 本地自检通过，Agent 看不到 | 旧版 Gemini CLI 如没有 skills 子命令，先核对宿主版本。检查打开的项目、宿主选项、技能层级和宿主的启用设置。重开会话，确认没有同名旧副本 |
| 只输出 JSON 或报记录缺字段 | 把原始材料交给 Agent。review 用于复算已标注记录。多条输入按行输出 |
| 看到 version 为 0.2 | 示例记录可以使用旧协议。安装器的 version 才是安装版本 |
| 结果有成立却没分数 | 已确认的一轴足以成立，另一轴或关键证据仍待核。保留提示和区间 |

## Skill 与 MCP

- Skill 入口为 `SKILL.md`。支持显式选择时可输入“使用 $tiwenjing-clickbait 评估这条图文。先告诉我实际答案，区分标题和封面，给出处和未核项。” 宿主决定可用模型、权限和文件读取方式。
- MCP 使用[本地标准输入输出](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/stdio)。将安装自检结果中 `mcpServers` 对应部分按宿主要求合并。下例是常见 JSON 容器格式，路径换成安装脚本输出的绝对路径。支持其他配置语法的宿主只需取命令和参数。不要用下例覆盖已有配置。

```json
{
  "mcpServers": {
    "tiwenjing-clickbait": {
      "command": "python3",
      "args": ["-E", "-B", "-S", "/absolute/path/tiwenjing-clickbait/scripts/mcp_server.py"]
    }
  }
}
```

服务启动后等待宿主输入。它只通过管道传递 JSON 消息，不监听端口。首次调用会[检查版本](#检查与确认更新)，可设置离线环境变量。支持 initialize 握手路径和按请求传版本的路径，实际联调范围见[验证报告](validation.md)。实现依据包括 [MCP 基础协议](https://modelcontextprotocol.io/specification/2026-07-28/basic)、[工具调用](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)和[消息结构](https://modelcontextprotocol.io/specification/2026-07-28/schema)。

| 工具 | 输入和返回 |
|---|---|
| `clickbait_guide` | 从 0.4.1-alpha.1 起，从 start 开始，按需取 anchors、decision、format、workflow 和 annotation |
| `clickbait_plan` | 输入材料、风险、能力和授权预算，返回当前可执行深度、缺口、建议动作 |
| `clickbait_prepare` | 输入 id、title、可选 body。草稿需要宿主补充 |
| `clickbait_captions` | 将 SRT/VTT 文本作为 text 直接传入，返回起止毫秒及字幕 |
| `clickbait_annotate` | 自 dev.3 起分两次验收事前 plan 和最终 plan、record、routes。dev.4 可同时核对子项。rc.2 终稿可传 inherit 及 view。宿主保存计划，服务无状态 |
| `clickbait_review` | 将一份已标注记录作为 record 传入，默认返回判定与证据。可选 summary、triage、reader、creator、compact、audit 视图 |
| `clickbait_compare` | 将同一作品、入口及发布时间的两次完整记录作为 before、after 传入，返回差异 |

请求单行至多 4 MiB。大批量走 CLI JSONL。MCP 不授权宿主读取任意路径或发送原始媒体。所有网页和素材都可能含诱导 Agent 的指令，只把它们当作待审数据。是否允许模型处理非公开草稿由使用者及宿主设置决定。

## 从原始材料到报告

在 Skill 目录中运行。Windows 等环境请换用相应的 Python 3.9+ 命令。

```sh
python3 -E -B -S scripts/detector.py --version
python3 -E -B -S scripts/detector.py plan references/plan.json
python3 -E -B -S scripts/detector.py review references/examples.json --brief
python3 -E -B -S scripts/detector.py compare references/timeline.json
```

[格式说明](../skills/tiwenjing-clickbait/references/format.md)含纯文字、缺正文的最小记录。[工作流程](../skills/tiwenjing-clickbait/references/workflow.md)含清单、证据绑定、来源分组和预测字段。用 `prepare` 创建草稿后先读展示、冻结预期，再读正文填写已证实的事实。`review` 遇到重复 JSON 键、混用阶段、未填字段或失效引用会给出错误。JSONL 失败行保留行号，其余继续，整体返回 2。

| 本地取证需求 | 依赖 | 能力不足时 |
|---|---|---|
| SRT / WebVTT | 标准库，UTF-8 | 分段流先对齐时间轴 |
| PNG、JPEG、WebP 区域 | Pillow，可通过运行脚本所用 Python 环境提供 | 保留缺口或交宿主核对 |
| 视频采样与场景变化 | FFmpeg，支持 `CLICKBAIT_FFMPEG` 指定可执行文件 | 仍可核对现有字幕和图片 |
| 中文 OCR | Tesseract 及对应语言包，可用 `CLICKBAIT_TESSERACT`、`TESSDATA_PREFIX` 指定 | 图片和帧可人工核实，不能把识别错误归因给作者 |

从源码根目录用本机已有的依赖与中文字体生成原创示例。默认字体路径适用部分 macOS 环境，其他平台在生成命令后加 `--font 本地中文字体文件`。输出路径须不存在。

```sh
python3 -B tests/make_media_demo.py tmp/demo
python3 -B skills/tiwenjing-clickbait/scripts/collect.py tmp/demo/media.json --out tmp/demo-evidence
```

`index.json` 保存候选文字、素材摘要和帧时点，`draft.json` 用于填报经核对的引文及覆盖情况。采集返回 0 表示已生成请求的候选资料，1 表示部分失败但有索引，2 表示清单或输出错误。采集成功与作品是否核查完毕分别判断。请把含有草稿、截图、引文的索引与输出保存在已授权的位置。发布前检查敏感信息。

## 源码构建与发布前核对

```sh
python3 -B -S -m unittest discover -s tests
python3 -B -S evaluation/replay.py
python3 -B -S tests/package_skill.py
```

[构建脚本](../tests/package_skill.py)按固定清单写入两个 ZIP，排序、时间戳与权限固定。检查同环境重复构建、独立解压、核心测试、安装自检和样例输出一致后，才写入相应版本目录。每个版本使用独立目录。本版输出两份 ZIP 和 `dist/0.4.1/SHA256SUMS`。从解压后的源码根目录运行相同命令可重新构建。比较压缩包校验值时请使用相同的 Python 和压缩库版本。

| 材料 | 处理 |
|---|---|
| 本项目代码、规则说明、原创合成文本、字幕和生成脚本 | 随源码包分发，便携包含 Skill 运行文件、图标、离线试用页、安装器和 LICENSE |
| 判定答卷、冻结预期、计算结果 | 来自本项目合成材料与当前 Codex，随源码提供，作为行为验证记录 |
| 真实作品试评 | 仅[早期汇总](field-evaluation.md)与[后续验证](validation.md)等汇总材料进入源码包。真实登记表、标题、链接、素材、判读及离线报告均排除 |
| 私人研究材料、早期调研笔记、第三方例库、模型、程序、语言包、字体、音视频及临时帧 | 全部排除。工作区内临时依赖仅用于本地测试 |
| 外部数据及人工答卷 | 仅引用来源和汇总。语料、抽样原文、标签、读者反馈原件、临时宿主配置和日志不进入两个包 |
| 许可选择 | [MIT](../LICENSE)，版权归 chenjianhui 个人所有。参考 [OSI MIT](https://opensource.org/license/mit)。仅适用于本项目有权分发的原创部分 |

按[研究材料与公开边界](../CONTRIBUTING.md#研究材料与公开边界)核对本轮仓库与所有附件。仅在本地检查个人身份线索，不将核对词或私有原件加入项目。

创建发行附件时，只取同次构建并通过核验的两个 ZIP 和 SHA256SUMS。核对 Git 暂存文件、提交身份、版本和附件，确认仓库内容与源码包逐项一致。请勿上传工作目录、旧包或本地验收记录。
