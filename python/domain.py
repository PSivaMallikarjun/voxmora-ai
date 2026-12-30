"""Shared industry templates, validation, slot generation and explainable lead scores."""
import json, math, re
from datetime import datetime, timedelta, time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from zoneinfo import ZoneInfo

INDUSTRIES=json.loads((Path(__file__).with_name("industries.json")).read_text())
def clean(value, limit=200):
    return value.strip()[:limit] if isinstance(value,str) else ""
def industry(key):
    if not isinstance(key,str) or key not in INDUSTRIES: raise ValueError("Choose a supported industry.")
    return INDUSTRIES[key]
def public_website(value):
    try:
        u=urlsplit(value); host=u.hostname or ""
        if u.scheme!="https" or u.username or u.password or u.port or "." not in host or host.endswith((".local",".internal",".")) or re.match(r"^[\d\[]", host): raise ValueError()
    except (TypeError,ValueError,AttributeError): raise ValueError("Use a public HTTPS domain without credentials or custom ports.") from None
    return urlunsplit(("https",u.netloc,u.path or "/","",""))
def profile(b):
    vertical=b.get("vertical"); template=industry(vertical); website=public_website(b.get("website"))
    zone=b.get("timezone","Asia/Kolkata"); hours=b.get("hours","09:00–17:00")
    try: ZoneInfo(zone)
    except Exception: raise ValueError("Invalid time zone.") from None
    try:
        start,end=re.split("[–-]",hours); s=time.fromisoformat(start); e=time.fromisoformat(end)
        if not re.fullmatch(r"\d{2}:\d{2}[–-]\d{2}:\d{2}", hours) or s>=e: raise ValueError()
    except Exception: raise ValueError("Enter business hours as HH:MM–HH:MM.") from None
    language=b.get("language","en-IN")
    return dict(name=clean(b.get("name"),100) or urlsplit(website).hostname.removeprefix("www.").split(".")[0],website=website,vertical=vertical,knowledge=clean(b.get("knowledge"),8000),hours=hours,language=language if language in ["en-IN","en-US","te-IN","hi-IN"] else "en-IN",timezone=zone,services=template["services"],intro=template["intro"],intent=template["intent"])
def phone_number(text):
    digits="zero one two three four five six seven eight nine".split()
    text=re.sub(r"\b("+"|".join(digits)+r")\b",lambda m:str(digits.index(m[0].lower())),text,flags=re.I)
    n=re.sub(r"[\s().-]","",text)
    return n if re.fullmatch(r"(?:\+?[1-9][0-9]{7,14}|0[0-9]{9,14})",n) else None
def number(v, ceiling):
    try:
        n=float(v); return max(0,min(n,ceiling)) if math.isfinite(n) else 0
    except (ValueError,TypeError): return 0
def score(row):
    website=clean(row.get("website"),500); phone=clean(row.get("phone"),50)
    reviews=number(row.get("reviews"),100000); rating=number(row.get("rating"),5)
    after=row.get("afterHours") is True
    fit=(30 if website else 0)+(20 if phone else 0)+(25 if reviews>=100 else 18 if reviews>=20 else 8 if reviews>0 else 0)+(15 if rating>=4 else 8 if rating>=3 else 0)+(10 if after else 0)
    return {**row,"name":clean(row.get("name"),160) or "Unnamed business","website":website,"phone":phone,"reviews":reviews,"rating":rating,"score":fit,"reasons":["Has a website for widget placement" if website else "Website must be verified","Public business contact available" if phone else "Contact not provided","Visible customer engagement" if reviews>=20 else "Customer volume not established","After-hours opportunity reported" if after else "Missed-call volume not verified"],"pitch":"Offer an embeddable receptionist for enquiries and appointment capture." if website else "Confirm a digital channel before offering website voice automation."}
def demo_leads(vertical,location):
    name=industry(vertical)["name"]
    return [dict(name=f"Demo • {x} {name}",website=w,phone="",reviews=r,rating=t,afterHours=a,location=location,source="fictional demo") for x,w,r,t,a in [("Meridian","https://example.com",132,4.6,True),("Horizon","https://example.org",49,4.4,False),("Cedar","",9,4.0,False)]]
def slots(agent, booked, now=None):
    zone=ZoneInfo(agent["timezone"]); now=now.astimezone(zone) if now else datetime.now(zone)
    start,end=map(time.fromisoformat,re.split("[–-]",agent["hours"])); result=[]
    for d in range(14):
        day=now.date()+timedelta(days=d)
        if day.weekday()>=5: continue
        cursor=datetime.combine(day,start,zone); until=datetime.combine(day,end,zone)
        while cursor+timedelta(minutes=30)<=until:
            item=cursor.strftime("%Y-%m-%dT%H:%M")
            if cursor>=now+timedelta(minutes=30) and item not in booked: result.append(item)
            cursor+=timedelta(minutes=30)
    return result
