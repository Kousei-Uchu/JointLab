// Setting magnet poles by hand. Headset: pick a magnet off the tray under the menu, turn it, and let go at a pocket;
// pinch a set magnet to take it out. Desktop: click a magnet to step through its settings. Red is north, blue south.
const Magnets=(()=>{
 let on=false,tray=null,hover=null;
 const Y=()=>new THREE.Vector3(0,1,0),say=t=>{$('note').textContent=t;if(xr)drawPanel(t)},name={N:'north out',S:'south out',off:'not a magnet','':'pole not set'};
 const axis=k=>k.ax.clone().applyQuaternion(k.b.q),at=k=>world(k.b,k.p);
 const usable=()=>mags.filter(k=>!rejected(k.m));
 function nearest(point,reach,test){let best=null,d=reach;for(const k of usable()){if(test&&!test(k))continue;const e=toWorld(at(k)).distanceTo(point);if(e<d){d=e;best=k}}return best}
 const put=(k,out)=>saveHardware({slots:{['magnet-'+k.m.size]:'confirmed'},magnets:{[k.m.id]:out}});
 function disc(size,grow){const[d,h]=SIZE[size],g=new THREE.Group();
  for(const s of[1,-1]){const m=new THREE.Mesh(new THREE.CylinderGeometry(d/2*grow,d/2*grow,h/2*grow,32),new THREE.MeshLambertMaterial({color:POLE[s>0?'N':'S']}));m.position.y=s*h/4*grow;g.add(m)}
  return g}
 // two of every size in the print: one lying red side up, one blue side up
 function makeTray(){if(tray)panel3.remove(tray);tray=new THREE.Group();const sizes=[...new Set(mags.map(k=>k.m.size))];
  sizes.forEach((size,n)=>['N','S'].forEach((up,k)=>{const g=disc(size,.0028);g.position.set((n*2+k-(sizes.length*2-1)/2)*.032,-.215,0);
   g.rotation.x=up==='N'?Math.PI/2:-Math.PI/2;g.userData={size,up};tray.add(g)}));
  panel3.add(tray);tray.visible=on}
 function hold(H,size,out,north,pose){const mesh=disc(size,1);root.add(mesh);
  H.mag={size,out,mesh,q:new THREE.Quaternion().setFromUnitVectors(Y(),north),q0:null,wrist:pose&&pose.q.clone(),over:null};H.mag.q0=H.mag.q.clone()}
 // which pole faces out follows how the magnet is turned; sideways on, it is the colour that was picked up
 function facing(M_,k){const d=Y().applyQuaternion(M_.q).dot(axis(k));return Math.abs(d)>.3?(d>0?'N':'S'):M_.out}
 const screen=k=>{const v=toWorld(at(k)).project(cam),b=R.domElement.getBoundingClientRect();return{x:b.left+(v.x+1)/2*b.width,y:b.top+(1-v.y)/2*b.height}};
 function under(e){let best=null,d=18;for(const k of usable()){const s=screen(k),r=Math.hypot(s.x-e.clientX,s.y-e.clientY);if(r<d){d=r;best=k}}return best}
 function swell(k){for(const{m,halves}of magMarks)halves.forEach(o=>o.scale.setScalar(k&&k.m.id===m.id?1.35:1))}
 return{
  get on(){return on},
  toggle(){on=!on;if(tray)tray.visible=on;else if(on&&xr)makeTray();swell(null);
   say(on?(xr?'Take a magnet from below the menu':'Click a magnet to change its pole'):'Magnets done')},
  // headset: called for a fresh pinch. True if the pinch was about a magnet.
  grab(H,p,pose){if(!on)return false;if(!tray||tray.parent!==panel3)makeTray();
   for(const g of tray.children)if(g.getWorldPosition(new THREE.Vector3()).distanceTo(p)<.018){const{size,up}=g.userData;
    hold(H,size,up,new THREE.Vector3(0,0,up==='N'?1:-1),pose);say(up==='N'?'Red side up':'Blue side up');return true}
   const k=nearest(p,.012,k=>k.m.out==='N'||k.m.out==='S');if(!k)return false;
   hold(H,k.m.size,k.m.out,axis(k).multiplyScalar(k.m.out==='N'?1:-1),pose);put(k,null);say('Magnet taken out');return true},
  carry(H,p,pose){const M_=H.mag;if(pose&&M_.wrist)M_.q.copy(pose.q).multiply(M_.wrist.clone().invert()).multiply(M_.q0);
   const k=nearest(p,.02,k=>k.m.size===M_.size&&k.m.out!=='N'&&k.m.out!=='S');
   if(k){const out=facing(M_,k);M_.mesh.position.copy(at(k));M_.mesh.quaternion.setFromUnitVectors(Y(),axis(k).multiplyScalar(out==='N'?1:-1));
    if(M_.over!==k||M_.shown!==out){say('Let go: '+name[out]);M_.shown=out}}
   else{M_.mesh.position.copy(toModel(p));M_.mesh.quaternion.copy(M_.q)}
   M_.over=k},
  drop(H){const M_=H&&H.mag;if(!M_)return;H.mag=null;root.remove(M_.mesh);if(M_.over){const out=facing(M_,M_.over);put(M_.over,out);say('In: '+name[out])}},
  click(e){if(!on||xr||e.button!==0)return false;const k=under(e);if(!k)return false;
   const order=['','N','S','off'],out=order[(order.indexOf(k.m.out||'')+1)%4];put(k,out||null);say('Magnet '+(k.m.id+1)+': '+name[out]);return true},
  move(e){if(on&&!xr)swell(under(e))},
  attach(){if(mags.length)button('Magnets',b=>{this.toggle();b.className=on?'on':''})}}})();
