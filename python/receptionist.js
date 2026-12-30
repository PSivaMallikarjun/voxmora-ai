const $=id=>document.getElementById(id),agentId=new URLSearchParams(location.search).get('agent');
let session='',profile,enabledVoice=false,busy=false,available=[];
const speech=window.SpeechRecognition||window.webkitSpeechRecognition;
function status(msg){$('receptionStatus').textContent=msg;}
function bubble(text,who){const n=document.createElement('div');n.className='bubble '+who;n.textContent=text;$('messages').append(n);$('messages').scrollTop=$('messages').scrollHeight;}
function say(text){if(!enabledVoice||!('speechSynthesis' in window))return;window.speechSynthesis.cancel();const utterance=new SpeechSynthesisUtterance(text);utterance.lang=profile?.language||'en-IN';window.speechSynthesis.speak(utterance);}
async function call(endpoint,body){const response=await fetch('/api/widget/'+encodeURIComponent(agentId)+(endpoint?'/'+endpoint:''),body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{});const data=await response.json();if(!response.ok)throw new Error(data.error);return data;}
function show(data){bubble(data.text,'agent');say(data.text);$('actions').replaceChildren();for(const action of data.actions||[]){const button=document.createElement('button');button.type='button';button.textContent=action.label;button.onclick=()=>send(action.value,action.label);$('actions').append(button);}available=data.slots||[];$('slots').classList.toggle('hidden',!available.length);if(available.length){$('date').replaceChildren(...[...new Set(available.map(x=>x.slice(0,10)))].map(x=>new Option(x,x)));updateTime();}}
function updateTime(){$('time').replaceChildren(...available.filter(x=>x.startsWith($('date').value)).map(x=>new Option(x.slice(11),x)));}
$('date').onchange=updateTime;$('selectSlot').onclick=()=>send($('time').value,$('time').value.replace('T',' at '));
async function start(){if(busy)return;busy=true;try{profile=await call('');$('localAudio').classList.toggle('hidden',!profile.whisper||!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder);$('receptionName').textContent=profile.name;$('intro').textContent=profile.intro;const d=await call('session',{});session=d.session;$('messages').replaceChildren();show(d);status('Ready. English workflows; speech recognition depends on your browser.');}catch(e){status(e.message);}finally{busy=false;}}
async function send(message,label=message){if(busy||!session||!message.trim())return;busy=true;$('message').value='';bubble(label,'visitor');$('actions').replaceChildren();$('slots').classList.add('hidden');status('Thinking…');try{show(await call('turn',{session,message}));status('Ready');}catch(e){status(e.message+' You can retry or start over.');}finally{busy=false;}}
$('messageForm').onsubmit=e=>{e.preventDefault();send($('message').value);};
$('reset').onclick=start;$('voiceToggle').onclick=()=>{enabledVoice=!enabledVoice;$('voiceToggle').setAttribute('aria-pressed',String(enabledVoice));$('voiceToggle').textContent=enabledVoice?'Turn spoken replies off':'Enable spoken replies';if(enabledVoice)say('Spoken replies enabled.');else window.speechSynthesis?.cancel();};
if(!speech){$('mic').disabled=true;$('mic').title='Speech recognition unavailable in this browser. Type instead.';}else{
$('mic').onclick=()=>{if(busy)return;const recognition=new speech();recognition.lang=profile?.language||'en-IN';recognition.interimResults=false;recognition.maxAlternatives=1;recognition.onstart=()=>{$('mic').classList.add('listening');status('Listening…');};recognition.onresult=e=>{const text=e.results[0][0].transcript;$('message').value=text;status('Review the recognized text, then send.');};recognition.onerror=e=>status('Microphone / speech recognition unavailable: '+e.error+'. Type instead.');recognition.onend=()=>$('mic').classList.remove('listening');window.speechSynthesis?.cancel();try{recognition.start();}catch{status('Unable to start microphone. Type instead.');}};}
// Optional explicitly consented recording. Audio is processed by local Whisper only.
let recorder,stream,parts=[],stopTimer;
$('localMic').onclick=async()=>{
 if(recorder?.state==='recording'){recorder.stop();return;}
 if(!session||busy)return;
 if(!confirm('Allow this recording to be sent to the Voxmora server for local speech transcription? Raw audio is deleted after processing.'))return;
 try{
  stream=await navigator.mediaDevices.getUserMedia({audio:true});
  recorder=new MediaRecorder(stream);parts=[];
  recorder.ondataavailable=e=>{if(e.data.size)parts.push(e.data);};
  recorder.onstop=async()=>{
   clearTimeout(stopTimer);stream.getTracks().forEach(t=>t.stop());$('localMic').textContent='Record with local Whisper';
   const audio=new Blob(parts,{type:recorder.mimeType});parts=[];
   if(audio.size>5*1024*1024){status('Recording too large. Please record a shorter message.');return;}
   const data=new FormData();data.append('audio',audio,'recording.webm');data.append('session',session);data.append('consent','true');
   busy=true;status('Transcribing locally…');
   try{const r=await fetch('/api/widget/'+encodeURIComponent(agentId)+'/transcribe',{method:'POST',body:data});const d=await r.json();if(!r.ok)throw Error(d.error||'Transcription failed.');$('message').value=d.text;status('Review and send the recognized text.');}
   catch(e){status(e.message);}finally{busy=false;}
  };
  recorder.start();$('localMic').textContent='Stop recording';status('Recording (max 30 seconds)…');stopTimer=setTimeout(()=>{if(recorder.state==='recording')recorder.stop();},30000);
 }catch(e){stream?.getTracks().forEach(t=>t.stop());status('Microphone unavailable: '+e.message);}
};
start();
