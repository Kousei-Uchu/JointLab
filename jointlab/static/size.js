// Size picture: the model uncurled (or as posed), turned square, measured in mm and drawn with its dimensions.
const Size=(()=>{
 const UP=new THREE.Vector3(0,0,1);
 // Uncurl the longest chain of joints: each segment is turned about the vertical to run the same way, carrying everything past it.
 // Rises and dips are kept, and so is anything branching off (legs, wings).
 function uncurl(){
  const B=sim.bodies,near=B.map(()=>[]);
  sim.joints.forEach(k=>{const A=B[k.a],p=(k.hinge?k.anchors[0][0].clone().add(k.anchors[1][0]).multiplyScalar(.5):k.la.clone()).applyQuaternion(A.q).add(A.x);
   const at={p};near[k.a].push({to:k.b,at});near[k.b].push({to:k.a,at})});
  const walk=from=>{const via=new Map([[from,null]]),q=[from];let last=from;while(q.length){last=q.shift();for(const e of near[last])if(!via.has(e.to)){via.set(e.to,{from:last,at:e.at});q.push(e.to)}}return{last,via}};
  let best=[];
  for(let i=0;i<B.length;i++){const end=walk(walk(i).last);const path=[];for(let n=end.last;n!==null;n=end.via.get(n)?.from??null)path.push({body:n,at:end.via.get(n)?.at});if(path.length>best.length)best=path}
  if(best.length<3)return false;
  const chain=best.reverse(),pts=[B[chain[0].body].x,...chain.slice(1).map(c=>c.at.p),B[chain[chain.length-1].body].x];
  const lead=Math.atan2(pts[1].y-pts[0].y,pts[1].x-pts[0].x);   // every link runs the way the first one does
  for(let i=1;i<chain.length;i++){
   const d=pts[i+1].clone().sub(pts[i]);if(Math.hypot(d.x,d.y)<.5)continue;
   const turnBy=new THREE.Quaternion().setFromAxisAngle(UP,lead-Math.atan2(d.y,d.x)),pivot=pts[i].clone();
   const past=new Set([chain[i].body]),q=[chain[i].body];
   while(q.length){const n=q.shift();for(const e of near[n])if(e.to!==chain[i-1].body&&!past.has(e.to)){past.add(e.to);q.push(e.to)}}
   const move=p=>p.sub(pivot).applyQuaternion(turnBy).add(pivot);
   past.forEach(n=>{move(B[n].x);B[n].q.premultiply(turnBy)});
   const moved=new Set([pts[i]]);past.forEach(n=>near[n].forEach(e=>{if(past.has(e.to)&&!moved.has(e.at.p)){moved.add(e.at.p);move(e.at.p)}}));
   for(let j=i+1;j<pts.length-1;j++)if(!moved.has(pts[j]))move(pts[j]);
  }
  return true}
 function points(){const out=[];meshes.forEach((m,i)=>{const b=sim.bodies[i],a=m.geometry.attributes.position,step=Math.max(1,a.count/20000|0);
   for(let k=0;k<a.count;k+=step)out.push(new THREE.Vector3().fromBufferAttribute(a,k).applyQuaternion(b.q).add(b.x))});return out}
 const extent=(pts,yaw)=>{const box=new THREE.Box3(),v=new THREE.Vector3();pts.forEach(p=>box.expandByPoint(v.copy(p).applyAxisAngle(UP,yaw)));return box};
 // the turn about vertical with the smallest footprint, with the longer side along X
 function square(pts){let best=0,area=Infinity;for(let d=-90;d<90;d+=.5){const s=extent(pts,d*Math.PI/180).getSize(new THREE.Vector3());if(s.x>=s.y&&s.x*s.y<area-1e-6){area=s.x*s.y;best=d*Math.PI/180}}return best}
 function measure(straighten,pose){
  const kept=sim.bodies.map(b=>[b.x.clone(),b.q.clone()]);
  try{if(pose)sim.bodies.forEach((b,i)=>{b.x.fromArray(pose[i][0]);b.q.fromArray(pose[i][1])});
   const uncurled=straighten&&uncurl(),pts=points(),yaw=square(pts),box=extent(pts,yaw),s=box.getSize(new THREE.Vector3());
   const group=new THREE.Group();group.rotation.z=yaw;
   meshes.forEach((m,i)=>{const c=new THREE.Mesh(m.geometry,m.material);c.position.copy(sim.bodies[i].x);c.quaternion.copy(sim.bodies[i].q);group.add(c)});
   const turn=new THREE.Matrix4().makeRotationZ(yaw),one=new THREE.Vector3(1,1,1);
   const matrices=meshes.map((o,i)=>turn.clone().multiply(new THREE.Matrix4().compose(sim.bodies[i].x,sim.bodies[i].q,one)).multiply(new THREE.Matrix4().makeTranslation(-o.userData.c.x,-o.userData.c.y,-o.userData.c.z)).toArray().map(v=>+v.toFixed(4)));
   return{matrices,group,box,length:s.x,width:s.y,height:s.z,uncurled}}
  finally{sim.bodies.forEach((b,i)=>{b.x.copy(kept[i][0]);b.q.copy(kept[i][1])})}}
 function view(r,m,axis,pxPerMm){
  const c=m.box.getCenter(new THREE.Vector3()),w=(axis==='side'?m.length:m.width),W=Math.max(2,Math.ceil(w*pxPerMm)),H=Math.max(2,Math.ceil(m.height*pxPerMm));
  const cam=new THREE.OrthographicCamera(-w/2,w/2,m.height/2,-m.height/2,.1,1e5);cam.up.set(0,0,1);
  cam.position.copy(c).add(axis==='side'?new THREE.Vector3(0,-5000,0):new THREE.Vector3(5000,0,0));cam.lookAt(c);
  const scene=new THREE.Scene(),sun=new THREE.DirectionalLight(0xffffff,.5);sun.position.copy(cam.position).add(new THREE.Vector3(1000,0,3000));
  scene.add(m.group,new THREE.HemisphereLight(0xffffff,0x555566,.85),sun);r.setSize(W,H);r.render(scene,cam);return{W,H,image:r.domElement}}
 function draw(m){
  const r=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true,alpha:true}),k=1100/Math.max(m.length+m.width,m.height*1.6),gap=170,pad=120;
  const out=document.createElement('canvas');out.width=Math.ceil((m.length+m.width)*k)+pad*2+gap;out.height=Math.ceil(m.height*k)+pad*2;
  const g=out.getContext('2d');g.fillStyle='#fff';g.fillRect(0,0,out.width,out.height);
  g.strokeStyle=g.fillStyle='#222';g.lineWidth=2;g.font='30px system-ui,sans-serif';g.textAlign='center';g.textBaseline='middle';
  const rule=(x1,y1,x2,y2,text)=>{const up=x1===x2;g.beginPath();g.moveTo(x1,y1);g.lineTo(x2,y2);
   for(const[x,y]of[[x1,y1],[x2,y2]]){g.moveTo(x-(up?10:0),y-(up?0:10));g.lineTo(x+(up?10:0),y+(up?0:10))}g.stroke();
   g.save();g.translate((x1+x2)/2-(up?28:0),(y1+y2)/2+(up?0:30));if(up)g.rotate(-Math.PI/2);g.fillText(text,0,0);g.restore()};
  const mm=v=>v.toFixed(0)+' mm';
  let x=pad;for(const[axis,label,size]of[['side','Length',m.length],['end','Width',m.width]]){
   const v=view(r,m,axis,k);g.drawImage(v.image,x,pad);rule(x,pad+v.H+20,x+v.W,pad+v.H+20,label+' '+mm(size));
   if(axis==='side')rule(x-30,pad,x-30,pad+v.H,'Height '+mm(m.height));x+=v.W+gap}
  r.dispose();r.forceContextLoss();return out}
 const current=()=>sim.bodies.map(b=>[b.x.toArray(),b.q.toArray()]);
 return{measure,draw,current,picture(straighten){const m=measure(straighten),a=document.createElement('a');
  a.href=draw(m).toDataURL('image/png');a.download=(M.name||'model').replace(/\.\w+$/,'')+'-size.png';a.click();
  if(straighten&&!m.uncurled)$('note').textContent='No chain of joints to uncurl, so it was measured as it is.'}}
})();
// Forge, showing this page in a frame, asks for the picture. Only a page on this PC is answered.
let answering;                                   // Forge repeats a request until answered; build each scene once
addEventListener('message',async e=>{
 if(e.data?.type!=='size-request'||!/^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(e.origin))return;
 if(typeof meshes==='undefined'||!meshes?.length||!sim)return;            // still solving: Forge asks again
 if(e.data.scene){if(answering===e.data.asked)return;answering=e.data.asked}
 // a pose kept by Forge is only used if it still fits this model
 const fits=e.data.pose?.length===sim.bodies.length,m=Size.measure(e.data.uncurl,fits?e.data.pose:null);
 // for a Blender picture Forge also needs the posed model itself
 let scene=null,error=null;
 if(e.data.scene)try{const r=await fetch('/api/models/'+new URLSearchParams(location.search).get('id')+'/sizescene',{method:'POST',body:JSON.stringify({matrices:m.matrices,size:{length:m.length,width:m.width,height:m.height}})}),d=await r.json();
  if(!r.ok)throw new Error(d.error||r.status);scene=d}catch(x){error=x.message}
 e.source.postMessage({type:'size',scene,error,asked:e.data.asked,length:m.length,width:m.width,height:m.height,png:Size.draw(m).toDataURL('image/png'),
  pose:Size.current(),stale:!!e.data.pose&&!fits},e.origin)});
