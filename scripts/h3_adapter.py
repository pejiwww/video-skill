"""Zenstory H3 runtime card and external video adapter. Original skills are read-only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
import uuid
import media_api as media
from media_api import check, encode

CARD = "5536aa95572af88f44d05412ae7d59b8bb1b1145a589be9571015082d61c3a72"
MODEL = "MiniMax-H3"
ADAPTER = "arcreel-h3"
IMAGES = ["first_frame", "last_frame", "reference_image"]


def runtime_card(source, v1):
    raw = source.read_bytes().replace(b"\r\n", b"\n")
    check(hashlib.sha256(raw).hexdigest() == CARD,
          "未核验的 H3 模型卡版本，请对照新版更新自有映射。原件未改动。")
    lines = raw.decode().splitlines()
    # Only the pinned model card's parameter paragraphs are replaced.
    limits = ("4–15 秒，480p / 768P / 1080p。只收文字和图片，不接收参考音频或视频，"
              "不支持优先通道和增强。下文参考音视频与扩写说明不适用于此通道。"
              if v1 else "4–30 秒，480p / 768P / 1080p，2K 最长 15 秒。"
              "参考视频或音频与首尾帧互斥，每类最多三段，单段 2–15 秒，每类合计最多 15 秒。")
    if v1:
        lines[47] = "带有 reference_image 时统一采用六段结构。"
        lines[89] = lines[89].split("跨镜锁音色时")[0].rstrip("。") + "。"
    else:
        lines[47] = "带有 reference_image、reference_video 或 reference_audio 时沿用六段结构。参考视频使用显式任务绑定。"
        lines[9] = lines[9].replace('"max": 15', '"max": 30')
    lines[82:85] = ["纯文本请求需提供具体画幅。只使用当前绑定支持的参数。"]
    lines[17:29] = ['''## 当前外部 H3 通道能力

Zenstory 生产任务选择 arcreel-h3，模型 MiniMax-H3。保留原始绑定顺序与用途。
首帧 first_frame 和尾帧 last_frame 各最多一张，可同时包含人物、场景等 reference_image。
所有输入图片合计最多九张。指定首尾帧仍可生成原声，generate_audio 控制输出。
纯文本或仅锁帧采用原卡 Base 结构。有额外参考图时沿用原卡参考结构，
同时保留已指定的锁帧角色，不把它们降为普通参考。多镜合生的普通构图图与锁帧分别标注。
''' + limits]
    text = "\n".join(lines)
    text = text.replace("超过 9 张 `reference_image` 上限", "超过含首尾帧共 9 张图片的上限")
    text = text.replace("采用 `full-reference` 多镜合生", "仅在无锁帧、采用 `full-reference` 多镜合生")
    text = text.replace("（与 `first_frame` 首帧硬锁的条件取舍见上文「模式互斥与首帧锁图权衡」）", "（仅限支持参考音频的通道且未锁帧）")
    text = text.replace("官方依据（", "原卡参考资料，接口限制以当前外部通道为准（")
    return text + "\n"


def identity(config):
    base, _, model = media.endpoint(config, "video")
    check(model == MODEL, "H3 model required")
    return base.endswith("/v1"), hashlib.sha256(base.encode()).hexdigest()


def setup(skills, config, folder):
    v1, signature = identity(config)
    tool = skills / "short-drama-produce/scripts/production_tool.py"
    check(tool.is_file(), "缺少 short-drama-produce")
    source = skills / "short-drama-video-prompts/references/minimax-h3.md"
    text = runtime_card(source, v1)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="h3-", dir=folder))
    card = out / "minimax-h3.md"
    card.write_text(text, encoding="utf-8")
    adapter = out / "adapters.json"
    spec = dict(command=[sys.executable, "-B", str(Path(__file__).resolve()), "serve", signature],
                timeout_seconds=3600, audio_capable=not v1,
                reference_roles=IMAGES + ([] if v1 else ["reference_video","reference_audio"]))
    adapter.write_bytes(encode({"adapters": {ADAPTER: spec}}))
    return dict(card=str(card), references=str(source.parent), adapter_config=str(adapter),
                production_tool=str(tool), channel="V1" if v1 else "V2")


def request_body(job):
    p = dict(job["parameters"])
    p.pop("prompt_language", None)
    check(p.keys() <= {"model","duration","ratio","resolution","generate_audio","fast_mode",
                       "context_ir_enabled","generate_tail_frame","aigc_watermark"}, "unknown parameters")
    check(p["model"] == MODEL and type(p["generate_audio"]) is bool, "model or sound missing")
    root = Path(job["project_root"]).resolve(strict=True)
    content = [{"type":"text", "text":job["prompt"]}]
    refs = job.get("reference_bindings", [])
    paths = [r["path"] for r in refs]
    check(job.get("references", []) in (paths, list(dict.fromkeys(paths))), "reference mismatch")
    for i, ref in enumerate(refs, 1):
        role = ref["role"]
        path = (root / ref["path"]).resolve(strict=True)
        check(ref["order"] == i and path.is_relative_to(root) and path.is_file(), "bad reference")
        kind = "image" if role in IMAGES else {"reference_audio":"audio","reference_video":"video"}[role]
        content.append(dict(type=kind+"_url", role=role, _file=str(path)))
    return dict(p, content=content)


def execute(job, signature, state):
    check(job["adapter"] == ADAPTER and job["modality"] == "video" and
          len(job["outputs"]) == 1 and job["outputs"][0].lower().endswith(".mp4"), "invalid job")
    cfg = media.bindings()
    check(identity(cfg)[1] == signature, "binding changed")
    check(job["parameters"]["model"] == MODEL, "wrong model")
    def call(action, **kw):
        return media.run(SimpleNamespace(action=action, kind="video", **kw), config=cfg)

    out = Path(job["output_root"]) / "result.mp4"
    if "collect_provider_job_id" in job:
        task = job["collect_provider_job_id"]
        check(isinstance(task, str) and task.strip(), "missing existing task")
    else:
        handle = Path(job["handle_path"])
        handle.parent.mkdir(parents=True, exist_ok=True)
        check(not handle.exists(), "invalid handle")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "request.json"
            path.write_bytes(encode(request_body(job)))
            digest = call("preview", file=path)["review"]
            key = str(uuid.uuid5(uuid.NAMESPACE_URL, ADAPTER + "/" + job["run_id"]))
            state["stage"] = "submit_unknown"
            task = call("submit", file=path, review=digest, uuid=key)["task_id"]
            with tempfile.NamedTemporaryFile(dir=handle.parent, delete=False) as f:
                f.write(encode(dict(provider_job_id=task, model=MODEL)))
            os.replace(f.name, handle)
    state["stage"] = "collect_failed"
    while True:
        status = call("status", task=task)["status"]
        if status == "succeeded":
            break
        check(status in {"running","processing","queued","pending","in_progress"}, "terminal or unknown")
        time.sleep(8)
    call("download", task=task, output=out)
    return dict(outputs=[dict(target=job["outputs"][0], source=str(out))],
                provider_job_id=task, model=MODEL)


def serve(signature):
    state = {"stage":"preflight_failed"}
    try:
        job = json.loads(sys.stdin.buffer.read())
        result = execute(job, signature, state)
    except Exception:
        error = dict(provider=ADAPTER, category="invalid_request" if state["stage"]=="preflight_failed" else "unknown",
                     code=state["stage"], retryable=False)
        if state["stage"] == "preflight_failed":
            error["submitted"] = False
        sys.stdout.buffer.write(encode(dict(error=error)))
        return 1
    sys.stdout.buffer.write(encode(result))
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("serve").add_argument("signature")
    sub.add_parser("setup").add_argument("skills", type=Path)
    args = parser.parse_args()
    if args.action == "serve":
        sys.exit(serve(args.signature))
    try:
        print(json.dumps(setup(args.skills.resolve(), media.bindings(), media.MODEL_FILE.parent / "runtime")))
    except Exception as exc:
        sys.exit(str(exc) if type(exc) is ValueError else "H3 setup failed: check skills and binding")
