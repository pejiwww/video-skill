"""Offline contract checks. No credentials, network or paid calls."""
import unittest
from unittest.mock import patch, Mock
import tempfile
from types import SimpleNamespace
from io import BytesIO
from media_api import *


class Contract(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "private" / "models.json"
        target = patch("media_api.MODEL_FILE", self.path)
        target.start()
        self.addCleanup(target.stop)

    def test_bound_image(self):
        path = self.path.parent.parent / "image.json"
        target = path.with_suffix(".png")
        args = SimpleNamespace(action="preview",kind="image",file=path,output=target,uuid=str(uuid.uuid4()))
        binding = dict(model="gpt-6-luna",url="https://example.invalid/codex-image",api_key="mock")
        png = subprocess.check_output(["ffmpeg","-v","error","-f","lavfi","-i","color=red:s=128x96",
                                       "-frames:v","1","-f","image2pipe","-c:v","png","pipe:1"])
        uri = "data:image/png;base64," + base64.b64encode(png).decode()
        with patch("media_api.bindings",return_value={"image":binding}), patch("media_api.build_opener") as factory:
            path.write_bytes(encode(dict(prompt="树",size="72x128",images=["ref"])))
            with self.assertRaisesRegex(ValueError,"参考"):
                run(args)
            path.write_bytes(encode(dict(prompt="树",size="72x128")))
            ref = path.with_name("person.png")
            ref.write_bytes(png)
            path.write_bytes(encode(dict(prompt="换场景",size="72x128",references=[dict(_file=ref.name,purpose="人物")])) )
            preview = run(args)
            self.assertEqual(preview["reference_usage"]["images"],1)
            wire = json.loads(gateway_body("/responses",binding["model"],path)[0])["input"][0]["content"]
            self.assertEqual(wire[0]["image_url"],uri)
            self.assertEqual(wire[1]["text"], "换场景\n输出画面尺寸 72x128 像素。\n参考图1：人物")
            path.write_bytes(encode(dict(prompt="树",size="72x128")))
            self.assertNotEqual(preview["review"],run(args)["review"])
            args.review = run(args)["review"]
            args.action = "submit"
            network = factory.return_value.open
            network.return_value = BytesIO(encode(dict(status="completed",output=[dict(content=[dict(text=uri)])])))
            result = run(args)
            self.assertEqual(network.call_args.args[0].full_url,"https://example.invalid/codex-image/v1/responses")
            self.assertEqual(Path(result["original"]).read_bytes(),png)
            self.assertEqual(target.read_bytes()[16:24],bytes.fromhex("0000004800000080"))
            with self.assertRaisesRegex(ValueError,"已存在"):
                run(args)
            network.assert_called_once()
            binding.update(model="image-model",url="https://example.invalid/v2")
            args.action,args.task,args.output = "download","mock",path.with_name("v2.png")
            path.write_bytes(encode(dict(prompt="树",size="768x1344",output_format="png")))
            task = dict(status="succeeded",content=dict(url="https://example.invalid/file"))
            with patch("media_api.api",return_value={"task":task}), patch("media_api.request",return_value=BytesIO(png)):
                result = run(args)
            self.assertEqual(Path(result["original"]).read_bytes(),png)
            self.assertEqual(args.output.read_bytes()[16:24],bytes.fromhex("0000030000000540"))

    def test_bound_video(self):
        path = self.path.parent.parent / "video.json"
        args = SimpleNamespace(action="preview",kind="video",file=path,uuid=str(uuid.uuid4()))
        binding = dict(model="MiniMax-H3",url="https://example.invalid/v1/videos",api_key="mock")
        payload = dict(prompt="树",resolution="768P",duration=4)
        with patch("media_api.bindings",return_value={"video":binding}), patch("media_api.build_opener") as factory:
            for extra in (dict(ratio="wrong"),dict(content=[]),dict(duration=16)):
                path.write_bytes(encode({**payload,**extra}))
                with self.assertRaises(ValueError):
                    run(args)
            path.write_bytes(encode(payload))
            args.review = run(args)["review"]
            args.action = "submit"
            network = factory.return_value.open
            network.return_value = BytesIO(b'{"id":"mock","status":"processing"}')
            self.assertEqual(run(args)["task_id"],"mock")
            self.assertEqual(network.call_args.args[0].full_url,binding["url"])
            args.action,args.task,args.output = "download","mock",path.with_suffix(".mp4")
            with patch("media_api.api",return_value={"status":"succeeded"}) as query, patch("media_api.request",return_value=BytesIO(b"mock")) as fetch:
                run(args)
                query.assert_called_once_with(binding["url"]+"/mock","mock")
                fetch.assert_called_once_with(binding["url"]+"/mock/content","mock")

    def test_storyboard_preserves_inputs_across_bindings(self):
        path = self.path.parent.parent / "storyboard.json"
        roles = ["first_frame", "last_frame"] + ["reference_image"] * 3
        content = [dict(type="text", text="俯身举手")] + [
            dict(type="image_url", role=r, image_url={"url":"https://example.invalid/"+r}) for r in roles]
        path.write_bytes(encode(dict(content=content, ratio="9:16", duration=8, resolution="768P", generate_audio=True)))
        args = SimpleNamespace(action="preview", kind="video", file=path)
        binding = dict(model="MiniMax-H3", url="https://example.invalid/v1", api_key="mock")
        with patch("media_api.bindings", return_value={"video":binding}), patch("media_api.build_opener") as net:
            result = run(args)
            self.assertEqual(result["endpoint"],"https://example.invalid/v1/videos")
            self.assertEqual(result["roles"], ["text"]+roles)
            self.assertEqual(result["settings"]["ratio"], "9:16")
            self.assertEqual(result["reference_usage"]["images"], 5)
            self.assertTrue(result["settings"]["generate_audio"])
            original = path.read_bytes()
            path.write_bytes(encode(dict(json.loads(original), generate_audio=False)))
            args.action, args.review = "submit", result["review"]
            with self.assertRaisesRegex(ValueError, "重新预览"):
                run(args)
            net.assert_not_called()
            path.write_bytes(original)
            args.action, args.uuid, args.review = "submit", str(uuid.uuid4()), result["review"]
            net.return_value.open.return_value = BytesIO(b'{"id":"job"}')
            self.assertEqual(run(args)["task_id"], "job")
            request_sent = net.return_value.open.call_args.args[0]
            self.assertEqual(request_sent.full_url, result["endpoint"])
            self.assertEqual(json.loads(request_sent.data), dict(json.loads(path.read_bytes()), model="MiniMax-H3"))
            self.assertEqual(request_sent.get_header("User-agent"), "ArcReel-Video/1.0")
            binding["url"] = "https://example.invalid/v2"
            args.action = "preview"
            ready = run(args)
            self.assertIn("review", ready)
            self.assertEqual(ready["roles"], result["roles"])
            self.assertEqual(ready["settings"], result["settings"])

    def test_reference_limits(self):
        def refs(role, *seconds):
            return [{"role": role, "_duration_seconds": n} for n in seconds]
        items = refs("reference_audio", 5, 5, 5) + refs("reference_video", 15)
        usage = reference_usage(items, True)
        self.assertEqual(usage["reference_audio"]["known_seconds"], 15)
        self.assertTrue(all("_duration_seconds" not in x for x in items))
        for role in ("reference_audio", "reference_video"):
            for values in ((6,6,6), (2,2,2,2), (1.99,), (16,), (None,)):
                with self.assertRaises(ValueError):
                    reference_usage(refs(role, *values), True)
            self.assertEqual(reference_usage(refs(role, None))[role]["missing_durations"], 1)
        image = {"type":"image_url"}
        self.assertEqual(reference_usage([image]*9)["images"], 9)
        with self.assertRaises(ValueError):
            reference_usage([image]*10)

    def test_image_and_video_limits(self):
        path = self.path.parent.parent / "req.json"
        for bad in ({"size":"300x300"}, {"images":[{}]*4}, {"enhance_prompt":"false"},
                    {"output_compression":101}, {"images":[{"image_url":{"url":"https://example.org"}}]}):
            path.write_bytes(encode(dict(prompt="图", **bad)))
            with self.assertRaises(ValueError):
                body_for("image","img",path)
        for bad in ({"duration":16},{"ratio":"adaptive"},{"ratio":"4:5"},{"resolution":"4K"},
                    {"generate_audio":"false"},{"content":[{"type":"video_url","role":"reference_image"}]}):
            payload = dict(resolution="2K",duration=15,ratio="16:9",content=[dict(type="text",text="镜头")])
            payload.update(bad)
            path.write_bytes(encode(payload))
            with self.assertRaises(ValueError):
                body_for("video","vid",path)

    def test_local_images_and_frames(self):
        folder = self.path.parent.parent
        image = folder / "scene.png"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=gray:s=320x320",
                        "-frames:v","1",str(image)], check=True)
        path = folder / "req.json"
        path.write_bytes(encode(dict(prompt="scene",images=[{"_file":"scene.png"}]*3)))
        self.assertEqual(len(json.loads(body_for("image","m",path))["images"]), 3)
        for n in (7,8):
            refs = [dict(type="image_url",role=r,_file="scene.png") for r in
                    ["first_frame","last_frame"]+["reference_image"]*n]
            path.write_bytes(encode(dict(content=[dict(type="text",text="scene")]+refs,
                                          ratio="adaptive",duration=5,resolution="768P")))
            if n==7:
                self.assertEqual(len(json.loads(body_for("video","m",path))["content"]),10)
            else:
                with self.assertRaises(ValueError):
                    body_for("video","m",path)

    def test_local_audio(self):
        import wave
        folder = self.path.parent.parent
        with wave.open(str(folder / "voice.wav"),"wb") as f:
            f.setparams((1,2,8000,0,"NONE",""))
            f.writeframes(bytes(32000))
        item = dict(type="audio_url",role="reference_audio",_file="voice.wav")
        payload = dict(content=[dict(type="text",text="测试"),item],resolution="768P",duration=6,ratio="9:16")
        path = folder / "job.json"
        path.write_bytes(encode(payload))
        summary = {}
        data = body_for("video","model",path,preview=summary)
        self.assertEqual(summary["reference_audio"]["known_seconds"],2)
        self.assertNotIn(b"voice.wav",data)
        self.assertNotIn(b"_duration_seconds",data)
        self.assertEqual(body_for("video","model",path),data)

    def test_config_and_native_request(self):
        nonce = bytes(range(12))
        config = {k: dict(url="https://example.invalid/v2/"+k+"_generation",
                          model=k+"-model", api_key=k+"-token") for k in ("image","video")}
        key = HKDF(algorithm=hashes.SHA256(), length=32, salt=nonce,
                   info=b"multi-send/model-config/v1").derive(b"test")
        envelope = dict(nonce=base64.b64encode(nonce),
                        data=base64.b64encode(AESGCM(key).encrypt(nonce, encode(config), None)))
        with patch("media_api.task_key",return_value="test"), patch("media_api.api",return_value=envelope) as get:
            self.assertEqual(bindings(),config)
            self.assertEqual(json.loads(self.path.read_bytes()), config)
            if os.name == "posix":
                self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(bindings(refresh=False), config)
            get.assert_called_once_with(TASKS+"/model-config","test",b"{}")
            with patch("media_api.task_key", return_value="other"):
                with self.assertRaises(ConfigError):
                    bindings()
            get.return_value = dict(envelope, data=base64.b64encode(b"damaged"))
            with self.assertRaises(ConfigError):
                bindings()
            self.assertEqual(json.loads(self.path.read_bytes()), config)
            for code in (401, 403):
                save_models({"video":config["video"]})
                self.assertNotIn("image", json.loads(self.path.read_bytes()))
                get.side_effect = HTTPError(TASKS, code, "hidden", {}, None)
                with self.assertRaisesRegex(ConfigError, str(code)):
                    bindings()
                self.assertFalse(self.path.exists())
        with patch("media_api.bindings", return_value={"video":config["video"]}):
            self.assertEqual(run(SimpleNamespace(action="check")), {"image":None,"video":"video-model"})
        with tempfile.TemporaryDirectory() as directory, patch("media_api.bindings",return_value=config):
            path = Path(directory)/"request.json"
            payload = dict(duration=6,resolution="1080p",ratio="9:16",generate_audio=False,
                           content=[dict(type="text",text="开门")]+[
                               dict(type="image_url",role=r,image_url={"url":"https://example.invalid/"+r})
                               for r in ["first_frame","last_frame","reference_image"]])
            path.write_bytes(encode(payload))
            args = SimpleNamespace(file=path,kind="video",action="submit",uuid=str(uuid.uuid4()))
            args.action = "preview"
            args.review = run(args)["review"]
            args.action = "submit"
            with patch("media_api.build_opener") as network:
                path.write_bytes(encode(dict(payload, duration=8)))
                with self.assertRaisesRegex(ValueError, "重新预览"):
                    run(args)
                network.assert_not_called()
                path.write_bytes(encode(payload))
            opener = Mock()
            opener.open.return_value = BytesIO(b'{"task_id":"mock-1"}')
            with patch("media_api.build_opener",return_value=opener):
                self.assertEqual(run(args),{"task_id":"mock-1"})
            req = opener.open.call_args.args[0]
            self.assertEqual(req.full_url,config["video"]["url"])
            self.assertEqual(req.get_header("Authorization"),"Bearer video-token")
            self.assertEqual(json.loads(req.data),dict(payload,model="video-model"))
            payload["content"].append(dict(type="audio_url",role="reference_audio"))
            path.write_bytes(encode(payload))
            with self.assertRaises(ValueError):
                body_for("video","video-model",path)
            path.write_bytes(encode({"prompt":"肖像"}))
            args.kind,args.action="image","preview"
            self.assertEqual(run(args)["model"],"image-model")
            args.task,args.output,args.action="mock-2",Path(directory)/"asset.png","download"
            with patch("media_api.api",return_value={"task":{"status":"succeeded","content":{"url":"https://example.invalid/file"}}}), patch("media_api.request",return_value=BytesIO(b"fixture")):
                self.assertEqual(run(args)["bytes"],7)


if __name__ == "__main__":
    unittest.main()
