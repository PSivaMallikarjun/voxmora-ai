export const industries = {
  'real-estate': {name:'Real estate', intent:'Property viewing', services:['Property enquiries','Site visits','Buyer callbacks'], intro:'Looking for your next property?', keywords:'real estate agents', question:'I can help with property enquiries, arrange a site visit, or request a callback.'},
  healthcare: {name:'Healthcare', intent:'Consultation', services:['Clinic information','Appointment scheduling','Reception callbacks'], intro:'How can we assist with your visit?', keywords:'clinics', question:'I can help arrange a non-emergency appointment or connect you with reception. I cannot provide medical advice.'},
  automotive: {name:'Automotive', intent:'Service appointment', services:['Test drives','Vehicle servicing','Sales enquiries'], intro:'Ready to talk about your vehicle?', keywords:'car dealerships', question:'I can schedule a service visit, request a test drive, or arrange a callback.'},
  education: {name:'Education', intent:'Admissions consultation', services:['Admissions enquiries','Campus visits','Counselling appointments'], intro:'Let’s find your next learning opportunity.', keywords:'training institutes', question:'I can arrange an admissions consultation, campus visit, or callback.'},
  hospitality: {name:'Hospitality', intent:'Reservation enquiry', services:['Reservation enquiries','Event enquiries','Guest callbacks'], intro:'How can we make your visit special?', keywords:'hotels', question:'I can arrange a reservation enquiry or ask our team to call you. I cannot confirm room availability.'},
  retail: {name:'Retail & e-commerce', intent:'Product consultation', services:['Product enquiries','Store visits','Support callbacks'], intro:'How can we help you today?', keywords:'retail stores', question:'I can arrange a product consultation, store visit, or callback.'},
  'professional-services': {name:'Professional services', intent:'Introductory consultation', services:['Service enquiries','Consultation booking','Client callbacks'], intro:'Let’s connect you with the right team.', keywords:'professional service firms', question:'I can arrange an introductory consultation or callback. I cannot provide legal, tax or financial advice.'},
  'home-services': {name:'Home services', intent:'Service visit', services:['Service enquiries','Technician visit requests','Callback requests'], intro:'Need help at home?', keywords:'home service companies', question:'I can arrange a service consultation or request a callback.'},
  finance: {name:'Financial services', intent:'Introductory appointment', services:['General information','Advisor appointments','Callback requests'], intro:'Let’s connect you with an advisor.', keywords:'financial advisors', question:'I can schedule a general consultation or callback. I cannot give financial advice or collect account details.'},
  other: {name:'Other business', intent:'Appointment', services:['General enquiries','Appointments','Callbacks'], intro:'How can we assist you today?', keywords:'local businesses', question:'I can arrange an appointment or callback.'}
};
export function industry(key) {
  if (!Object.hasOwn(industries,key)) throw Object.assign(new Error('Choose a supported industry.'),{status:400});
  return industries[key];
}
export const clean = (value,max=200) => typeof value === 'string' ? value.trim().slice(0,max) : '';
export function normalizePhone(text) {
  if (typeof text !== 'string') return null;
  const normalized=text.trim().replace(/\b(zero|one|two|three|four|five|six|seven|eight|nine)\b/gi,x=>String(['zero','one','two','three','four','five','six','seven','eight','nine'].indexOf(x.toLowerCase()))).replace(/[\s().-]/g,'');
  return /^(\+?[1-9]\d{7,14}|0\d{9,14})$/.test(normalized)?normalized:null;
}
export function publicWebsite(input) {
  let url;
  try { url=new URL(input); } catch { throw Object.assign(new Error('Enter a complete https:// website URL.'),{status:400}); }
  if (url.protocol!=='https:' || url.username || url.password || url.port || !url.hostname.includes('.') || url.hostname.endsWith('.local') || url.hostname.endsWith('.internal') || /^\d|^\[/.test(url.hostname)) throw Object.assign(new Error('Use a public HTTPS domain without credentials or custom ports.'),{status:400});
  url.hash=''; url.search=''; return url.href;
}
export function scoreLead(item) {
  const website=clean(item.website,500), phone=clean(item.phone,50), reviews=Math.max(0,Math.min(Number(item.reviews)||0,100000)), rating=Math.max(0,Math.min(Number(item.rating)||0,5));
  const fit=(website?30:0)+(phone?20:0)+(reviews>=100?25:reviews>=20?18:reviews>0?8:0)+(rating>=4?15:rating>=3?8:0)+(item.afterHours===true?10:0);
  const reasons=[website?'Has a website for widget placement':'Website must be verified',phone?'Public business contact available':'Contact not provided',reviews>=20?'Visible customer engagement':'Customer volume not established',item.afterHours===true?'After-hours opportunity reported':'Missed-call volume not verified'];
  return { ...item, name:clean(item.name,160)||'Unnamed business',website,phone,reviews,rating,score:fit,reasons,pitch:website?'Offer an embeddable receptionist for enquiries and appointment capture.':'Confirm a digital channel before offering website voice automation.' };
}
export function rankLeads(rows) {return rows.slice(0,100).map(scoreLead).sort((a,b)=>b.score-a.score);}
export function makeProfile({name,website,vertical,knowledge='',hours='09:00–17:00',language='en-IN',timezone='Asia/Kolkata'}) {
  const template=industry(vertical); const url=publicWebsite(website);
  const label=clean(name,100)||new URL(url).hostname.replace(/^www\./,'').split('.')[0];
  try { new Intl.DateTimeFormat('en',{timeZone:timezone}).format(); } catch {throw Object.assign(new Error('Invalid time zone.'),{status:400});}
  const match=/^(\d{2}):(\d{2})[–-](\d{2}):(\d{2})$/.exec(hours);
  if(!match||Number(match[1])>23||Number(match[3])>23||Number(match[2])>59||Number(match[4])>59||hours.slice(0,5)>=hours.slice(-5)) throw Object.assign(new Error('Enter business hours as HH:MM–HH:MM.'),{status:400});
  return {name:label,website:url,vertical,knowledge:clean(knowledge,8000),hours,language:['en-IN','en-US','hi-IN','te-IN'].includes(language)?language:'en-IN',timezone,services:template.services,intro:template.intro,intent:template.intent};
}
export const demoLeads = (vertical,location) => [
  {name:'Demo • Meridian '+industry(vertical).name,website:'https://example.com',phone:'',reviews:132,rating:4.6,afterHours:true,location,source:'fictional demo'},
  {name:'Demo • Horizon '+industry(vertical).name,website:'https://example.org',phone:'',reviews:49,rating:4.4,afterHours:false,location,source:'fictional demo'},
  {name:'Demo • Cedar '+industry(vertical).name,website:'',phone:'',reviews:9,rating:4.0,location,source:'fictional demo'}
];
