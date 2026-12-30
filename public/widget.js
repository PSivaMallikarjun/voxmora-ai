(() => {
  const script=document.currentScript;
  if(!script||!script.dataset.agent)return;
  const base=new URL(script.src).origin, id=script.dataset.agent;
  if(!/^[\w-]+$/.test(id)||document.querySelector('[data-voxmora-widget="'+id+'"]'))return;
  const mount=()=>{
    const host=document.createElement('div');host.dataset.voxmoraWidget=id;
    Object.assign(host.style,{position:'fixed',bottom:'18px',right:'18px',zIndex:'2147483000',fontFamily:'system-ui,sans-serif'});
    const button=document.createElement('button');button.type='button';button.textContent='Talk to AI reception';button.setAttribute('aria-expanded','false');button.setAttribute('aria-controls','voxmora-receptionist-'+id);
    Object.assign(button.style,{background:'#087e81',color:'#fff',border:'0',borderRadius:'24px',padding:'14px 18px',fontWeight:'650',fontSize:'14px',cursor:'pointer',boxShadow:'0 8px 24px #12343f35',display:'block',marginLeft:'auto'});
    const frame=document.createElement('iframe');frame.id='voxmora-receptionist-'+id;frame.title='Voxmora AI receptionist';frame.allow='microphone';frame.hidden=true;
    Object.assign(frame.style,{display:'none',border:'0',borderRadius:'16px',width:'min(400px, calc(100vw - 36px))',height:'min(650px, calc(100dvh - 100px))',boxShadow:'0 10px 30px #12343f33',background:'#fff',marginBottom:'10px'});
    button.addEventListener('click',()=>{const open=frame.hidden;if(open&&!frame.src)frame.src=base+'/receptionist?agent='+encodeURIComponent(id);frame.hidden=!open;frame.style.display=open?'block':'none';button.textContent=open?'Close receptionist':'Talk to AI reception';button.setAttribute('aria-expanded',String(open));});
    host.append(frame,button);document.body.append(host);
  };if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount,{once:true});else mount();
})();
