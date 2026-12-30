// Pose sets: poses saved from one model and offered on any model with the same skeleton.
// A skeleton is the tree of joints: where it branches and where each limb ends. Limbs may have any number of parts, so a
// pose is carried over by shape: each part is turned to run the way the saved limb ran at the same distance along it.
const Skeleton=(()=>{
 const V=a=>new THREE.Vector3(...a),Q=a=>new THREE.Quaternion(...a),UP=new THREE.Vector3(0,0,1);
 const round=v=>v.toArray().map(x=>+x.toFixed(5));
 // centres: each part's unposed centre. joints: {a,b,at} with `at` the unposed position of the joint.
 function read(centres,joints){
  const near=centres.map(()=>[]);joints.forEach(j=>{near[j.a].push({to:j.b,at:j.at});near[j.b].push({to:j.a,at:j.at})});
  const seen=new Set();let best=[];
  centres.forEach((_,i)=>{if(seen.has(i))return;const found=[i];seen.add(i);
   for(let k=0;k<found.length;k++)for(const e of near[found[k]])if(!seen.has(e.to)){seen.add(e.to);found.push(e.to)}
   if(found.length>best.length)best=found});
  if(best.length<2)return null;
  const links=centres.map(()=>[]),reached=new Set([best[0]]);       // a tree: any joint closing a loop is left out
  for(const q=[best[0]];q.length;){const n=q.shift();for(const e of near[n])if(!reached.has(e.to)){reached.add(e.to);q.push(e.to);links[n].push(e);links[e.to].push({to:n,at:e.at})}}
  const key=n=>links[n].length!==2;
  // the limbs leaving a branch or end: the parts passed through, and the joints between them
  const limbs=n=>links[n].map(first=>{const bodies=[n,first.to],at=[first.at];let from=n,here=first.to;
   while(!key(here)){const next=links[here].find(e=>e.to!==from);bodies.push(next.to);at.push(next.at);from=here;here=next.to}
   return{bodies,at,end:here}});
  // the middle of the tree of branches and ends: take the ends off until one or two are left
  let left=new Map(best.filter(key).map(n=>[n,new Set(limbs(n).map(l=>l.end))]));
  while(left.size>2){const ends=[...left].filter(([,s])=>s.size<2).map(([n])=>n);for(const n of ends){for(const m of left.get(n))left.get(m)?.delete(n);left.delete(n)}}
  const far=Math.max(1e-6,...best.map(n=>centres[n].distanceTo(centres[best[0]])));
  const trees=[...left.keys()].map(root=>{
   const spread=Math.max(1e-6,...best.map(n=>centres[n].distanceTo(centres[root])))||far;
   const node=(n,from)=>{const kids=limbs(n).filter(l=>l.bodies[1]!==from).map(l=>{
      const last=l.bodies.length-1,segs=[];
      for(let i=1;i<=last;i++){const leaf=i===last&&links[l.end].length===1;if(i<last)segs.push({body:l.bodies[i],vec:l.at[i].clone().sub(l.at[i-1])});else if(leaf)segs.push({body:l.bodies[i],vec:centres[l.bodies[i]].clone().sub(l.at[i-1])})}
      return{segs,node:node(l.end,l.bodies[last-1])}});
    return{body:n,off:centres[n].clone().sub(centres[root]).divideScalar(spread),kids,sig:'('+kids.map(k=>k.node.sig).sort().join('')+')'}};
   return node(root,-1)});
  return{centres,links,trees}}
 // what is kept of a posed skeleton. quats: each part's posed rotation.
 function capture(skel,quats){
  if(!skel)return[];
  const node=n=>({sig:n.sig,off:round(n.off),q:round(quats[n.body]),kids:n.kids.map(k=>({node:node(k.node),
   segs:k.segs.map(s=>({dir:round(s.vec.clone().normalize().applyQuaternion(quats[s.body])),len:+s.vec.length().toFixed(3),q:round(quats[s.body])}))}))});
  return skel.trees.map(node)}
 function orders(list){if(list.length<2)return[list];if(list.length>6)return[list];return list.flatMap((x,i)=>orders(list.filter((_,j)=>j!==i)).map(rest=>[x,...rest]))}
 // how badly two skeletons of the same shape fit at this turn, and which limb goes with which
 function fit(saved,mine,turn){
  let best=null;
  for(const order of orders(saved.kids)){
   if(!order.every((k,i)=>k.node.sig===mine.kids[i].node.sig))continue;
   let cost=0;const pairs=[];
   for(let i=0;i<order.length;i++){const s=order[i],m=mine.kids[i],below=fit(s.node,m.node,turn);if(!below){cost=Infinity;break}
    cost+=V(s.node.off).applyQuaternion(turn).distanceToSquared(m.node.off)+below.cost;pairs.push({saved:s,mine:m,below})}
   if(cost<Infinity&&(!best||cost<best.cost))best={cost,pairs}}
  return best}
 // null when the saved skeleton is not the same shape as this one
 function match(trees,skel){
  if(!skel||!trees.length)return!skel&&!trees.length?{yaw:0,cost:0,plan:null}:null;
  let best=null;
  for(const saved of trees)for(const mine of skel.trees){if(saved.sig!==mine.sig)continue;
   for(let d=0;d<360;d+=15){const yaw=d*Math.PI/180,found=fit(saved,mine,new THREE.Quaternion().setFromAxisAngle(UP,yaw));
    if(found&&(!best||found.cost<best.cost-1e-9))best={yaw,cost:found.cost,plan:{saved,mine,found}}}}
  return best}
 // the saved limb's direction and rotation at the fraction f along it
 function sample(segs,f){
  const total=segs.reduce((n,s)=>n+s.len,0)||1;let run=0;const mids=segs.map(s=>{const m=(run+s.len/2)/total;run+=s.len;return m});
  let i=0;while(i<segs.length-1&&mids[i+1]<f)i++;
  const a=segs[i],b=segs[Math.min(i+1,segs.length-1)],t=Math.max(0,Math.min(1,(f-mids[i])/((mids[i+1]??mids[i])-mids[i]||1)));
  return{dir:V(a.dir).lerp(V(b.dir),t).normalize(),q:Q(a.q).slerp(Q(b.q),t)}}
 // each part's position and rotation, keyed by its number, with this skeleton bent into the saved shape
 function apply(skel,found){
  if(!found.plan)return new Map();
  const turn=new THREE.Quaternion().setFromAxisAngle(UP,found.yaw),back=turn.clone().invert();
  const turned=q=>turn.clone().multiply(q).multiply(back),quats=new Map();
  const walk=(saved,mine,fitted)=>{quats.set(mine.body,turned(Q(saved.q)));
   for(const{saved:s,mine:m,below}of fitted.pairs){
    const total=m.segs.reduce((n,x)=>n+x.vec.length(),0)||1;let run=0;
    for(const seg of m.segs){const length=seg.vec.length(),want=s.segs.length?sample(s.segs,(run+length/2)/total):null;run+=length;
     const q=turned(want?want.q:Q(s.node.q));
     if(want&&length>1e-6){const now=seg.vec.clone().normalize().applyQuaternion(q);q.premultiply(new THREE.Quaternion().setFromUnitVectors(now,want.dir.applyQuaternion(turn)))}
     quats.set(seg.body,q)}
    const end=m.node.kids.length?null:quats.get(m.node.body);walk(s.node,m.node,below);if(end)quats.set(m.node.body,end)}};
  const{saved,mine}=found.plan;walk(saved,mine,found.plan.found);
  // hang every part from the joint it shares with the one before
  const c=skel.centres,out=new Map([[mine.body,{x:c[mine.body].clone(),q:quats.get(mine.body)}]]);
  for(const q=[mine.body];q.length;){const n=q.shift(),P=out.get(n);for(const e of skel.links[n])if(!out.has(e.to)){
   const at=e.at.clone().sub(c[n]).applyQuaternion(P.q).add(P.x),r=quats.get(e.to);
   out.set(e.to,{x:at.sub(e.at.clone().sub(c[e.to]).applyQuaternion(r)),q:r});q.push(e.to)}}
  return out}
 return{read,capture,match,apply}})();

// the viewer's panel; uses the viewer's globals
const PoseSets=(()=>{
 let panel,toggle,doc={sets:{}},busy=false;
 const UP=new THREE.Vector3(0,0,1);
 const skeleton=()=>{const centres=meshes.map(m=>m.userData.c);return Skeleton.read(centres,sim.joints.map(k=>({a:k.a,b:k.b,
  at:(k.hinge?k.anchors[0][0].clone().add(k.anchors[1][0]).multiplyScalar(.5):k.la.clone()).add(centres[k.a])})))};
 const middle=()=>{const box=new THREE.Box3(),v=new THREE.Vector3();sim.bodies.forEach(b=>{const step=Math.max(1,b.pts.length/500|0);
  for(let i=0;i<b.pts.length;i+=step)box.expandByPoint(v.copy(b.pts[i]).applyQuaternion(b.q).add(b.x))});return box.getCenter(new THREE.Vector3())};
 // the camera and lights as distances in model sizes from the model's middle, so they frame any model alike
 function keepStudio(){Studio.world();const s=Studio.state(),c=middle(),rel=p=>new THREE.Vector3(...p).sub(c).divideScalar(size).toArray().map(x=>+x.toFixed(5));
  return{ambient:s.ambient,focal:s.camera.focal,position:rel(s.camera.position),target:rel(s.camera.target),lights:s.lights.map(l=>({...l,dist:l.dist/size}))}}
 function useStudio(k,yaw){const c=middle(),at=p=>new THREE.Vector3(...p).applyAxisAngle(UP,yaw).multiplyScalar(size).add(c).toArray();
  Studio.restore({ambient:k.ambient,camera:{focal:k.focal,position:at(k.position),target:at(k.target)},lights:k.lights.map(l=>({...l,az:((l.az+yaw*180/Math.PI+540)%360)-180,dist:l.dist*size}))})}
 function apply(entry){
  const skel=skeleton(),found=Skeleton.match(entry.trees,skel);if(!found)return false;
  [...grabs].forEach(drop);
  const posed=Skeleton.apply(skel,found);let low=Infinity;const v=new THREE.Vector3();
  posed.forEach((p,i)=>{for(const point of sim.bodies[i].pts)low=Math.min(low,v.copy(point).applyQuaternion(p.q).z+p.x.z)});
  posed.forEach((p,i)=>{const b=sim.bodies[i];p.x.z+=sim.floor-low;b.x.copy(p.x);b.px.copy(p.x);b.q.copy(p.q);b.fix=false;b.fly=0;meshes[i].material.emissive.setHex(0)});
  sim.joints.forEach(k=>k.rest=bend(k));useStudio(entry.studio,found.yaw);
  log('viewer','pose set entry '+entry.label);return true}
 const post=async body=>{doc=await j('/api/posesets',{method:'POST',body:JSON.stringify(body)});draw()};
 const say=t=>$('note').textContent=t;
 async function exportAll(entries){if(busy)return;busy=true;let done=0;const model=M;
  try{for(const e of entries){if(M!==model)break;if(!apply(e))continue;
    await new Promise(r=>setTimeout(r,1500));   // let the joint limits and the floor have their say
    await j('/api/models/'+id+'/scene',{method:'POST',body:JSON.stringify({matrices:matrices(),scale,studio:Studio.world()})});done++}
   say('Exported '+done+' pose'+(done===1?'':'s')+'.')}catch(e){say(e.message)}busy=false}
 function el(tag,text,parent){const e=document.createElement(tag);if(text)e.textContent=text;parent.appendChild(e);return e}
 function draw(){
  const skel=skeleton();let fits=0;const groups=Object.entries(doc.sets).map(([name,entries])=>{const ok=entries.filter(e=>Skeleton.match(e.trees,skel));fits+=ok.length;return{name,entries,ok}});
  toggle.textContent='Pose sets'+(fits?' ('+fits+' fit)':'');
  if(panel.hidden)return;
  panel.textContent='';el('b','Pose sets',panel);
  for(const g of groups){el('hr','',panel);el('b',g.name,panel);
   for(const e of g.entries){const row=el('div','',panel),fitted=g.ok.includes(e);el('span',e.label+(fitted?'':' (different skeleton)'),row);
    if(fitted)el('button','Apply',row).onclick=()=>{apply(e);say('Applied '+e.label+'.')};
    const del=el('button','Delete',row);del.onclick=()=>{if(del.textContent!=='Delete')return post({delete:e.id}).catch(x=>say(x.message));del.textContent='Press again'}}
   if(g.ok.length)el('button','Export '+g.ok.length+' as scenes',panel).onclick=()=>exportAll(g.ok)}
  el('hr','',panel);
  const set=el('input','',panel),label=el('input','',panel);set.placeholder='Set name, such as Dogs';label.placeholder='Pose name, such as standing';
  el('button','Save this pose',panel).onclick=()=>{
   if(!set.value.trim()||!label.value.trim())return say('Give the set and the pose a name.');
   const skel=skeleton(),quats=sim.bodies.map(b=>b.q.clone());
   post({set:set.value.trim(),entry:{label:label.value.trim(),trees:Skeleton.capture(skel,quats),studio:keepStudio()}}).then(()=>say('Saved.')).catch(x=>say(x.message))}}
 const reload=()=>{if(panel)j('/api/posesets').then(d=>{doc=d;draw()}).catch(e=>console.warn('pose sets '+e.message))};
 return{reload,apply,attach(){panel=document.createElement('div');panel.id='poses';panel.hidden=true;document.body.appendChild(panel);
   button('Pose sets',b=>{panel.hidden=!panel.hidden;b.className=panel.hidden?'':'on';reload()});toggle=bar.lastChild;reload()}}})();
if(typeof module!=='undefined')module.exports=Skeleton;
