# Arc 项目管理接入

<a id="install"></a>

## 1　先装 ArcReel，只选一条路线

先核对有无已运行的工作台。记录「设置 → 关于」中的版本、工作区名称和存储位置。已有项目时先备份。不要覆盖旧数据目录、重复启动同一服务或把两套程序同时指向同一数据库。

### A　Apple 芯片 Mac 或 Windows x64，优先桌面版

1. 在 Mac 打开「关于本机」看芯片，在 Windows 打开「设置 → 系统 → 系统信息」看系统类型。到 [ArcReel v1.1.0 官方发布页](https://github.com/ArcReel/ArcReel/releases/tag/v1.1.0) 的 Assets 下载安装包和同版 `SHA256SUMS.txt`。
2. 在下载目录核对 SHA-256，结果与清单中同名文件一致再安装。文件名和安装动作见下表。该版桌面端处于 Beta，Windows 包未签名，出现系统警告先检查来源和校验值，不关闭系统保护。
3. 启动 ArcReel，选择**本机工作区**。进入项目大厅即可，本机模式免网页登录。桌面包自带运行时，无需自行装 Python、数据库、Docker 或前端工具。
4. 打开「设置 → 存储与回收站 → 本地数据目录」。首次使用可选择空间充足的本地磁盘。换目录不会自动搬走原项目。用外接盘时先接盘再启动，避免把数据库放在多个设备会同时同步写入的目录。
5. 保持 ArcReel 运行。要接外部 Agent 时，打开「设置 → Agent → 外部接入 → 手动配置」，记下页面显示的完整 `/mcp` 地址。端口以实际页面为准。继续[连接验证](#connect)。

| 平台 | 安装包与操作 | 默认数据目录 |
|---|---|---|
| macOS Apple Silicon | `ArcReel-1.1.0-arm64.dmg`，打开后拖入「应用程序」并启动 | `~/Library/Application Support/ArcReel/data` |
| Windows x64 | `ArcReel-1.1.0-x64-setup.exe`，按安装向导启动 | `%LOCALAPPDATA%\ArcReel\data` |

Mac 在终端核对下载文件。

```bash
shasum -a 256 ArcReel-1.1.0-arm64.dmg
```

Windows 在 PowerShell 核对下载文件。

```powershell
Get-FileHash .\ArcReel-1.1.0-x64-setup.exe -Algorithm SHA256
```

### B　Linux、Intel Mac 或需要常驻服务，用 Docker

安装 [Git](https://git-scm.com/downloads) 和 [Docker Desktop](https://www.docker.com/products/docker-desktop/) 或 [Docker Engine 与 Compose 插件](https://docs.docker.com/engine/install/)。启动 Docker。Windows 走这条路线时可使用已接通 Docker Desktop 的 WSL2。以下命令在 Bash 中运行。建议至少留出 2 GB 可用内存，媒体存储另计。使用远程模型时通常不要求本机配备独立 GPU。

在「视频创作」目录执行。`ArcReel-server` 是新目录名。目录已存在时先确认归属，复用已安装实例或换一个空目录，不覆盖原有 `.env`。

```bash
docker version
docker compose version
git --version
git clone --depth 1 --branch v1.1.0 https://github.com/ArcReel/ArcReel.git ArcReel-server
cd ArcReel-server/deploy
cp -n .env.example .env
chmod 600 .env
```

**启动前先编辑两份文件。** 用本机私密编辑器填写，别把文件内容发到聊天里。

- `docker-compose.yml` 只改原模板的两处。把 `image: arcreel/arcreel:latest` 改为 `image: arcreel/arcreel:1.1.0`，把 `"1241:1241"` 改为 `"127.0.0.1:1241:1241"`。保留原有卷挂载和健康检查。若本机 1241 已占用，只换宿主端口，例如 `"127.0.0.1:18242:1241"`，后文地址同步换端口。
- `.env` 设置 `AUTH_USERNAME`、独立强密码 `AUTH_PASSWORD`，以及由密码管理器随机生成并长期保存的 `AUTH_TOKEN_SECRET`，建议用 64 位十六进制随机字符串。保持认证开启。勿把密钥写到命令行或打印完整配置。

在同一 `deploy` 目录启动。以下按 1241 端口举例。

```bash
docker compose config --quiet
docker compose pull arcreel
docker compose up -d --wait arcreel
docker compose ps
curl -fsS http://127.0.0.1:1241/health
```

看到 `"status":"ok"` 后，打开 [本机工作台](http://127.0.0.1:1241/app/)，使用 `.env` 中的账号密码登录。对应的 MCP 端点为 `http://127.0.0.1:1241/mcp`。日常停止用 `docker compose stop arcreel`，重开用 `docker compose up -d --wait arcreel`。保留 `deploy/projects/` 整个数据根、`.env` 和各运行时挂载目录。镜像获取失败时查 [官方部署与运维](https://docs.arc-reel.com/ops/deployment/)，不要悄悄切到其他版本。

### C　只换电脑或 Agent，继续连原实例

从新电脑用浏览器打开已有工作台的受保护地址。桌面版也可在「设置 → 通用 → 工作区连接」选择远程实例。按[连接验证](#connect)接入原实例。

- `127.0.0.1` 只指发起请求的那台机器。云端 Agent、容器或另一台电脑访问这个地址时，看不到原 Mac 的本机服务。原电脑仅本地运行时，需要可用的安全隧道或受保护的远程服务。
- 非回环连接使用 HTTPS，代理须支持 SSE 长连接。勿把 1241 或供应商端口直接开放到公网。远程实例须保持在线。
- 连接同一实例后项目仍保存在原处。核对当前用户、项目、全局记忆和已启用的技能。新装的独立空实例不会自动继承原项目。


<a id="connect"></a>
## 2　连接与验证

按同版官方 `setup-arcreel-skills` 检查宿主与工作区连接、Git 忽略规则和已跟踪文件。已连通直接验证。缺项时在「设置 → Agent → 外部接入」创建客户端令牌，按手动配置将实际 /mcp 地址填入宿主，服务名 arcreel，协议 Streamable HTTP，安全输入 Bearer 凭据，保存后重载。连接被拒查服务与地址，401 查令牌。只在本机受保护位置保存凭据，不回显、不打包。若工作区已有项目，用一个已知项目核对连接目标。

**在目标宿主执行只读验证。**

> 只读检查名为 arcreel 的 MCP。检查 tools/list 中实际工具、参数与风险，确认工作区与宿主指向同一实例，不显示令牌。无参数调用 list_projects，报告 projects 是否为数组，并和网页核对。展示能找到的脚本、设定、分镜和剪辑技能名称及来源。不要建项目或调用生成工具。

空数组 `[]` 也表示连接成功。已有项目时比对一个已知标题及内部名。若网页有项目而 MCP 为空，先查是否连错实例。分别核对只读、编辑、付费生成和删除覆盖权限。连通性检查无需付费权限。v1.1.0 将批量剪辑工具 `edit_timeline` 的最高风险标为删除覆盖。遇到宿主审批时应核对目标时间线和具体操作，不能为方便而放开所有高风险工具。
