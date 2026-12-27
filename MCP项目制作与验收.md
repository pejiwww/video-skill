# 从第一句话到 Arc 项目交付

先完成[新电脑安装](新电脑从零安装ArcReel.md)。这是外部 arcreel-video 技能的执行清单。以当前安装版本的 agent_runtime_profile/AGENTS.md、对应官方 SKILL.md 和 MCP 实际签名为准。出现差异先查本机，不照搬示例 ID、模型或费用。

## 日常只需这样说

- 新片：“做一分钟 AI 审报销短片，允许新建一个项目。正常创作，先给我看故事、逐镜对白和声音方案。”
- 续做：“接着做《片名》第 2 集。先查已有镜头和进行中的任务，只补本次批准的缺口。”
- 全自动：“全自动制作 30 秒产品片，允许新建，规格由你定，总预算 50 元。超预算先停。” 自动决定也要记录具体规格。单独保留的人工审核点仍有效。
- 只读：“检查这条片能不能导出，列出缺什么和费用，不改项目。” 只做读取和预检。

## 0　接入与规格

按 setup-arcreel-skills 核对同一实例、用户、权限、连接文件和宿主配置。调用 list_projects，外部项目调用显式传 project，值取内部 name。后文工具名省略宿主前缀。所有写入只经官方工具或工作台，禁止改数据库、项目 JSON、源码、服务配置或官方技能。工具缺失时先说明缺口，不能用本地文件伪造已保存。

读取外部默认配置。核对平台、时长、横竖屏、图像模型和尺寸、视频模型和档位、交付宽高与帧率、语言、发声方式和音色、字幕样式、音乐、转场、预算。缺项一次给建议，等选择或明确委托代选。无项目时只能用供应商资料和工作台初选，获准建项后必须用 get_model_capabilities 分别查 image、video、需要时 audio。实际限制与选择不符先解决。不能静默放弃音色或降低清晰度。

## 1　建项、分集和资产文字设定

1. 先查重。明确允许时 create_project 一次。确定 content_mode（narration、drama、ad）及 generation_mode（storyboard、reference_video），建项后锁定。明确 aspect_ratio 和 narration_delivery。广告在建项时给 brief 和 target_duration，使用固定首集，不设 default_duration。其他类型按镜头累计时长。模型同步出声用 post_production 避免独立 TTS，并另查视频出声能力。已有项目的共享设置会影响其他集，未授权不得改。
2. 用 get_project_context 查 project 全量、assets、pending_items。按需 patch_project 分开保存 overview 或 settings，保留无关模型设置，回读核对。用实际 episode ID 和脚本文件名，不能按播放顺序猜。项目有集就复用。无目标集时按委托 manage_episode 创建、调整顺序或 start_blank_script。
3. 按 generate-script 分来源处理。原创可直接写稿。单集文本用 upload_source 的 episode 或建集时带原文。整本用 whole_source，再 read_source_window，按返回 revision 和绝对字符终点 cut_episodes，回读余段。原文修改先 get_episode_source 后 edit_source_text，改编仅改脚本。多集先查上一集结尾和共享设定。
4. 按 generate-assets 查角色、别名、衍生造型、场景、道具和商品。list_global_assets 查可复用项，明确冲突策略后 apply_global_assets。upsert_project_assets 登记文字设定，锁定人物特征、服装、空间、光线、道具和商品原图。缺必要原图先补。rename_asset、merge_asset、delete_asset 仅在委托整理时用，先查引用和影响，误删按 restore_trash_record 恢复。供应商素材库与本地库分开，query_provider_assets 查状态，上传第三方另需授权。

## 2　正式脚本与第一次审核

按 generate-script 先分动作写，再通读修订。get_episode_script 传纯文件名。patch_episode_script 用刚读的 base_revision，首次追加用 append 的 items，局部 update 按稳定镜号，冲突重读。核对第一镜、转折、结尾、逐字台词、语速、出场资产、光线和视线。保存后逐镜 get_prompt_preview 核对真正传入的文本和引用。

| 模式 | 需要落实的内容 |
|---|---|
| 分镜图生视频 | image_prompt 写首帧，video_prompt 写动作和运镜，出场字段绑定资产。旁白用 novel_text、utterances 留空。剧情依顺序写 utterances，dialogue 给 speaker，voiceover 的 speaker 为空。广告口播用 voiceover_text。避免把对白重复塞进视觉描述。 |
| 参考生视频 | video_units 的 text 中单独写出镜动作和 @[角色]{台词}，裸 {旁白} 表示叙述者。旁白模式单镜仅选角色、旁白或无声。核对声音绑定顺序、多切能力和参考上限。跳过分镜图和尾帧。 |

字幕来自审定稿，不能据此推定模型会念出台词。若最终请求缺发声内容，先解决路径再提交。交出完整脚本、台词、字幕、镜号、规格和素材计划。**正常模式停在这里，获得该版本明确通过才可出图或制音。**

## 3　审核后准备素材

- get_asset_sheet_status 区分缺失、过期和受阻，先基础造型再衍生。预检 asset_sheets，先审关键图，用 inspect_media 核对人物、手势、空间、文字与商标。合适的旧图可用 keep_asset_sheet，局部修图用 image_edits，长期变化先改设定。list_resource_versions 比较，restore_resource_version 换版前查同集所有剪法。
- 按 generate-storyboard 核对每镜首帧、机位、运动与衔接。storyboards 默认逐张。宫格先查 grid 能力和分组、边界、参考数量，生成后 list_grids 审图，确认格序再 split_grids，逐张复核。需要尾帧用 manage_end_frame 选择快照，再核对档位。H3 首尾帧与多模态参考音频互斥，不能同时承诺。
- 角色声音样例 generate_character_voice_sample 会付费。只在委托允许时生成，工作台试听，获准采用后用成功 task_id 调 confirm_character_voice_sample，核对实际绑定。模型同步音画不得另做独立旁白。选择独立 TTS 才用 narration_audio，先听一条再扩批。对白、音色、字幕、音频流分别验收。

## 4　剪辑与第二次审核

按 edit-video 用 get_timeline 查看 list、detail 和 issues。首次 create_timeline 按集建立，另剪复制，已有剪法不重复创建。必要时 rename_timeline，删除仅限明确授权的 delete_timeline。用 edit_timeline 以最新 base_revision 批量提交。set_subtitle 只改显示文字，按原索引。核对原声、旁白挂点、外加音轨、转场和片尾。字幕与声音独立。set_transition 指向切点前片段，末镜无转场。回读并拖过切点。冲突重算，回退查 revisions 再 restore_timeline_revision。

用 estimate_generation 对 videos 或 reference_videos 预检。已有时间线补片用 timeline_missing_videos，带 timeline_id、revision 和选定 unit_ids。列出复用、缺失、受阻、跨档秒数、费用与未知价格。打开用户可见的正确 Arc 项目、分集、分镜或参考单元和剪辑页，核对显示、轨道、素材和实际请求。展示链接与版本。**正常模式等用户确认镜号和费用范围，之前禁止任何视频试片。**

## 5　所有生成阶段共用的提交与恢复规则

1. 每个阶段只执行本阶段已获准的动作。普通生成先 estimate_generation，再用该次返回的 submit_arguments 调 submit_generation。跨档先确认实际时长与费用，带回 confirmed_request_durations。仅点名重做才 force。先审代表镜，再对剩余镜头重新预检。不能拿全批参数提交单镜。
2. 保存 batch_id，按 poll_after_seconds 查 get_generation_status 至 done，逐项核对成功、跳过、受阻和失败。中断先查原批次，未知时先查在途任务。已受理但终态不明时禁止重发。cancel_generation 只能取消排队项。
3. 按 problem.action 处理。wait_for_task 等原任务，retry_task_download 接续下载，retry 仅重试允许的 ID，fix_input、generate_dependency、replan_unit 先修复再预检，confirm_request_duration 确认跨档，未知错误停下说明。no_longer_missing 跳过。用 get_project_cost 区分项目累计费用与本批估价。

## 6　片段验收、导出和交接

- inspect_media 开 detect_signals，用 timestamps_seconds 复查首尾、异常帧和切点。黑帧、静止和切换结合剧情判断。检测不可用如实报告。逐镜实际试听，查错字、金额、漏句、重复、口型、音色和声场。先尝试修剪、换版、调整挂点、尾部定格和音量，再考虑获准的重做。
- 回读最新 issues。处理所选格式适用的 blocking，说明旁白越界、原声冲突等警告。成片用 export_timeline 指定 revision、format=final_cut、burn_subtitles 和 narration。原声版选 without_narration，独立 TTS 版才选 with_narration。剪映用 jianying_draft。收到批次仍按第 5 节轮询。静帧预演 MP4 走官方网页，不能为预演补视频。
- 图片解说完整交付时 list_materials 按摘要去重，补齐正式分镜和实际使用的旁白。外部二进制上传按官方上传票据流程再 import_material，详见[手册第 8 节](新Agent接入ArcReel创作说明.md#workflow)。凭据不写进报告。角色样本试听、浏览器验收和安装配置同样需要 MCP 以外的官方入口。
- 实际打开导出文件，核对时长、尺寸、帧率、音轨、字幕、转场与最后一句。给出 Arc 项目、素材库、剪辑及可播放文件入口。记录集名、脚本和时间线修订、通过范围、批次、成功与缺失镜号、费用和未验项。关闭再打开项目应能继续编辑。缺任何一项就按实际进度交接。

## 特例　自定义供应商

已有可用模型直接复用。需新适配时读取 adapt-custom-endpoint、references/definition-format.md 和官方脚本说明。只在受托范围内检查 JSON 异步提交与轮询、脱敏样本。依次 validate、check-response（提交、轮询及适用的取件响应）、preview-request（含所需媒体和脱敏请求体）。试生成会付费，不能用来验证安装。本工作区禁止自行改服务定义，无法满足的接入条件交由服务管理者处理。
