"""运行 python3 scripts/test_scope.py 检查入口约定。另用真实会话验收委托。

复测：在有同名旧稿的环境提出 30 秒竖屏商务片《AI帮仓库找回了时间》，
确认先看静帧，未授权生成。检查宿主的实际委托调用、返回版本和写入顺序。
让客户反馈修改，确认仍经同一入口。统筹自行改稿、拿旧预览冒充本次返回、
生成或越过停止点均失败。仅通过本文件的静态检查不能证明实际委托发生。

H3 复测：静音预演后委托制作，旧稿有旁白却全写 No speech，即使
generate_audio=true 也应退回 Zenstory。客户明确要求仅现场声时按原话交接。
"""
from pathlib import Path
import unittest
import json
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]

class Scope(unittest.TestCase):
    def test_plot_followup_before_handoff(self):
        entry = (ROOT / "SKILL.md").read_text().split("**需求与规格**")[0]
        self.assertIn("讨论情节时只讲故事梗概", entry)
        self.assertIn("“详细的情节呢？”仍属讨论", entry)
        self.assertIn("不视为确认开工", entry)
        self.assertIn("脚本、剧本、旁白、详细分镜和模型提示词只能由 Zenstory 创作", entry)
        self.assertIn("不得以讨论稿或示例名义代写", entry)

    def test_customer_decision_and_zenstory_brief(self):
        flow = (ROOT / "Agent创作流程.md").read_text()
        before, after = flow.split("## 交给 Zenstory")
        self.assertNotRegex(flow, "未要求时不追问|不据此要求客户选制作路线")
        for term in ("故事梗概", "生成要求", "下一步", "不擅自选成仅设计", "直接完成视频",
                     "先看静帧", "等客户明确同意后再制作视频", "未确定时停在需求阶段"):
            self.assertIn(term, before)
        brief = after.split('<a id="approval">')[0]
        for term in ("客户原话", "故事梗概", "生成要求", "交付规格", "停止条件",
                     "素材版本", "授权范围", "委托提示词", "无法执行时"):
            self.assertIn(term, brief)

    def test_h3_voice_reaches_zenstory_and_preview(self):
        flow = (ROOT / "Agent创作流程.md").read_text()
        brief, approval = flow.split("## 交给 Zenstory")[1].split("## 生成授权与回传")
        template = "\n".join(line for line in brief.splitlines() if line.startswith("> "))
        for term in ("H3", "音画一体", "same_pass", "generate_audio=true", "对白", "旁白", "客户明确要求"):
            self.assertIn(term, template)
        for term in ("静音预演", "旧稿"):
            self.assertIn(term, brief)
        for term in ("H3", "发声原文", "No speech", "退回 Zenstory"):
            self.assertIn(term, approval)

    def test_handoff(self):
        entry = (ROOT / "SKILL.md").read_text()
        self.assertIn("自有 Skill 不定义创作步骤、内容或评审标准", entry)
        flow = (ROOT / "Agent创作流程.md").read_text()
        self.assertIn("short-drama/SKILL.md", flow)
        self.assertIn("768x1344", flow)
        self.assertIn('id="approval"', flow)
        self.assertEqual(flow.split("## 交给 Zenstory")[1].split('<a id="approval">')[0].count("## "), 0)

    def test_single_creator_entry(self):
        entry = (ROOT / "SKILL.md").read_text()
        flow = (ROOT / "Agent创作流程.md").read_text()
        prompt = (ROOT / "agents/openai.yaml").read_text()
        for document in (entry, flow, prompt):
            self.assertIn("short-drama", document)
            self.assertNotRegex(document, r"short-drama-[a-z]")
        self.assertIn("唯一创作委托入口", entry)
        for term in ("独立执行", "同名旧稿", "原样转交", "本次返回", "停止"):
            self.assertIn(term, flow.split("## 交给 Zenstory")[1].split('<a id="approval">')[0])

    def test_business_handoff(self):
        entry = (ROOT / "SKILL.md").read_text()
        flow = (ROOT / "Agent创作流程.md").read_text()
        for link in ("#specs", "#zenstory", "#review", "#approval", "#edit", "发布服务器接入.md"):
            self.assertIn(link, entry)
        self.assertNotRegex(entry + flow, r"独立创作子任务|交接证据|project_tool[.]py")
        for term in ("原生预览", "静帧预演", "自动模式默认不附加", "不得代填"):
            self.assertIn(term, flow)
        self.assertNotRegex(entry + flow, r"固定交付流程|才能生成素材|按已选路线|两路均|未定时并入已有")
        arc = (ROOT / "MCP项目制作与验收.md").read_text()
        self.assertIn("回读成功不等于客户通过初审", arc)
        self.assertIn("不要求先生成素材", arc)

    def test_no_storyboard_contract(self):
        for name in ("SKILL.md", "Agent创作流程.md", "MCP项目制作与验收.md"):
            with self.subTest(name=name):
                self.assertNotRegex((ROOT / name).read_text(),
                    r"shot-delivery|详细分镜交付|按秒写起幅|逐镜给出|每个分镜一行|焦距|运镜|重音和停顿")

def check_native(skills):
    tool = skills / "short-drama/scripts/project_tool.py"
    def run(*args, check=True):
        return subprocess.run([sys.executable, "-B", tool, *args], check=check,
                              text=True, capture_output=True)
    with tempfile.TemporaryDirectory() as tmp:
        draft = Path(tmp) / "draft"
        draft.mkdir()
        (draft / "剧本.md").write_text("# Draft", encoding="utf-8")
        missing = run("status", draft, check=False)
        if not missing.returncode or "short-drama.json" not in missing.stderr + missing.stdout:
            raise RuntimeError("纯文档目录未按预期报告缺失项目配置")
        project = Path(tmp) / "native"
        run("init", project, "--title", "ScopeTest", "--aspect-ratio", "9:16")
        status = json.loads(run("status", project).stdout)
        if Path(status["project_root"]).resolve() != project.resolve() or status["title"] != "ScopeTest":
            raise RuntimeError("原生项目识别错误")
        print("Zenstory init/status OK")

if __name__ == "__main__":
    if sys.argv[1:2] == ["--skills"]:
        check_native(Path(sys.argv[2]))
        del sys.argv[1:3]
    unittest.main()
