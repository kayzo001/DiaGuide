"""Headless Streamlit UI regression checks."""
import unittest
from unittest.mock import patch,Mock
from streamlit.testing.v1 import AppTest
from diaguide import config


class StreamlitFlow(unittest.TestCase):
    def test_chat_alert_and_playback(self):
        app=AppTest.from_file(str(config.ROOT/"ui/app.py"),default_timeout=30)
        response=Mock(ok=True,content=b"RIFF")
        response.json.return_value=dict(answer="Body",alert="Warning",sources=[],facts=[],lang="en",status="emergency")
        with patch("requests.post",return_value=response) as post:
            app.run()
            self.assertFalse(app.exception)
            app.chat_input[0].set_value("Question").run()
            self.assertFalse(app.exception)
            self.assertEqual(app.error[0].value,"Warning")
            app.button(key="tts1").click().run()
            self.assertEqual(post.call_args.kwargs["json"]["text"],"Warning Body")
            self.assertFalse(app.exception)

    def test_pending_warning(self):
        app=AppTest.from_file(str(config.ROOT/"ui/app.py"),default_timeout=30)
        app.session_state["voice_alert"]="Warning"
        app.session_state["transcript"]="Value 45"
        app.session_state["confirm_numbers"]=True
        app.session_state["last_audio"]="fixture"
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(app.error[0].value,"Warning")
        self.assertEqual(len(app.checkbox),1)

    def test_admin_login_page(self):
        app=AppTest.from_file(str(config.ROOT/"ui/pages/admin.py"),default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertTrue(app.text_input)

    def test_authenticated_admin(self):
        app=AppTest.from_file(str(config.ROOT/"ui/pages/admin.py"),default_timeout=30)
        app.session_state["admin_token"]="test"
        def request(method,url,**kwargs):
            data={
                "status":dict(ollama={"ok":True,"models":["bge-m3","qwen2.5:7b"]},neo4j={"ok":True},
                              turbovec={"ok":True},stt={"ok":True},tts={"ok":True},
                              llm_model="qwen2.5:7b",embed_model="bge-m3"),
                "feedback":{"total":0,"useful":0},"documents":[{"doc_id":"sample"}],"graph-stats":{"review":[]},
                "conflicts":[],"medical":[],"relations":[{"id":"test","source":"X","type":"TRAITE","cible":"Y","passages":{"cid":"Evidence"}}]}
            r=Mock(ok=True,status_code=200)
            r.json.return_value=data[url.rsplit("/",1)[-1]]
            return r
        with patch("requests.request",side_effect=request):
            app.run()
            self.assertFalse(app.exception)
            self.assertTrue(any("Aucun dossier" in info.value for info in app.info))

    def test_conflict_form(self):
        from diaguide import conflicts
        app=AppTest.from_file(str(config.ROOT/"ui/pages/admin.py"),default_timeout=30)
        app.session_state["admin_token"]="fixture"
        votes=[]
        with patch.object(conflicts.graph,"run",return_value=[]):
            rows=conflicts.queue()
            detail=conflicts.detail(rows[0]["id"])
        def request(method,url,**kwargs):
            result=Mock(ok=True,status_code=200)
            path=url.split("/admin/")[-1]
            if method=="POST":
                votes.append(kwargs["json"])
                result.json.return_value={"seq":1}
            else:
                data={"status":dict(ollama={"ok":True,"models":[]},neo4j={"ok":True},turbovec={"ok":True},
                    stt={"ok":True},tts={"ok":True},llm_model="qwen",embed_model="bge"),
                    "feedback":{"total":0,"useful":0},"documents":[{"doc_id":"test"}],"graph-stats":{"review":[]},
                    "medical":[],"medical-history":[],"conflicts":rows,"conflicts/"+detail["id"]:detail}
                result.json.return_value=data[path]
            return result
        with patch("requests.request",side_effect=request):
            app.run()
            self.assertFalse(app.exception)
            key="cf_"+detail["version"]+"0"
            submit=lambda:next(x for x in app.button if x.label=="Consigner la décision").click().run()
            submit()
            self.assertFalse(votes)
            for field in ["name","qual","ref"]:
                app.text_input(key=key+field).set_value("Fixture")
            app.text_area(key=key+"reason").set_value("Test only")
            app.checkbox(key=key+"confirm").check()
            submit()
            self.assertFalse(app.exception)
            self.assertEqual(votes[0]["version"],detail["version"])
