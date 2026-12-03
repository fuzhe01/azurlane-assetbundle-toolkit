// 复制下面整段，粘贴到 SIREN 页面（侧边栏浏览器）的控制台，回车执行。
// 它会每 150ms 把「差分」面板文字上报到本地接收服务 8899。
// 停止上报：在控制台执行  clearInterval(window.__diffTimer)
// 启动接收服务：py -3 scripts/diag/siren_diff_receiver.py

(function(){
  if(window.__diffTimer) clearInterval(window.__diffTimer);
  window.__diffTimer = setInterval(function(){
    try{
      var els=document.querySelectorAll('div,span,section');
      var best=null,bs=-1;
      for(var i=0;i<els.length;i++){
        var e=els[i], t=(e.textContent||'').trim();
        if(t.indexOf('差分')<0 || t.length>1500) continue;
        var sc=(t.indexOf('Param')>=0 || t.indexOf('→')>=0 ? 100:0) - t.length/10;
        if(sc>bs){bs=sc;best=e;}
      }
      var txt = best ? (best.textContent||'').trim() : 'NO_PANEL';
      fetch('http://127.0.0.1:8899/diff', {
        method:'POST',
        headers:{'Content-Type':'text/plain'},
        body: txt
      }).catch(function(){});
    }catch(e){}
  }, 150);
  return '差分上报已启动，拖分屏线吧。停止：clearInterval(window.__diffTimer)';
})()
