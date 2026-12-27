// Finds the four marks on the A4 sheet with the headset camera and works out where the sheet is.
// The browser gives no camera position or focal length, so both are solved along with the sheet,
// from several viewpoints, knowing the sheet lies flat.
(function(g){const T=g.THREE,MM=[[-118,-75],[118,-75],[-118,75],[118,75]],S=20;
const PAGE=MM.flatMap(([x,z])=>[[x-S,z-S],[x+S,z-S],[x+S,z+S],[x-S,z+S]].map(([a,b])=>new T.Vector3(a/1000,0,b/1000)));
function residuals(p,views,W,Ht,p0,sd){const[f,tx,ty,tz,rx,ry,rz,ox,oy,oz,yaw]=p,r=[],up=new T.Vector3(0,1,0),
  ce=new T.Matrix4().makeRotationFromEuler(new T.Euler(rx,ry,rz)).setPosition(tx,ty,tz),pts=PAGE.map(v=>v.clone().applyAxisAngle(up,yaw).add({x:ox,y:oy,z:oz}));
 for(const v of views){const m=v.head.clone().multiply(ce).invert();pts.forEach((w,i)=>{const c=w.clone().applyMatrix4(m),d=Math.max(-c.z,.02);
   r.push(W/2+f*c.x/d-v.px[i][0],Ht/2-f*c.y/d-v.px[i][1])})}
 for(let i=0;i<7;i++)r.push((p[i]-p0[i])/sd[i]*2);return r}
const sq=r=>r.reduce((a,v)=>a+v*v,0);
function lm(p,fn){let r=fn(p),c=sq(r),l=1e-3;const n=p.length;
 for(let it=0;it<60;it++){const J=p.map((v,j)=>{const q=p.slice(),e=j?1e-5:.1;q[j]+=e;return fn(q).map((x,i)=>(x-r[i])/e)});
  const A=J.map((a,i)=>[...J.map((b,j)=>a.reduce((s,v,k)=>s+v*b[k],0)*(i===j?1+l:1)),-a.reduce((s,v,k)=>s+v*r[k],0)]);
  for(let i=0;i<n;i++)for(let k=i+1;k<n;k++){const m=A[k][i]/A[i][i];for(let j=i;j<=n;j++)A[k][j]-=m*A[i][j]}
  const d=Array(n).fill(0);for(let i=n-1;i>=0;i--){let s=A[i][n];for(let j=i+1;j<n;j++)s-=A[i][j]*d[j];d[i]=s/A[i][i]}
  const q=p.map((v,i)=>v+d[i]),rq=fn(q),cq=sq(rq);if(cq<c){const done=c-cq<1e-6;p=q;r=rq;c=cq;l/=4;if(done)break}else l*=8}
 return{p,cost:c}}
function solve(views,W,Ht,side=-1,known){const p0=known||[W*.68,.032*side,-.01,-.06,-.17,0,0],sd=[W*.15,.025,.02,.025,.12,.08,.06];
 const h=views[0].head,at=new T.Vector3(0,-.15,-.5).applyMatrix4(h),fn=p=>residuals(p,views,W,Ht,p0,sd);let best;
 for(let k=0;k<8;k++){const a=lm([...p0,at.x,at.y,at.z,k*Math.PI/4],fn);if(!best||a.cost<best.cost)best=a}
 const res=fn(best.p).slice(0,-7);return{p:best.p,o:best.p.slice(7,10),yaw:best.p[10],rms:Math.sqrt(sq(res)/res.length)}}
let video,det,side=-1,views=[],tick=0,prev;const cv=g.document&&document.createElement('canvas');
async function camera(){const md=navigator.mediaDevices;let s=await md.getUserMedia({video:{facingMode:'environment',width:1280,height:960}});
 const cams=(await md.enumerateDevices()).filter(d=>d.kind==='videoinput'),want=cams.find(d=>/back.*left|left.*back/i.test(d.label))||cams.find(d=>/back/i.test(d.label));
 if(want){s.getTracks().forEach(t=>t.stop());s=await md.getUserMedia({video:{deviceId:{exact:want.deviceId},width:1280,height:960}});side=/right/i.test(want.label)?1:-1}
 video=document.createElement('video');video.muted=true;video.playsInline=true;video.srcObject=s;await video.play();det=new AR.Detector({dictionaryName:'ARUCO_MIP_36h12',maxHammingDistance:5});return want?want.label:'unnamed camera'}
// Call every frame with the XR head camera. Returns {text} while looking, {o,yaw,text} once solved.
function update(cam){const now=performance.now();if(!video||now-tick<250)return;tick=now;
 const head=cam.matrixWorld.clone(),pos=new T.Vector3(),q=new T.Quaternion();head.decompose(pos,q,new T.Vector3());
 const still=prev&&pos.distanceTo(prev.pos)<.015&&q.angleTo(prev.q)<.05;prev={pos,q};if(!still)return{text:'Hold your head still'};
 const W=video.videoWidth,H=video.videoHeight;if(!W)return{text:'Waiting for the camera'};cv.width=W;cv.height=H;const c=cv.getContext('2d',{willReadFrequently:true});c.drawImage(video,0,0);
 const found=det.detect(c.getImageData(0,0,W,H)),m=[0,1,2,3].map(i=>found.find(k=>k.id===i));
 if(m.some(k=>!k))return{text:'Codes seen: '+m.filter(k=>k).length+' of 4'};
 let known;try{known=JSON.parse(localStorage.getItem('alignCam'))}catch(e){}
 if(views.some(v=>v.pos.distanceTo(pos)<.05&&v.q.angleTo(q)<.14))return{text:'Views '+views.length+': now move somewhere else'};
 views.push({head,pos,q,px:m.flatMap(k=>k.corners.map(a=>[a.x,a.y]))});if(views.length>12)views.shift();
 const need=known?2:6;if(views.length<need)return{text:'Views '+views.length+' of '+need+': move and tilt your head'};
 const s=solve(views,W,H,side,known);if(s.rms>5)return{text:'Fit '+s.rms.toFixed(1)+' px, keep moving'};
 try{localStorage.setItem('alignCam',JSON.stringify(s.p.slice(0,7)))}catch(e){}views=[];return{o:s.o,yaw:s.yaw,text:'Aligned, fit '+s.rms.toFixed(1)+' px'}}
g.Align={camera,update,solve,PAGE,reset(){views=[]},get ready(){return!!video}}})(typeof window!=='undefined'?window:global);
