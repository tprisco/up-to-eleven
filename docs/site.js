/* Shared by every page: colour scale, number format, song matching and the bar chart. */
var $=function(i){return document.getElementById(i)},reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
var INK='#F6ECEE',AIR='#110A0C',FACE='Text,system-ui,sans-serif',BIG='Display,Text,sans-serif',FLOOR=-24;
/* one colour rule for the whole site: brighter means louder */
var STOPS=[[-20,[78,18,30]],[-15,[124,20,36]],[-12,[158,18,38]],[-9,[214,26,42]],[-7,[255,62,66]],[-4,[255,170,170]]];
function col(l){var a=STOPS[0],i;if(l<=a[0])return a[1];for(i=1;i<STOPS.length;i++){var b=STOPS[i];if(l<=b[0]){var t=(l-a[0])/(b[0]-a[0]);return a[1].map(function(v,k){return Math.round(v+(b[1][k]-v)*t)})}a=b}return a[1]}
function css(l,o){return 'rgba('+col(l).join()+','+(o==null?1:o)+')'}
function onCol(l){var c=col(l).map(function(v){v/=255;return v<=.03928?v/12.92:Math.pow((v+.055)/1.055,2.4)}),L=.2126*c[0]+.7152*c[1]+.0722*c[2];return 1.05/(L+.05)>=4.5?'#fff':AIR}
function f(x){return (x<0?'\u2212':'')+Math.abs(x).toFixed(1)}
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return '&#'+c.charCodeAt(0)+';'})}
function cap(s){return s.charAt(0).toUpperCase()+s.slice(1)}
function fit(cv){var d=devicePixelRatio||1,w=cv.clientWidth,h=cv.clientHeight,x=cv.getContext('2d');cv.width=w*d;cv.height=h*d;x.setTransform(d,0,0,d,0,0);return [x,w,h]}
function font(x,w,s,big){x.font=w+' '+s+'px '+(big?BIG:FACE)}

/* album file -> songs matched across editions */
function norm(s){return s.toLowerCase().replace(/\(.*?remaster.*?\)/g,'').replace(/[^a-z0-9]/g,'')}
/* Pair each song with itself in another edition: same title first (nearest position if it appears twice),
   then the same slot with a similar title, then the same slot if both discs have the same number of songs. */
function pair(base,tr){
  var used={},out=base.map(function(){return null});
  function take(i,ok){var b=-1;tr.forEach(function(t,k){if(!used[k]&&ok(t,k)&&(b<0||Math.abs(k-i)<Math.abs(b-i)))b=k});if(b>=0){used[b]=1;out[i]=tr[b]}}
  base.forEach(function(b,i){take(i,function(t){return norm(t.title)===norm(b.title)})});
  base.forEach(function(b,i){if(!out[i])take(i,function(t,k){return k===i&&norm(t.title).slice(0,9)===norm(b.title).slice(0,9)})});
  if(tr.length===base.length)base.forEach(function(b,i){if(!out[i])take(i,function(t,k){return k===i})});
  return out}
function shape(a){
  var vs=a.versions.slice().sort(function(p,q){return p.year-q.year}),base=vs[0].tracks,songs=[],rows=vs.map(function(){return []});
  var P=vs.map(function(v){return pair(base,v.tracks)});
  base.forEach(function(b,i){if(P.every(function(p){return p[i]})){songs.push(b.title.split(/\s*(?:…|\.\.\.|\/)/)[0]);P.forEach(function(p,k){rows[k].push(p[i].lufs)})}});
  return {title:a.title,artist:a.artist,songs:songs,versions:vs.map(function(v,k){var m=v.metrics;return {year:v.year,label:v.label,catalog:v.catalog,rip:(v.rip||{}).accuraterip||'No log',lufs:m.lufs,lra:m.lra,gap:Math.round((m.true_peak-m.lufs)*10)/10,tracks:rows[k]}})}
}
function kindOf(v,i){var l=v.label.toLowerCase();return /mfsl|mobile fid/.test(l)?'MFSL CD':/remix/.test(l)?'Remix':/vinyl/.test(l)?'Vinyl':/remaster/.test(l)?'Remaster':i===0||/original/.test(l)?'Original CD':'Reissue'}

/* the bar chart, used by the story and by every album */
function Bars(root,TOP){
  root.innerHTML='<canvas role="img"></canvas><div class="names" aria-hidden="true"></div><div class="eds" role="group" aria-label="Choose an edition"></div>';
  var cv=root.children[0],nm=root.children[1],eb=root.children[2],x,W,H,A=null,ed=0,cur=[],vel=[],al=[],hold=[],out=0,gap=0,o={},raf=0,last=0,me={};
  var low=FLOOR;function y(l){return TOP+(l/low)*(H-TOP)}
  function size(){var r=fit(cv);x=r[0];W=r[1];H=r[2];place();if(A)draw()}
  function place(){if(!A)return;var b=W/A.songs.length;[].forEach.call(nm.children,function(s,i){s.style.left=(b*i+b/2)+'px';s.style.fontSize=b<24?'11px':'';s.style.visibility=b<15?'hidden':''})}
  function press(){[].forEach.call(eb.children,function(b,i){b.setAttribute('aria-pressed',String(i===ed))})}
  function wantGap(){return o.gap&&ed===o.gap?1:0}
  function dim(i){return o.hot&&o.hot.indexOf(i)<0}
  me.album=function(a){if(a===A)return;A=a;low=Math.min(FLOOR,Math.min.apply(null,[].concat.apply([],A.versions.map(function(v){return v.tracks})))-6);cur=A.songs.map(function(){return low});vel=cur.map(function(){return 0});al=cur.map(function(){return 1});out=gap=0;
    nm.innerHTML='';A.songs.forEach(function(s){var e=document.createElement('span');e.textContent=s;nm.appendChild(e)});place();
    cv.setAttribute('aria-label','Bar chart of the average loudness of each song on '+A.title+'. Louder songs are taller and brighter.');
    eb.innerHTML='';A.versions.forEach(function(v,i){var b=document.createElement('button');b.type='button';b.innerHTML='<b>'+v.year+'</b>'+kindOf(v,i)+', '+f(v.lufs);b.onclick=function(){ed=i;press();kick()};eb.appendChild(b)})};
  me.show=function(e,opt){ed=e;o=opt||{};press();[].forEach.call(nm.children,function(s,k){s.style.opacity=dim(k)?0:1});kick()};
  me.size=size;me.top=function(i){return y(Math.max.apply(null,A.versions[i].tracks))};
  function steps(){var t=A.versions[0].tracks,b=W/t.length;x.beginPath();t.forEach(function(l,i){var q=y(l);if(i)x.lineTo(b*i,q);else x.moveTo(0,q);x.lineTo(b*(i+1),q)});x.stroke()}
  function draw(){
    var n=A.songs.length,b=W/n,sm=W<760,i;x.clearRect(0,0,W,H);
    for(i=0;i<n;i++){var t=y(cur[i]);x.globalAlpha=al[i];x.fillStyle=css(cur[i]);x.fillRect(Math.round(b*i),t,Math.round(b*(i+1))-Math.round(b*i)-(sm?1:2),H-t);
      if(H-t>120&&al[i]>.6&&b>26){var tight=H-t<nm.children[i].offsetWidth+142;x.fillStyle=tight?INK:onCol(cur[i]);font(x,700,sm?11:17);x.textAlign='center';x.fillText(f(cur[i]),b*i+b/2,tight?t-8:t+(sm?18:27))}
      if(nm.children[i])nm.children[i].style.color=onCol(cur[i])}
    x.globalAlpha=1;
    if(out>.01&&ed!==0){x.globalAlpha=out;x.lineWidth=sm?2.5:4;x.strokeStyle=AIR;steps();
      x.save();x.beginPath();for(i=0;i<n;i++)x.rect(b*i,0,b+1,y(cur[i]));x.clip();x.strokeStyle=INK;steps();x.restore();x.globalAlpha=1}
    if(gap>.01)[[0,sm?.67:.64],[o.gap||ed,sm?.84:.83]].forEach(function(q){
      var v=A.versions[q[0]],px=W*q[1],a=TOP+4,e=a+(y(v.lufs)-a)*gap,k=sm?12:26,air=y(cur[Math.min(n-1,Math.floor(px/b))]),mid=y(A.versions[o.gap||ed].lufs);
      [[INK,0,air],[AIR,air,H]].forEach(function(z){x.save();x.beginPath();x.rect(0,z[1],W,z[2]-z[1]);x.clip();x.strokeStyle=z[0];x.lineWidth=sm?4:7;x.beginPath();x.moveTo(px,a);x.lineTo(px,e);x.moveTo(px-k,e);x.lineTo(px+k,e);x.stroke();x.restore()});
      var ly=TOP+(mid-TOP)*.55;x.globalAlpha=gap;x.fillStyle=INK;x.textAlign='left';font(x,800,sm?15:34,1);x.fillText(v.gap.toFixed(1)+(sm?'':' dB'),px+(sm?6:16),ly);font(x,500,sm?12:17);x.fillText(v.year+' gap',px+(sm?6:16),ly+(sm?16:26));x.globalAlpha=1})}
  function tick(t){
    var dt=Math.min(.032,(t-last)/1000||.016),T=A.versions[ed].tracks,busy=false,g=wantGap(),oo=o.outline?1:0;last=t;
    for(var i=0;i<cur.length;i++){
      if(hold[i]>0){hold[i]-=dt;busy=true}else{vel[i]+=((T[i]-cur[i])*95-vel[i]*13)*dt;cur[i]+=vel[i]*dt}
      var ta=dim(i)?.28:1;al[i]+=(ta-al[i])*Math.min(1,dt*7);
      if(Math.abs(T[i]-cur[i])>.01||Math.abs(vel[i])>.01||Math.abs(ta-al[i])>.01)busy=true}
    out+=(oo-out)*Math.min(1,dt*6);gap+=(g-gap)*Math.min(1,dt*5);
    if(Math.abs(oo-out)>.01||Math.abs(g-gap)>.01)busy=true;
    draw();raf=busy?requestAnimationFrame(tick):0}
  function kick(){if(!x)size();
    if(reduce){cur=A.versions[ed].tracks.slice();al=cur.map(function(_,i){return dim(i)?.28:1});out=o.outline?1:0;gap=wantGap();draw();return}
    hold=cur.map(function(_,i){return Math.min(.45,i*.035)});if(!raf){last=performance.now();raf=requestAnimationFrame(tick)}}
  return me}


function ready(){return Promise.all(['700 17px Text','800 30px Display'].map(function(q){return document.fonts.load(q).catch(function(){})}))}
function getJSON(p){return fetch('data/'+p).then(function(r){if(!r.ok)throw new Error(p);return r.json()})}
var cache={};
function load(a){return cache[a.id]=cache[a.id]||getJSON(a.file).then(function(j){var s=shape(j);s.raw=j;return s})}
function summary(){return getJSON('summary.json').then(function(d){d.by={};d.albums.forEach(function(a){d.by[a.id]=a});d.live=d.albums.filter(function(a){return !a.held});d.first=d.by[d.lead]||d.live[0];return d})}
