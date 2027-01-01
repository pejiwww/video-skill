"""Offline Zenstory protocol regression. Only synthetic jobs and mocked transport."""
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import h3_adapter as h

CFG = {"video":dict(url="https://offline.invalid/v1",model=h.MODEL,api_key="mock")}
ROLES = h.IMAGES + ["reference_image"]*2


def fake_adapter(mode, trace, signature):
    log = Path(trace)
    def record(s):
        with log.open("a") as f:
            f.write(s+"\n")
    def post(req, **kwargs):
        body=json.loads(req.data)
        assert body["generate_audio"] is True
        assert [i["role"] for i in body["content"][1:]] == ROLES
        assert body["content"][0]["text"]=="Test prompt"
        assert all(i["image_url"]["url"].startswith("data:image/") for i in body["content"][1:])
        record("submit")
        return BytesIO(b'{"id":"mock-job"}')
    def status(url, token):
        assert url.endswith("/mock-job")
        record("query")
        if mode=="interrupt":
            raise TimeoutError
        return dict(status="succeeded")
    with patch.object(h.media,"bindings",return_value=CFG), patch.object(h.media,"api",status), \
         patch.object(h.media,"request",return_value=BytesIO(Path(trace+".mp4").read_bytes())), \
         patch.object(h.media,"build_opener") as net, patch("socket.socket.connect",side_effect=AssertionError):
        net.return_value.open.side_effect=post
        sys.exit(h.serve(signature))


class Integration(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name).resolve()
        self.info=h.setup(SKILLS, CFG, self.folder)
        self.conf=Path(self.info["adapter_config"])
        self.cfg=json.loads(self.conf.read_bytes())
        self.spec=self.cfg["adapters"][h.ADAPTER]
        self.project=self.folder/"project"
        self.project.mkdir()
        (self.project/"short-drama.json").write_text("{}")
        self.trace=self.folder/"trace"
        self.job=self.folder/"job.json"

    def test_card(self):
        self.assertEqual(self.spec["reference_roles"],h.IMAGES)
        self.assertFalse(self.spec["audio_capable"])
        self.assertNotIn("mock",self.conf.read_text())
        card=Path(self.info["card"]).read_text(encoding="utf8")
        self.assertIn("人物、场景",card)
        self.assertNotIn("搭配多张设定图",card)
        self.assertNotIn("禁用 `first_frame`",card)
        self.assertIn("### 对白说话人绑定",card)
        v2=h.setup(SKILLS,dict(video=dict(CFG["video"],url="https://offline.invalid/v2")),self.folder)
        self.assertIn("reference_audio",json.loads(Path(v2["adapter_config"]).read_bytes())["adapters"][h.ADAPTER]["reference_roles"])
        with self.assertRaises(ValueError):
            h.runtime_card(self.conf,True)

    def invoke(self,verb,*params,ok=True):
        cmd=[sys.executable,"-B",self.info["production_tool"],verb,str(self.project),*params]
        r=subprocess.run(cmd,capture_output=True,timeout=30)
        if bool(r.returncode)==ok:
            self.fail((r.stdout+r.stderr).decode(errors="replace")[:850])
        if ok:
            return json.loads(r.stdout)

    def sample(self):
        png=subprocess.check_output(["ffmpeg","-loglevel","error","-f","lavfi","-i","color=size=320x320","-frames:v","1","-f","image2pipe","-c:v","png","pipe:1"])
        subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i","color=size=320x320","-frames:v","1","-c:v","mpeg4",str(self.trace)+".mp4"],check=True)
        refs=[]
        for i,purpose in enumerate(["起始帧","结束帧","场景","主体","主体"],1):
            (self.project/f"{i}.png").write_bytes(png)
            refs.append(f"REF-{i}（顺序：{i}）·{i}.png《图片{i}》（用途：{purpose}；控制：位置；不得控制：动作）")
        src="剧集/EP001/视频提示词.md"
        self.source=self.project/src
        self.source.parent.mkdir(parents=True)
        self.source.write_text("## MOTION-EP001-001\n- 时长：5秒\n- 输入参考图："+"；".join(refs)+"\n\n### 可复制提示词\n\n> Test prompt\n",encoding="utf8")
        job=dict(job_id="demo",adapter=h.ADAPTER,modality="video",outputs=["production/test.mp4"],
                 source=src,source_entry="MOTION-EP001-001",
                 parameters=dict(model=h.MODEL,resolution="768P",duration=5,ratio="9:16",generate_audio=True,prompt_language="en"))
        self.job.write_bytes(h.encode(job))
        return self.invoke("prepare","--job",str(self.job))

    def transport(self,mode):
        cmd=self.spec["command"]
        self.spec["command"]=[sys.executable,"-B",str(Path(__file__).resolve()),"--fake",mode,str(self.trace),cmd[-1]]
        self.conf.write_bytes(h.encode(self.cfg))
        return ["--job-id","demo","--adapter-config",str(self.conf)]

    def test_run(self):
        preview=self.sample()
        args=self.transport("ok")
        self.invoke("run",*args,ok=False)
        self.assertFalse(self.trace.exists())
        self.invoke("confirm","--job-id","demo","--confirmation",preview["confirmation"])
        self.invoke("run",*args)
        self.assertEqual((self.project/"production/test.mp4").read_bytes(),Path(str(self.trace)+".mp4").read_bytes())
        self.invoke("run",*args,ok=False)
        self.assertEqual(self.trace.read_text().count("submit"),1)

    def test_batch(self):
        self.sample()
        second=self.folder/"next.json"
        second.write_bytes(h.encode(dict(json.loads(self.job.read_bytes()), job_id="next", outputs=["production/next.mp4"])))
        batch=self.invoke("prepare-batch","--jobs",str(self.job),str(second))
        self.assertEqual(batch["job_count"],2)
        self.transport("ok")
        bid=["--batch-id",batch["batch_id"]]
        self.invoke("confirm-batch",*bid,"--confirmation",batch["confirmation"])
        for _ in range(2):
            self.invoke("run-batch",*bid,"--adapter-config",str(self.conf))
        self.assertEqual(self.trace.read_text().count("submit"),2)
        self.assertTrue((self.project/"production/next.mp4").is_file())

    def test_gateway_variants(self):
        self.sample()
        job=dict(json.loads(self.job.read_bytes()),project_root=str(self.project),output_root=str(self.folder),
                 handle_path=str(self.folder/"handle"),prompt="Test",run_id="demo")
        job["parameters"]["generate_audio"]=False
        job["reference_bindings"]=[dict(role=r,order=n,path=f"{n}.png") for n,r in enumerate(ROLES,1)]
        job["references"]=[i["path"] for i in job["reference_bindings"]]
        for version in ("v1","v2"):
            cfg=dict(video=dict(CFG["video"],url="https://offline.invalid/"+version))
            signature=h.identity(cfg)[1]
            job["handle_path"]=str(self.folder/version)
            reply=b'{"id":"test-id"}' if version=="v1" else b'{"task_id":"test-id"}'
            task=dict(status="succeeded",content={"url":"https://offline.invalid/result"})
            with patch.object(h.media,"bindings",return_value=cfg), patch.object(h.media,"build_opener") as net, \
                 patch.object(h.media,"api",return_value=task if version=="v1" else dict(task=task)), \
                 patch.object(h.media,"request",return_value=BytesIO(b"mock")):
                net.return_value.open.return_value=BytesIO(reply)
                out=self.folder/("result-"+version)
                out.mkdir()
                result=h.execute(dict(job,output_root=str(out)),signature,{})
                req=net.return_value.open.call_args.args[0]
                self.assertEqual(net.return_value.open.call_count,1)
                self.assertTrue(req.full_url.endswith("/videos" if version=="v1" else "/video_generation"))
                self.assertFalse(json.loads(req.data)["generate_audio"])
                self.assertEqual(result["provider_job_id"],"test-id")
                self.assertEqual(json.loads(Path(job["handle_path"]).read_bytes())["provider_job_id"],"test-id")

    def test_binding_and_mismatch(self):
        self.sample()
        job=dict(json.loads(self.job.read_bytes()),project_root=str(self.project),output_root=str(self.folder),
                 handle_path=str(self.folder/"handle"),prompt="Test",run_id="demo")
        with patch.object(h.media,"bindings",return_value=CFG), patch.object(h.media,"build_opener") as net:
            with self.assertRaisesRegex(ValueError,"binding changed"):
                h.execute(job,"wrong",{})
            for key,value in (("duration",16),("resolution","2K"),("context_ir_enabled",True),("unsupported",True)):
                params=dict(job["parameters"])
                params[key]=value
                with self.assertRaises(ValueError):
                    h.execute(dict(job,parameters=params),self.spec["command"][-1],{})
            net.assert_not_called()
        with self.assertRaises(ValueError):
            h.request_body(dict(job,references=["missing.png"]))

    def test_collect(self):
        preview=self.sample()
        self.invoke("confirm","--job-id","demo","--confirmation",preview["confirmation"])
        self.invoke("run",*self.transport("interrupt"),ok=False)
        self.assertEqual(self.trace.read_text(),"submit\nquery\n")
        self.invoke("collect",*self.transport("ok"))
        self.assertEqual(self.trace.read_text().count("submit"),1)
        self.assertTrue((self.project/"production/test.mp4").exists())

    def test_changed_source(self):
        preview=self.sample()
        self.invoke("confirm","--job-id","demo","--confirmation",preview["confirmation"])
        self.source.write_text(self.source.read_text(encoding="utf8").replace("Test prompt","Changed"),encoding="utf8")
        self.invoke("run",*self.transport("ok"),ok=False)
        self.assertFalse(self.trace.exists())


if __name__=="__main__":
    if sys.argv[1]=="--fake":
        fake_adapter(*sys.argv[2:])
    SKILLS=Path(sys.argv.pop(1)).resolve()
    unittest.main()
