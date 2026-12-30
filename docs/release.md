# 安装、升级与排错

**v0.4.0**　[首页](../README.md) · [试用](examples/try.md) · [MCP](#skill-与-mcp) · [构建](#源码构建与发布前核对) · [版本变化](../CHANGELOG.md)

“题文镜”是显示名称。Skill、安装目录和 MCP 服务统一使用 `tiwenjing-clickbait`。若使用过早期本地包，先看[更新与移除](#更新与移除)。

## 应该选哪个包

| 拿到的文件 | 解压后进入 | 适合 |
|---|---|---|
| tiwenjing-clickbait-0.4.0.zip | tiwenjing-clickbait | 安装 Skill 或使用本地 MCP |
| tiwenjing-clickbait-0.4.0-source.zip | tiwenjing-clickbait-0.4.0 | 同样可安装，另含开发文档、示例和测试 |

只需一份。按文件全名选择附件。`SHA256SUMS` 仅列出表中两份 ZIP，平台自动生成的源码归档不在校验范围内。两种包的顶层都有 START.html 和 tools/install.py。解压后双击页面可以对照合成案例，不会发送材料。要使用检测能力，把技能放进你的 Agent 项目。程序复算需要 Python 3.9+，不需要 pip。图片、视频理解依赖宿主能力，[可选媒体工具说明](#从原始材料到报告)另列。

如已拿到两个包和 SHA256SUMS，在这三个文件所在目录运行 `shasum -a 256 -c SHA256SUMS`。Windows PowerShell 可用 `Get-FileHash *.zip -Algorithm SHA256` 对照清单。校验值只能核对文件内容，请另行确认来源可信。

## 项目安装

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

### 更新与移除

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
| 找不到 tools/install.py | 先解压，进入与 START.html 同级的目录。不能在 ZIP 内运行 |
| 目标不存在或路径有链接 | 确认工作项目已存在，使用独立的普通目录，路径含空格时保留引号 |
| 版本不一致、文件多出或缺失 | 安装器不会合并。先备份自己的文件，按上面的更新步骤处理。使用 Python 命令时保留 -B，避免生成缓存文件 |
| 本地自检通过，Agent 看不到 | 检查打开的项目、宿主选项、技能层级和宿主的启用设置。重开会话，确认没有同名旧副本 |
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

服务启动后等待宿主输入。它只通过管道传递 JSON 消息，不监听端口。支持 initialize 握手路径和按请求传版本的路径，实际联调范围见[验证报告](validation.md)。实现依据包括 [MCP 基础协议](https://modelcontextprotocol.io/specification/2026-07-28/basic)、[工具调用](https://modelcontextprotocol.io/specification/2026-07-28/server/tools)和[消息结构](https://modelcontextprotocol.io/specification/2026-07-28/schema)。

| 工具 | 输入和返回 |
|---|---|
| `clickbait_guide` | 从 0.4.0-alpha.1 起，从 start 开始，按需取 anchors、decision、format、workflow 和 annotation |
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

[构建脚本](../tests/package_skill.py)按固定清单写入两个 ZIP，排序、时间戳与权限固定。检查同环境重复构建、独立解压、核心测试、安装自检和样例输出一致后，才写入相应版本目录。每个版本使用独立目录。本版输出两份 ZIP 和 `dist/0.4.0/SHA256SUMS`。从解压后的源码根目录运行相同命令可重新构建。比较压缩包校验值时请使用相同的 Python 和压缩库版本。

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
