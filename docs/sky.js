/* The backdrop: a quiet starfield. The red horizon itself is in site.css, so the page still looks right without this. */
(function(){
  var still=matchMedia('(prefers-reduced-motion: reduce)').matches,box=document.createElement('div'),c=document.createElement('canvas'),w=0,seed;
  box.id='sky';box.setAttribute('aria-hidden','true');box.appendChild(c);document.body.insertBefore(box,document.body.firstChild);
  function rnd(){seed=(seed*16807)%2147483647;return (seed-1)/2147483646}
  function paint(){
    if(innerWidth===w)return;w=innerWidth;seed=2112;
    var h=Math.round(screen.height*1.25),d=Math.min(2,devicePixelRatio||1),x=c.getContext('2d'),i,n=Math.round(w*h/3600);
    c.width=w*d;c.height=h*d;c.style.height=h+'px';x.scale(d,d);
    for(i=0;i<n;i++){
      var px=rnd()*w,py=rnd()*h,m=rnd();
      /* two in five stars gather along a diagonal band */
      if(rnd()<.4)py=h*(.72-.5*px/w)+(rnd()+rnd()+rnd()-1.5)*h*.2;
      var big=m>.985,z=big?1.5:.45+m*.6;
      x.globalAlpha=big?.75:.12+m*m*.42;x.fillStyle=rnd()<.16?'#FF5C7E':'#F6ECEE';
      x.beginPath();x.arc(px,py,z,0,7);x.fill()}
    [].slice.call(box.querySelectorAll('i')).forEach(function(e){box.removeChild(e)});
    if(!still)for(i=0;i<16;i++){var e=document.createElement('i');e.style.cssText='left:'+(rnd()*100).toFixed(1)+'%;top:'+(rnd()*85).toFixed(1)+'%;animation-delay:-'+(rnd()*7).toFixed(1)+'s;animation-duration:'+(4+rnd()*5).toFixed(1)+'s';box.appendChild(e)}
  }
  function drift(){var room=document.documentElement.scrollHeight-innerHeight;c.style.transform='translateY('+(-(room>0?Math.min(1,scrollY/room):0)*.2*innerHeight).toFixed(1)+'px)'}
  paint();addEventListener('resize',paint);if(!still)addEventListener('scroll',drift,{passive:true});
})();
