"""Bound image and video client. Private per-user model configuration. No secrets in arguments or output."""
import argparse
import hashlib
import mimetypes
import subprocess
import re
import base64
import json
import os
import tempfile
import shutil
import sys
import uuid
from pathlib import Path
from urllib.parse import quote, urlsplit
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from deliver import TASKS, NoRedirect, api, check, encode, request, task_key


MODEL_FILE = Path.home() / ".s6cy-video" / "models.json"


class ConfigError(ValueError):
    """Safe to display without exposing the response or credentials."""


def save_models(config):
    folder = MODEL_FILE.parent
    folder.mkdir(mode=0o700, exist_ok=True)
    if folder.is_symlink() or (os.name == "posix" and
                               (folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077)):
        raise ConfigError("请检查模型配置目录的所有者和私有权限")
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as tmp:
        path = Path(tmp.name)
        try:
            tmp.write(encode(config))
            tmp.close()
            path.replace(MODEL_FILE)
        finally:
            path.unlink(missing_ok=True)


def bindings(refresh=True):
    if not refresh and MODEL_FILE.is_file() and not MODEL_FILE.is_symlink():
        return json.loads(MODEL_FILE.read_bytes())
    secret = task_key()
    try:
        envelope = api(TASKS + "/model-config", secret, b"{}")
    except HTTPError as exc:
        if exc.code in (401, 403):
            MODEL_FILE.unlink(missing_ok=True)
        messages = {401: "服务端 Key 无效或已撤销，请检查本机凭据",
                    403: "当前用户尚未开通模型，请在后台「用户管理 → 模型」核对绑定"}
        raise ConfigError(f"HTTP {exc.code} " + messages.get(exc.code, "服务端模型配置领取失败")) from None
    try:
        nonce, data = (base64.b64decode(envelope[k], validate=True) for k in ("nonce", "data"))
        if len(nonce) != 12:
            raise ValueError
        key = HKDF(algorithm=hashes.SHA256(), length=32, salt=nonce,
                   info=b"multi-send/model-config/v1").derive(secret.encode())
        config = json.loads(AESGCM(key).decrypt(nonce, data, None))
        if not isinstance(config, dict) or not config or not config.keys() <= {"image", "video"}:
            raise ValueError
        for item in config.values():
            if not isinstance(item, dict) or not all(isinstance(item.get(field), str) and item[field].strip()
                                                     for field in ("url", "api_key", "model")):
                raise ValueError
        save_models(config)
        return config
    except (KeyError, TypeError, ValueError, InvalidTag):
        raise ConfigError("模型配置格式或认证失败，已停止调用") from None


def endpoint(config, kind):
    item = config.get(kind)
    check(item and item.get("model") and item.get("api_key"), "未绑定该类型模型")
    url = item["url"].rstrip("/")
    u = urlsplit(url)
    check(u.scheme == "https" and u.hostname and not (u.username or u.password or u.query or u.fragment),
          "模型地址无效")
    if kind == "image" and item["model"] == "gpt-6-luna" and not url.endswith(("/v2", "/v2/image_generation")):
        base = url.removesuffix("/responses")
        if not base.endswith("/v1"):
            base += "/v1"
        return base, item["api_key"], item["model"]
    if kind == "video" and item["model"] == "MiniMax-H3" and url.removesuffix("/videos").endswith("/v1"):
        return url.removesuffix("/videos"), item["api_key"], item["model"]
    suffix = "/" + kind + "_generation"
    base = url[:-len(suffix)] if url.endswith(suffix) else url
    check(base.endswith("/v2"), "未识别为 V2 根地址或对应生成端点，请核实绑定")
    return base, item["api_key"], item["model"]


def reference_usage(content, require_duration=False):
    usage = {}
    for role, label in (("reference_audio", "音频"), ("reference_video", "视频")):
        refs = [item for item in content if item.get("role") == role]
        check(len(refs) <= 3, f"H3 参考{label}超过 3 段")
        seconds = [item.pop("_duration_seconds", None) for item in refs]
        known = [n for n in seconds if n is not None]
        check(all(type(n) in (int, float) and 2 <= n <= 15 for n in known),
              f"H3 参考{label}单段须为 2–15 秒")
        total = sum(known)
        check(total <= 15, f"H3 参考{label}合计 {total:g} 秒，超过 15 秒")
        missing = len(refs) - len(known)
        check(not require_duration or not missing, f"H3 参考{label}缺少实测 _duration_seconds")
        usage[role] = dict(count=len(refs), known_seconds=total, missing_durations=missing)
    usage["images"] = sum(x.get("type") == "image_url" for x in content)
    check(usage["images"] <= 9, "H3 图片总数超过 9 张，含首尾帧")
    return usage


def local_media(item, kind, folder):
    """Private helper syntax. Resolve local files without exposing paths to the model."""
    path = (folder / item.pop("_file")).resolve(strict=True)
    limit = {"image": 30, "video": 50, "audio": 15}[kind]
    check(path.is_file() and 0 < path.stat().st_size <= limit * 1024**2, "H3 素材大小不合规")
    allowed = {"image": {".jpg",".jpeg",".png",".webp",".heic",".heif"},
               "audio": {".wav",".mp3",".m4a"}, "video": {".mp4",".mov"}}
    check(path.suffix.lower() in allowed[kind], "H3 本地素材格式不支持")
    mime = {".m4a": "audio/mp4", ".wav": "audio/wav", ".mp3": "audio/mpeg"}.get(
        path.suffix.lower(), mimetypes.guess_type(path.name)[0])
    check(mime and mime.startswith(kind + "/"), "H3 素材类型不匹配")
    if kind in ("video", "image"):
        metadata = json.loads(subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=width,height,codec_name", "-of", "json", str(path)], stderr=subprocess.DEVNULL, timeout=30))
        check(metadata.get("streams"), "H3 缺少可读画面")
        stream = metadata["streams"][0]
        w, h = stream["width"], stream["height"]
        check(256 <= min(w,h) and max(w,h) <= 5760 and 0.4 <= w/h <= 2.5, "H3 输入尺寸或比例超限")
        check(kind != "video" or stream["codec_name"] in ("h264","hevc"), "H3 视频编码不支持")
    if kind != "image":
        seconds = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nw=1:nk=1", str(path)], stderr=subprocess.DEVNULL, timeout=30)
        item["_duration_seconds"] = float(seconds)
    return "data:" + mime + ";base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def check_media_url(url, kind):
    check(isinstance(url, str) and (url.startswith(("https://", "http://", "mm_file://"))
          and urlsplit(url).hostname or url.startswith("data:" + kind + "/") and ";base64," in url),
          "H3 需要有效的素材地址或 _file")


def image_inputs(body, folder):
    check(isinstance(body.get("prompt"), str) and body["prompt"].strip()
          and len(body["prompt"]) <= 2000, "H3 生图提示词需 1–2000 字符")
    images = body.get("images", [])
    check(isinstance(images, list) and len(images) <= 3, "H3 生图最多 3 张参考图")
    match = re.fullmatch(r"([0-9]+)x([0-9]+)", str(body.get("size", "2560x1440")))
    check(match, "H3 图片尺寸格式应为宽x高")
    w, h = map(int, match.groups())
    check(655360 <= w*h <= 20000000 and w <= 3*h and h <= 3*w, "H3 图片像素或比例超限")
    quality = body.get("output_compression", 95)
    check(type(quality) is int and 0 <= quality <= 100 and body.get("output_format","jpeg")
          in ("jpeg","jpg","png","webp"), "H3 图片输出设置无效")
    for item in images:
        check(isinstance(item, dict) and set(item) in ({"image_url"}, {"_file"}), "H3 生图参考格式错误")
        if "_file" in item:
            item["image_url"] = local_media(item, "image", folder)
        check_media_url(item["image_url"], "image")


def video_inputs(body, folder):
    roles = {"first_frame": "image", "last_frame": "image", "reference_image": "image",
             "reference_audio": "audio", "reference_video": "video"}
    check(body.get("resolution") in ("480p", "768P", "1080p", "2K"), "H3 分辨率无效")
    check(body.get("ratio") in ("adaptive","21:9","16:9","4:3","1:1","3:4","9:16"), "H3 画幅无效")
    check(isinstance(body.get("content"), list), "H3 缺少 content 数组")
    for item in body["content"]:
        if item.get("type") == "text":
            check(isinstance(item.get("text"), str) and item["text"].strip()
                  and set(item) == {"type","text"}, "H3 文本格式错误")
            continue
        kind = roles.get(item.get("role"))
        check(kind and item.get("type") == kind + "_url", "H3 媒体类型与用途不匹配")
        field = item["type"]
        if "_file" in item:
            check(field not in item, "H3 同一素材不可同时指定 _file 与 URL")
            item[field] = {"url": local_media(item, kind, folder)}
        check(isinstance(item.get(field),dict), "H3 视频参考需提供 URL 对象")
        check_media_url(item[field].get("url"), kind)
        check(kind != "image" or "_duration_seconds" not in item, "H3 图片不带时长")


def body_for(kind, model, path, *, preview=None):
    body = json.loads(Path(path).read_bytes())
    check(body.get("model") in (None, model, "MODEL_FROM_SERVICE", "IMAGE_MODEL_FROM_SERVICE"),
          "模板与服务端模型不同，请重新核对")
    body["model"] = model
    for key in ("generate_audio","fast_mode","context_ir_enabled","generate_tail_frame","aigc_watermark","enhance_prompt"):
        check(key not in body or type(body[key]) is bool, "H3 开关请使用布尔值")
    if kind == "image":
        image_inputs(body, Path(path).parent)
        if preview is not None:
            preview["images"] = len(body.get("images", []))
    if kind == "video":
        video_inputs(body, Path(path).parent)
        content = body["content"]
        roles = [x.get("role") for x in content if x.get("type") != "text"]
        check(any(x.get("type") == "text" and x.get("text", "").strip() for x in content), "缺提示词")
        frames = roles.count("first_frame") + roles.count("last_frame")
        check(roles.count("first_frame") <= 1 and roles.count("last_frame") <= 1
              and frames + roles.count("reference_image") <= 9, "图片数量超限")
        check(not frames or not {"reference_video", "reference_audio"}.intersection(roles),
              "H3 首尾帧不能混入音视频参考")
        usage = reference_usage(content, require_duration=preview is None)
        if preview is not None:
            preview.update(usage)
        check(body.get("ratio") and (roles or body["ratio"] != "adaptive"), "请核对画幅")
        check(type(body["duration"]) is int and 4 <= body["duration"] <= (15 if body["resolution"] == "2K" else 30),
              "H3 时长超限")
    data = encode(body)
    check(len(data) <= 64 * 1024 * 1024, "请求体过大")
    return data


def dimensions(size):
    check(isinstance(size, str) and re.fullmatch(r"[1-9][0-9]{0,4}x[1-9][0-9]{0,4}", size),
          "图片目标尺寸应为宽x高")
    w, h = map(int, size.split("x"))
    check(w*h <= 20000000 and max(w,h) <= 8192 and 0.25 <= w/h <= 4, "图片目标尺寸过大")
    return w, h


def image_paths(output, extension="png"):
    check(output and Path(output).suffix.lower() == ".png", "图片处理需要 --output 目标.png")
    target = Path(output)
    original = target.with_name(target.stem + ".original." + extension)
    check(target.parent.is_dir() and not target.exists() and not original.exists(), "图片目录不存在或文件已存在")
    return original, target


def fit_image(source, target, size):
    w, h = dimensions(size)
    filters = f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h},setsar=1"
    with target.open("xb") as out:
        try:
            subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(source.resolve()),
                            "-vf",filters,"-frames:v","1","-c:v","png","-f","image2pipe","pipe:1"],
                           stdout=out, check=True, timeout=90)
            check(out.tell(), "图片处理无输出")
        except BaseException:
            out.close()
            target.unlink(missing_ok=True)
            raise
    return {"original": str(source), "output": str(target), "size": size}


def gateway_body(route, model, path, summary=None):
    body = json.loads(Path(path).read_bytes())
    check(body.get("model") in (None, model, "MODEL_FROM_SERVICE", "IMAGE_MODEL_FROM_SERVICE"),
          "模板与服务端模型不同，请重新核对")
    prompt = body.get("prompt")
    check(isinstance(prompt,str) and prompt.strip(), "缺少 prompt")
    if route == "/responses":
        check(body.keys() <= {"model","prompt","size","references"}, "参考图请使用 references，其他参数不支持")
        size = body.get("size")
        dimensions(size)
        text = f"{prompt}\n输出画面尺寸 {size} 像素。"
        refs = body.get("references", [])
        check(isinstance(refs,list) and ("references" not in body or 1 <= len(refs) <= 3), "参考图需要 1–3 张")
        parts, details = [], []
        for i, ref in enumerate(refs,1):
            check(isinstance(ref,dict) and set(ref)=={"_file","purpose"} and
                  all(isinstance(v,str) and v.strip() for v in ref.values()), "参考图需提供 _file 和 purpose")
            src = Path(path).parent / ref["_file"]
            check(src.is_file() and 0 < src.stat().st_size <= 8*1024**2 and src.suffix.lower()==".png", "参考图需为本地 PNG，最大 8 MiB")
            raw = src.read_bytes()
            check(raw.startswith(b"\x89PNG\r\n\x1a\n") and raw.endswith(b"IEND\xaeB`\x82")
                  and all(1 <= int.from_bytes(raw[j:j+4],"big") <= 5760 for j in (16,20)), "PNG 文件或尺寸无效")
            parts.append(dict(type="input_image",image_url="data:image/png;base64,"+base64.b64encode(raw).decode()))
            details.append(dict(index=i,purpose=ref["purpose"],sha256=hashlib.sha256(raw).hexdigest()))
            text += f"\n参考图{i}：{ref['purpose']}"
        if summary is not None:
            summary.update(images=len(refs),references=details)
        check(len(text.encode()) <= 65536, "提示词超过 64 KiB")
        value = [dict(role="user",content=parts+[dict(type="input_text",text=text)])] if parts else text
        data = encode(dict(model=model, input=value, stream=False))
        check(len(data) <= (24*1024**2 if parts else 65536), "请求体超限，请核对编码后字节数")
        return data, {"size":size}
    check(body.keys() <= {"model","prompt","resolution","duration","ratio"} and body.get("ratio","16:9") in ("16:9","9:16","21:9","3:4","4:3","1:1"),
          "H3 当前绑定与请求参数不匹配，请核对视频接口")
    check(len(prompt) <= 10000 and body.get("resolution") in ("480p","768P","1080p")
          and type(body.get("duration")) is int and 4 <= body["duration"] <= 15, "H3 V1 提示词、分辨率或时长无效")
    body["model"] = model
    return encode(body), dict(duration=body["duration"], resolution=body["resolution"], ratio=body.get("ratio","16:9"))


def save_response(reply, output, size):
    check(reply.get("status") == "completed", "图片生成未完成")
    uri = reply["output"][0]["content"][0]["text"]
    prefix, _, data = uri.partition(",")
    check(prefix == "data:image/png;base64", "图片接口未返回 PNG")
    png = base64.b64decode(data, validate=True)
    check(png.startswith(b"\x89PNG\r\n\x1a\n") and png.endswith(b"IEND\xaeB`\x82"), "图片 PNG 不完整")
    original, target = output
    with original.open("xb") as out:
        out.write(png)
    return {"status":"succeeded", **fit_image(original,target,size)}


def run(args, *, config=None):
    if args.action == "fit":
        check(args.file and args.output and args.size, "缺少 --file 原图 --output 目标.png --size 宽x高")
        return fit_image(Path(args.file), Path(args.output), args.size)
    if config is None:
        config = bindings(refresh=args.action != "preview")
    if args.action == "check":
        return {k: config.get(k, {}).get("model") for k in ("image", "video")}
    kind = args.kind
    base, token, model = endpoint(config, kind)
    gateway = base.endswith("/v1")
    route = ("/responses" if kind == "image" else "/videos") if gateway else "/" + kind + "_generation"
    if args.action in ("preview", "submit"):
        summary = {} if args.action == "preview" else None
        structured = route == "/videos" and "content" in json.loads(Path(args.file).read_bytes())
        if gateway and not structured:
            data, settings = gateway_body(route, model, args.file, summary)
            if summary is not None:
                summary.setdefault("images",0)
        else:
            data = body_for(kind, model, args.file, preview=summary)
            body = json.loads(data)
            if structured:
                check(body.keys() <= {"model","content","duration","resolution","ratio","generate_audio","fast_mode","context_ir_enabled"}
                      and not body.get("fast_mode") and not body.get("context_ir_enabled"), "H3 当前绑定仅开放标准视频参数")
                check(body["duration"]<=15 and body["resolution"]!="2K", "H3 当前绑定支持 4–15 秒，最高 1080p")
                check(all(i["type"] in ("text","image_url") for i in body["content"]), "H3 当前绑定暂不接收音视频参考，请保留原请求")
            settings = {k: body[k] for k in ("duration","resolution","ratio","size","generate_audio","fast_mode",
                                              "context_ir_enabled","generate_tail_frame","aigc_watermark","enhance_prompt") if k in body}
        digest = hashlib.sha256(encode([base,kind,model]) + data).hexdigest()
        if args.action == "preview":
            body = json.loads(data)
            result = {"model":model, "bytes":len(data), "reference_usage":summary, "settings":settings,
                      "roles":[x.get("role","text") for x in body.get("content", [])]}
            return {**result, "endpoint":base+route, "review":digest}
        check(args.review == digest, "请求体、素材或模型配置已变化，请重新预览")
        if route == "/responses":
            output = image_paths(args.output)
        headers = {"User-Agent": "ArcReel-Video/1.0", "Authorization": "Bearer " + token, "Content-Type": "application/json",
                   "Idempotency-Key": str(uuid.UUID(args.uuid))}
        opener = build_opener(ProxyHandler({}), NoRedirect())
        with opener.open(Request(base + route, data=data, headers=headers), timeout=600 if route == "/responses" else 90) as response:
            reply = json.load(response)
            if route == "/responses":
                return save_response(reply, output, settings["size"])
            task_id = reply.get("id" if gateway else "task_id")
            check(isinstance(task_id,str) and task_id.strip(), "H3 受理回执缺少任务编号")
            return {"task_id": task_id}
    check(route != "/responses", "图片接口同步返回，无需查询或下载")
    check(args.task and args.task not in (".",".."), "缺少有效任务 ID")
    query = base + ("" if gateway else "/query") + route + "/" + quote(args.task, safe="")
    task = api(query, token) if gateway else api(query, token)["task"]
    result = {"task_id": args.task, "status": task["status"]}
    if args.action == "download":
        check(task["status"] == "succeeded", "任务尚未成功")
        url = query + "/content" if gateway else task["content"]["url"]
        check(urlsplit(url).scheme == "https", "下载链接无效")
        target = Path(args.output)
        size = None
        if kind == "image" and getattr(args, "file", None):
            spec = json.loads(Path(args.file).read_bytes())
            size = spec.get("size")
            if size:
                dimensions(size)
                extension = spec.get("output_format", "jpeg")
                check(extension in ("jpeg","jpg","png","webp"), "图片格式无效")
                target, processed = image_paths(args.output, extension)
        with request(url, token if gateway else None) as response, target.open("xb") as out:
            try:
                shutil.copyfileobj(response, out)
                result["bytes"] = out.tell()
                length = getattr(response, "headers", {}).get("Content-Length")
                check(out.tell() and (length is None or int(length) == out.tell()), "下载不完整")
            except BaseException:
                out.close()
                target.unlink(missing_ok=True)
                raise
        if size:
            result.update(fit_image(target, processed, size))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["check","preview","submit","status","download","fit"])
    parser.add_argument("--kind", choices=["image","video"], default="video")
    parser.add_argument("--file")
    parser.add_argument("--uuid", type=uuid.UUID)
    parser.add_argument("--review", help="preview 返回的请求摘要")
    parser.add_argument("--task")
    parser.add_argument("--output")
    parser.add_argument("--size")
    args = parser.parse_args()
    if args.uuid:
        args.uuid = str(args.uuid)
    if args.action in ("preview","submit") and not args.file:
        parser.error("缺少 --file")
    if args.action == "download" and not args.output:
        parser.error("缺少 --output")
    if args.action == "submit" and not args.review:
        parser.error("缺少预览摘要 --review")
    if args.action == "submit" and not args.uuid:
        parser.error("submit 需要已记录的 --uuid")
    try:
        print(json.dumps(run(args), ensure_ascii=False))
    except ConfigError as exc:
        sys.exit(str(exc))
    except Exception as exc:
        message = "HTTP " + str(exc.code) if isinstance(exc, HTTPError) else type(exc).__name__
        if type(exc) is ValueError and str(exc).startswith(("未绑定","模型地址","未识别","模板","缺","图片","H3","音视频","请核对","请求体","任务","下载","未配置")):
            message = str(exc)
        sys.exit(message + ("。如已提交，先查原任务，不换键重发。" if args.action == "submit" else ""))
