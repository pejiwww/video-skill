# Zenstory 的 H3 运行时接入

仅用于绑定 MiniMax-H3 的视频任务。安装原版 Zenstory，自有包不包含第三方 Skill。所有命令以自有 Skill 为工作目录，使用安装依赖的同一个 Python。SKILLS 代表实际安装的 Zenstory 各子技能的共同父目录，允许与自有 Skill 分开放置。

## 选定 H3 时

在 Zenstory 规划参考素材前运行，切换电脑、模型绑定或 Zenstory 版本后重新执行。只更新本机配置与运行文件，不提交生成。

```sh
python -B scripts/h3_adapter.py setup "SKILLS"
```

1. 检查返回的 channel。脚本读取绑定，校验原模型卡 SHA-256，生成独立运行目录中的 card 和 adapter_config。原版不写入，已有全局配置不覆盖，生成的路径和配置不随包迁移。未知卡版本先核对差异并更新自有适配脚本，禁止直接放过摘要或覆盖原卡。
2. 把本次 card 路径明确交给执行 Zenstory 的 Agent。其入口仍为 short-drama，目标模型与提示词档均为 minimax-h3。凡本次流程要求读取 references/minimax-h3.md，实际读取 card 返回的文件，卡内相对链接从返回的 references 目录解析。其他指导全部沿用原件。此替换由自有 Skill 在当前会话指引，不修改全局搜索路径。单独启动原版 Zenstory 不会自动继承。
3. 仅对 H3 视频选用外部适配器 arcreel-h3。不要用内置 minimax-h3 执行器，不再手工 POST 或另跑 media_api.py submit。图片等其他委托维持原路径。适配器配置只用于本批 H3，其他模型使用各自配置。

## 执行方的原生任务和确认

本节供收到[委托](Agent创作流程.md#zenstory)的 Zenstory 执行方使用。统筹方负责转交预览和客户原始答复，不另行建单或提交。

以 Zenstory 的 short-drama-produce/SKILL.md 和 references/adapter-contract.md 为准。保留原始 source、source_entry、任务编号、参考用途、顺序和输出路径。使用项目内已落盘的素材。未完成的依赖在总表列明，等实际文件就绪再由原生工具预览对应批次。每项一个 MP4。以下只示范字段，实际参数取自确定的任务。

```json
{
  "schema_version":"1.0", "job_id":"EP001-001", "modality":"video", "adapter":"arcreel-h3",
  "source":"剧集/EP001/视频提示词.md", "source_entry":"MOTION-EP001-001",
  "outputs":["剧集/EP001/制作成果/video/001.mp4"],
  "parameters":{"model":"MiniMax-H3","duration":5,"resolution":"768P","ratio":"9:16","generate_audio":true,"prompt_language":"en"}
}
```

使用返回的 production_tool 和 adapter_config 的绝对路径替换 TOOL、CONFIG。PROJECT 为项目根目录。先 prepare 或 prepare-batch，结合[确认表](Agent创作流程.md#approval)展示实际任务参数、素材、输出路径、未指定的默认项和警告。逐项核对[通道限制](H3调用说明.md#shots)与[官方参考费用](H3调用说明.md#pricing)。客户对本批预览明确确认后才能执行对应的 confirm 和 run。原生确认回执不可代填或复用。测试仅在隔离的模拟项目内使用模拟确认。

```sh
python -B "TOOL" prepare "PROJECT" --job "JOB.json"
python -B "TOOL" prepare-batch "PROJECT" --jobs "JOB1.json" "JOB2.json"
```

下面为确认后的单条命令。批量改用 confirm-batch 和 run-batch，将 --job-id 换为 --batch-id，填原批次编号与确认内容。单条与批量二选一。

```sh
python -B "TOOL" confirm "PROJECT" --job-id "ID" --confirmation "CONFIRMATION"
python -B "TOOL" run "PROJECT" --job-id "ID" --adapter-config "CONFIG"
```

适配器只读原生快照，校验绑定、参数和素材，以 run_id 派生幂等键，受理后先写 handle 再轮询。获取输出后由原生工具登记，执行方把选用版本和回执交给统筹方按[Arc 管理说明](MCP项目制作与验收.md)归档。中断后先查原任务。已有远端编号只用 collect，回执未知先核账，不能重发。换机取件需要原项目任务记录和相同绑定下新生成的配置。

```sh
python -B "TOOL" status "PROJECT" --job-id "ID"
python -B "TOOL" collect "PROJECT" --job-id "ID" --adapter-config "CONFIG"
```

## 离线自检

```sh
python -B scripts/test_h3_adapter.py "SKILLS"
```

测试使用临时项目、合成测试图和本机模拟传输，调用已安装的原版生产工具，不读取真实账号、不产生生成费。测试脚本不作为生产适配器使用。
