![题文镜。视频封面写所有人永久免费，口播和付款页却说明新用户试用七天，随后每月 29 元。](docs/brand/hero.svg)

# 题文镜 · 给 Agent 用的标题党检测工具

点击前看到的承诺，和点进去实际得到的内容，差在哪里？题文镜让 Agent 对照标题、封面、正文和视频，**先给答案和证据位置，再分别判断过度诱导与实质误导**。

**[v0.4.1 下载](https://github.com/chenjianhui01/tiwenjing-clickbait/releases/tag/v0.4.1) · MIT**　[复制给 Agent](#复制给-agent-安装) · [一条命令安装](#一条命令安装) · [检查更新](#检查更新) · [试用](#先试一次) · [安装与排错](docs/release.md) · [版本记录](CHANGELOG.md)

## 复制给 Agent 安装

**推荐先装到当前项目。** 在目标项目里打开 Agent，复制下面整段发给它。Agent 需要能联网、运行命令和写入项目目录。

```text
请只在当前项目安装题文镜 v0.4.1。
https://github.com/chenjianhui01/tiwenjing-clickbait
按首页说明，选择当前 Agent 的命令。
若已有副本，请勿覆盖或重复安装。
检查技能列表，复算 11 条内置样例。
告诉我调用方式和验证结果，列出未验证项。
```

<details>
<summary><strong>想在多个项目使用？展开复制全局安装提示词</strong></summary>

```text
请为当前 Agent 全局安装题文镜 v0.4.1。
https://github.com/chenjianhui01/tiwenjing-clickbait
按首页说明装到当前用户目录，不改项目文件。
检查已有副本，避免覆盖或重复安装。
在另一个空项目检查技能列表，复算 11 条样例。
告诉我调用方式和验证结果，列出未验证项。
```

</details>

## 检查更新

从 v0.4.1 起，Agent 开始检测时会按技能说明查询 GitHub 最新正式版。发现新版时先问你，**只有你明确同意，才下载并更新当前副本**。选择暂不更新，或者检查超时，都可以继续使用现有版本。可用 `TIWENJING_OFFLINE=1` 关闭版本查询。[更新范围与隐私](docs/release.md#检查与确认更新)

<details>
<summary><strong>已安装 v0.4.0？展开复制一次性升级提示词</strong></summary>

旧版没有检查入口。把这段话交给能使用终端的 Agent，首次迁移后才会有更新提示。

```text
请按题文镜官方指南升级现有的 v0.4.0。
https://github.com/chenjianhui01/tiwenjing-clickbait/blob/main/docs/release.md
先定位正在使用的副本并查询最新正式版。
告诉我版本和安装范围，等我确认后再更新。
不覆盖本地修改，不改变安装范围。
升级后核对版本、技能发现和 11 条内置样例。
```

</details>

## 一条命令安装

如果已让 Agent 安装，可以跳过本节。手动运行 `npx skills` 需要 Node.js、npx 和 Git。**按宿主和范围只选一条**。命令会跳过安装确认，已有副本请先看[更新与移除](docs/release.md#更新与移除)。

**Codex · 当前项目**　先进入要使用题文镜的项目根目录。

```sh
npx -y skills@1.13.1 add chenjianhui01/tiwenjing-clickbait@v0.4.1 -a codex -y
```

**Codex · 全局**　加上 `-g`，当前用户的多个项目可用。

```sh
npx -y skills@1.13.1 add chenjianhui01/tiwenjing-clickbait@v0.4.1 -a codex -g -y
```

<details>
<summary><strong>Claude Code 安装命令</strong></summary>

当前项目

```sh
npx -y skills@1.13.1 add chenjianhui01/tiwenjing-clickbait@v0.4.1 -a claude-code -y
```

全局

```sh
npx -y skills@1.13.1 add chenjianhui01/tiwenjing-clickbait@v0.4.1 -a claude-code -g -y
```

</details>

<details>
<summary><strong>Gemini CLI 安装命令</strong></summary>

当前项目

```sh
npx -y skills@1.13.1 add chenjianhui01/tiwenjing-clickbait@v0.4.1 -a gemini-cli -y
```

全局

```sh
npx -y skills@1.13.1 add chenjianhui01/tiwenjing-clickbait@v0.4.1 -a gemini-cli -g -y
```

</details>

Codex 和 Gemini CLI 共用 `.agents/skills`，同一范围通常只装一次。没有 Node.js 可以用 [Python 项目安装](docs/release.md#项目安装)。[其他安装方式、目录和排错](docs/release.md#安装范围) · [接入本地 MCP](docs/release.md#skill-与-mcp)

## 先试一次

重开项目或新会话，确认技能列表里有 `tiwenjing-clickbait`。Codex 可选 `$tiwenjing-clickbait`，Claude Code 可输入 `/tiwenjing-clickbait`。试着把这个合成案例发给 Agent。

```text
请用 tiwenjing-clickbait 检查这段视频摘录。
标题是“剪辑软件收费调整”，封面写“所有人永久免费”。
00:42 口播说只有新用户能试用七天。
00:46 付款页写着之后每月 29 元。
我想长期免费用，值得点进去吗？请指出证据和需要修改的地方。
```

**预期回答**　可以跳过。00:42 的口播限定了人群和期限，00:46 的付款页确认了月费。标题可以保留，封面有实质误导，建议改为“新用户试用 7 天，之后 29 元/月”。仅核对了所给片段。

题文镜沿用 Agent 的模型，无需另配模型密钥。[复算 11 条样例](docs/release.md#确认安装效果)需要 Python 3.9+。只想看效果，可以下载[便携包](https://github.com/chenjianhui01/tiwenjing-clickbait/releases/download/v0.4.1/tiwenjing-clickbait-0.4.1.zip)，解压后双击 [START.html](START.html)，离线切换内置案例。

## 用自己的材料试试

复制下面的问题，把方括号里的内容换成实际材料。只有链接时，先让 Agent 说明它能读到哪些内容。

> 使用 $tiwenjing-clickbait 帮我判断是否值得点开。我关心的是[费用或时间]。点击前看到[标题、封面或摘要]，点击后看到[正文、图片或带时间的片段]。先给建议，再列出改变判断的证据和仍待核实的部分。

## 还能做什么

| 场景 | [示例](docs/examples/try.md) |
|---|---|
| 读文章或图文 | 找出关键承诺、额外门槛和证据位置，说明哪些条件会改变选择 |
| 批量筛选 | 按原顺序区分成立、未构成、待核和处理失败，保留中等偏差提示 |
| 发布前自检 | 指出可能让人误解的标题或画面，按材料给出替换文案 |

Agent 负责理解内容。CLI 和本地 MCP 用于证据整理、校验及复算。工具不会自动访问平台或抓取付费内容。先确认宿主能读取所给材料，私密草稿请先[脱敏](SECURITY.md)。

## 同一个标题，两种结果

> **这款剪辑软件今天起全面免费**

| 读完正文才知道 | 应该怎样回答 | 合成样例复算 |
|---|---|---|
| 所有用户的全部功能都免费 | 正文支持标题里的承诺 | 未构成 · 0 分 |
| 只有新用户可以试用七天 | 第八天起需要付费。需要长期免费的话，可以跳过 | 误导型 · 85 分 |

如果标题再加上“不转发就没有良心”，即使内容兑现，仍可能构成过度诱导。只有标题时，无法证实收费条件，保留待核项。分数是标题党指数，不表示内容为假的概率。

## 为什么做题文镜？

我最初关心的是标题和正文能不能对得上。后来发现，有时标题只写“软件收费调整”，承诺“永久免费”的是封面。真正影响我决定的那句“仅限新用户试用七天”，却要看到视频末尾才知道。

所以我想让已经能读文章、看图和理解视频的 AI Agent 多做一步。先记下我们看到标题和封面时会期待什么，再带着这些问题去找证据。即使标题和内容聊的是同一件事，也要核对最关键的条件。

于是有了题文镜。希望它能帮助我们在投入时间、注意力甚至金钱之前，更清楚地了解自己即将得到什么。

**作者与维护者**　chenjianhui

## 验证与进度

[最近一轮真实样本盲测](docs/validation.md#phase-10)覆盖 18 个入口。两位判读者在 9 个入口上都完成了双轴判断且结论一致，8 个共同保留待核，另 1 个仅一方判完。样本有限，适合辅助阅读和复核，不建议用单次结果直接处罚或作出消费决定。

[v0.4.1](https://github.com/chenjianhui01/tiwenjing-clickbait/releases/tag/v0.4.1) 已通过[打包与回归验证](docs/validation.md#v041)，三种宿主的[项目级与全局安装验证](docs/validation.md#安装验证)记录了测试版本和范围。下一步优先补充完整领取路径、真实音画冲突和独立读者标注。欢迎用[脱敏的最小对照案例](.github/ISSUE_TEMPLATE/judgment.md)反馈误判或漏判。

[设计与检测规范](docs/README.md) · [历史进度](docs/history.md) · [开发与贡献](CONTRIBUTING.md) · [隐私与安全](SECURITY.md) · [MIT 许可](LICENSE)
