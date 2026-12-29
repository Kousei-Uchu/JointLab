// Studio lights and camera. Uses the viewer's globals (scene, root, meshes, sim, cam, R, el).
// Everything is kept in model millimetres, Z up; world() converts it for the scene file.
const Studio=(()=>{
 let on=false,looking=false,camBox,screen,target,backdrop,framed=false,following=false,st,sel=0,rig=[],floor,fill,centre0,panel,view;
 let tools,knob,supply,ghost,outline,black=false;const DISCS=5;
 const RAD=Math.PI/180,v3=a=>new THREE.Vector3(...a),arr=v=>v.toArray().map(x=>+x.toFixed(3));
 const newLight=az=>({az,el:45,dist:size*2,power:.9,soft:.4,color:'#fff4e6'});
 const at=l=>v3([Math.cos(l.az*RAD)*Math.cos(l.el*RAD),Math.sin(l.az*RAD)*Math.cos(l.el*RAD),Math.sin(l.el*RAD)]).multiplyScalar(l.dist).add(centre0);
 function fromView(){scene.updateMatrixWorld(true);st.camera.position=arr(toModel(cam.position));st.camera.target=arr(toModel(centre))}
 function reset(){centre0=centre.clone();sel=0;rig=[];
  st={ambient:.35,lights:[newLight(-60)],camera:{position:[0,0,0],target:[0,0,0],focal:38}};
  const sky=scene.children.find(o=>o.isHemisphereLight);reset.sky=sky;
  floor=new THREE.Mesh(new THREE.PlaneGeometry(size*40,size*40),new THREE.MeshPhongMaterial({specular:0,shininess:1}));floor.material.color.setRGB(.18,.18,.18);
  fill=new THREE.AmbientLight(0xffffff,0);scene.add(fill);backdrop=scene.background;looking=false;
  floor.position.set(centre0.x,centre0.y,sim.floor);floor.receiveShadow=true;root.add(floor);
  view=new THREE.PerspectiveCamera(20,1.5,1,20000);view.up.set(0,0,1);
  camBox=new THREE.Group();const grey=new THREE.MeshBasicMaterial({color:0x8a93a3}),lens=new THREE.Mesh(new THREE.CylinderGeometry(size*.025,size*.025,size*.05),grey);
  lens.rotation.x=Math.PI/2;lens.position.z=-size*.05;camBox.add(new THREE.Mesh(new THREE.BoxGeometry(size*.1,size*.07,size*.05),grey),lens);camBox.visible=false;root.add(camBox);screen=target=null;
  R.shadowMap.enabled=true;R.shadowMap.type=THREE.PCFShadowMap;meshes.forEach(m=>{m.castShadow=m.receiveShadow=true});
  apply()}
 // the camera starts where the view is, read only once the view has been framed
 function frameOnce(){if(!framed){framed=true;fromView()}}
 // studio mode draws the way the renderer does: linear light, sRGB output, filament colours
 const UNKNOWN=.35;   // a part whose filament is not known, as the renderer shows it
 function look(want){if(want===looking)return;looking=want;R.outputEncoding=want?THREE.sRGBEncoding:THREE.LinearEncoding;
  meshes.forEach(m=>{const mat=m.material,info=m.userData.look||{},col=m.geometry.attributes.color;
   if(!m.userData.plain)m.userData.plain={c:mat.color.clone(),v:col&&col.array.slice()};
   const was=m.userData.plain,fil=info.fil&&new THREE.Color(info.fil).convertSRGBToLinear();
   mat.color.copy(was.c);if(col)col.array.set(was.v);
   if(want&&!col)fil?mat.color.copy(fil):mat.color.setRGB(UNKNOWN,UNKNOWN,UNKNOWN);
   if(want&&col){const c=new THREE.Color(),printed=info.hw===undefined?col.count:info.hw*3;
    for(let k=0;k<col.count;k++){if(!info.paint&&k<printed)fil?c.copy(fil):c.setRGB(UNKNOWN,UNKNOWN,UNKNOWN);else c.fromArray(was.v,k*3).convertSRGBToLinear();c.toArray(col.array,k*3)}}
   if(col)col.needsUpdate=true;mat.needsUpdate=true});
  floor.material.needsUpdate=true}
 function apply(){look(on);
  while(rig.length>st.lights.length){const r=rig.pop();root.remove(r.light,r.light.target,r.dot,...r.discs)}
  st.lights.forEach((l,i)=>{let r=rig[i];
   if(!r){r=rig[i]={light:new THREE.SpotLight(),dot:new THREE.Mesh(new THREE.SphereGeometry(size*.03),new THREE.MeshBasicMaterial())};
    r.light.shadow.mapSize.set(1024,1024);r.light.shadow.bias=-.0005;root.add(r.light,r.light.target,r.dot);
    r.discs=Array.from({length:DISCS},()=>{const d=disc(Math.max(size*.05,12));d.visible=false;root.add(d);return d})}
   const s=r.light;s.position.copy(at(l));r.dot.position.copy(s.position);s.target.position.copy(centre0);s.color.set(l.color).convertSRGBToLinear();r.dot.material.color.set(l.color);
   r.dot.scale.setScalar(i===sel?1.5:1);s.intensity=l.power;s.angle=Math.min(1.2,Math.atan(size/l.dist)+.15);s.penumbra=l.soft;
   s.shadow.radius=1+l.soft*12;s.castShadow=true;s.shadow.camera.near=1;s.shadow.camera.far=(l.dist+size*3)*scale*(R.xr.isPresenting?.001:1);   // the headset's scene is in metres
   s.shadow.camera.near=R.xr.isPresenting?.01:1;s.shadow.camera.updateProjectionMatrix();s.visible=r.dot.visible=on;
   const toward=centre0.clone().sub(s.position).normalize();   // haze discs stand between the light and the model
   r.discs.forEach((d,k)=>{d.position.copy(s.position).addScaledVector(toward,Math.min(l.dist*.12,Math.max(size*.07,8))*(k+1));d.lookAt(root.localToWorld(centre0.clone()));d.visible=on&&R.xr.isPresenting&&k<Math.round(l.soft*DISCS)})});
  floor.visible=on;fill.intensity=on?st.ambient:0;if(reset.sky)reset.sky.intensity=on?0:.8;if(sun)sun.visible=!on;
  if(!R.xr.isPresenting)scene.background=on?new THREE.Color().setScalar(Math.min(1,st.ambient)).convertLinearToSRGB():backdrop}
 const disc=r=>new THREE.Mesh(new THREE.CircleGeometry(r,24),new THREE.MeshBasicMaterial({color:0xffffff,transparent:true,opacity:.35,side:THREE.DoubleSide,depthWrite:false}));
 // The headset's own controls, under the AR menu: a brightness slider and a supply of haze discs.
 function makeTools(panel3){tools=new THREE.Group();tools.position.set(0,-.17,0);const flat=c=>new THREE.MeshBasicMaterial({color:c});
  knob=new THREE.Mesh(new THREE.SphereGeometry(.011),flat(0xffb45c));supply=disc(.018);supply.position.x=.125;supply.material.opacity=.7;
  tools.add(new THREE.Mesh(new THREE.BoxGeometry(.16,.006,.006),flat(0x8a93a3)),knob,supply);panel3.add(tools)}
 const shown=()=>on&&R.xr.isPresenting;
 // A pinch at room point p on the slider, a disc or the camera view. Returns what is now held, or null.
 function hold(p,w){if(!shown()||!tools||!tools.visible)return null;tools.updateWorldMatrix(true,true);
  const l=tools.worldToLocal(p.clone());
  if(Math.abs(l.y)<.022&&Math.abs(l.z)<.03&&Math.abs(l.x)<.095&&st.lights[sel])return{kind:'slider'};
  if(l.distanceTo(supply.position)<.025)return carry(p);
  if(screen&&screen.visible){const s=screen.worldToLocal(p.clone());
   if(Math.abs(s.x)<.09&&Math.abs(s.y)<.06&&Math.abs(s.z)<.03)return{kind:'view',off:screen.position.clone().sub(screen.parent.worldToLocal(p.clone()))}}
  for(let i=0;i<st.lights.length;i++)if(rig[i].discs.some(d=>{const n=d.position.distanceTo(w);return d.visible&&n<20/scale&&n<at(st.lights[i]).distanceTo(w)})){
   sel=i;addHaze(i,-1);return carry(p)}
  return null}
 function carry(p){if(!ghost){ghost=disc(.018);ghost.material.opacity=.7;scene.add(ghost)}ghost.position.copy(p);ghost.visible=true;return{kind:'disc'}}
 function addHaze(i,by){const l=st.lights[i];l.soft=clip(Math.round(l.soft*DISCS)+by,0,DISCS)/DISCS;apply();draw()}
 function move(h,p,w){h.w=w.clone();
  if(h.kind==='slider'){const l=st.lights[sel];if(!l)return'';l.power=+clip((tools.worldToLocal(p.clone()).x+.08)/.16*3,0,3).toFixed(2);apply();draw();return'brightness '+l.power}
  if(h.kind==='view')screen.position.copy(screen.parent.worldToLocal(p.clone())).add(h.off);
  if(h.kind==='disc'){ghost.position.copy(p);ghost.lookAt(cam.getWorldPosition(new THREE.Vector3()))}
  return''}
 // letting go of a disc over a light adds it; anywhere else it is thrown away
 function release(h){if(!h||h.kind!=='disc')return'';ghost.visible=false;
  let best=60/scale,hit=-1;st.lights.forEach((l,i)=>{const d=h.w?at(l).distanceTo(h.w):Infinity;if(d<best){best=d;hit=i}});
  if(hit<0)return'disc put away';sel=hit;addHaze(hit,1);return'light '+(hit+1)+', softness '+st.lights[hit].soft}
 // the edges of what the camera sees, drawn at the distance of the point it looks at
 function frame(){if(!outline){outline=new THREE.LineSegments(new THREE.BufferGeometry(),new THREE.LineBasicMaterial({color:0x66d9ff}));outline.frustumCulled=false;root.add(outline)}
  const eye=v3(st.camera.position),ahead=v3(st.camera.target).sub(eye),n=ahead.length()||1;ahead.normalize();
  const right=ahead.clone().cross(v3([0,0,1])).normalize(),up=right.clone().cross(ahead),h=n*12/st.camera.focal,w=h*1.5;
  const c=[[-1,-1],[1,-1],[1,1],[-1,1]].map(([x,y])=>eye.clone().addScaledVector(ahead,n).addScaledVector(right,x*w).addScaledVector(up,y*h));
  outline.geometry.setFromPoints(c.flatMap((q,i)=>[eye,q,q,c[(i+1)%4]]))}
 function slider(label,min,max,step,value,set){const l=document.createElement('label');l.textContent=label+' ';
  const i=document.createElement('input');Object.assign(i,{type:'range',min,max,step});i.value=value;i.oninput=()=>{set(+i.value);apply()};l.appendChild(i);panel.appendChild(l)}
 function btn(text,f){const b=document.createElement('button');b.textContent=text;b.onclick=f;panel.appendChild(b)}
 function draw(){panel.hidden=!on;if(Studio.button)Studio.button.className=on?'on':'';panel.innerHTML='<b>Studio</b>';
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
 // In the headset there is no page to click: the AR menu calls press(), and a pinch moves a light or the camera.
 const NAMES=['Add light','Remove light','Next light','Brighter','Dimmer','Softness','Fill +','Fill -','Colour','Zoom in','Zoom out','Camera here','Lights off','Back','Black behind'];
 const COLOURS=['#fff4e6','#ffffff','#dbe8ff','#ffb45c','#ff5d5d','#5d9bff'],clip=(v,a,b)=>Math.min(b,Math.max(a,v));
 function open(){on=true;frameOnce();apply();draw()}
 function close(){on=false;apply();draw()}
 function press(n,head){const l=st.lights[sel],c=st.camera;let msg='';
  if(n==='Add light'){if(st.lights.length<4){st.lights.push(newLight(30+st.lights.length*70));sel=st.lights.length-1}else msg='four lights at most'}
  else if(n==='Remove light'){st.lights.splice(sel,1);sel=0}
  else if(n==='Next light')sel=st.lights.length?(sel+1)%st.lights.length:0;
  else if(n==='Brighter'||n==='Dimmer'){if(l)l.power=+clip(l.power+(n==='Brighter'?.15:-.15),0,3).toFixed(2)}
  else if(n==='Softness'){if(l){l.soft=l.soft>.9?0:+clip(l.soft+.2,0,1).toFixed(2);msg='softness '+l.soft}}
  else if(n==='Fill +'||n==='Fill -'){st.ambient=+clip(st.ambient+(n==='Fill +'?.1:-.1),0,1.5).toFixed(2);msg='fill '+st.ambient}
  else if(n==='Colour'){if(l)l.color=COLOURS[(COLOURS.indexOf(l.color)+1)%COLOURS.length]}
  else if(n==='Zoom in'||n==='Zoom out'){c.focal=Math.round(clip(c.focal*(n==='Zoom in'?1.15:1/1.15),24,200));msg='lens '+c.focal+' mm'}
  else if(n==='Camera here'){framed=true;c.position=arr(toModel(head));c.target=arr(centre0);msg='camera at your head'}
  else if(n==='Black behind'){black=!black;msg=black?'black behind the camera view':'studio backdrop'}
  apply();draw();return msg||(st.lights[sel]?'light '+(sel+1)+', brightness '+st.lights[sel].power:'no lights')}
 // the light or camera within 30 mm (in the room) of a pinch, so parts near them can still be picked up
 function grab(w){if(!on)return null;let best=30/scale,hit=null;
  st.lights.forEach((l,i)=>{const d=at(l).distanceTo(w);if(d<best){best=d;hit=i}});
  if(v3(st.camera.position).distanceTo(w)<best)hit='camera';
  if(typeof hit==='number'){sel=hit;apply();draw()}return hit}
 function drag(what,w){
  if(what==='camera'){framed=true;st.camera.position=arr(v3([w.x,w.y,Math.max(w.z,sim.floor)]));st.camera.target=arr(centre0)}
  else{const l=st.lights[what];if(!l)return;const d=w.clone().sub(centre0),n=d.length()||1;
   l.az=Math.atan2(d.y,d.x)/RAD;l.el=clip(Math.asin(d.z/n)/RAD,5,89);l.dist=clip(n,size*.8,size*5)}
  apply()}
 // a screen standing above the AR menu, showing what the studio camera sees
 function headset(panel3){const show=on&&R.xr.isPresenting&&panel3.visible;camBox.visible=on&&R.xr.isPresenting;
  if(camBox.visible){camBox.position.copy(v3(st.camera.position));camBox.up.set(0,0,1);
   const d=v3(st.camera.target).sub(camBox.position);camBox.quaternion.setFromRotationMatrix(new THREE.Matrix4().lookAt(camBox.position,camBox.position.clone().add(d),camBox.up))}
  if(shown()){if(!tools)makeTools(panel3);frame()}
  if(tools){tools.visible=show&&studioPage&&!!st.lights[sel];if(tools.visible)knob.position.x=st.lights[sel].power/3*.16-.08}
  if(outline)outline.visible=shown();
  if(screen)screen.visible=show;if(!show)return;
  if(!screen){target=new THREE.WebGLRenderTarget(600,400);target.texture.encoding=THREE.sRGBEncoding;
   screen=new THREE.Mesh(new THREE.PlaneGeometry(.18,.12),new THREE.MeshBasicMaterial({map:target.texture}));screen.position.set(0,.165,0)}
  if(screen.parent!==panel3)panel3.add(screen);screen.visible=true;
  if(frames%3)return;   // a third of the headset's rate is enough, and leaves time for the two eyes
  draw2(panel3)}
 function draw2(panel3){root.updateMatrixWorld(true);view.position.copy(toWorld(v3(st.camera.position)));view.up.set(0,0,1).transformDirection(root.matrixWorld);view.lookAt(toWorld(v3(st.camera.target)));
  const unit=R.xr.isPresenting?.001:1;view.near=unit;view.far=20000*unit;view.fov=2*Math.atan(12/st.camera.focal)/RAD;view.updateProjectionMatrix();
  const hide=[panel3,grid,gz,camBox,outline,tip,...grabs.map(g=>g.dot),...rig.flatMap(r=>[r.dot,...r.discs]),...scene.children.filter(o=>o!==table&&!o.isLight&&o.type!=='Object3D')].filter(o=>o&&o.visible);
  const was={t:R.getRenderTarget(),xr:R.xr.enabled,bg:scene.background};
  hide.forEach(o=>o.visible=false);floor.visible=true;R.xr.enabled=false;scene.background=black?new THREE.Color(0):new THREE.Color().setScalar(Math.min(1,st.ambient)).convertLinearToSRGB();
  const floorWas=floor.visible;if(black)floor.visible=false;
  R.setRenderTarget(target);R.clear();R.render(scene,view);floor.visible=floorWas;
  R.setRenderTarget(was.t);R.xr.enabled=was.xr;scene.background=was.bg;floor.visible=false;hide.forEach(o=>o.visible=true)}
 return{
  NAMES,open,close,press,grab,drag,hold,move,release,headset,isOn:()=>on,
  recolour(change){const want=looking;look(false);change();meshes.forEach(m=>delete m.userData.plain);look(want)},
  reload(){if(!panel)return;const keep=st,c=centre0,s=sel;reset();st=keep;centre0=c;sel=s;apply();draw()},
  // back on the desktop: the page's lighting and panel follow what was done in the headset
  left(){camBox.visible=false;for(const o of [screen,outline,ghost])if(o)o.visible=false;apply();draw()},
  attach(){reset();panel=document.createElement('div');panel.id='studio';panel.hidden=true;document.body.appendChild(panel);
   button('Studio',b=>{on=!on;if(on)frameOnce();apply();draw();log('viewer','studio '+on)});this.button=bar.lastChild},
  state:()=>st,
  // what the live preview shows: the studio camera when the studio is on, otherwise this view
  live(){const s=JSON.parse(JSON.stringify(st));if(!on&&!R.xr.isPresenting){s.camera.position=arr(toModel(cam.position));s.camera.target=arr(toModel(centre));s.camera.focal=38}return{studio:s,lit:on}},
  follow(s){following=true;on=true;st=s;sel=-1;apply()},
  restore(s){if(!s)return;framed=true;st=JSON.parse(JSON.stringify(s));sel=0;apply();draw()},
  world(){frameOnce();root.updateMatrixWorld(true);const w=p=>arr(toWorld(v3(p)));
   return{ambient:st.ambient,camera:{position_mm:w(st.camera.position),target_mm:w(st.camera.target),focal_length_mm:st.camera.focal,sensor_mm:[36,24]},
    lights:st.lights.map(l=>({type:'spot',position_mm:w(arr(at(l))),target_mm:w(arr(centre0)),brightness:l.power,softness:l.soft,color:l.color}))}},
  // the studio camera's picture, in the upper right corner
  preview(){if(floor)floor.visible=on&&!R.xr.isPresenting;
   if(!(on||following)||R.xr.isPresenting)return;
   view.position.copy(toWorld(v3(st.camera.position)));view.lookAt(toWorld(v3(st.camera.target)));
   view.fov=2*Math.atan(12/st.camera.focal)/RAD;view.updateProjectionMatrix();
   const w=following?Math.min(el.clientWidth,el.clientHeight*1.5):Math.min(360,el.clientWidth*.4),h=w/1.5;
   const hide=[grid,gz,...grabs.map(g=>g.dot),...rig.map(r=>r.dot),typeof dbg!=='undefined'&&dbg].filter(o=>o&&o.visible);
   hide.forEach(o=>o.visible=false);const x=following?(el.clientWidth-w)/2:el.clientWidth-w-8,y=following?(el.clientHeight-h)/2:el.clientHeight-h-8;if(following){R.setViewport(0,0,el.clientWidth,el.clientHeight);R.clear()}R.setScissorTest(true);R.setScissor(x,y,w,h);R.setViewport(x,y,w,h);R.render(scene,view);
   R.setScissorTest(false);R.setViewport(0,0,el.clientWidth,el.clientHeight);hide.forEach(o=>o.visible=true)}}})();
