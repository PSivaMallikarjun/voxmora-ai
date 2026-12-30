import http from 'node:http';
import {randomUUID,timingSafeEqual} from 'node:crypto';
import {readFile} from 'node:fs/promises';
import {resolve,dirname,join} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {openStore} from './storage.js';
import {industries,industry,makeProfile,rankLeads,demoLeads,clean} from './domain.js';
import {greeting,turn} from './conversation.js';
import {discover,inspectSite,faqProvider} from './providers.js';
const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
const staticRoutes={'/':'index.html','/styles.css':'styles.css','/dashboard.js':'dashboard.js','/receptionist':'receptionist.html','/receptionist.js':'receptionist.js','/widget.js':'widget.js'};
const types={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8'};
function error(status,message){return Object.assign(new Error(message),{status});}
function sameToken(a,b){const x=Buffer.from(a||''),y=Buffer.from(b||'');return x.length===y.length&&timingSafeEqual(x,y);}
function json(res,status,data){res.writeHead(status,{'Content-Type':'application/json; charset=utf-8','Cache-Control':'no-store'});res.end(JSON.stringify(data));}
async function body(req){if(!String(req.headers['content-type']).startsWith('application/json'))throw error(415,'Use application/json.');let n=0,chunks=[];for await(const x of req){n+=x.length;if(n>64*1024)throw error(413,'Request too large.');chunks.push(x);}let data;try{data=JSON.parse(Buffer.concat(chunks).toString());}catch{throw error(400,'Invalid JSON.');}if(!data||Array.isArray(data)||typeof data!=='object')throw error(400,'Expected a JSON object.');return data;}
function safePublic(a){const {knowledge,...info}=a;return info;}
export function createApp({dbPath=':memory:',adminToken='',publicUrl='http://localhost:3000',production=false,googleKey='',siteScan=false,ai={},rateLimit=true}={}){
  if(production&&(!adminToken||adminToken.length<32||!publicUrl.startsWith('https://')))throw new Error('Production requires a 32+ character ADMIN_TOKEN and HTTPS PUBLIC_URL.');
  const store=openStore(dbPath), answer=faqProvider(ai),limits=new Map(),busy=new Set();
  if(!store.agents().length)store.createAgent(makeProfile({name:'Example Property Studio',website:'https://example.com',vertical:'real-estate',knowledge:'Example Property Studio is a fictional demo. The team handles property enquiries and site-visit requests. No property inventory, exact prices, or actual business details are available.'}));
  const server=http.createServer(async(req,res)=>{
    res.setHeader('X-Content-Type-Options','nosniff');res.setHeader('Referrer-Policy','strict-origin-when-cross-origin');
    res.setHeader('Permissions-Policy','camera=(), microphone=(self), geolocation=()');
    res.setHeader('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'");
    if(production)res.setHeader('Strict-Transport-Security','max-age=31536000');
    const url=new URL(req.url,'http://localhost'),path=url.pathname,method=req.method;
    try {
      if(path==='/health')return json(res,200,{status:'ok'});
      if(method==='GET'&&Object.hasOwn(staticRoutes,path)){
        if(path==='/receptionist')res.setHeader('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors *");
        const file=staticRoutes[path];res.writeHead(200,{'Content-Type':types[file.slice(file.lastIndexOf('.'))],'Cache-Control':'no-cache'});return res.end(await readFile(join(root,'public',file)));
      }
      if(!path.startsWith('/api/'))throw error(404,'Not found.');
      const isPublic=path.startsWith('/api/widget/');
      if(rateLimit){const key=(req.socket.remoteAddress||'unknown')+(isPublic?':widget':':admin'),now=Date.now();if(limits.size>10000)for(const [k,v] of limits)if(v.until<now)limits.delete(k);if(limits.size>20000)throw error(503,'Service busy.');let l=limits.get(key)||{count:0,until:now+60000};if(l.until<now)l={count:0,until:now+60000};limits.set(key,l);if(++l.count>(isPublic?90:180))throw error(429,'Too many requests. Try again in a minute.');}
      if(!isPublic&&adminToken&&!sameToken(req.headers.authorization,'Bearer '+adminToken))throw error(401,'Administrator token required.');
      if(method==='GET'&&path==='/api/config')return json(res,200,{industries,google:!!googleKey,scan:siteScan,ai:!!ai.model,publicUrl});
      if(method==='GET'&&path==='/api/agents')return json(res,200,store.agents());
      if(method==='POST'&&path==='/api/agents')return json(res,201,store.createAgent(makeProfile(await body(req))));
      if(method==='POST'&&path==='/api/inspect'){
        if(!siteScan)throw error(403,'Website scan is disabled. Enter a website and business information manually.');
        const b=await body(req);return json(res,200,await inspectSite(b.website));
      }
      if(method==='POST'&&path==='/api/leads'){
        const b=await body(req);industry(b.vertical);
        if(b.source==='demo')return json(res,200,{leads:rankLeads(demoLeads(b.vertical,clean(b.location,160))),source:'fictional demo'});
        if(b.source==='import'){if(!Array.isArray(b.rows)||b.rows.length>100||b.rows.some(x=>!x||typeof x!=='object'||Array.isArray(x)))throw error(400,'Import up to 100 valid business objects.');const rows=b.rows.map(x=>({name:x.name,website:x.website,phone:x.phone,location:clean(x.location,200),rating:x.rating,reviews:x.reviews,afterHours:x.afterHours===true,source:'user-provided'}));return json(res,200,{leads:rankLeads(rows),source:'user-provided'});}
        if(b.source==='google'){if(!clean(b.location,160))throw error(400,'Enter a city or location.');return json(res,200,{leads:rankLeads(await discover({vertical:b.vertical,location:b.location,googleKey})),source:'Google Maps'});}
        throw error(400,'Unknown lead source.');
      }
      if(method==='GET'&&path==='/api/inbox')return json(res,200,store.inbox());
      const inbox=path.match(/^\/api\/inbox\/([\w-]+)$/);
      if(inbox&&method==='PATCH'){const b=await body(req);if(!['new','contacted','completed','cancelled'].includes(b.status))throw error(400,'Invalid status.');if(!store.update(inbox[1],b.status))throw error(404,'Request not found.');return json(res,200,{ok:true});}
      if(inbox&&method==='DELETE'){if(!store.remove(inbox[1]))throw error(404,'Request not found.');return json(res,200,{ok:true});}
      const widget=path.match(/^\/api\/widget\/([\w-]+)(?:\/(session|turn))?$/);
      if(widget){
        const agent=store.agent(widget[1]);if(!agent)throw error(404,'Receptionist not found.');
        if(method==='GET'&&!widget[2])return json(res,200,safePublic(agent));
        if(method==='POST'&&widget[2]==='session'){await body(req);return json(res,201,{session:store.createSession(agent.id),text:greeting(agent),actions:[{label:'Request a callback',value:'callback'},{label:'Book an appointment',value:'appointment'},{label:'Ask a question',value:'question'}]});}
        if(method==='POST'&&widget[2]==='turn'){const b=await body(req);const session=clean(b.session,100),state=store.session(session,agent.id);if(!state)throw error(404,'Conversation expired. Start again.');if(!clean(b.message,500))throw error(400,'Please enter a message.');if(busy.has(session))throw error(409,'A message is already processing.');busy.add(session);try{return json(res,200,await turn({agent,sessionId:session,state,message:b.message,store,answer}));}finally{busy.delete(session);}}
      }
      throw error(404,'Not found.');
    }catch(err){const status=err.status||500;if(status===500)console.error('Request failed:',err.code||err.name);if(!res.headersSent)json(res,status,{error:status===500?'Unexpected server error.':err.message});else res.end();}
  });
  return {server,store};
}
if(process.argv[1]&&import.meta.url===pathToFileURL(resolve(process.argv[1])).href){
  const {server}=createApp({dbPath:join(process.env.DATA_DIR||join(root,'data'),'voxmora.sqlite'),adminToken:process.env.ADMIN_TOKEN||'',publicUrl:process.env.PUBLIC_URL||'http://localhost:3000',production:process.env.NODE_ENV==='production',googleKey:process.env.GOOGLE_PLACES_API_KEY,siteScan:process.env.ENABLE_SITE_SCAN==='true',ai:{base:process.env.AI_BASE_URL||'http://127.0.0.1:11434/v1',model:process.env.AI_MODEL,key:process.env.AI_API_KEY}});
  const host=process.env.HOST||'127.0.0.1';if(!['127.0.0.1','localhost','::1'].includes(host)&&!process.env.ADMIN_TOKEN)throw new Error('Non-loopback hosting requires ADMIN_TOKEN.');
  server.listen(Number(process.env.PORT||3000),host,()=>console.log('Voxmora AI listening on '+host+':'+(process.env.PORT||3000)));
}
