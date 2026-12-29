# 新电脑从零安装 ArcReel，接通视频创作 Agent

适合一台还没安装 ArcReel 的电脑。下面以官方 v1.1.0 桌面版为例，不需要旧电脑、旧项目、Git 或开发环境。使用其他版本时，安装包、校验清单、官方指引和技能要选同一版本。

**装好后的目标**　打开“视频创作”文件夹，告诉 Agent 想拍什么。它能读到你的偏好，通过 Arc 工作台准备项目，在约定的节点停下来请你审阅。

## 1　先下载并安装 ArcReel

1. Mac 点苹果菜单 → 关于本机，查看芯片。Windows 打开设置 → 系统 → 系统信息，查看系统类型。已有 ArcReel 时先确认工作区和数据位置，不要重复安装或清空数据。
2. 打开 [ArcReel 官方下载页](https://github.com/ArcReel/ArcReel/releases/tag/v1.1.0)，展开 Assets，按下表下载安装包和 SHA256SUMS.txt。页面上的 Source code 是源码，不能当安装程序打开。
3. 打开下载文件夹，在该目录的终端或 PowerShell 执行下表校验命令。与清单中同名文件逐字比对，一致后安装。没有对应平台的包时不要混装。

| 电脑 | 校验命令 | 安装动作 |
|---|---|---|
| Apple 芯片 Mac | `shasum -a 256 ArcReel-1.1.0-arm64.dmg` | 打开 dmg，把 ArcReel 拖入“应用程序”，再从那里启动 |
| Windows x64 | `Get-FileHash .\ArcReel-1.1.0-x64-setup.exe -Algorithm SHA256` | 双击 exe，按向导安装并启动 |
| Intel Mac、Linux 或服务器 | 按[详细手册第 1 节 B](新Agent接入ArcReel创作说明.md#install)安装 Docker 并启动服务 | 能打开工作台后回到第 2 步 |

4. 桌面版首次启动选择“本机工作区”。打开设置 → 存储与回收站 → 本地数据目录，确认磁盘位置和剩余空间。项目大厅为空也正常。记下“关于”里的版本，保持 ArcReel 运行。

## 2　准备 Agent 和独立工作目录

先选一个能打开本地文件夹、使用技能并支持远程 MCP 的客户端。已有合适的客户端可以直接用。例如从 [Cursor 官网](https://cursor.com/downloads) 下载对应系统版本，安装、登录并确认能在 Agent 对话中使用模型。只用外部 Agent 时无需再购买或配置 Arc 内置会话模型。

在文档目录新建“视频创作”，用客户端的“打开文件夹”打开它。Mac 按 Command + Shift + . 显示隐藏文件，Windows 在资源管理器开启“查看 → 显示 → 隐藏的项目”。以下所有工作区路径都从这个文件夹开始。它与 Arc 的程序目录、数据库目录分开。

## 3　先装 Arc 官方技能

**自动配置前先保护凭据。** 先读[第 3.3 节的忽略规则检查](新Agent接入ArcReel创作说明.md#connect)。工作区如在 Git 中，先确认私密文件被仓库规则忽略且未被跟踪。客户端登录、Arc 令牌和供应商密钥分别保管。安装只做接入，不建项目、不提交生成。

打开 Arc 设置 → Agent → 外部接入，查看本实例的安装指引。优先用“自动配置”，把页面给出的不含密钥的安装指令交给刚才的 Agent。若它同时请求连接，按第 5 步操作。安装后检查下表，已齐全就不重复安装。

**无需 Git 或 Node.js 的手动路线**　下载 [官方 v1.1.0 源码 ZIP](https://github.com/ArcReel/ArcReel/archive/refs/tags/v1.1.0.zip)，解压后找到包含 agent_runtime_profile 和 skills 的那一层。先在“视频创作”下建普通文件夹 ArcReel（已有同版目录时复用），把这两个目录完整复制到“视频创作/ArcReel/”下面。保留隐藏目录。这些文件仅供阅读和加载，不用编译，也不覆盖桌面程序。即使选了自动安装，也应确认 Agent 能读取同版 agent_runtime_profile/AGENTS.md。

在“视频创作”下新建 .agents/skills/，从下面位置复制整个技能文件夹，保留脚本与引用资料。客户端提供技能导入时也可逐项导入。Windows 不方便创建点号目录时可请 Agent 在当前工作区创建。

| 来源（相对刚才解压的目录） | 必须能找到的官方技能 |
|---|---|
| skills/ | setup-arcreel-skills（连接与验收） |
| agent_runtime_profile/.agents/skills/ | generate-script（脚本）、generate-assets（资产）、generate-storyboard（分镜和视频）、edit-video（剪辑）、adapt-custom-endpoint（自定义端点适配） |

已装 Node.js 的电脑也可按[官方外部接入说明](https://github.com/ArcReel/ArcReel/blob/v1.1.0/public/agent-installation-guide.md)在工作区执行 `npx skills add ArcReel/skills`，选择当前客户端和上述六项。无论采用哪种方式，都要在重载后检查客户端是否识别各项。只能直接读文件时如实记录。

## 4　再装本仓库的创作流程

1. 优先解压本次交付的 arcreel-video.zip。也可从 [video-skill 仓库](https://github.com/pejiwww/video-skill) 下载，先核对下列文件是否齐全，旧版缺发布说明时使用本次交付包。
2. 将直接包含 SKILL.md 的目录放到“视频创作/.agents/skills/arcreel-video/”，不要多套一层。若已完整安装则复用。
3. 目录应包含 SKILL.md、agents/openai.yaml、scripts/deliver.py、scripts/test_deliver.py、MCP项目制作与验收.md、发布服务器接入.md、两份安装手册和空白视频创作默认配置.json。把默认配置和《新Agent接入ArcReel创作说明.md》放到工作区根目录，已有个人配置保留，手册优先链接同一份或更新到同版。按手册第 4.2 节配置 AGENTS.md，已有规则只补缺项。

4. 若客户端不读 AGENTS.md，在其常驻项目指令中加入下面这段。保存后重载工作区，打开新对话。

> 在这个工作区制作或续做视频前，先读根目录 AGENTS.md 和 .agents/skills/arcreel-video/SKILL.md，按任务读取同版 Arc 官方技能。首次先完成规格配置。正常模式先审故事和全部台词，出视频前打开 Arc 项目等待用户确认。不修改 ArcReel 本体。

完成后应能看到以下结构。第 3 步若采用客户端安装，六项官方技能可以位于客户端自己的技能目录。

```text
视频创作/
├── AGENTS.md
├── 视频创作默认配置.json
├── 新Agent接入ArcReel创作说明.md
├── ArcReel/agent_runtime_profile/AGENTS.md
├── ArcReel/skills/setup-arcreel-skills/SKILL.md
└── .agents/skills/
    ├── arcreel-video/SKILL.md
    ├── setup-arcreel-skills/
    ├── generate-script/
    ├── generate-assets/
    ├── generate-storyboard/
    ├── edit-video/
    └── adapt-custom-endpoint/
```

## 5　把 Agent 接到刚安装的 ArcReel

1. 打开 Arc 设置 → Agent → 外部接入。在“访问令牌”中为该客户端创建令牌。已经连通的客户端直接做第 3 项。不要把令牌发到聊天或提交到仓库。
2. 按 setup-arcreel-skills 和[详细手册第 3.3 节](新Agent接入ArcReel创作说明.md#connect)检查凭据保护。在“手动配置”选对应客户端，将页面实际提供的完整 /mcp 地址填入该客户端的远程 MCP 设置，服务名 arcreel，协议 Streamable HTTP。用客户端的安全输入框设置 Bearer 凭据。不要照搬旧电脑端口。按官方指引配置同一工作区连接，保存后重载。
3. 发送“只调用 list_projects，报告项目名称，不要创建项目或生成内容”。返回空列表也算连通。连接被拒先查 Arc 是否运行及地址，401 查令牌，找不到工具先查当前客户端是否启用了该 MCP 服务。

## 6　配置图片、视频与声音

由用户或管理员在官方页面完成首次服务配置。外部 Agent 检查可用项并引导操作，不修改 Arc 本体、内部技能、服务配置或数据库。

进入 Arc 全局设置 → 供应商与模型。用自己的供应商凭据启用需要的模型，保存并重新打开“默认模型”核对。供应商密钥和第 5 步的 Arc 访问令牌用途不同。

- 图片：选择绘图模型，核对参考图、画幅、可用尺寸和图片编辑能力。
- 视频：选择具体模型，核对可选清晰度、时长、首尾帧与参考图、参考音频能否组合。让 Agent 给出本片推荐方案及限制。
- 声音：模型同步出声时核对原声与音色参考能力，关闭额外独立旁白。独立配音时配置 TTS 模型、音色 ID 和语速。无声片明确选择无声。未找到可用音色时先说明，不能冒用默认值。

## 7　首次初始化，只问一轮

将这段发给 Agent：

> 请先检查当前电脑可用的模型和默认配置。给我一套建议，集中确认发布平台、时长、横竖屏、图片与视频分辨率、导出尺寸及帧率、音画同步或独立配音、语言、音色、字幕、音乐、剪辑与预算。列出不能同时使用的选项。等我选择后只保存我要求长期沿用的偏好并回读。不要创建项目、生成素材或付费试片。

回答“以后照这个”可以保存整套建议。回答“仅本次”只用于当前委托。没有项目而无法查询实际能力或价格时标为待核实，不为了检查新建项目。

## 8　最后验收，再开始创作

退出客户端并重新打开“视频创作”，新建对话发送：

> 只做新电脑验收。报告当前工作区、官方六项技能和外部 arcreel-video 的识别情况、实际读取的规则、已保存的画幅、分辨率与音色、连接的 Arc 项目列表，以及正常创作要在哪两处等我确认。不建项目，不生成，不显示密钥。

应能读回个人设置、列出项目，并明确“先审完整脚本和台词才出图，打开 Arc 项目验收后才提交视频”。缺一项就回对应步骤。这个检查只证明配置和连接，不代表供应商已成功出片。

通过后从 arcreel-video/SKILL.md 进入创作，按[项目交接清单](MCP项目制作与验收.md)验收。可以说“允许新建一个项目，做一分钟 AI 报销短片，先给我看脚本”。全自动创作须明确委托。更多部署、故障处理和迁移见[完整参考手册](新Agent接入ArcReel创作说明.md)。


## 9　需自动取件、保存平台草稿或公开发布时

按[发布服务器接入](发布服务器接入.md)第 2 节安装 keyring 并运行 check-key。首次启用发布或更换 Key 时由客户在本机终端运行 setup-key，验证后自动保存。核对发布客户端平台和账号。按第 3 节准备独立 Python 和 FFmpeg，运行离线测试。安装时只做获准的只读检查，不上传文件、不投测试任务。只做本地视频可跳过本节。
