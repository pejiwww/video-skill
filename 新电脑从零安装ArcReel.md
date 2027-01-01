# 新电脑安装

## 0　先检查再补齐

打开含 AGENTS.md 的目录，或在宿主的技能目录安装整个 arcreel-video 文件夹，保留 scripts、agents 和中文文档。重载宿主，核对实际加载路径和版本，避免旧版抢占。先查操作系统、Python、现有技能和授权范围。安装不生成、不上传、不建单。保留个人配置。只做创作无需发布客户端。

1. 从 [Zenstory 源码](https://github.com/zenstory-ai/drama-skills)同一版本的 skills 目录安装 short-drama 和所需 short-drama-* 文件夹，完整保留 references 与 scripts。H3 工作流需同版 short-drama-video-prompts 与 short-drama-produce。本次验证使用 zenstory-9d591ad 原版目录，实际按模型卡摘要校验。不要将自有安装包覆盖到 Zenstory 目录。按 Zenstory 自带入口核对宿主识别和所需依赖。不要复制旧电脑软链接。升级后重查能力，不修改其适配器。
2. 安装 Python 3.11+、FFmpeg 和 ffprobe。在用户目录创建独立环境，例如 python -m venv .venv。用该环境解释器执行 python -m pip install cryptography keyring。macOS 解释器在 .venv/bin/python，Windows 在 .venv/Scripts/python.exe。下文 python 均指此解释器。从自有 Skill 目录运行 python -B scripts/test_arc_project.py 和 python -B scripts/test_media_api.py，离线检查配置、图像、视频和声音预检。另按[运行时接入](Zenstory接入.md)运行 python -B scripts/test_h3_adapter.py "SKILLS"，SKILLS 换为原版技能共同父目录。需要验证发布链路时再运行 python -B scripts/test_deliver.py，使用本机临时端口和模拟服务。这些测试均不使用真实密钥。
3. 使用现有系统凭据，缺少时在本机终端运行 python scripts/deliver.py setup-key 安全录入一次服务端 Key。此命令使用空任务查询验证鉴权，不建单。仅支持环境变量的系统由宿主安全注入 MULTISEND_API_KEY。运行 python scripts/media_api.py check，将解密配置保存至当前用户的 ~/.s6cy-video/models.json，仅报告图片、视频模型名。绑定 MiniMax-H3 时按[运行时接入](Zenstory接入.md)执行 setup，确认 card 和 adapter_config 可读。仅离线安装时跳过凭据与绑定核验。模型配置接口不提供能力矩阵，检查绑定成功不证明生成成功。
4. 新机迁移用户模板与项目引用，不携带密钥或临时请求。核对宿主能否按[委托交接](Agent创作流程.md#zenstory)启动独立执行会话并收到返回。报告技能识别、委托能力、离线测试、配置领取、接口预览、Arc 连接和未验项。真实调用另按创作授权执行。
5. 需要 Arc 时按[安装与连接](新Agent接入ArcReel创作说明.md#install)选择路线。已有实例直接[验证连接](新Agent接入ArcReel创作说明.md#connect)。从当前安装包或工作台获取同版管理指引。
6. 委托包含发布环境时按[发布环境安装](发布环境安装.md)补齐对应设备，与模型配置分别验收。
