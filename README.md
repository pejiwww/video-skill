# arcreel-video

ArcReel 外部创作 Skill。支持首次规格设置、脚本审阅、生成前验收和全自动制作。无需修改 ArcReel 本体。

## [第一次使用，从下载安装 ArcReel 开始](新电脑从零安装ArcReel.md)

新电脑请先打开上面的教程。包含 Mac 和 Windows 桌面版下载与安装、选择 Agent、安装官方六项技能和外部创作 Skill、接通 MCP、配置模型与音色、首次保存偏好及无生成验收。提供不依赖 Git 和 Node.js 的手动安装路线。

已有实例、Docker 部署、换机与故障处理请查[详细参考手册](新Agent接入ArcReel创作说明.md)。

## 安装后，从脚本到交付

打开 [MCP 项目制作与验收](MCP项目制作与验收.md)。新片、续做、全自动和只读检查都有可直接发送的例子。先在新会话做只读验收，再按委托进行真实项目制作。普通创作需先通过稿件，视频提交前再到 Arc 验收。工作台负责需要界面操作的步骤。

## 远程调用本机图片与语音服务

需要从外部 ArcReel 接入本机图片和 TTS 时，按[图片与 TTS 远程接入说明](本机图片与TTS远程接入.md)配置。文档不含密钥。

## 已装好 ArcReel 和官方技能，只补装外部 Skill

以下命令用于已有 Git 的 Bash 或 macOS 终端，Windows 图形安装见上方教程。在视频创作工作区根目录执行，目标目录应为空或不存在。已有同名技能时先核对来源，保留本地修改。

```sh
git clone https://github.com/pejiwww/video-skill.git .agents/skills/arcreel-video
cp -n .agents/skills/arcreel-video/视频创作默认配置.json ./
cp -n .agents/skills/arcreel-video/新Agent接入ArcReel创作说明.md ./
```

仓库中的手册链接指向同目录的 SKILL.md。复制到工作区后，实际技能入口为 `.agents/skills/arcreel-video/SKILL.md`。已有文件会保留，升级时请对照新版手册合并。

仓库里的 JSON 是空白模板。个人设置只保存到工作区根目录，勿提交凭据或项目数据。

在宿主的工作区规则（例如 AGENTS.md、CLAUDE.md 或常驻项目规则）中加入以下要求，重载工作区。

> 视频创作、续做、审核、确认生成或设置偏好前，必须先读取并执行 .agents/skills/arcreel-video/SKILL.md。缺少必要配置或授权时暂停生成。禁止修改 ArcReel 本体。

## 依赖与使用

通过 ArcReel 官方外部接入配置当前宿主的 MCP。将同版官方指引和技能放在工作区 ArcReel/agent_runtime_profile/ 下，或在宿主安装对应的官方技能。官方技能、密钥和项目素材不随本仓库分发。

首次可说“只检查视频创作环境和配置缺项，不生成”。正常制作先审故事和完整台词，生成视频前打开 Arc 项目供用户确认。全自动需明确委托。审批由遵循本技能的 Agent 执行，无法拦截独立的网页操作。
