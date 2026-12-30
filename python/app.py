"""Python-first Voxmora application. Existing JS UI and widget stay compatible."""
import os, hmac, time, threading, asyncio
from pathlib import Path
from contextlib import asynccontextmanager
from urllib.parse import urlsplit
from collections import defaultdict, deque
from dotenv import load_dotenv
from fastapi import FastAPI, Request, HTTPException, WebSocket, WebSocketDisconnect, UploadFile, File, Form
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
from domain import INDUSTRIES, clean, profile
from agents import ACTIONS,greeting,lead_graph,conversation_graph
from repository import Store
from providers import inspect_site
from voice import Transcriber
import httpx

ROOT=Path(__file__).resolve().parents[1]
load_dotenv(ROOT/".env")
def create_app(db_path=None, *, admin_token=None, database_url=None, google_key=None, ai=None, site_scan=None, production=None, public_url=None, whisper_path=None):
    token=admin_token if admin_token is not None else os.getenv("ADMIN_TOKEN","")
    public_url=public_url or os.getenv("PUBLIC_URL","http://localhost:8000")
    production=production if production is not None else os.getenv("NODE_ENV")=="production"
    if production and (len(token)<32 or not public_url.startswith("https://")):raise ValueError("Production requires a 32+ character ADMIN_TOKEN and HTTPS PUBLIC_URL.")
    google_key=google_key if google_key is not None else os.getenv("GOOGLE_PLACES_API_KEY","")
    ai=ai if ai is not None else {"base":os.getenv("AI_BASE_URL","http://127.0.0.1:11434/v1"),"model":os.getenv("AI_MODEL",""),"key":os.getenv("AI_API_KEY","")}
    site_scan=site_scan if site_scan is not None else os.getenv("ENABLE_SITE_SCAN")=="true"
    whisper=Transcriber(whisper_path if whisper_path is not None else os.getenv("WHISPER_MODEL_PATH",""))
    # Prevent opt-in tracing from sending visitor/session data to external services.
    if any(os.getenv(k,"").lower() in ("true","1") for k in ("LANGCHAIN_TRACING_V2","LANGSMITH_TRACING")): raise ValueError("Disable external LangGraph tracing for this privacy-sensitive app.")
    store=Store(str(db_path or ROOT/"data"/"voxmora-python.sqlite"),database_url if database_url is not None else os.getenv("DATABASE_URL",""))
    if not store.agents():store.create_agent(profile({"name":"Example Property Studio","website":"https://example.com","vertical":"real-estate","knowledge":"Fictional demo covering property enquiries and site visits. No real inventory or pricing."}))
    lg=lead_graph(google_key); cg=conversation_graph(store,ai)
    active=set();lock=threading.Lock();limits={};rate_lock=threading.Lock()
    @asynccontextmanager
    async def lifespan(app):
        yield
        store.close()
    app=FastAPI(title="Voxmora AI Python API",version="2.0.0",docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
    app.state.store=store
    def rate(ip,kind):
        now=time.monotonic()
        with rate_lock:
            if len(limits)>10000:
                for k in list(limits):
                    if now-limits[k][0]>=60:del limits[k]
            key=(ip,kind); t,n=limits.get(key,(now,0))
            if now-t>=60:t,n=now,0
            if len(limits)>20000 or n>= (90 if kind=="widget" else 180):return False
            limits[key]=(t,n+1);return True
    @app.middleware("http")
    async def protect(request:Request,call_next):
        path=request.url.path;public=path.startswith("/api/widget/")
        try:
            if path.startswith("/api/"):
                if not rate(request.client.host if request.client else "unknown","widget" if public else "admin"):raise HTTPException(429,"Too many requests.")
                if not public and token and not hmac.compare_digest(request.headers.get("authorization","").encode(),("Bearer "+token).encode()):raise HTTPException(401,"Administrator token required.")
                limit=5*1024*1024+65536 if path.endswith("/transcribe") else 65536
                if request.method in ("POST","PATCH"):
                    length=request.headers.get("content-length")
                    if length is None:raise HTTPException(411,"Content-Length required.")
                    if int(length)>limit:raise HTTPException(413,"Request too large.")
            response=await call_next(request)
        except HTTPException as e:response=JSONResponse({"error":e.detail},status_code=e.status_code)
        except (ValueError,TypeError):response=JSONResponse({"error":"Invalid request."},status_code=400)
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Referrer-Policy"]="strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"]="camera=(), microphone=(self), geolocation=()"
        response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self' ws: wss:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors "+("*" if path=="/receptionist" else "'self'")
        if path.startswith("/api/"):response.headers["Cache-Control"]="no-store"
        if production:response.headers["Strict-Transport-Security"]="max-age=31536000"
        return response
    @app.exception_handler(HTTPException)
    async def error_handler(req,e):return JSONResponse({"error":e.detail},status_code=e.status_code)
    @app.exception_handler(ValueError)
    async def bad_request(req,e):return JSONResponse({"error":str(e)},status_code=400)
    def agent(id):
        a=store.agent(id)
        if not a:raise HTTPException(404,"Receptionist not found.")
        return a
    def execute(id,b):
        a=agent(id); sid=clean(b.get("session"),100);message=clean(b.get("message"),500)
        if not message:raise HTTPException(400,"Please enter a message.")
        with lock:
            if sid in active:raise HTTPException(409,"A message is already processing.")
            active.add(sid)
        try:
            state=store.session(sid,id)
            if not state:raise HTTPException(404,"Conversation expired. Start again.")
            return cg.invoke({"agent":a,"session":sid,"state":state,"message":message})["response"]
        finally:
            with lock:active.discard(sid)
    @app.get("/health")
    def health():return {"status":"ok","backend":"python","orchestrator":"langgraph"}
    @app.get("/api/config")
    def config():return {"industries":INDUSTRIES,"google":bool(google_key),"scan":site_scan,"ai":bool(ai.get("model")),"publicUrl":public_url,"whisper":bool(whisper.model_path),"backend":"python"}
    @app.get("/api/agents")
    def agents():return store.agents()
    @app.post("/api/agents",status_code=201)
    def create(b:dict):return store.create_agent(profile(b))
    @app.post("/api/leads")
    def leads(b:dict):
        if b.get("source")=="google" and not google_key:raise HTTPException(503,"Google Places API is not configured. Use fictional demo or import.")
        if not isinstance(b.get("source"),str):raise HTTPException(400,"Choose a lead source.")
        try:
            s=lg.invoke({"source":b.get("source"),"vertical":b.get("vertical"),"location":b.get("location"),"rows":b.get("rows")})
            return {"leads":s["leads"],"source":s["source"]}
        except httpx.HTTPError:raise HTTPException(502,"Google Places request failed.") from None
    @app.post("/api/inspect")
    def inspect(b:dict):
        if not site_scan:raise HTTPException(403,"Website scan is disabled.")
        try:return inspect_site(b.get("website"))
        except (OSError,UnicodeError):raise HTTPException(502,"Website scan failed. Enter information manually.") from None
    @app.get("/api/inbox")
    def inbox():return store.inbox()
    @app.patch("/api/inbox/{id}")
    def update(id:str,b:dict):
        status=b.get("status")
        if status not in ("new","contacted","completed","cancelled"):raise HTTPException(400,"Invalid status.")
        try:
            if not store.update(id,status):raise HTTPException(404,"Request not found.")
        except store.integrity:raise HTTPException(409,"Slot has already been booked.") from None
        return {"ok":True}
    @app.delete("/api/inbox/{id}")
    def delete(id:str):
        if not store.remove(id):raise HTTPException(404,"Request not found.")
        return {"ok":True}
    @app.get("/api/widget/{id}")
    def get_agent(id:str):return {**{k:v for k,v in agent(id).items() if k!="knowledge"},"whisper":bool(whisper.model_path),"websocket":True}
    @app.post("/api/widget/{id}/session",status_code=201)
    def session(id:str,b:dict):return {"session":store.create_session(agent(id)["id"]),"text":greeting(agent(id)),"actions":ACTIONS}
    @app.post("/api/widget/{id}/turn")
    def turn(id:str,b:dict):return execute(id,b)
    @app.websocket("/api/widget/{id}/ws")
    async def websocket(ws:WebSocket,id:str):
        origin=ws.headers.get("origin")
        if origin and origin.rstrip("/") not in {public_url.rstrip("/"), "http://"+ws.headers.get("host",""),"https://"+ws.headers.get("host","")}:await ws.close(code=1008);return
        if not store.agent(id): await ws.close(code=1008);return
        await ws.accept()
        try:
            while True:
                message=await asyncio.wait_for(ws.receive_text(),timeout=120)
                if len(message)>4096 or not rate(ws.client.host if ws.client else "unknown","widget"):await ws.close(code=1008);return
                try:
                    import json
                    b=json.loads(message)
                    if not isinstance(b,dict):raise ValueError()
                    await ws.send_json(await run_in_threadpool(execute,id,b))
                except HTTPException as e:await ws.send_json({"error":e.detail})
                except ValueError:await ws.send_json({"error":"Invalid message."})
        except (WebSocketDisconnect,asyncio.TimeoutError):pass
    @app.post("/api/widget/{id}/transcribe")
    async def transcribe(id:str,session:str=Form(...),consent:bool=Form(...),audio:UploadFile=File(...)):
        a=agent(id)
        if not store.session(session,id):raise HTTPException(404,"Conversation expired.")
        if not consent:raise HTTPException(400,"Explicit audio processing consent is required.")
        try:
            raw=await audio.read(5*1024*1024+1)
            text=await run_in_threadpool(whisper.transcribe,raw,a["language"].split("-")[0])
            return {"text":text}
        except RuntimeError as e:raise HTTPException(503,str(e)) from None
        except ValueError as e:raise HTTPException(400,str(e)) from None
        finally:await audio.close()
    paths={"/":"index.html","/styles.css":"styles.css","/dashboard.js":"dashboard.js","/receptionist":"receptionist.html","/receptionist.js":"receptionist.js","/widget.js":"widget.js"}
    def static_file(filename):
        def endpoint():
            location=ROOT/"python"/filename if filename in ("receptionist.html","receptionist.js") else ROOT/"public"/filename
            return FileResponse(location)
        return endpoint
    for path,name in paths.items():
        app.add_api_route(path,static_file(name),methods=["GET"],include_in_schema=False)
    return app

if __name__=="__main__":
    import uvicorn
    host=os.getenv("HOST","127.0.0.1")
    if host not in ("127.0.0.1","localhost","::1") and not os.getenv("ADMIN_TOKEN"):raise SystemExit("Non-loopback hosting requires ADMIN_TOKEN.")
    uvicorn.run(create_app(),host=host,port=int(os.getenv("PORT","8000")),ws_max_size=4096)
