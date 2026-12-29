// Live preview. A normal viewer publishes its pose and studio; one opened with ?follow=1 only shows them.
(()=>{
 const follow=new URLSearchParams(location.search).get('follow')==='1';
 let seq=0,last='',busy=false;
 const post=b=>fetch('/api/live',{method:'POST',body:b});
 async function publish(){
  const body=JSON.stringify({id,state:state(),scale,...Studio.live()});
  if(body!==last){await post(body);last=body}}
 async function show(){
  const r=await(await fetch('/api/live?after='+seq)).json();
  if(!r.data){if(r.seq<seq)seq=0;return}
  if(r.data.id!==id){location.replace('/?follow=1&id='+r.data.id);return}
  seq=r.seq;paused=true;setScale(r.data.scale||1);
  r.data.state.forEach((s,i)=>{const b=sim.bodies[i];if(!b)return;b.x.fromArray(s.p);b.px.copy(b.x);b.q.fromArray(s.q)});
  Studio.follow(r.data.studio,r.data.lit)}
 setInterval(async()=>{
  if(busy)return;busy=true;
  try{
   if(typeof sim!=='undefined'&&sim&&document.getElementById('studio'))await(follow?show():publish());
   else if(follow&&!id){const r=await(await fetch('/api/live?after=0')).json();if(r.data)location.replace('/?follow=1&id='+r.data.id)}
  }catch(e){console.warn('live preview',e)}
  busy=false},200);
 if(follow){const s=document.createElement('style');s.textContent='body *{visibility:hidden!important}#v{position:fixed!important;inset:0!important;width:100vw!important;height:100vh!important}canvas{visibility:visible!important}';document.head.appendChild(s)}
})();
