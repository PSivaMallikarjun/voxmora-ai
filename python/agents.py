"""LangGraph agents: deterministic orchestration; model only answers grounded FAQs."""
from typing import TypedDict, Any
import re
from langgraph.graph import StateGraph, START, END
from domain import clean, industry, phone_number, demo_leads, score, slots
from providers import google_search, faq_answer
from repository import stamp, uid

ACTIONS=[{"label":"Request a callback","value":"callback"},{"label":"Book an appointment","value":"appointment"},{"label":"Ask a question","value":"question"}]
CONSENT=[{"label":"I consent","value":"consent"},{"label":"No thanks","value":"cancel"}]
CONFIRM=[{"label":"Confirm","value":"confirm"},{"label":"Cancel","value":"cancel"}]
def result(text, actions=None, **extra): return {"text":text,"actions":actions or [],**extra}
def greeting(a): return f"Hi, I'm Voxmora, the AI receptionist for {a['name']}. {industry(a['vertical'])['question']}"
class LeadState(TypedDict,total=False):
    source:str; vertical:str; location:str; rows:list[dict]; leads:list[dict]
class TurnState(TypedDict,total=False):
    agent:dict; session:str; state:dict; message:str; route:str; response:dict

def lead_graph(google_key):
    def discover(s):
        v=s["vertical"]; industry(v); location=clean(s.get("location"),160)
        if s["source"]=="google":
            if not location: raise ValueError("Enter a city or location.")
            rows=google_search(google_key,v,location)
        elif s["source"]=="demo": rows=demo_leads(v,location)
        elif s["source"]=="import":
            rows=s.get("rows")
            if not isinstance(rows,list) or len(rows)>100 or any(not isinstance(x,dict) for x in rows): raise ValueError("Import up to 100 valid business objects.")
            rows=[{**{k:x.get(k) for k in ("name","website","phone","rating","reviews","afterHours")},"location":clean(x.get("location"),200),"source":"user-provided"} for x in rows]
        else: raise ValueError("Unknown lead source.")
        return {"rows":rows}
    def qualify(s): return {"leads":[score(x) for x in s["rows"]]}
    def rank(s): return {"leads":sorted(s["leads"],key=lambda x:x["score"],reverse=True),"source":{"google":"Google Maps","demo":"fictional demo","import":"user-provided"}[s["source"]]}
    g=StateGraph(LeadState);g.add_node("discovery_agent",discover);g.add_node("qualification_agent",qualify);g.add_node("ranking_agent",rank)
    g.add_edge(START,"discovery_agent");g.add_edge("discovery_agent","qualification_agent");g.add_edge("qualification_agent","ranking_agent");g.add_edge("ranking_agent",END)
    return g.compile()

def conversation_graph(store, ai):
    def router(s):
        m=s["message"].lower()
        route="workflow" if s["state"].get("stage")!="start" or re.search(r"callback|call me|call back|contact me|appointment|book|schedule|visit|reservation|consultation|test drive|కాల్|అపాయింట్|बुक|कॉल",m) else "faq"
        if m in ("cancel","start over","reset"):route="workflow"
        if s["agent"]["vertical"]=="healthcare" and re.search(r"emergency|chest pain|heart attack|stroke|suicid",m): route="emergency"
        return {"route":route}
    def emergency(s): return {"response":result("I cannot handle emergencies. Contact your local emergency service immediately if you need urgent help.")}
    def faq(s):
        a=s["agent"]; m=s["message"]
        fallback=industry(a["vertical"])["question"]+" For exact prices, availability or specialist advice, request a callback."
        return {"response":result("What would you like to know about our services?" if m.lower()=="question" else faq_answer(a,m,fallback,ai),ACTIONS)}
    def workflow(s):
        a,sid,state,raw=s["agent"],s["session"],s["state"],s["message"];m=raw.lower(); stage=state.get("stage")
        def update(**patch): store.state(sid,{**state,**patch})
        def respond(text,actions=None,**more):return {"response":result(text,actions,**more)}
        if m in ("cancel","start over","reset","no thanks"):
            store.state(sid,{"stage":"start"});return respond("No problem. How can I help?",ACTIONS)
        if stage=="start":
            booking=bool(re.search(r"appointment|book|schedule|visit|reservation|consultation|test drive|అపాయింట్|बुक",m))
            update(stage="consent",type="appointment" if booking else "callback",request_id=uid())
            return respond("To arrange this request, we need your phone number and, for an appointment, a preferred slot. We will store this information for the business to respond. Do you consent?",CONSENT)
        if stage=="consent":
            if m not in ("consent","i consent","yes","i agree","అవును","हाँ"): return respond("Please explicitly consent, or cancel the request.",CONSENT)
            update(stage="phone",consented=True,consent_at=stamp());return respond("Thank you. Please provide your phone number, including country code if needed.")
        if stage=="phone":
            phone=phone_number(raw)
            if not phone:return respond("Please enter a valid 8–15 digit phone number (you may include + and spaces).")
            if state["type"]=="callback":
                update(stage="confirm",phone=phone);return respond("Ready to submit your callback request for the number ending "+phone[-4:]+". Shall I confirm?",CONFIRM)
            update(stage="slot",phone=phone);return respond("Choose an available 30-minute appointment slot. Times are in "+a["timezone"]+".",slots=slots(a,store.booked(a["id"])))
        if stage=="slot":
            available=slots(a,store.booked(a["id"]))
            if raw not in available:return respond("That time is unavailable. Please choose another.",slots=available)
            update(stage="confirm",slot=raw);return respond("Confirm your "+a["intent"].lower()+" on "+raw.replace("T"," at ")+" ("+a["timezone"]+")?",CONFIRM)
        if stage=="confirm":
            if m not in ("confirm","yes","confirm appointment","confirm callback","అవును","हाँ"):return respond("Please confirm the request or cancel.",CONFIRM)
            if not state.get("consented") or not state.get("phone"):
                store.state(sid,{"stage":"start"});return respond("Please restart your request.",ACTIONS)
            if state["type"]=="appointment" and state.get("slot") not in slots(a,store.booked(a["id"])):
                update(stage="slot");return respond("That slot is no longer available. Choose another.",slots=slots(a,store.booked(a["id"])))
            try: receipt=store.confirm(a["id"],sid,state)
            except store.integrity:
                update(stage="slot");return respond("That slot was just booked. Please choose another.",slots=slots(a,store.booked(a["id"])))
            if not receipt:return respond("Your session changed. Please begin another request.",ACTIONS)
            return respond("Your callback request has been recorded. The team can reach out to you." if state["type"]=="callback" else "Your appointment is recorded for "+state["slot"].replace("T"," at ")+" ("+a["timezone"]+"). The business may contact you to confirm attendance.",ACTIONS,receipt=receipt)
        store.state(sid,{"stage":"start"});return respond("How can I help?",ACTIONS)
    g=StateGraph(TurnState)
    for n,fn in [("router_agent",router),("faq_agent",faq),("booking_and_callback_agent",workflow),("emergency_guard",emergency)]:g.add_node(n,fn)
    g.add_edge(START,"router_agent");g.add_conditional_edges("router_agent",lambda s:s["route"],{"faq":"faq_agent","workflow":"booking_and_callback_agent","emergency":"emergency_guard"})
    for n in ["faq_agent","booking_and_callback_agent","emergency_guard"]:g.add_edge(n,END)
    return g.compile()
