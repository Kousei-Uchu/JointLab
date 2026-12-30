// Exploded view, and Assemble: tap a face on a part, then the face it goes against. The arrangement is kept per file.
const Assemble=(()=>{
 const V=()=>new THREE.Vector3(),Qn=()=>new THREE.Quaternion();
 let on=false,spread=0,first=null,last=null,down=null,tools,saved={},placed=new Set(),history=[];
 const say=t=>{$('note').textContent=t};
 // how far part i is drawn from where it is. Spreading from a point on the floor keeps every part above it.
 function offset(i){if(!spread)return V();return sim.bodies[i].x.clone().sub(new THREE.Vector3(sim.wall.c.x,sim.wall.c.y,sim.floor)).multiplyScalar(spread)}
 // the flat face around one triangle: centre, normal, area and outline edges, in the part's own frame
 function face(mesh,start){
  const g=mesh.geometry,a=g.attributes.position,count=a.count/3,at=i=>V().fromBufferAttribute(a,i);
  const key=i=>Math.round(a.getX(i)*100)+','+Math.round(a.getY(i)*100)+','+Math.round(a.getZ(i)*100);
  let map=g.userData.touching;
  if(!map){map=g.userData.touching=new Map();for(let t=0;t<count;t++)for(let k=0;k<3;k++){const s=key(t*3+k);(map.get(s)||map.set(s,[]).get(s)).push(t)}}
  const tri=t=>{const p=[at(t*3),at(t*3+1),at(t*3+2)],c=p[1].clone().sub(p[0]).cross(p[2].clone().sub(p[0]));return{p,area:c.length()/2,n:c.normalize()}};
  const seed=tri(start),seen=new Set([start]),queue=[start],edges=new Map(),centre=V(),normal=V();let area=0;
  while(queue.length){const t=queue.pop(),f=tri(t);area+=f.area;normal.addScaledVector(f.n,f.area);
   centre.addScaledVector(f.p[0].clone().add(f.p[1]).add(f.p[2]),f.area/3);
   for(let k=0;k<3;k++){const s=key(t*3+k),e=key(t*3+(k+1)%3),id=s<e?s+'|'+e:e+'|'+s;
    if(edges.has(id))edges.delete(id);else edges.set(id,f.p[(k+1)%3].clone().sub(f.p[k]));
    for(const o of map.get(s))if(!seen.has(o)){const h=tri(o);
     if(h.area&&h.n.dot(seed.n)>.999&&Math.abs(h.p[0].clone().sub(seed.p[0]).dot(seed.n))<.05){seen.add(o);queue.push(o)}}}}
  return{centre:centre.divideScalar(area||1),normal:normal.normalize(),area,edges:[...edges.values()]}}
 // which way a face's square edges run, measured in the plane (u,v). null if it has no square edges.
 function squareAngle(edges,q,u,v){let s=0,c=0,total=0;
  for(const e of edges){const d=e.clone().applyQuaternion(q),L=d.length(),a=Math.atan2(d.dot(v),d.dot(u));s+=L*Math.sin(4*a);c+=L*Math.cos(4*a);total+=L}
  return Math.hypot(s,c)>total*.5?Math.atan2(s,c)/4:null}
 const group=i=>[...linked(sim.bodies[i])].map(b=>sim.bodies.indexOf(b));
 function remember(list){history.push(list.map(i=>{const b=sim.bodies[i];return{i,x:b.x.clone(),q:b.q.clone(),fix:b.fix,was:placed.has(i)}}))}
 function hold(i){const b=sim.bodies[i];b.px.copy(b.x);b.fix=true;b.fly=0;b.ox=null;placed.add(i)}
 function rotate(list,R,about,to){for(const i of list){const b=sim.bodies[i];b.x.sub(about).applyQuaternion(R).add(to);b.q.premultiply(R).normalize();hold(i)}
  sim.joints.forEach(k=>k.rest=bend(k))}
 function mark(i,v){if(meshes[i])meshes[i].material.emissive.setHex(v?0x885500:0)}
 function tap(e){
  scene.updateMatrixWorld(true);const pick=gpuPick(e);if(!pick)return;ray.setFromCamera(ndc(e),cam);
  const hit=ray.intersectObject(pick.object)[0];if(!hit)return;
  const i=pick.object.userData.i,f=face(pick.object,hit.faceIndex);
  if(!first){first={i,f};mark(i,true);say('Now tap the face it goes against.');return}
  const list=group(first.i);
  if(list.includes(i)){mark(first.i,false);first={i,f};mark(i,true);say('Now tap the face it goes against.');return}
  const A=sim.bodies[first.i],B=sim.bodies[i];
  const from=first.f.centre.clone().applyQuaternion(A.q).add(A.x),na=first.f.normal.clone().applyQuaternion(A.q),nb=f.normal.clone().applyQuaternion(B.q);
  // a face much bigger than the part's (a floor, a board top): put it where you tapped, otherwise centre to centre
  const to=f.area>first.f.area*3?toModel(hit.point):f.centre.clone().applyQuaternion(B.q).add(B.x);
  const R=Qn().setFromUnitVectors(na,nb.clone().negate()),u=new THREE.Vector3(1,0,0).cross(nb);
  if(u.lengthSq()<1e-4)u.set(0,1,0).cross(nb);u.normalize();const v=nb.clone().cross(u);
  const a=squareAngle(first.f.edges,R.clone().multiply(A.q),u,v),b=squareAngle(f.edges,B.q,u,v);
  if(a!==null&&b!==null){let t=b-a;t-=Math.round(t/(Math.PI/2))*Math.PI/2;R.premultiply(Qn().setFromAxisAngle(nb,t))}
  remember([...list,...group(i)]);rotate(list,R,from,to);for(const k of group(i))hold(k);
  mark(first.i,false);last={list,n:nb,u,at:to};first=null;say('Placed. Turn or flip it, or tap the next part.');log('viewer','assemble p'+list[0]+' onto p'+i)}
 function turn(deg){if(!last)return say('Place a part first.');remember(last.list);rotate(last.list,Qn().setFromAxisAngle(last.n,deg*Math.PI/180),last.at,last.at)}
 function flip(){if(!last)return say('Place a part first.');remember(last.list);
  const mid=V();last.list.forEach(i=>mid.add(sim.bodies[i].x));mid.divideScalar(last.list.length);rotate(last.list,Qn().setFromAxisAngle(last.u,Math.PI),mid,mid);
  let low=1e9;for(const i of last.list){const b=sim.bodies[i];for(const p of b.pts)low=Math.min(low,world(b,p).sub(last.at).dot(last.n))}
  for(const i of last.list){sim.bodies[i].x.addScaledVector(last.n,-low);hold(i)}}
 function undo(){const step=history.pop();if(!step)return say('Nothing to undo.');
  for(const s of step){const b=sim.bodies[s.i];b.x.copy(s.x);b.q.copy(s.q);b.px.copy(b.x);b.fix=s.fix;b.ox=null;s.was?placed.add(s.i):placed.delete(s.i)}
  sim.joints.forEach(k=>k.rest=bend(k));last=null}
 const url=()=>'/api/models/'+id+'/arrangement';
 async function save(){const parts={};for(const i of placed){const b=sim.bodies[i];parts[M.pieces[i]]={x:b.x.toArray(),q:b.q.toArray()}}
  try{await j(url(),{method:'POST',body:JSON.stringify({parts})});saved=parts;say('Saved. This file now opens arranged like this.')}catch(e){say('Could not save the arrangement: '+e.message)}}
 async function forget(){try{await j(url(),{method:'POST',body:JSON.stringify({parts:{}})});saved={};load(M);makeOverlay();say('Saved arrangement removed.')}catch(e){say('Could not remove it: '+e.message)}}
 function apply(){if(!M.pieces)return;let any=false;
  M.pieces.forEach((name,i)=>{const s=saved[name],b=sim.bodies[i];if(!s||!b)return;b.x.fromArray(s.x);b.q.fromArray(s.q);hold(i);any=true});
  if(any)sim.joints.forEach(k=>k.rest=bend(k))}
 function start(v){on=v;[...grabs].forEach(drop);gz.detach();if(first)mark(first.i,false);first=null;tools.style.display=v?'contents':'none';
  say(v?'Tap a face on the part you want to move.':M.note)}
 return{
  offset,holds:()=>on||spread>0,
  down(e){if(!(on||spread))return false;down=[e.clientX,e.clientY];drags.set(e.pointerId,{at:down});return true},   // dragging still orbits
  up(e){if(on&&down&&e.type==='pointerup'&&Math.hypot(e.clientX-down[0],e.clientY-down[1])<6){if(spread)say('Set Explode back to zero to place parts.');else tap(e)}down=null},
  loaded(){placed=new Set();history=[];first=last=null;apply()},
  async attach(){
   const l=document.createElement('label');l.innerHTML='Explode <input type="range" min="0" max="2" step="0.02" value="0">';bar.appendChild(l);
   const r=l.querySelector('input');r.oninput=()=>{[...grabs].forEach(drop);gz.detach();spread=+r.value};r.onchange=()=>r.blur();
   button('Assemble',b=>{start(!on);b.className=on?'on':''});
   tools=document.createElement('span');tools.style.display='none';bar.appendChild(tools);
   for(const[t,f]of[['Turn 90°',()=>turn(90)],['Turn 15°',()=>turn(15)],['Flip',flip],['Undo',undo],['Save arrangement',save],['Forget saved',forget]]){const b=document.createElement('button');b.textContent=t;b.onclick=f;tools.appendChild(b)}
   try{saved=(await j(url())).parts||{}}catch(e){console.warn('arrangement '+e.message)}apply()}}})();
