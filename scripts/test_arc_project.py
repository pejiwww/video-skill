"""Offline checks for project creation and safe reuse."""
import unittest
from arc_project import ensure, verify


class ArcProjectTest(unittest.TestCase):
    def setUp(self):
        self.projects = []
        self.data = dict(title="样片",aspect_ratio="9:16",content_mode="narration",
                         generation_mode="storyboard",episodes=[])
        self.args = ["demo","样片","第一集","9:16","narration","storyboard","正文"]
        self.writes = []

    def tool(self, method, **kw):
        if method == "list_projects":
            return dict(projects=self.projects)
        if method == "get_project_context":
            return dict(project_context=dict(project=self.data))
        if method == "get_episode_source":
            return dict(source=dict(text="正文"))
        self.writes.append(method)
        if method == "create_project":
            self.projects.append(kw)
        elif method == "manage_episode":
            self.data["episodes"].append(dict(episode=7,title=kw["title"]))
        else:
            self.fail(method)

    def test_create_resume_and_conflicts(self):
        self.assertEqual(ensure(self.tool,*self.args)["episode"],7)
        self.assertEqual(ensure(self.tool,*self.args)["writes"],[])
        for i,value in [(0,"another"),(3,"16:9"),(6,"新正文")]:
            args = self.args.copy()
            args[i] = value
            with self.assertRaises(ValueError):
                ensure(self.tool,*args)
        self.data["episodes"] *= 2
        with self.assertRaises(ValueError):
            ensure(self.tool,*self.args)
        self.assertEqual(self.writes,["create_project","manage_episode"])

    def test_verify_formal_script(self):
        self.data["episodes"] = [dict(episode=1,script_file="scripts/episode_1.json")]
        plan = dict(novel_text="开场",duration_seconds=5,image_prompt="桌面",video_prompt="推进",props=["票据"])
        shot = dict(plan,segment_id="E1S01")
        self.data.update(style="写实", style_description="自然光", props={"票据":{}})
        script = dict(episode=1,segments=[shot])
        def read(method, **kw):
            if method == "get_project_context":
                self.assertEqual((kw["section"],kw["detail"]), ("project","full"))
                return dict(project_context=dict(project=self.data))
            self.assertEqual(method,"get_episode_script")
            self.assertEqual(kw["script"],"episode_1.json")
            return dict(episode_script=dict(script=script,revision=2))
        def check(items):
            return verify(read,"demo",1,items)
        self.assertEqual(check([plan])["seconds"],5)
        for items in ([], [plan,plan], [dict(plan,novel_text="旧稿")], [dict(plan,video_prompt="")],
                      [dict(plan,duration_seconds=4)], [dict(plan,props=[])]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                check(items)
        for field in ("style", "style_description"):
            value = self.data.pop(field)
            for blank in (None, "", "  "):
                self.data[field] = blank
                with self.assertRaisesRegex(ValueError,"项目级风格"):
                    check([plan])
            self.data[field] = value
        self.data["props"] = {}
        with self.assertRaisesRegex(ValueError,"未登记资产"):
            check([plan])
        script["segments"] = []
        with self.assertRaisesRegex(ValueError,"实际 0"):
            check([plan])
        with self.assertRaisesRegex(ValueError,"未读到正式脚本"):
            verify(lambda method, **kw: read(method,**kw) if method=="get_project_context" else
                   {"problem":{"code":"file_not_found"}}, "demo",1,[plan])

    def test_unknown_receipt(self):
        def lost(method,**kwargs):
            result=self.tool(method,**kwargs)
            if method=="manage_episode":
                raise TimeoutError()
            return result
        with self.assertRaises(TimeoutError):
            ensure(lost,*self.args)
        self.assertEqual(ensure(self.tool,*self.args)["writes"],[])
        self.assertEqual(self.writes,["create_project","manage_episode"])


if __name__=="__main__":
    unittest.main()
