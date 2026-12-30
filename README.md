# arcreel-video

ArcReel 外部创作 Skill。支持首次规格设置、脚本审阅、生成前验收和全自动制作。无需修改 ArcReel 本体。

## [第一次使用，从下载安装 ArcReel 开始](新电脑从零安装ArcReel.md)

**[下载新电脑完整包](https://github.com/pejiwww/video-skill/raw/refs/heads/main/ArcReel-新电脑从零安装.zip)** · [仅下载外部 Skill](https://github.com/pejiwww/video-skill/raw/refs/heads/main/arcreel-video.zip)

将完整包解压一次，用 Agent 打开含 `开始使用.md` 和 `AGENTS.md` 的目录，发送下面这段话。

> 请按照开始使用.md 引导我完成创作和发布配置，复用已有环境，最后报告未验项。不要生成、上传或建单。

完整包提供技能与指引。ArcReel、Ego Lite 和发布助手等应用另装，发布助手安装包由交付方提供。详见[发布环境安装](发布环境安装.md)。

新电脑也可直接阅读上面的教程。包含 Mac 和 Windows 桌面版下载与安装、选择 Agent、安装官方六项技能和外部创作 Skill、接通 MCP、配置模型与音色、首次保存偏好及无生成验收。提供不依赖 Git 和 Node.js 的手动安装路线。

已有实例、Docker 部署、换机与故障处理请查[详细参考手册](新Agent接入ArcReel创作说明.md)。

## 安装后，从脚本到交付

从 [arcreel-video](SKILL.md) 进入流程。客户自己的 Agent 按同版 Arc 官方技能创作，按[项目交接清单](MCP项目制作与验收.md)核对可继续编辑的项目、素材和成片。正常模式先审完整稿件再出图制音，提交视频生成前打开 Arc 项目确认范围和费用。

## 将定稿交给自动发布助手

发布端按[接入说明](发布服务器接入.md)配置领取账号和平台。制作端首次按接入说明安装 keyring，运行 `setup-key`，验证后存入 macOS 钥匙串或 Windows 凭据管理器。后续自动读取，可用 `check-key` 验证。服务器需先支持 `POST /api/v1/uploads/presign`。

Agent 从 Arc 取回验收版本，用临时签名直传 COS，回读固定 CDN 地址校验后提交任务。仅制作或仅准备本地草稿不上传。明确授权后可选平台草稿（draft）或公开发布（publish）。任务一经受理即可领取，实际平台结果以回执为准。

可用 `python3 -B scripts/test_deliver.py` 离线自测，需安装 FFmpeg 和 ffprobe。测试不创建真实发布任务。

## 远程调用本机图片与语音服务

需要从外部 ArcReel 接入本机图片和 TTS 时，按[图片与 TTS 远程接入说明](本机图片与TTS远程接入.md)配置。文档不含密钥。

## 已装好 ArcReel 和官方技能，只补装外部 Skill

以下命令用于已有 Git 的 Bash 或 macOS 终端，Windows 图形安装见上方教程。在视频创作工作区根目录执行，目标目录应为空或不存在。已有同名技能时先核对来源，保留本地修改。

```sh
git clone https://github.com/pejiwww/video-skill.git .agents/skills/arcreel-video
cp -n .agents/skills/arcreel-video/视频创作默认配置.json ./
cp -n .agents/skills/arcreel-video/新Agent接入ArcReel创作说明.md ./
```

复制到工作区后，实际技能入口为 `.agents/skills/arcreel-video/SKILL.md`。已有文件会保留，升级时请对照新版手册合并。

仓库里的 JSON 是空白模板。个人设置只保存到工作区根目录，勿提交凭据或项目数据。

在宿主的工作区规则（例如 AGENTS.md、CLAUDE.md 或常驻项目规则）中加入以下要求，重载工作区。

> 视频创作、续做、审核、确认生成、设置偏好、取件或发布前，必须先读取并执行 .agents/skills/arcreel-video/SKILL.md。缺少必要配置或授权时暂停生成。禁止修改 ArcReel 本体。

## 依赖与使用

通过 ArcReel 官方外部接入配置当前宿主的 MCP。将同版官方指引和技能放在工作区 ArcReel/agent_runtime_profile/ 下，或在宿主安装对应的官方技能。官方技能、密钥和项目素材不随本仓库分发。

首次可说“只检查视频创作环境和配置缺项，不生成”。正常制作先审故事和完整台词，生成视频前打开 Arc 项目供用户确认。全自动需明确委托。审批由遵循本技能的 Agent 执行，无法拦截独立的网页操作。
