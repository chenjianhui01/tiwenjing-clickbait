# 参与方式

优先提交能说明判断分歧的最小对照。建议从[判定步骤](docs/README.md)、[记录协议](skills/tiwenjing-clickbait/references/format.md)和[评测说明](evaluation/README.md)开始。

## 从哪里开始

| 需求 | 对应位置 |
|---|---|
| 安装或调用有问题 | [排查与安装](docs/release.md) · [反馈模板](.github/ISSUE_TEMPLATE/installation.md) |
| 认为判错或证据不全 | [最小对照模板](.github/ISSUE_TEMPLATE/judgment.md) · [合成示例](docs/examples/try.md) |
| 修改集成与说明 | tools/install.py、START.html、skills/tiwenjing-clickbait、docs |
| 回归与分发 | tests、evaluation、[分发清单](tests/package_skill.py) · [变更说明模板](.github/PULL_REQUEST_TEMPLATE.md) |

源包和便携包共用安装脚本及离线试用页。页面只保存合成示例的展示字段，修改后运行 tests/test_onboarding.py 对齐结果。请勿把个人工作目录、宿主配置或现场案例整个提交。开放仓库应从已核对的干净源码包开始。

## 提供样例

1. 使用自拟或有权公开的中文材料，去除账号、私人链接、令牌、购买记录与无关身份信息。请勿提交第三方视频、字体、聊天截图或原始私有稿件。
2. 写出入口、时间、完整可见的展示和缺失项。分开保存看到展示时的合理预期与查完正文后的材料。图文标实际区域，视频标时间和字幕或画面。
3. 说明支持与反证、争议所在、最小修正，以及 I、M 各自取是、否或未知的理由。请保留正常宣传、合理悬念、真实风险、缺材料和不构成实质影响的反例。
4. 同一原作、转载和只变一个条件的对照放同组。新增样例另建数据版本，避免改变既有盲评 ID、分组、答卷和期望。评测数据只用于验证。

## 修改代码或规则

- 使用 Python 3.9+。核心 CLI 和 stdio 服务仅依赖标准库。可选媒体工具缺失时仍须保留可用线索和缺口。
- 判据或数字参数有变动时，说明影响的场景和变更前后的例子，补充边界测试，更新规范、Skill、记录协议及版本。不要通过修改已有预期来消除分歧。
- 复算不能执行素材内的命令。新增联网、持久化、平台账号访问或对外操作时，需单独说明调用边界和授权。
- 新增分发文件时核对来源、必要性和[打包清单](tests/package_skill.py)。本地研究资料和运行产生的证据放在 `tmp/` 下。

从项目根目录验证修改。

```sh
python3 -B -S -m unittest discover -s tests -v
python3 -B -S evaluation/replay.py
python3 -B -S tests/package_skill.py
```

若本机已装可选依赖，可在已解压的干净源码包中追加以下检查。原工作区的 evaluation/field 是保留原貌的本地实验档案，不应批量格式化或提交。媒体测试需要 Pillow、中文字体、Tesseract 中文数据和 FFmpeg，字体路径可通过 `DEMO_CJK_FONT` 指定。SDK 联调单独使用能导入 `mcp` 的 Python 环境。

```sh
RUN_MEDIA_TESTS=1 python3 -B -m unittest discover -s tests
python3 -B tests/check_mcp_sdk.py
ruff check skills/tiwenjing-clickbait/scripts tests tools evaluation
ruff format --check skills/tiwenjing-clickbait/scripts tests tools evaluation
```

提交说明请写清已执行的检查、实际跳过项和剩余限制。涉及私密内容或潜在安全问题时，先使用脱敏最小样例，避免在公开讨论中贴出敏感原件。

## 研究材料与公开边界

**保留研究思想、隐藏论文身份信息。** 用自己的话解释检测思路，配合独立编写的例子和可复现的验证。可以说明为什么题文主题相同仍可能误导，或怎样结合封面与口播判断承诺。

不得公开私人研究的原件、题名及译名、院校、导师、学号、原文摘录、截图和链接。检查专有缩写、章节对应关系及多项信息组合后能否识别来源。保留依法或依许可需要的第三方引用，无法满足公开条件时不收录该材料。

每次分发前复查本次源码包、便携包、仓库文件、提交署名和展示素材，包括文件名、链接和元数据。敏感比对项仅在本地读取，不写入测试、错误日志或公开检查表。只使用合成数据测试拦截逻辑。

## 独立验收与隐私

先确认样例来源、使用许可和可公开范围。提交原创材料时注明是否允许按仓库许可分发。仅有阅读授权时不要提交原件。涉及未公开草稿或安全问题时遵循[隐私与安全](SECURITY.md)。

读者先独立记录可见入口、预期及改变选择的条件，封存后再查看内容。分别记录过度诱导与实质误导的是、否或未知。保留参与者原判、理由和修订轨迹，个人答卷只在授权范围内保存。裁决前不要展示模型答案。样本用于修订规则后转入回归集，另取新题作下一轮独立验收。参见[验收说明](docs/acceptance.md)。

开源预检使用源码包解压出的干净目录。若已安装 detect-secrets，可在该目录运行 `detect-secrets scan --all-files --no-verify .` 离线检查，再人工核对告警位置。报告勿提交。判断运行产物是否可公开时以分发清单为准。
