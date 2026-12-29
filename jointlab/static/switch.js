// Forge can change which model is on screen. Every open viewer follows, and one in AR swaps the model without leaving AR.
// (The live preview window, ?follow=1, already follows the viewer, so it does nothing here.)
(()=>{
 if(new URLSearchParams(location.search).get('follow')==='1')return;
 let seen=null,busy=false,swapped=false;
 setInterval(async()=>{
  if(busy)return;busy=true;
  try{
   // leaving AR after a swap: reload once, so the page's panels and buttons belong to the new model
   if(swapped&&!xr){location.replace('/?id='+id);return}
   const now=await j('/api/current');
   if(now.seq===seen)return;
   const first=seen===null;
   if(!now.id||now.id===id||(first&&id)){seen=now.seq;return}
   const s=await j('/api/models/'+now.id);
   if(s.status==='queued'||s.status==='analyzing')return;          // look again when it has been solved
   seen=now.seq;
   if(s.status!=='ready')return;
   if(!xr){location.replace('/?id='+now.id);return}
   const rig=await j('/api/models/'+now.id+'/rig');
   await flush();
   id=now.id;swapped=true;
   if(rig.slots)hw=await j('/api/models/'+id+'/slots');
   xr.last=undefined;load(rig);makeOverlay();                      // the same steps as Reset in AR
   log('viewer','switched to '+rig.name);
  }catch(e){console.warn('model switch',e)}
  finally{busy=false}
 },1000);
})();
