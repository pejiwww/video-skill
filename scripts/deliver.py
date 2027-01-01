"""Agent MP4 or existing Arc final cut -> private review copy -> COS -> one MultiSend task."""
import argparse
import base64
import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener, ProxyHandler
import uuid
import warnings

ROOT = Path.home() / ".arcreel-delivery"
TASKS = "https://multi-send.s6cy.com/api/v1"
COS = "https://cosshp.s6cy.store/"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def env(key):
    value = os.getenv(key, "").strip()
    check(value, "缺少 " + key)
    return value


SERVICE = "com.s6cy.arcreel-video.multisend"
ACCOUNT = "MULTISEND_API_KEY"


def credential_store():
    try:
        if sys.platform == "darwin":
            from keyring.backends.macOS import Keyring
            return Keyring()
        if sys.platform == "win32":
            from keyring.backends.Windows import WinVaultKeyring
            return WinVaultKeyring()
    except ImportError:
        raise ValueError('请在当前 Python 环境安装 keyring，见发布服务器接入说明') from None
    raise ValueError("此系统请通过 MULTISEND_API_KEY 提供发布 Key")


def task_key():
    key = os.getenv(ACCOUNT, "").strip() or credential_store().get_password(SERVICE, ACCOUNT)
    check(key, "未配置发布 Key，请先运行 deliver.py setup-key")
    return key


def configure_key(save):
    if save:
        check(not os.getenv(ACCOUNT, "").strip(), "当前环境变量优先，请先取消 MULTISEND_API_KEY 再保存")
        store = credential_store()
        check(sys.stdin.isatty(), "请在客户本机交互终端运行 setup-key")
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            key = getpass.getpass("输入发布 API Key（不显示）: ").strip()
        check(key and key.isascii() and key.isprintable() and " " not in key, "发布 Key 格式无效")
    else:
        key = task_key()
    result = api(TASKS + "/client/tasks/visible", key, encode({"task_ids": []}))
    check(result.get("task_ids") == [], "任务站验证失败")
    if save:
        store.set_password(SERVICE, ACCOUNT, key)
        check(store.get_password(SERVICE, ACCOUNT) == key, "系统凭据保存后回读失败")
    return {"verified": True, "source": "environment" if os.getenv(ACCOUNT, "").strip() else "system"}


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False).encode()


def read(path):
    return json.loads(path.read_bytes())


def fingerprint(stream):
    digest = hashlib.sha256()
    size = 0
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        digest.update(chunk)
        size += len(chunk)
    return {"sha256": digest.hexdigest(), "bytes": size}


def info(path):
    with path.open("rb") as f:
        return fingerprint(f)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, token=None, body=None):
    headers = {"User-Agent":"ArcReel-Video/1.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if body is not None:
        headers["Content-Type"] = "application/json"
    opener = build_opener(ProxyHandler({}), NoRedirect())
    return opener.open(Request(url, data=body, headers=headers), timeout=90)


def api(url, token, body=None, expected=200):
    with request(url, token, body) as response:
        check(response.status == expected, "接口返回意外状态")
        return json.load(response)


class Arc:
    def __init__(self, args):
        if os.getenv("ARCREEL_MCP_URL"):
            self.url = env("ARCREEL_MCP_URL")
            self.key = env("ARCREEL_API_TOKEN")
        else:
            settings = read(Path(".arcreel/settings.json"))
            self.url, self.key = settings["mcp_url"], settings["api_key"]
        u = urlsplit(self.url)
        check(u.scheme in ("http", "https") and u.hostname in ("127.0.0.1", "localhost", "::1")
              and not u.username and not u.password and u.path == "/mcp" and not u.query
              and not u.fragment and self.key, "请使用当前本机 Arc /mcp 配置")
        for part in (args.project, args.timeline):
            check(part.strip() and part not in (".", "..") and not re.search(r"[/\\]", part), "项目或时间线无效")
        self.base = (self.url[:-4] + "/api/v1/projects/" + quote(args.project, safe="")
                     + "/edit-timelines/" + quote(args.timeline, safe=""))
        self.variant = dict(narration=args.narration, subtitles=args.subtitles)
        self.args = args

    def inspect(self):
        a = self.args
        t = api(self.base, self.key)
        check(t["timeline"]["id"] == a.timeline and t["timeline"]["episode"] == a.episode
              and t["latest_revision"] == t["revision"] == a.revision, "时间线、分集或修订已变化")
        cut = api(self.base + "/final-cut?" + urlencode(self.variant), self.key)
        check(cut["timeline_id"] == a.timeline and cut["episode"] == a.episode
              and all(cut[k] == v for k, v in self.variant.items()), "Arc 返回了其他成片")
        return dict(instance=self.url, project=a.project, revision=a.revision, duration=t["duration"],
                    **{k: cut[k] for k in ("episode", "timeline_id", "version", "rendered_at",
                                           "status", "artifact_path", "narration", "subtitles")})

    def current(self):
        cut = self.inspect()
        check(cut["status"] == "current" and cut["version"] == self.args.version
              and self.args.version > 0, "成片缺失、已过期或版本不符，请重新 inspect")
        return cut

    def download(self, path):
        params = dict(version=self.args.version, **self.variant)
        ticket = api(self.base + "/download/token", self.key, encode(dict(kind="final_cut", **params)))
        params["download_token"] = ticket["download_token"]
        with request(self.base + "/final-cut/download?" + urlencode(params)) as r, path.open("xb") as out:
            check(r.status == 200 and r.headers.get_content_type() == "video/mp4", "未取得 MP4")
            shutil.copyfileobj(r, out)
            if r.headers.get("Content-Length"):
                check(out.tell() == int(r.headers["Content-Length"]), "成片下载不完整")


def probe(path):
    return json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "format=duration,format_name:stream=codec_type,codec_name",
        "-of", "json", str(path)], stderr=subprocess.DEVNULL))


class LocalCut:
    def __init__(self, path):
        self.path = Path(path).absolute()

    def current(self):
        return dict(source="local", path=str(self.path), digest=info(self.path),
                    duration=float(probe(self.path)["format"]["duration"]))

    def download(self, path):
        shutil.copyfile(self.path, path)


def prepare(source, args):
    cut = source.current()
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        temp = Path(tmp)
        video = temp / "final.mp4"
        source.download(video)
        data = probe(video)
        kinds = {s["codec_type"] for s in data["streams"]}
        duration = float(data["format"]["duration"])
        check("video" in kinds and "mp4" in data["format"]["format_name"]
              and duration > 0 and abs(duration - cut["duration"]) <= 0.5, "视频格式或时长异常")
        check("audio" in kinds or (args.silent and args.narration == "without_narration"), "缺少音轨")
        cover = None
        if args.cover:
            codec = probe(args.cover)["streams"][0]["codec_name"]
            check(codec in ("png", "mjpeg"), "封面须为 PNG 或 JPEG")
            cover = temp / ("cover.png" if codec == "png" else "cover.jpg")
            shutil.copyfile(args.cover, cover)
            check(cover.read_bytes().startswith(b"\x89PNG\r\n\x1a\n" if codec == "png" else b"\xff\xd8\xff"), "封面格式无效")
        elif args.second is not None:
            cover = temp / "cover.jpg"
            second = args.second
            check(0 <= second < duration, "封面时间超出成片")
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", str(second), "-i", str(video),
                            "-frames:v", "1", "-q:v", "2", str(cover)], check=True)
        check((cover is None or cover.stat().st_size > 0) and source.current() == cut, "取件过程中发生变化")
        manifest = dict(cut=cut, media=data, files={p.name: info(p) for p in (video, cover) if p})
        if cut.get("source") == "local":
            check(manifest["files"]["final.mp4"] == cut["digest"], "定稿复制时发生变化")
        identifier = hashlib.sha256(encode(manifest)).hexdigest()
        folder = ROOT / identifier
        if not folder.exists():
            (temp / "review.json").write_bytes(encode(manifest))
            temp.rename(folder)
        verify(folder, manifest)
        return dict(review=identifier, folder=str(folder), **manifest)


def verify(folder, manifest):
    check(read(folder / "review.json") == manifest, "取件记录已改变")
    for name, expected in manifest["files"].items():
        check(info(folder / name) == expected, "本地文件已变化，请重新取件")


def remote(key, expected):
    try:
        with request(COS + key) as r:
            check(r.status == 200 and fingerprint(r) == expected, "COS 文件与定稿不一致")
            return True
    except HTTPError as exc:
        if exc.code != 404:
            raise
        return False


def upload_spec(path):
    digest = hashlib.md5(usedforsecurity=False)
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return dict(name=path.name, size=path.stat().st_size, md5=base64.b64encode(digest.digest()).decode())


def check_destination(url):
    u = urlsplit(url)
    check(u.scheme == "https" and u.hostname and u.hostname.endswith(".myqcloud.com")
          and not u.username and not u.password and not u.fragment, "无效的 COS 上传地址")


def presign(token, review, folder, files):
    specs = [upload_spec(folder / name) for name in files]
    signed = api(TASKS + "/uploads/presign", token, encode(dict(review=review, files=specs)))["files"]
    check(set(signed) == set(files), "签名文件清单不符")
    for spec in specs:
        name = spec["name"]
        item = signed[name]
        check_destination(item["upload_url"])
        u = urlsplit(item["url"])
        check(item["url"].startswith(COS + "fabu/") and not u.query and not u.fragment
              and u.path.endswith("/" + name) and u.path == urlsplit(item["upload_url"]).path,
              "上传和下载地址不匹配")
        mime = {"final.mp4": "video/mp4", "cover.jpg": "image/jpeg", "cover.png": "image/png"}[name]
        check(item["headers"] == {"Content-Length": str(spec["size"]), "Content-MD5": spec["md5"],
                                  "Content-Type": mime}, "上传签名参数不匹配")
    return signed


def upload(folder, signed, files):
    for name, item in signed.items():
        key = item["url"][len(COS):]
        marker = folder / ("upload-" + hashlib.sha256(key.encode()).hexdigest())
        if marker.exists() and remote(key, files[name]):
            continue
        marker.touch(mode=0o600)
        with (folder / name).open("rb") as stream:
            req = Request(item["upload_url"], data=stream, headers=item["headers"], method="PUT")
            with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=1800) as response:
                check(response.status == 200, "COS 上传未确认")
        check(remote(key, files[name]), "COS 上传后未读到文件，暂不建单")


def visible(task_id):
    result = api(TASKS + "/client/tasks/visible", task_key(), encode({"task_ids": [task_id]}))
    return dict(task_id=task_id, visible=task_id in result["task_ids"], platform_result="unverified")


def submit(args):
    check(re.fullmatch("[a-f0-9]{64}", args.review), "取件编号无效")
    folder = ROOT / args.review
    manifest = read(folder / "review.json")
    check(hashlib.sha256(encode(manifest)).hexdigest() == args.review, "取件记录已改变")
    cut = manifest["cut"]
    source = (LocalCut(cut["path"]) if cut.get("source") == "local" else
              Arc(argparse.Namespace(**cut, timeline=cut["timeline_id"])))
    check(source.current() == cut, "定稿已变化")
    verify(folder, manifest)
    copy = read(args.copy)
    check(set(copy) == {"title", "description", "tags", "ai_generated", "commercial_content"}
          and all(type(copy[k]) is bool for k in ("ai_generated", "commercial_content"))
          and all(isinstance(copy[k], str) and len(copy[k]) <= limit for k, limit in
                  (("title", 240), ("description", 10000), ("tags", 10000)))
          and copy["title"].strip(), "请检查文案字段、长度和声明")
    token = task_key()
    files = manifest["files"]
    # Same movie and action share a durable submission guard, even after changing covers.
    job = ROOT / (files["final.mp4"]["sha256"] + "-" + args.action)
    job.mkdir(mode=0o700, exist_ok=True)
    task = job / "task.json"
    marker = job / "attempt.json"
    if marker.exists():
        return visible(read(task)["task_id"])
    signed = presign(token, args.review, folder, files)
    cover = next((name for name in files if name in ("cover.jpg", "cover.png")), None)
    payload = dict(content_type="video", end_mode=args.action, video_url=signed["final.mp4"]["url"],
                   image_urls=[], **copy)
    if cover:
        payload["cover_image_url"] = signed[cover]["url"]
    if not task.exists():
        with task.open("xb") as f:
            f.write(encode(dict(task_id="arc_" + uuid.uuid4().hex, **payload)))
    raw = task.read_bytes()
    saved = json.loads(raw)
    task_id = saved.pop("task_id")
    check(saved == payload, "同一成片已有不同任务记录，请先核查 " + task_id)
    upload(folder, signed, files)
    verify(folder, manifest)
    check(source.current() == cut, "上传期间定稿已变化，不建单")
    with marker.open("xb") as f:
        f.write(encode(dict(review=args.review, task_id=task_id, sha256=hashlib.sha256(raw).hexdigest())))
        f.flush()
        os.fsync(f.fileno())
    print("提交记录", task_id, job, file=sys.stderr, flush=True)
    receipt = api(TASKS + "/tasks", token, raw, 201)
    (job / "receipt.json").write_bytes(encode(receipt))
    check(receipt.get("task_id") == task_id and receipt.get("status") == "pending", "回执待核")
    return dict(task_id=task_id, status="pending", platform_result="unverified",
                video_url=payload["video_url"], cover_image_url=payload.get("cover_image_url"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    def cover_options(p):
        g = p.add_mutually_exclusive_group()
        g.add_argument("--cover", type=Path)
        g.add_argument("--second", type=float)
        p.add_argument("--silent", action="store_true")

    local = commands.add_parser("prepare-local", help="核验 Agent 本地定稿，不上传")
    local.add_argument("file", type=Path)
    local.set_defaults(narration="without_narration")
    cover_options(local)
    for action in ("inspect", "prepare"):
        p = commands.add_parser(action)
        p.add_argument("project")
        p.add_argument("episode", type=int)
        p.add_argument("timeline")
        p.add_argument("revision", type=int)
        p.add_argument("narration", choices=["with_narration", "without_narration"])
        p.add_argument("subtitles", choices=["burned_subtitles", "no_subtitles"])
        if action == "prepare":
            p.add_argument("version", type=int)
            cover_options(p)
    for action in ("draft", "publish"):
        p = commands.add_parser(action)
        p.add_argument("review")
        p.add_argument("copy", type=Path)
    commands.add_parser("status").add_argument("task_id")
    commands.add_parser("setup-key", help="验证并保存或更换系统凭据")
    commands.add_parser("check-key", help="验证发布 Key，不上传不建单")
    a = parser.parse_args()
    if a.action in ("setup-key", "check-key"):
        return configure_key(a.action == "setup-key")
    if a.action == "status":
        return visible(a.task_id)
    if a.action == "prepare-local":
        return prepare(LocalCut(a.file), a)
    if a.action == "inspect":
        return Arc(a).inspect()
    if a.action == "prepare":
        return prepare(Arc(a), a)
    return submit(a)


if __name__ == "__main__":
    os.umask(0o077)
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(encode(main()).decode())
    except Exception as e:
        # Never print download tickets, request headers or SDK error bodies.
        message = str(e) if type(e) is ValueError else type(e).__name__
        if isinstance(e, HTTPError):
            message = "HTTP " + str(e.code)
        if isinstance(e, FileNotFoundError):
            message += " " + str(e.filename)
        sys.exit(message + "。若已尝试建单，按原 ID 核查，不重投。")
