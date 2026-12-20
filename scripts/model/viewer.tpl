<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>交屋格局</title>
<style>
body{margin:0;background:#edf1f3;color:#19374a;font:15px system-ui}canvas{width:100%;height:100vh;touch-action:none;display:block}
header,footer{position:fixed;left:3%;pointer-events:none}header{top:3%}footer{bottom:3%;font-size:13px}
b{font-size:24px}button,label{pointer-events:auto;display:inline-block;border:none;background:white;padding:9px;margin:4px 2px;border-radius:6px;color:inherit;cursor:pointer}input{accent-color:#197f80}
</style>
<canvas></canvas>
<svg id="mark" style="position:fixed;inset:0;width:100%;height:100%;pointer-events:none">
<polygon fill="#d83d28" fill-opacity=".12" stroke="#cf3927" stroke-width="3" stroke-dasharray="9 4"/>
<text text-anchor="middle" fill="#a22819" stroke="white" stroke-width="4" paint-order="stroke" font-weight="bold"></text>
</svg><header><b>交屋格局</b>　V1.3　／　淨高暫估 HEIGHT_M m<p>
<button onclick="reset(0,1.570796)">平面</button><button onclick="reset(-.44,.93)">軸測</button>
<label><input id="cut" type=checkbox checked>低牆</label>
<label><input id="beams" type=checkbox>梁</label>
<label><input id="kitchen" type=checkbox checked>廚具</label>
<label><input id="glass" type=checkbox checked>窗玻璃</label><label><input id="doors" type=checkbox checked>門片</label>
<label><input id="roof" type=checkbox>頂板</label>
<label><input id="air" type=checkbox>流體域</label><label><input id="equipment" type=checkbox checked>設備預留區</label><span id="interior"><label><input id="furn" type=checkbox checked>家具與櫃體</label><label><input id="finish" type=checkbox>裝潢天花</label></span></header>
<footer>拖曳旋轉　滾輪縮放　／　低牆截至 1.18 m，梁保留原高　／　流體域各色代表獨立空間　／　尺寸待現場覆核</footer>
<script>
const reservation=ZONE_JSON;
const [leaves,zones,lowZones]=EXTRA_JSON;
const parts=PARTS_JSON, canvas=document.querySelector('canvas'),gl=canvas.getContext('webgl');
document.getElementById('interior').hidden=!parts.some(p=>p[0]=='finish');
const get=id=>document.getElementById(id).checked;
const program=gl.createProgram();
function shader(t,s){let h=gl.createShader(t);gl.shaderSource(h,s);gl.compileShader(h);
if(!gl.getShaderParameter(h,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(h));gl.attachShader(program,h)}
shader(gl.VERTEX_SHADER,'attribute vec3 pos,col; varying vec3 rgb; void main(){gl_Position=vec4(pos,1.0);rgb=col;}');
shader(gl.FRAGMENT_SHADER,'precision mediump float; varying vec3 rgb;void main(){gl_FragColor=vec4(rgb,1.0);}');
gl.linkProgram(program);gl.useProgram(program);gl.enable(gl.DEPTH_TEST);
gl.clearColor(.929,.945,.953,1);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
['pos','col'].forEach((n,i)=>{let a=gl.getAttribLocation(program,n);gl.enableVertexAttribArray(a);gl.vertexAttribPointer(a,3,gl.FLOAT,false,24,12*i)});
const center=[2,3].map(i=>(Math.min(...parts.map(p=>p[i]))+Math.max(...parts.map(p=>p[i+3])))/2);
let angle=-.44,tilt=.93,zoom=1;
function reset(a,t){angle=a;tilt=t;zoom=1;draw()}
function draw(){
let w=canvas.width=innerWidth*devicePixelRatio,h=canvas.height=innerHeight*devicePixelRatio;
gl.viewport(0,0,w,h);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
let data=[],co=Math.cos(angle),si=Math.sin(angle),ct=Math.cos(tilt),st=Math.sin(tilt),k=Math.min(w,h)*zoom/7850;
function point(x,y,z){x-=center[0];y-=center[1];z-=1000;let u=x*co-y*si,v=x*si+y*co;
return [u*k/w,(v*st+z*ct)*k/h-.055,(v*ct-z*st)/20000]}
const mark=document.getElementById('mark');
mark.style.display=get('equipment')?'block':'none';
if(get('equipment')){
 const [l,b,r,t]=reservation.zone_mm;
 const corners=[[l,b],[r,b],[r,t],[l,t]].map(([x,y])=>{
  const [u,v]=point(x,y,reservation.plane);
  return [(1+u)*innerWidth/2,(1-v)*innerHeight/2];
 });
 mark.querySelector('polygon').setAttribute('points',corners.join(' '));
 const caption=mark.querySelector('text');
 caption.textContent=reservation.zone_label;
 caption.setAttribute('x',(corners[0][0]+corners[2][0])/2);
 caption.setAttribute('y',Math.min(...corners.map(c=>c[1]))-10);
}
function surface(tris,color){
 for(let tri of tris){
  let [a,b,c]=tri;
  let u=b.map((t,i)=>t-a[i]),v=c.map((t,i)=>t-a[i]);
  let [nx,ny,nz]=[0,1,2].map(i=>u[(i+1)%3]*v[(i+2)%3]-u[(i+2)%3]*v[(i+1)%3]);
  let shade=.75+(.12*nx-.08*ny+.22*nz)/Math.hypot(nx,ny,nz);
  let rgb=[16,8,0].map(j=>((color>>j)&255)*shade/255);
  for(let [x,y,z] of tri)data.push(...point(x,y,get('cut')?Math.min(z,1180):z),...rgb)
 }
}
if(get('air')){
 (get("cut")?lowZones:zones).forEach((tris,i)=>surface(tris,[0x47b5bb,0xf8ae55,0x9989df,0xe58a94,0x8bb26c,0x6995c9][i%6]))
}else{
if(get('doors'))leaves.forEach(t=>surface(t,0xc17642));
for(let [g,n,x,y,z,X,Y,Z] of parts){
 if((g=='furniture'||g=='cabinet')&&!get('furn')||g=='finish'&&!get('finish'))continue;
 if(g=='ceiling'&&!get('roof'))continue;
 if(g=='beam'&&!get('beams')||g=='glass'&&!get('glass')||g=='kitchen'&&!get('kitchen'))continue;
 if(get('cut')&&g!='beam'){Z=Math.min(Z,1180);if(z>=Z)continue}
 let color={finish:0xebe2d4,cabinet:0xb5855f,furniture:0xcfa375,ceiling:0xd2dce0,wall:0xfffcf2,column:0x718595,beam:0xf3a250,deck:0xb0c0c2,floor:0xe6cda9,glass:0x77c3dc,kitchen:0x5ba69c}[g];
 if(/bed|sofa|chaise|arm/.test(n))color=0x93aba8;
 if(n=='hob'||n=='sink')color=0x384f59;
 let v=[z,Z].flatMap(t=>[[x,y],[X,y],[X,Y],[x,Y]].map(([a,b])=>point(a,b,t)));
 [[0,1,2,3],[4,5,6,7],[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7]].forEach(([a,b,c,d],i)=>{
 let rgb=[16,8,0].map(j=>((color>>j)&255)*[.53,1,.78,.65,.74,.6][i]/255);
 for(let m of [a,b,c,a,c,d])data.push(...v[m],...rgb)
 })
}
}
gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(data),gl.DYNAMIC_DRAW);gl.drawArrays(gl.TRIANGLES,0,data.length/6)}
canvas.onpointerdown=e=>canvas.setPointerCapture(e.pointerId);
canvas.onpointermove=e=>{if(canvas.hasPointerCapture(e.pointerId)){angle+=e.movementX*.008;tilt=Math.max(.05,Math.min(Math.PI/2,tilt+e.movementY*.008));draw()}};
canvas.onwheel=e=>{zoom=Math.min(4,Math.max(.5,zoom*Math.exp(-e.deltaY*.001)));draw()};
window.onresize=draw;
window.onchange=e=>{
 if(['roof','finish'].includes(e.target.id)&&e.target.checked)document.getElementById('cut').checked=false;
 if(get('cut'))for(let id of ['roof','finish'])document.getElementById(id).checked=false;
 for(let id of ['furn','finish','doors','roof','glass','beams','kitchen'])document.getElementById(id).disabled=get('air');
 draw()
};draw()
</script>
