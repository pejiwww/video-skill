# Arc 项目和资产管理

## 设计交接

收到 Zenstory 成果后查重并补齐 Arc 项目和分集，无需另问。单项仅执行委托涉及的读写。仅本地时跳到[版本核对](#edit)，不操作 Arc。先 list_projects，再查 tools/list，读取与当前 Arc 同版的 generate-script 和 generate-assets 管理段。先按已有的内部 name、集号、标题、画幅、原文和主角确认归属。续作复用项目；同题不同版本不能覆盖旧集。无法判定归属时先澄清，不能因一次网络错误认定项目不存在。

用 create_project 仅补缺失项目，get_project_context 读回。已有集按真实集号复用，缺集用 manage_episode(action=create)，新片未指定集数先建第 1 集。记录实例、项目内部 name、播出集号和脚本文件。正式制作前回读确认。在已配置同一实例的工作区，可以调用随包工具完成按内部名和唯一集名查建，路径相对工作区，参数换成真实值：

```sh
python .agents/skills/arcreel-video/scripts/arc_project.py --name my-film --title "片名" --episode-title "第一集" --aspect 9:16 --mode narration --generation storyboard
```

已有定稿可加 --source 剧本.md，仅建集时导入原文，再次执行只比对原文。工具返回脚本路径不代表正式稿已存在。generation 是 Arc 存储模式，不触发模型。遇到同名集、改名、模式冲突或回执不明，按内部名和集号回查，禁止盲重试。安全存储仅对宿主开放时直接调用宿主 MCP。

<a id="review"></a>
## Arc 初审

不要求先生成素材。按委托同步已有成果（如剧本、正式分镜、设定或已授权的试片）后，按下文回读，提供可定位的项目、分集和版本供客户审阅。回读成功不等于客户通过初审。缺图导致提示词预览不可用时单列说明，不为解锁预览提前出图。若接口无法完整承载设计，说明差异并附原稿，不虚报同步完成。

按本次交付物执行对应项。以下只使用 Arc 同版 generate-assets 和 generate-script 的管理功能。写入前把创作字段逐项对应到[本次委托返回的原件](Agent创作流程.md#zenstory)。缺项或需改写时退回原委托，不根据 Arc 字段要求自行创作。

**项目级视觉定调**。在设计定调后、登记资产前，读取 get_project_context(project=内部名, section="project", detail="full") 的 project。create_project 不接收风格。新项目用 patch_project 的 settings 同时写入 style（定调名称）和 style_description（本片共用的表现形式、色彩、光影等），再用相同的完整查询逐项对照定调。已有项目沿用原有风格、模板和参考图，只补本次明确缺失的内容，冲突时保留原设置并说明。完整设计交付以项目字段回读为准，分镜内的风格词不能代替项目设置。

1. **原文**。仅导入对应剧本，get_episode_source 核对原文。分集已有原文时先确认版本。
2. **设定**。先用 get_project_context 查重，upsert_project_assets 补齐设定，get_asset_sheet_status 核对描述、造型与图片状态。仅设计可以缺图，明确哪些尚未生成。
3. **正式分镜**。按 generate-script 的模式字段绑定角色、场景、道具和商品。用 get_episode_script 读稿。确认无稿时首次 patch_episode_script 直接 append；已有稿按 revision 和镜号补缺或局部更新。冲突或未知回执先重读，保留其他版本。
4. **回读交付**。get_episode_script 读回整集，逐镜对照 Zenstory 的顺序、内容、出场引用、时长、台词和提示词。对照原文核对发声，get_prompt_preview 抽查关键镜头并说明不可用原因。只有原文、缺稿、空镜头时，正式分镜尚未交付。要求打开时在对应工作台检查镜头数和首尾内容。只核过接口就说明页面未核实。

已有本版完整写入 items 时，可通过标准输入复用它做只读字段比对。建档返回 unchecked，verify 返回的 verified 检查项目风格字段完整性及所传镜头字段，风格内容仍需对照定调。无需为核验重写稿件或从回读结果反造预期。

```sh
python .agents/skills/arcreel-video/scripts/arc_project.py verify --name my-film --episode 1 < 本次临时items.json
```

## 素材登记

定妆和场景图入库后按角色和场景绑定、回读。按镜号将选用版本与原件对应，逐阶段按[素材核对](#assets)登记、绑定并回读。Arc 连接受阻时保留本地进度，恢复后只补缺项。

<a id="edit"></a>
## 版本核对

按 Zenstory 的选用结果和交付要求登记工程，保留原件与历史。时间线操作只查同版 edit-video 的管理说明。需要关联原稿时保留 unit_id，单独插入 material_id 不自动继承字幕。用 get_timeline 回读分集、版本、修订、素材引用和时间线数据，核对与交付来源是否一致。发现不兼容或缺项时保留源文件，将差异交回 Zenstory，不自行改变内容。

本地交付核对文件与约定规格。Arc 归档以实际回读为准。记录可追溯到选定版本的文件、摘要和归档状态，按委托交给[上传服务](发布服务器接入.md)。

<a id="assets"></a>
## 素材核对

复用时核实素材可读取，保持文件摘要、版本、角色和音色的对应关系。上传按 import_material 当前说明取得上传凭证，通过官方接口或页面登记并回读，只补缺项，保留历史。单独记录已入库、已绑定、已回读。不能把入库当作已绑定。暂不支持的关系保留在项目交接说明中。

外部 Agent 用 list_materials 分页查项目素材库，另查 project_sources 和 global 中已授权的可复用项。当前版本对外部 MCP 使用同一 Arc Bearer 向 `POST /api/v1/projects/{project_name}/materials/upload-ticket` 传 multipart 的 file，再用一次性 upload_ticket 调 import_material（有效期 10 分钟）。不传内嵌 Agent 的 local_path。若回执不明先回查，避免重复登记。工具签名以当前实例为准。

续作按项目、分集、素材 ID、文件摘要和选用版本取回 Zenstory 指定的原件。Arc 素材 ID 不能直接作为模型文件 ID。读取失败时反馈缺项，不另选替代品。
