"""Open or create a production project and episode through Arc's official MCP."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def connect(settings):
    cfg = json.loads(Path(settings).read_text(encoding="utf-8"))
    url = cfg["mcp_url"]
    u = urlsplit(url)
    if not (u.scheme == "https" or (u.scheme == "http" and u.hostname in ("localhost","127.0.0.1","::1"))) or not u.path.endswith("/mcp"):
        raise ValueError("Arc 连接地址无效")
    headers = {"Authorization":"Bearer "+cfg["api_key"], "Content-Type":"application/json",
               "Accept":"application/json, text/event-stream"}
    opener = build_opener(NoRedirect())
    seq = 0

    def rpc(method, params):
        nonlocal seq
        seq += 1
        msg = dict(jsonrpc="2.0", method=method, params=params)
        if method != "notifications/initialized":
            msg["id"] = seq
        req = Request(url, json.dumps(msg).encode(), headers)
        with opener.open(req, timeout=600) as response:
            session = response.headers.get("Mcp-Session-Id")
            if session:
                headers["Mcp-Session-Id"] = session
            if "id" not in msg:
                return
            if response.headers.get_content_type() == "text/event-stream":
                for line in response:
                    if line.startswith(b"data:"):
                        reply = json.loads(line[5:])
                        if reply.get("id") == seq:
                            break
                else:
                    raise RuntimeError("未收到 MCP 回执，先回查")
            else:
                reply = json.load(response)
            if reply.get("id") != seq or "error" in reply:
                raise RuntimeError(f"{method} 回执异常，请回查")
            return reply["result"]

    rpc("initialize",dict(protocolVersion="2025-03-26",capabilities={},clientInfo=dict(name="arc-project",version="1")))
    rpc("notifications/initialized",{})

    def tool(name, /, **kwargs):
        r = rpc("tools/call",dict(name=name,arguments=kwargs))
        if r.get("isError"):
            raise RuntimeError(f"{name} 失败，请从官方 MCP 核查错误及写入状态")
        return r["structuredContent"] if "structuredContent" in r else json.loads(r["content"][0]["text"])
    return tool


def ensure(tool, name, title, episode_title, aspect, mode, generation, source=None):
    if not all(x.strip() for x in (name,title,episode_title,aspect)):
        raise ValueError("项目与分集参数不能为空")
    def context():
        return tool("get_project_context",project=name)["project_context"]["project"]
    projects = tool("list_projects")["projects"]
    actions = []
    if not any(p["name"] == name for p in projects):
        if any(p.get("title") == title for p in projects):
            raise ValueError("同标题项目已存在，请核对内部 name")
        tool("create_project",name=name,title=title,aspect_ratio=aspect,content_mode=mode,generation_mode=generation)
        actions.append("create_project")
    project = context()
    if any(project.get(k) != v for k,v in dict(title=title,aspect_ratio=aspect,content_mode=mode,generation_mode=generation).items()):
        raise ValueError("项目名称、画幅或模式不符，停止写入")
    def matches(data):
        return [e for e in data["episodes"] if e.get("title")==episode_title]
    episodes = matches(project)
    if not episodes:
        extras = dict(source_text=source,source_kind="screenplay") if source else {}
        tool("manage_episode",project=name,action="create",title=episode_title,**extras)
        actions.append("manage_episode")
        episodes = matches(context())
    if len(episodes)!=1:
        raise ValueError("无法唯一确定分集，先核对回执和集号")
    episode = episodes[0]
    if source:
        actual = tool("get_episode_source",project=name,episode_id=episode["episode"])["source"]["text"]
        if actual.strip() != source.strip():
            raise ValueError("分集原文不一致，请核对版本。未覆盖已有原文")
    return dict(project=name,episode=episode["episode"],title=episode_title,
                script_file=episode.get("script_file"),writes=actions,script_status="unchecked")


def verify(tool, name, episode, expected):
    """Compare the approved Arc items with the persisted episode, without writing."""
    if not isinstance(expected, list) or not expected:
        raise ValueError("需要本版完整的预期镜头列表")
    project = tool("get_project_context", project=name, section="project", detail="full")["project_context"]["project"]
    if not (project.get("style_template_id") or project.get("style_image")):
        for field in ("style", "style_description"):
            if not (project.get(field) or "").strip():
                raise ValueError(f"缺少项目级风格字段：{field}")
    matches = [e for e in project["episodes"] if e["episode"] == episode]
    if len(matches) != 1 or not matches[0].get("script_file"):
        raise ValueError("分集不存在或没有正式脚本路径")
    filename = Path(matches[0]["script_file"]).name
    result = tool("get_episode_script", project=name, script=filename)
    if not result.get("episode_script"):
        raise ValueError("未读到正式脚本，请核查原始回执和写入状态")
    data = result["episode_script"]
    script = data["script"]
    if script["episode"] != episode:
        raise ValueError("脚本集号不符")
    reference = project["generation_mode"] == "reference_video"
    kind = "unit" if reference else {"narration":"segment", "drama":"scene", "ad":"shot"}[project["content_mode"]]
    shots = script.get("video_units" if reference else kind+"s", [])
    if len(shots) != len(expected):
        raise ValueError(f"正式稿镜头数不符，预期 {len(expected)}，实际 {len(shots)}")
    ids = []
    for n, (shot, plan) in enumerate(zip(shots, expected), 1):
        key = shot.get(kind+"_id")
        if not key or key in ids:
            raise ValueError(f"第{n}镜编号缺失或重复")
        ids.append(key)
        if not isinstance(plan, dict) or not plan:
            raise ValueError(f"{key} 缺预期内容")
        required = ["text"] if reference else ["image_prompt", "video_prompt"]
        if kind == "segment":
            required.append("novel_text")
        for field in required:
            if not isinstance(plan.get(field), str) or not plan[field].strip():
                raise ValueError(f"{key} 缺 {field}")
        if type(plan.get("duration_seconds")) is not int or plan["duration_seconds"] <= 0:
            raise ValueError(f"{key} 缺有效时长")
        for field, value in plan.items():
            if shot.get(field) != value:
                raise ValueError(f"{key} 与本版设计不符：{field}")
        for field, table in [(f"characters_in_{kind}", "characters"), ("scenes","scenes"), ("props","props")]:
            for asset in shot.get(field, []):
                if asset.split("/",1)[0] not in project.get(table, {}):
                    raise ValueError(f"{key} 未登记资产：{asset}")
    return dict(project=name, episode=episode, revision=data["revision"], ids=ids, style=project.get("style"),
                seconds=sum(x["duration_seconds"] for x in shots), script_status="verified")


if __name__ == "__main__":
    import sys
    if sys.argv[1:2] == ["verify"]:
        parser = argparse.ArgumentParser(description="只读核对正式脚本，标准输入为本版完整 items 数组")
        parser.add_argument("--settings", default=".arcreel/settings.json")
        parser.add_argument("--name", required=True)
        parser.add_argument("--episode", type=int, required=True)
        args = parser.parse_args(sys.argv[2:])
        items = json.load(sys.stdin)
        print(json.dumps(verify(connect(args.settings), args.name, args.episode, items), ensure_ascii=False))
        sys.exit(0)

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--settings",default=".arcreel/settings.json")
    for key in ("name","title","episode-title","aspect"):
        parser.add_argument("--"+key,required=True)
    parser.add_argument("--mode",choices=["narration","drama","ad"],required=True)
    parser.add_argument("--generation",choices=["storyboard","reference_video"],required=True)
    parser.add_argument("--source",type=Path)
    a=parser.parse_args()
    result=ensure(connect(a.settings),a.name,a.title,a.episode_title,a.aspect,a.mode,a.generation,
                  a.source.read_text(encoding="utf-8") if a.source else None)
    print(json.dumps(result,ensure_ascii=False))
