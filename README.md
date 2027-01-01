# arcreel-video

自有 Skill 负责确认需求、委托 Zenstory 和交付。Zenstory 负责创作与制作，ArcReel 用于项目、素材和剪辑管理。

## [第一次使用，从下载安装 ArcReel 开始](新电脑从零安装ArcReel.md)

**[下载新电脑完整包](https://github.com/pejiwww/video-skill/raw/refs/heads/main/ArcReel-新电脑从零安装.zip)** · [仅下载外部 Skill](https://github.com/pejiwww/video-skill/raw/refs/heads/main/arcreel-video.zip)

将完整包解压一次，用 Agent 打开含 `开始使用.md` 和 `AGENTS.md` 的目录，发送下面这段话。

> 请按照开始使用.md 检查创作环境，复用现有配置，核对 Zenstory、模型绑定和 Arc 连接。列出未验项，不生成、不上传、不建单。

完整包提供自有 Skill、工作区入口和空白配置。按[安装说明](新电脑从零安装ArcReel.md)另装 Zenstory、Python 依赖、FFmpeg 和所需的 ArcReel 环境。需要发布时再按[发布环境安装](发布环境安装.md)配置。

已有实例、Docker 部署、换机与故障处理请查[详细参考手册](新Agent接入ArcReel创作说明.md)。

## 安装后，从脚本到交付

从 [arcreel-video](SKILL.md) 进入，确认故事梗概、生成要求和停止点，按[委托模板](Agent创作流程.md#zenstory)交给 Zenstory。选择先看静帧时，等客户同意后再制作视频。外部生成按[生成授权与回传](Agent创作流程.md#approval)执行。

**H3 默认音画一体。** 每次委托都明确由 H3 同步生成剧本中的对白、旁白、画外音和现场声。只有客户明确要求时才采用其他方式。详见 [H3 接入](Zenstory接入.md)和[项目交接清单](MCP项目制作与验收.md)。

## 将定稿交给自动发布助手

发布端按[接入说明](发布服务器接入.md)配置领取账号和平台。制作端首次按接入说明安装 keyring，运行 `setup-key`，验证后存入 macOS 钥匙串或 Windows 凭据管理器。后续自动读取，可用 `check-key` 验证。服务器需先支持 `POST /api/v1/uploads/presign`。

Agent 从 Arc 取回验收版本，用临时签名直传 COS，回读固定 CDN 地址校验后提交任务。仅制作或仅准备本地草稿不上传。明确授权后可选平台草稿（draft）或公开发布（publish）。任务一经受理即可领取，实际平台结果以回执为准。

可用 `python3 -B scripts/test_deliver.py` 离线自测，需安装 FFmpeg 和 ffprobe。测试不创建真实发布任务。

## 远程调用本机图片与语音服务

需要从外部 ArcReel 接入本机图片和 TTS 时，按[图片与 TTS 远程接入说明](本机图片与TTS远程接入.md)配置。文档不含密钥。

## 用 Git 安装自有 Skill

以下命令用于已有 Git 的 Bash 或 macOS 终端，Windows 图形安装见上方教程。在视频创作工作区根目录执行，目标目录应为空或不存在。已有同名技能时先核对来源，保留本地修改。

```sh
git clone https://github.com/pejiwww/video-skill.git .agents/skills/arcreel-video
cp -n .agents/skills/arcreel-video/视频创作默认配置.json ./
```

复制到工作区后，实际技能入口为 `.agents/skills/arcreel-video/SKILL.md`。已有文件会保留，升级时请对照新版手册合并。

仓库里的 JSON 是空白模板。个人设置只保存到工作区根目录，勿提交凭据或项目数据。

在宿主的工作区规则（例如 AGENTS.md、CLAUDE.md 或常驻项目规则）中加入以下要求，重载工作区。

> 视频创作、续做、审核、确认生成、设置偏好、取件或发布前，必须先读取并执行 .agents/skills/arcreel-video/SKILL.md。缺少必要配置或授权时暂停生成。禁止修改 ArcReel 本体。
