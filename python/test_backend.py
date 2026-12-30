import unittest
from datetime import datetime, timezone
from fastapi.testclient import TestClient
from app import create_app
from domain import INDUSTRIES,profile,phone_number,slots,score
from agents import lead_graph
class API(unittest.TestCase):
    def setUp(self):
        self.app=create_app(":memory:",admin_token="test",database_url="",google_key="",ai={},site_scan=False,production=False,public_url="http://testserver",whisper_path="")
        self.c=TestClient(self.app);self.c.__enter__();self.headers={"Authorization":"Bearer test"}
        self.agent=self.c.get("/api/agents",headers=self.headers).json()[0]
        self.prefix="/api/widget/"+self.agent["id"]
    def tearDown(self):self.c.__exit__(None,None,None)
    def new(self):return self.c.post(self.prefix+"/session",json={}).json()["session"]
    def send(self,s,m):return self.c.post(self.prefix+"/turn",json={"session":s,"message":m}).json()
    def inbox(self):return self.c.get("/api/inbox",headers=self.headers).json()
    def test_auth_and_assets(self):
        self.assertEqual(self.c.get("/api/agents").status_code,401)
        self.assertNotIn("knowledge",self.c.get(self.prefix).json())
        for path in ("/","/receptionist","/widget.js","/styles.css"):self.assertEqual(self.c.get(path).status_code,200)
        self.assertEqual(self.c.get("/health").json()["orchestrator"],"langgraph")
        self.assertNotIn("ADMIN_TOKEN",self.c.get("/?filename=../.env").text)
    def test_callback(self):
        s=self.new()
        self.send(s,"callback");self.send(s,"9876543210");self.assertEqual(self.inbox(),[])
        self.send(s,"consent");self.send(s,"invalid");self.send(s,"+91 98765 43210");self.assertEqual(self.inbox(),[])
        r=self.send(s,"confirm");self.assertTrue(r["receipt"]);self.assertEqual(self.inbox()[0]["phone"],"+919876543210")
        self.send(s,"confirm");self.assertEqual(len(self.inbox()),1)
    def test_slot_conflict(self):
        a,b=self.new(),self.new()
        for s in a,b:self.send(s,"appointment");self.send(s,"consent")
        slot=self.send(a,"9876543210")["slots"][0]
        self.send(b,"9876543211");self.send(a,slot);self.send(b,slot)
        r=self.send(a,"confirm");self.assertTrue(r["receipt"]);self.assertNotIn(slot,self.send(b,"confirm")["slots"])
        self.c.patch("/api/inbox/"+r["receipt"],headers=self.headers,json={"status":"cancelled"})
        self.assertIn("Confirm",self.send(b,slot)["text"])
    def test_leads(self):
        r=self.c.post("/api/leads",headers=self.headers,json={"source":"demo","vertical":"retail","location":"Hyderabad"})
        self.assertEqual(r.json()["source"],"fictional demo");self.assertEqual(len(r.json()["leads"]),3)
        self.assertEqual(self.c.post("/api/leads",headers=self.headers,json={"source":"google","vertical":"retail","location":"Hyderabad"}).status_code,503)
        r=self.c.post("/api/leads",headers=self.headers,json={"source":"import","vertical":"retail","rows":[{"name":"Test","website":"https://example.com"}]})
        self.assertEqual(r.json()["leads"][0]["score"],30)
    def test_agent_validation_and_session_scope(self):
        self.assertEqual(self.c.post("/api/agents",headers=self.headers,json={"website":"https://127.0.0.1","vertical":"retail"}).status_code,400)
        a=self.c.post("/api/agents",headers=self.headers,json={"website":"https://example.org","vertical":"healthcare"}).json()
        s=self.new();self.assertEqual(self.c.post("/api/widget/"+a["id"]+"/turn",json={"session":s,"message":"callback"}).status_code,404)
    def test_websocket(self):
        s=self.new()
        with self.c.websocket_connect(self.prefix+"/ws",headers={"origin":"http://testserver"}) as ws:
            ws.send_json({"session":s,"message":"callback"});self.assertIn("consent",ws.receive_json()["text"].lower())
    def test_whisper_consent(self):
        s=self.new()
        r=self.c.post(self.prefix+"/transcribe",data={"session":s,"consent":"false"},files={"audio":("sample.webm",b"test","audio/webm")})
        self.assertEqual(r.status_code,400)
        r=self.c.post(self.prefix+"/transcribe",data={"session":s,"consent":"true"},files={"audio":("sample.webm",b"test","audio/webm")})
        self.assertEqual(r.status_code,503)
    def test_production(self):
        with self.assertRaises(ValueError):create_app(":memory:",admin_token="",production=True,public_url="http://localhost")
class Domain(unittest.TestCase):
    def test_industries(self):
        self.assertEqual(len(INDUSTRIES),10)
        for k in INDUSTRIES:self.assertTrue(profile({"website":"https://example.com","vertical":k})["services"])
    def test_scoring(self):self.assertEqual(score({"website":"https://example.com","phone":"123","rating":5,"reviews":100,"afterHours":True})["score"],100)
    def test_phone(self):self.assertEqual(phone_number("nine eight seven six five four three two one zero"),"9876543210")
    def test_slots(self):
        p=profile({"website":"https://example.com","vertical":"other","timezone":"UTC","hours":"09:00–10:00"})
        self.assertNotIn("2026-12-31T09:30",slots(p,{"2026-12-31T09:30"},datetime(2026,12,31,8,40,tzinfo=timezone.utc)))
if __name__=="__main__":unittest.main()
