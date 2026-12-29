// Studio lights and camera. Uses the viewer's globals (scene, root, meshes, sim, cam, R, el).
// Everything is kept in model millimetres, Z up; world() converts it for the scene file.
const Studio=(()=>{
 let on=false,framed=false,following=false,st,sel=0,rig=[],floor,fill,centre0,panel,view;
 const RAD=Math.PI/180,v3=a=>new THREE.Vector3(...a),arr=v=>v.toArray().map(x=>+x.toFixed(3));
 const newLight=az=>({az,el:45,dist:size*2,power:.9,soft:.4,color:'#fff4e6'});
 const at=l=>v3([Math.cos(l.az*RAD)*Math.cos(l.el*RAD),Math.sin(l.az*RAD)*Math.cos(l.el*RAD),Math.sin(l.el*RAD)]).multiplyScalar(l.dist).add(centre0);
 function fromView(){scene.updateMatrixWorld(true);st.camera.position=arr(toModel(cam.position));st.camera.target=arr(toModel(centre))}
 function reset(){centre0=centre.clone();sel=0;rig=[];
  st={ambient:.35,lights:[newLight(-60)],camera:{position:[0,0,0],target:[0,0,0],focal:38}};
  fill=scene.children.find(o=>o.isHemisphereLight);
  floor=new THREE.Mesh(new THREE.PlaneGeometry(size*12,size*12),new THREE.ShadowMaterial({opacity:.35}));
  floor.position.set(centre0.x,centre0.y,sim.floor);floor.receiveShadow=true;root.add(floor);
  view=new THREE.PerspectiveCamera(20,1.5,1,20000);view.up.set(0,0,1);
  R.shadowMap.enabled=true;R.shadowMap.type=THREE.PCFShadowMap;meshes.forEach(m=>{m.castShadow=m.receiveShadow=true});
  apply()}
 // the camera starts where the view is, read only once the view has been framed
 function frameOnce(){if(!framed){framed=true;fromView()}}
 function apply(){
  while(rig.length>st.lights.length){const r=rig.pop();root.remove(r.light,r.light.target,r.dot)}
  st.lights.forEach((l,i)=>{let r=rig[i];
   if(!r){r=rig[i]={light:new THREE.SpotLight(),dot:new THREE.Mesh(new THREE.SphereGeometry(size*.03),new THREE.MeshBasicMaterial())};
    r.light.shadow.mapSize.set(1024,1024);r.light.shadow.bias=-.0005;root.add(r.light,r.light.target,r.dot)}
   const s=r.light;s.position.copy(at(l));r.dot.position.copy(s.position);s.target.position.copy(centre0);s.color.set(l.color);r.dot.material.color.set(l.color);
   r.dot.scale.setScalar(i===sel?1.5:1);s.intensity=l.power;s.angle=Math.min(1.2,Math.atan(size/l.dist)+.15);s.penumbra=l.soft;
   s.shadow.radius=1+l.soft*12;s.castShadow=true;s.shadow.camera.near=1;s.shadow.camera.far=(l.dist+size*3)*scale;s.shadow.camera.updateProjectionMatrix();s.visible=r.dot.visible=on});
  floor.visible=on;if(fill)fill.intensity=on?st.ambient:.8;if(sun)sun.visible=!on}
 function slider(label,min,max,step,value,set){const l=document.createElement('label');l.textContent=label+' ';
  const i=document.createElement('input');Object.assign(i,{type:'range',min,max,step});i.value=value;i.oninput=()=>{set(+i.value);apply()};l.appendChild(i);panel.appendChild(l)}
 function btn(text,f){const b=document.createElement('button');b.textContent=text;b.onclick=f;panel.appendChild(b)}
 function draw(){panel.innerHTML='<b>Studio</b>';
  st.lights.forEach((_,i)=>btn((i===sel?'● ':'')+'Light '+(i+1),()=>{sel=i;apply();draw()}));
  if(st.lights.length<4)btn('Add light',()=>{st.lights.push(newLight(30+st.lights.length*70));sel=st.lights.length-1;apply();draw()});
  const l=st.lights[sel];
  if(l){slider('Around',-180,180,1,l.az,v=>l.az=v);slider('Height',5,89,1,l.el,v=>l.el=v);slider('Distance',size*.8,size*5,1,l.dist,v=>l.dist=v);
   slider('Brightness',0,3,.05,l.power,v=>l.power=v);slider('Softness',0,1,.05,l.soft,v=>l.soft=v);
   const c=document.createElement('input');c.type='color';c.value=l.color;c.oninput=()=>{l.color=c.value;apply()};panel.appendChild(c);
   btn('Remove light',()=>{st.lights.splice(sel,1);sel=0;apply();draw()})}
  slider('Fill light',0,1.5,.05,st.ambient,v=>st.ambient=v);
  panel.appendChild(document.createElement('hr'));btn('Set camera from this view',()=>{framed=true;fromView()});
  slider('Lens (mm)',24,200,1,st.camera.focal,v=>st.camera.focal=v)}
 return{
  attach(){reset();panel=document.createElement('div');panel.id='studio';panel.hidden=true;document.body.appendChild(panel);
   button('Studio',b=>{on=!on;if(on)frameOnce();b.className=on?'on':'';panel.hidden=!on;apply();draw();log('viewer','studio '+on)})},
  state:()=>st,
  // what the live preview shows: the studio camera when the studio is on, otherwise this view
  live(){const s=JSON.parse(JSON.stringify(st));if(!on&&!R.xr.isPresenting){s.camera.position=arr(toModel(cam.position));s.camera.target=arr(toModel(centre));s.camera.focal=38}return{studio:s,lit:on}},
  follow(s,lit){following=true;on=lit;st=s;sel=-1;apply()},
  restore(s){if(!s)return;framed=true;st=JSON.parse(JSON.stringify(s));sel=0;apply();draw()},
  world(){frameOnce();root.updateMatrixWorld(true);const w=p=>arr(toWorld(v3(p)));
   return{ambient:st.ambient,camera:{position_mm:w(st.camera.position),target_mm:w(st.camera.target),focal_length_mm:st.camera.focal,sensor_mm:[36,24]},
    lights:st.lights.map(l=>({type:'spot',position_mm:w(arr(at(l))),target_mm:w(arr(centre0)),brightness:l.power,softness:l.soft,color:l.color}))}},
  // the studio camera's picture, in the upper right corner
  preview(){if(!(on||following)||R.xr.isPresenting)return;
   view.position.copy(toWorld(v3(st.camera.position)));view.lookAt(toWorld(v3(st.camera.target)));
   view.fov=2*Math.atan(12/st.camera.focal)/RAD;view.updateProjectionMatrix();
   const w=following?Math.min(el.clientWidth,el.clientHeight*1.5):Math.min(360,el.clientWidth*.4),h=w/1.5;
   const hide=[grid,gz,...grabs.map(g=>g.dot),...rig.map(r=>r.dot),typeof dbg!=='undefined'&&dbg].filter(o=>o&&o.visible);
   hide.forEach(o=>o.visible=false);const x=following?(el.clientWidth-w)/2:el.clientWidth-w-8,y=following?(el.clientHeight-h)/2:el.clientHeight-h-8;if(following){R.setViewport(0,0,el.clientWidth,el.clientHeight);R.clear()}R.setScissorTest(true);R.setScissor(x,y,w,h);R.setViewport(x,y,w,h);R.render(scene,view);
   R.setScissorTest(false);R.setViewport(0,0,el.clientWidth,el.clientHeight);hide.forEach(o=>o.visible=true)}}})();
