// Exploded view, and Assemble: tap a face on a part, then the face it goes against. The arrangement is kept per file.
const Assemble=(()=>{
 const V=()=>new THREE.Vector3(),Qn=()=>new THREE.Quaternion();
 let snap=false,on=false,spread=0,repeating=false,held=null,bases=new Set(),first=null,last=null,down=null,tools,saved={},placed=new Set(),history=[];
 const say=t=>{$('note').textContent=t;if(xr)drawPanel(t)};   // in the headset the menu's top bar shows it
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
  if(repeating&&last&&!first){if(!last.list.includes(i))again(i,f,hit.point);return}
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
  for(const k of group(i))bases.add(k);mark(first.i,false);last={list,n:nb,u,at:to,area:first.f.area};first=null;say('Placed. Turn or flip it, or tap the next part.');log('viewer','assemble p'+list[0]+' onto p'+i)}
 // Copies of one object share their triangle order, so three matching corners give the turn between two of them.
 function corners(i){const a=meshes[i].geometry.attributes.position,mean=V(),p=V();for(let k=0;k<a.count;k++)mean.add(p.fromBufferAttribute(a,k));mean.divideScalar(a.count);return{a,mean}}
 function frame(a){const p=k=>V().fromBufferAttribute(a,k),o=p(0),x=p(1).sub(o).normalize(),z=x.clone().cross(p(2).sub(o)).normalize();return Qn().setFromRotationMatrix(new THREE.Matrix4().makeBasis(x,z.clone().cross(x),z))}
 function twin(src,i){const a=meshes[src].geometry.attributes.position,b=meshes[i].geometry.attributes.position;if(i===src||a.count!==b.count)return null;
  const s=corners(src),t=corners(i),R=frame(s.a).multiply(frame(t.a).invert());   // turns copy i to sit like the source
  for(let k=0;k<a.count;k+=Math.max(1,a.count/60|0)){const x=V().fromBufferAttribute(b,k).sub(t.mean).applyQuaternion(R),y=V().fromBufferAttribute(a,k).sub(s.mean);if(x.distanceTo(y)>.1)return null}
  return{R,mean:t.mean,from:s.mean}}
 // put the nearest unused copy of the last part against this face, the same way round as the last one
 function again(target,f,point){const src=last.list[0],S=sim.bodies[src],B=sim.bodies[target],nb=f.normal.clone().applyQuaternion(B.q),centre=f.centre.clone().applyQuaternion(B.q).add(B.x);
  const to=f.area>last.area*3?toModel(point):centre,Rn=Qn().setFromUnitVectors(last.n,nb);let best=null;
  sim.bodies.forEach((b,i)=>{if(placed.has(i)||i===target||linked(b).size>1)return;const d=b.x.distanceTo(to);if(best&&d>=best.d)return;const t=twin(src,i);if(t)best={i,d,t}});
  if(!best)return say('No unused copy of that part is left.');
  const{i,t}=best,b=sim.bodies[i],at=t.from.clone().applyQuaternion(S.q).add(S.x).sub(last.at).applyQuaternion(Rn).add(to),q=Rn.clone().multiply(S.q).multiply(t.R);
  remember([i,target]);b.q.copy(q).normalize();b.x.copy(at).sub(t.mean.clone().applyQuaternion(b.q));hold(i);hold(target);bases.add(target);
  last={list:[i],n:nb,u:last.u.clone().applyQuaternion(Rn),at:to,area:last.area};say('Placed a copy. Tap the next square.')}
 // Dragging a part slides it across the model. Letting go drops it onto what is under it, squared and centred in a recess.
 function under(origin,dir,skip){scene.updateMatrixWorld(true);const o=toWorld(origin),d=toWorld(origin.clone().add(dir)).sub(o).normalize();
  return new THREE.Raycaster(o,d).intersectObjects(meshes.filter((m,k)=>!skip.includes(k)))[0]}
 const DOWN=new THREE.Vector3(0,0,-1);
 function drop_(list,reach){const i=list[0],b=sim.bodies[i],hit=under(b.x.clone().add(new THREE.Vector3(0,0,size*2)),DOWN,list);
  const lowest=()=>{let z=1e9;for(const k of list){const c=sim.bodies[k];for(const p of c.pts)z=Math.min(z,world(c,p).z)}return z};
  for(const k of list){meshes[k].position.copy(sim.bodies[k].x);meshes[k].quaternion.copy(sim.bodies[k].q)}   // rays see the drawn meshes: bring them up to date
  let low=lowest();
  if(reach!==undefined&&(!hit||low-toModel(hit.point).z>reach))return false;   // let go in the air: a normal release
  if(!hit){for(const k of list){sim.bodies[k].x.z+=sim.floor-low;hold(k)}return say('Put on the floor.')}
  const target=hit.object.userData.i,B=sim.bodies[target],f=face(hit.object,hit.faceIndex),n=f.normal.clone().applyQuaternion(B.q),centre=f.centre.clone().applyQuaternion(B.q).add(B.x);
  if(n.z<.9){if(reach!==undefined)return false;say('No flat face under it: tap the faces instead.');return}
  const self=new THREE.Raycaster();scene.updateMatrixWorld(true);const from=toWorld(new THREE.Vector3(b.x.x,b.x.y,low-1));
  self.set(from,toWorld(new THREE.Vector3(b.x.x,b.x.y,low)).sub(from).normalize());const own=self.intersectObject(meshes[i])[0],g=own&&face(meshes[i],own.faceIndex);
  if(g){const down=g.normal.clone().applyQuaternion(b.q);   // level it if the hand left it tilted
   if(down.dot(DOWN)>.7){const about=b.x.clone();rotate(list,Qn().setFromUnitVectors(down.normalize(),n.clone().negate()),about,about);low=lowest()}}
  if(g){const u=new THREE.Vector3(1,0,0),v=new THREE.Vector3(0,1,0),a=squareAngle(g.edges,b.q,u,v),c=squareAngle(f.edges,B.q,u,v);
   if(a!==null&&c!==null){let t=c-a;t-=Math.round(t/(Math.PI/2))*Math.PI/2;const R=Qn().setFromAxisAngle(n,t),about=b.x.clone();rotate(list,R,about,about)}}
  const recess=g&&f.area<g.area*2.5,move=new THREE.Vector3(0,0,toModel(hit.point).z-low);
  if(recess){const mine=g.centre.clone().applyQuaternion(b.q).add(b.x);move.x=centre.x-mine.x;move.y=centre.y-mine.y}
  for(const k of list){sim.bodies[k].x.add(move);hold(k)}hold(target);bases.add(target);sim.joints.forEach(k=>k.rest=bend(k));
  last={list,n,u:new THREE.Vector3(1,0,0),at:recess?centre:new THREE.Vector3(b.x.x,b.x.y,toModel(hit.point).z),area:g?g.area:f.area};say(recess?'Snapped into the recess.':'Placed.');return true}
 // Headset: parts are carried by the hands, with physics running.
 const level=(e,z)=>{ray.setFromCamera(ndc(e),cam);const w=ray.ray.intersectPlane(new THREE.Plane(new THREE.Vector3(0,0,1),-toWorld(new THREE.Vector3(0,0,z)).z),V());return w&&toModel(w)};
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
  // entering the headset: the mouse modes would stop physics, so they are switched off
  vr(){if(on)start(false);spread=0;for(const e of bar.querySelectorAll('input[max="2"]'))e.value=0;for(const b of bar.querySelectorAll('button'))if(b.textContent==='Assemble')b.className=''},
  lift(i){if(!snap||bases.has(i))return;const list=group(i);remember(list);for(const k of list)if(placed.delete(k))sim.bodies[k].fix=false},
  release(g){if(!snap)return false;const list=group(g.i);
   if(bases.has(g.i)||grabs.some(x=>x!==g&&list.includes(x.i)))return false;return drop_(list,40)===true},
  pinch(w){if(!repeating||!last)return false;const hit=under(w.clone().add(new THREE.Vector3(0,0,20)),DOWN,[]);
   if(!hit||!bases.has(hit.object.userData.i)||w.z-toModel(hit.point).z>25)return false;
   again(hit.object.userData.i,face(hit.object,hit.faceIndex),hit.point);return true},
  press(n){if(n==='Snap'){snap=!snap;if(!snap)repeating=false;say(snap?'Let go over a square to snap':'Snapping off')}
   else if(n==='Repeat'){if(!snap||!last)return say('Turn Snap on and place one part first');repeating=!repeating;say(repeating?'Pinch each square for a copy':'Repeat off')}
   else if(n==='Undo')undo();else save()},
  get snapping(){return snap},get repeating(){return repeating},
  down(e){if(!(on||spread))return false;down=[e.clientX,e.clientY];held=null;
   const pick=on&&!spread&&e.button===0&&gpuPick(e);
   // a part slides; the background, and anything with parts on it, orbits
   if(pick&&!bases.has(pick.object.userData.i))held={id:e.pointerId,list:group(pick.object.userData.i),z:toModel(pick.point).z,from:null,moved:false};
   else drags.set(e.pointerId,{at:down});return true},
  move(e){if(!held||held.id!==e.pointerId)return false;if(!held.moved&&Math.hypot(e.clientX-down[0],e.clientY-down[1])<6)return true;
   if(!held.moved){held.moved=true;remember(held.list);held.from=level({clientX:down[0],clientY:down[1]},held.z)}
   const to=level(e,held.z);if(to&&held.from){const d=to.clone().sub(held.from);for(const k of held.list){sim.bodies[k].x.add(d);hold(k)}held.from=to}return true},
  up(e){const h=held;held=null;if(h&&h.moved){down=null;return drop_(h.list)}
   if(on&&down&&e.type==='pointerup'&&Math.hypot(e.clientX-down[0],e.clientY-down[1])<6){if(spread)say('Set Explode back to zero to place parts.');else tap(e)}down=null},
  loaded(){bases=new Set();placed=new Set();history=[];first=last=null;apply()},
  async attach(){
   const l=document.createElement('label');l.innerHTML='Explode <input type="range" min="0" max="2" step="0.02" value="0">';bar.appendChild(l);
   const r=l.querySelector('input');r.oninput=()=>{[...grabs].forEach(drop);gz.detach();spread=+r.value};r.onchange=()=>r.blur();
   button('Assemble',b=>{start(!on);b.className=on?'on':''});
   tools=document.createElement('span');tools.style.display='none';bar.appendChild(tools);
   const rep=document.createElement('button');rep.textContent='Repeat';tools.appendChild(rep);
   rep.onclick=()=>{repeating=!repeating;rep.className=repeating?'on':'';if(first)mark(first.i,false);first=null;say(repeating?(last?'Tap each square that should get another copy.':'Place one part first, then tap the other squares.'):'Tap a face on the part you want to move.')};
   for(const[t,f]of[['Turn 90°',()=>turn(90)],['Turn 15°',()=>turn(15)],['Flip',flip],['Undo',undo],['Save arrangement',save],['Forget saved',forget]]){const b=document.createElement('button');b.textContent=t;b.onclick=f;tools.appendChild(b)}
   try{saved=(await j(url())).parts||{}}catch(e){console.warn('arrangement '+e.message)}apply()}}})();
