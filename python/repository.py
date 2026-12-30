"""Parameterized SQL storage, compatible with local SQLite and a PostgreSQL DSN."""
import json, sqlite3, threading, time, uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCHEMA=[
"CREATE TABLE IF NOT EXISTS agents(id TEXT PRIMARY KEY, profile TEXT NOT NULL, created TEXT NOT NULL)",
"CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, agent_id TEXT NOT NULL REFERENCES agents(id), state TEXT NOT NULL, expires BIGINT NOT NULL)",
"CREATE TABLE IF NOT EXISTS enquiries(id TEXT PRIMARY KEY, agent_id TEXT NOT NULL REFERENCES agents(id), type TEXT NOT NULL CHECK(type IN ('callback','appointment')), phone TEXT NOT NULL, slot TEXT, status TEXT NOT NULL DEFAULT 'new', consent_at TEXT NOT NULL, created TEXT NOT NULL)",
"CREATE UNIQUE INDEX IF NOT EXISTS unique_booking ON enquiries(agent_id,slot) WHERE type='appointment' AND status!='cancelled'",
"CREATE INDEX IF NOT EXISTS session_expiration ON sessions(expires)"]
def stamp(): return datetime.now(timezone.utc).isoformat()
def uid(): return str(uuid.uuid4())

class Store:
    def __init__(self,path,dsn=""):
        self.lock=threading.RLock(); self.postgres=bool(dsn); self.path=path
        if dsn:
            import psycopg
            from psycopg.rows import dict_row
            self.db=psycopg.connect(dsn,autocommit=True,row_factory=dict_row)
            self.integrity=(psycopg.IntegrityError,)
        else:
            if path!=":memory:": Path(path).parent.mkdir(parents=True,exist_ok=True,mode=0o700)
            self.db=sqlite3.connect(path,check_same_thread=False,isolation_level=None)
            self.db.row_factory=sqlite3.Row; self.integrity=(sqlite3.IntegrityError,)
            self.db.execute("PRAGMA foreign_keys=ON"); self.db.execute("PRAGMA journal_mode=WAL")
        for sql in SCHEMA: self.db.execute(sql)
    def sql(self,query,*params):
        with self.lock: return self.db.execute(query.replace("?", "%s") if self.postgres else query,params)
    @contextmanager
    def transaction(self):
        with self.lock:
            if self.postgres:
                with self.db.transaction(): yield
            else:
                self.db.execute("BEGIN IMMEDIATE")
                try: yield
                except BaseException: self.db.rollback(); raise
                else: self.db.commit()
    def agents(self): return [dict(id=x["id"],**json.loads(x["profile"])) for x in self.sql("SELECT * FROM agents ORDER BY created DESC").fetchall()]
    def agent(self,id):
        x=self.sql("SELECT * FROM agents WHERE id=?",id).fetchone()
        return dict(id=x["id"],**json.loads(x["profile"])) if x else None
    def create_agent(self,profile):
        id=uid(); self.sql("INSERT INTO agents VALUES(?,?,?)",id,json.dumps(profile),stamp()); return dict(id=id,**profile)
    def create_session(self,agent):
        id=uid(); now=int(time.time()*1000)
        with self.transaction():
            self.sql("DELETE FROM sessions WHERE expires<?",now)
            self.sql("INSERT INTO sessions VALUES(?,?,?,?)",id,agent,json.dumps({"stage":"start"}),now+3600000)
        return id
    def session(self,id,agent):
        x=self.sql("SELECT state FROM sessions WHERE id=? AND agent_id=? AND expires>?",id,agent,int(time.time()*1000)).fetchone()
        return json.loads(x["state"]) if x else None
    def state(self,id,state):
        self.sql("UPDATE sessions SET state=?,expires=? WHERE id=?",json.dumps(state),int(time.time()*1000)+3600000,id)
    def booked(self,agent): return {x["slot"] for x in self.sql("SELECT slot FROM enquiries WHERE agent_id=? AND type='appointment' AND status!='cancelled'",agent).fetchall()}
    def confirm(self,agent,session,state):
        """Session row lock + primary-key idempotency + slot uniqueness, all one transaction."""
        with self.transaction():
            row=self.sql("SELECT state FROM sessions WHERE id=? AND agent_id=? AND expires>?"+(" FOR UPDATE" if self.postgres else ""),session,agent,int(time.time()*1000)).fetchone()
            if not row or json.loads(row["state"])!=state: return None
            id=state["request_id"]; at=stamp()
            self.sql("INSERT INTO enquiries(id,agent_id,type,phone,slot,consent_at,created) VALUES(?,?,?,?,?,?,?)",id,agent,state["type"],state["phone"],state.get("slot"),state["consent_at"],at)
            self.state(session,{"stage":"start"})
            return id
    def inbox(self):
        result=[]
        for row in self.sql("SELECT enquiries.*,agents.profile FROM enquiries JOIN agents ON agents.id=enquiries.agent_id ORDER BY enquiries.created DESC").fetchall():
            x=dict(row); x["business"]=json.loads(x.pop("profile"))["name"]; result.append(x)
        return result
    def update(self,id,status): return self.sql("UPDATE enquiries SET status=? WHERE id=?",status,id).rowcount>0
    def remove(self,id): return self.sql("DELETE FROM enquiries WHERE id=?",id).rowcount>0
    def close(self): self.db.close()
