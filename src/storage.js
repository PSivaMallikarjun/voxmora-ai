import {DatabaseSync} from 'node:sqlite';
import {randomUUID} from 'node:crypto';
import {mkdirSync} from 'node:fs';
import {dirname} from 'node:path';
export function openStore(path) {
  if(path!==':memory:') mkdirSync(dirname(path),{recursive:true,mode:0o700});
  const db=new DatabaseSync(path);
  db.exec(`PRAGMA foreign_keys=ON; PRAGMA journal_mode=WAL;
  CREATE TABLE IF NOT EXISTS agents(id TEXT PRIMARY KEY, profile TEXT NOT NULL, created TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY, agent_id TEXT NOT NULL REFERENCES agents(id), state TEXT NOT NULL, expires INTEGER NOT NULL);
  CREATE TABLE IF NOT EXISTS enquiries(id TEXT PRIMARY KEY, agent_id TEXT NOT NULL REFERENCES agents(id), type TEXT NOT NULL CHECK(type IN ('callback','appointment')), phone TEXT NOT NULL, slot TEXT, status TEXT NOT NULL DEFAULT 'new', consent_at TEXT NOT NULL, created TEXT NOT NULL);
  CREATE UNIQUE INDEX IF NOT EXISTS unique_booking ON enquiries(agent_id,slot) WHERE type='appointment' AND status!='cancelled';
  CREATE INDEX IF NOT EXISTS session_expiration ON sessions(expires);`);
  const stamp=()=>new Date().toISOString();
  return {
    db, createAgent(profile){const id=randomUUID(); db.prepare('INSERT INTO agents VALUES(?,?,?)').run(id,JSON.stringify(profile),stamp());return {id,...profile};},
    agents(){return db.prepare('SELECT * FROM agents ORDER BY created DESC').all().map(x=>({id:x.id,...JSON.parse(x.profile)}));},
    agent(id){const x=db.prepare('SELECT * FROM agents WHERE id=?').get(id);return x?{id:x.id,...JSON.parse(x.profile)}:null;},
    createSession(agentId){const id=randomUUID();db.prepare('DELETE FROM sessions WHERE expires < ?').run(Date.now());db.prepare('INSERT INTO sessions VALUES(?,?,?,?)').run(id,agentId,JSON.stringify({stage:'start'}),Date.now()+3600000);return id;},
    session(id,agentId){const x=db.prepare('SELECT state FROM sessions WHERE id=? AND agent_id=? AND expires>?').get(id,agentId,Date.now());return x?JSON.parse(x.state):null;},
    state(id,state){db.prepare('UPDATE sessions SET state=?,expires=? WHERE id=?').run(JSON.stringify(state),Date.now()+3600000,id);},
    save(agentId,type,phone,slot){const id=randomUUID(),created=stamp(); db.prepare('INSERT INTO enquiries(id,agent_id,type,phone,slot,consent_at,created) VALUES(?,?,?,?,?,?,?)').run(id,agentId,type,phone,slot||null,created,created);return id;},
    booked(agentId){return new Set(db.prepare("SELECT slot FROM enquiries WHERE agent_id=? AND type='appointment' AND status!='cancelled'").all(agentId).map(x=>x.slot));},
    inbox(){return db.prepare('SELECT enquiries.*,agents.profile FROM enquiries JOIN agents ON agents.id=enquiries.agent_id ORDER BY enquiries.created DESC').all().map(({profile,...x})=>({...x,business:JSON.parse(profile).name}));},
    update(id,status){return db.prepare('UPDATE enquiries SET status=? WHERE id=?').run(status,id).changes>0;},
    remove(id){return db.prepare('DELETE FROM enquiries WHERE id=?').run(id).changes>0;},
    close(){db.close();}
  };
}
