import {industry,normalizePhone,clean} from './domain.js';
export function localParts(date,zone) {
  return Object.fromEntries(new Intl.DateTimeFormat('en-CA',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hourCycle:'h23',weekday:'short'}).formatToParts(date).filter(x=>x.type!=='literal').map(x=>[x.type,x.value]));
}
export function slots(profile,booked=new Set(),now=new Date()) {
  const p=localParts(now,profile.timezone);
  const today=p.year+'-'+p.month+'-'+p.day, time=p.hour+':'+p.minute;
  const min=(t)=>Number(t.slice(0,2))*60+Number(t.slice(3)), fmt=(n)=>String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0');
  const start=min(profile.hours.slice(0,5)), end=min(profile.hours.slice(-5)), out=[];
  for(let d=0;d<14;d++){
    const date=new Date(Date.parse(today+'T12:00:00Z')+d*86400000); const day=date.toISOString().slice(0,10);
    if([0,6].includes(date.getUTCDay()))continue;
    for(let m=start;m+30<=end;m+=30){const t=fmt(m),slot=day+'T'+t;
      if((day===today&&min(t)<min(time)+30)||booked.has(slot))continue;
      out.push(slot);
    }
  }return out;
}
export const greeting = (agent)=>`Hi, I'm Voxmora, the AI receptionist for ${agent.name}. ${industry(agent.vertical).question}`;
const options=[{label:'Request a callback',value:'callback'},{label:'Book an appointment',value:'appointment'},{label:'Ask a question',value:'question'}];
const reply=(text,actions=[],extra={})=>({text,actions,...extra});
export async function turn({agent,sessionId,state,message,store,answer}) {
  const raw=clean(message,500), m=raw.toLowerCase();
  const set=(s)=>{store.state(sessionId,s);state=s;};
  if(/^cancel$|^start over$|^reset$/.test(m)){set({stage:'start'});return reply('No problem. How can I help?',options);}
  if(state.stage==='start'){
    const booking=/appointment|book|schedule|visit|reservation|consultation|test drive/.test(m);
    const callback=/callback|call me|call back|contact me/.test(m);
    if(booking||callback){set({stage:'consent',type:booking?'appointment':'callback'});return reply('To arrange this request, we need your phone number and, for an appointment, a preferred slot. We will store this information for the business to respond. Do you consent?', [{label:'I consent',value:'consent'},{label:'No thanks',value:'cancel'}]);}
    if(m==='question')return reply('What would you like to know about our services?');
    const fallback=industry(agent.vertical).question+' For exact pricing, availability or specialist advice, please request a callback.';
    if(/emergency|chest pain|suicid|heart attack|stroke|fire|accident/i.test(raw)&&agent.vertical==='healthcare')return reply('I cannot handle emergencies. Please contact your local emergency service immediately if you need urgent help.');
    const text=answer?await answer(agent,raw,fallback):fallback;
    return reply(text,options);
  }
  if(state.stage==='consent'){
    if(!/^(consent|i consent|yes|i agree)$/.test(m))return reply('Please explicitly consent, or cancel the request.', [{label:'I consent',value:'consent'},{label:'Cancel',value:'cancel'}]);
    set({...state,stage:'phone',consented:true});return reply('Thank you. Please provide your phone number, including country code if needed.');
  }
  if(state.stage==='phone'){
    const phone=normalizePhone(raw);
    if(!phone)return reply('Please enter a valid 8–15 digit phone number (you may include + and spaces).');
    if(state.type==='callback'){set({...state,stage:'confirm',phone});return reply('Ready to submit your callback request for the number ending '+phone.slice(-4)+'. Shall I confirm?', [{label:'Confirm callback',value:'confirm'},{label:'Cancel',value:'cancel'}]);}
    set({...state,stage:'slot',phone});return reply('Choose an available 30-minute appointment slot. Times are in '+agent.timezone+'.',[],{slots:slots(agent,store.booked(agent.id))});
  }
  if(state.stage==='slot'){
    if(!slots(agent,store.booked(agent.id)).includes(raw))return reply('That time is unavailable. Please choose a future available slot.',[],{slots:slots(agent,store.booked(agent.id))});
    set({...state,stage:'confirm',slot:raw});return reply('Confirm your '+agent.intent.toLowerCase()+' on '+raw.replace('T',' at ')+' ('+agent.timezone+')?', [{label:'Confirm appointment',value:'confirm'},{label:'Cancel',value:'cancel'}]);
  }
  if(state.stage==='confirm'){
    if(m!=='confirm' && m!=='yes' && m!=='confirm appointment' && m!=='confirm callback')return reply('Please confirm the request or cancel.',[{label:'Confirm',value:'confirm'},{label:'Cancel',value:'cancel'}]);
    if(!state.consented||!state.phone){set({stage:'start'});return reply('Please restart your request.',options);}
    if(state.type==='appointment'&&!slots(agent,store.booked(agent.id)).includes(state.slot)){set({...state,stage:'slot'});return reply('That slot is no longer available. Choose another.',[],{slots:slots(agent,store.booked(agent.id))});}
    let id;
    try {id=store.save(agent.id,state.type,state.phone,state.slot);}catch(err){
      if(state.type==='appointment'&&String(err.message).includes('UNIQUE')){set({...state,stage:'slot'});return reply('That slot was just booked. Please choose another.',[],{slots:slots(agent,store.booked(agent.id))});}throw err;
    }
    const type=state.type,slot=state.slot;set({stage:'start'});
    return reply(type==='callback'?'Your callback request has been recorded. The team can reach out to you.':`Your appointment is recorded for ${slot.replace('T',' at ')} (${agent.timezone}). The business may contact you to confirm attendance.`,options,{receipt:id});
  }
  set({stage:'start'});return reply('How can I help?',options);
}
