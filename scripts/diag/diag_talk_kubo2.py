#!/usr/bin/env python3
"""S783 用**正确的 HOOK 注入**复现 kubo_2，拿到完整失败数据。

## 上一轮 S782 的方法错误（必须记录）
```
我直接 launch 页面、没注入 `window.__AUD` 的 HOOK
⇒ `hasAUD: false`、`vkBtns: []`
⇒ 那些"无槽位按钮"的结论**全部无效**（我的探针缺陷，不是产品缺陷）
⇒ 判据（§573 同族）：**探针要复现断言，必须复现它的前置条件**（HOOK 注入）
```

## 正确做法（对齐 talk_verify.py）
```
① `Page.addScriptToEvaluateOnNewDocument` 注入 HOOK（**加载前**）
② 等页面就绪 + 调 `__l2LoadVoiceMap` / `__l2LoadWords`
③ 打开 voice 面板 → 点槽位按钮 → 读 __AUD
```
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
URL = 'http://127.0.0.1:8778/gallery_v2/index.html'
MODEL = 'kubo_2'

HOOK = r"""
window.__AUD = [];
(function(){
  const Real = window.Audio;
  function Wrapped(src){
    const el = new Real(src);
    const rec = {src: String(src||'').split('/').pop(), events: [], el: el};
    window.__AUD.push(rec);
    el.addEventListener('play', ()=>rec.events.push('play'));
    el.addEventListener('pause', ()=>rec.events.push('pause'));
    el.addEventListener('error', ()=>rec.events.push('error'));
    return el;
  }
  Wrapped.prototype = Real.prototype;
  window.Audio = Wrapped;
})();
"""


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 13820
    prof = os.path.join(ROOT, '.diag', 's783_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--autoplay-policy=no-user-gesture-required',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling', 'about:blank'],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(80):
        try:
            tabs = _j.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
                                                  timeout=5))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if x.get('type') == 'page' and x.get('webSocketDebuggerUrl')]
            if tt:
                ws = websocket.create_connection(tt[0], timeout=200, max_size=None)
                break
        except Exception:
            pass
        time.sleep(0.5)
    if ws is None:
        print('FAIL CDP')
        CT.kill_tree(proc.pid, profile=prof)
        return 3
    mid = [0]

    def cmd(method, params=None, t=60):
        mid[0] += 1
        ws.send(_j.dumps({'id': mid[0], 'method': method,
                          'params': params or {}}))
        end = time.time() + t
        while time.time() < end:
            m = _j.loads(ws.recv())
            if m.get('id') == mid[0]:
                return m
        return {}

    def ev(expr, t=120):
        r = cmd('Runtime.evaluate',
                {'expression': expr, 'returnByValue': True, 'awaitPromise': True}, t)
        res = r.get('result', {})
        if res.get('exceptionDetails'):
            d = (res['exceptionDetails'] or {}).get('exception') or {}
            return 'EXC:' + str(d.get('description') or '')[:240]
        return res.get('result', {}).get('value')

    # ① 注入 HOOK（页面加载**之前**）—— **必须先 Page.enable**
    #    S783 实测：不调 Page.enable ⇒ addScriptToEvaluateOnNewDocument 返回空、不生效
    #    ⇒ hasAUD:false ⇒ 后续所有结论无效（探针缺陷，非产品）
    cmd('Page.enable')
    r = cmd('Page.addScriptToEvaluateOnNewDocument', {'source': HOOK})
    print('[HOOK] 注入: %s' % ('OK' if r.get('result') else r))

    # ② 打开页面
    cmd('Page.navigate', {'url': URL + '?ship=' + MODEL})
    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=240)
    print('[ready] %s' % ok)
    for _ in range(160):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.GALLERY!=='undefined';})()", 20) is True:
            break
    print('  语音/台词表加载: %s' % str(ev(
        """(async()=>{try{
          await Promise.all([window.__l2LoadVoiceMap&&window.__l2LoadVoiceMap(),
                             window.__l2LoadWords&&window.__l2LoadWords()]);
          const sw=(typeof SW!=='undefined')?SW:null;
          return JSON.stringify({wc:(sw&&sw.w)?Object.keys(sw.w).length:0,
                                 audLen:(window.__AUD||[]).length});
        }catch(e){return 'ERR:'+e.message;}})()""", 60))[:200])
    time.sleep(8.0)

    print('')
    print('=' * 96)
    print('S783 kubo_2（正确 HOOK 注入）')
    print('=' * 96)

    print('\n[① 页面与面板状态]')
    print('  %s' % str(ev("""(()=>{try{
      const out={};
      out.hasAUD=!!window.__AUD; out.audLen=(window.__AUD||[]).length;
      out.vkBtns=[...document.querySelectorAll('button[data-vk]')].map(b=>b.dataset.vk);
      out.allBtnTexts=[...document.querySelectorAll('button')].map(b=>(b.textContent||'').trim()).filter(Boolean).slice(0,20);
      out.vbox=!!document.querySelector('.vbox');
      out.l2voice=(document.getElementById('l2Voice')||{}).textContent;
      out.l2voiceCls=(document.getElementById('l2Voice')||{}).className;
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()""", 40))[:800])

    print('\n[② 点 l2Voice 开面板]')
    print('  %s' % str(ev("""(()=>{try{
      const vb=document.getElementById('l2Voice');
      /* S783 l2Voice 是**文字 pill**（显示"语音 12 组 · 台词 24 条"），
         不是按钮 ⇒ 点它无效。真实路径是**点立绘**触发 speak()。 */
      return 'l2Voice 是 pill（文本='+(vb?vb.textContent:'?')+'），改用点立绘';
    }catch(e){return 'ERR:'+e.message;}})()""", 30))[:200])
    time.sleep(3.0)

    print('\n[③ 面板打开后]')
    print('  %s' % str(ev("""(()=>{try{
      const out={};
      out.vkBtns=[...document.querySelectorAll('button[data-vk]')].map(b=>b.dataset.vk);
      out.vbox=!!document.querySelector('.vbox');
      out.vboxHTML=((document.querySelector('.vbox')||{}).innerHTML||'').slice(0,300);
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()""", 40))[:600])

    print('\n[④ 真实路径：选「（语音）」标记的组 + dispatch change]')
    print('  ' + str(ev("""(()=>{try{
      const sel=document.getElementById('l2Motion');
      if(!sel) return 'no l2Motion';
      const opts=[...sel.options];
      const marked=opts.filter(o=>/（语音）/.test(o.textContent)).map(o=>o.value);
      return JSON.stringify({nOpts:opts.length, nMarked:marked.length,
                             marked:marked.slice(0,14),
                             sample:opts.slice(0,6).map(o=>o.textContent)});
    }catch(e){return 'ERR:'+e.message;}})()""", 40))[:700])

    print('\n[⑤ 点槽位按钮，完整音频数据]')
    r4 = ev("""(()=>{return new Promise(function(res){
      try{
        const btns=[...document.querySelectorAll('button[data-vk]')];
        if(!btns.length){ res(JSON.stringify({err:'无槽位按钮'})); return; }
        const before=(window.__AUD||[]).length;
        const b=btns[0];
        b.click();
        const sync=window.__AUD.length-before;
        let n=0;
        const tick=function(){
          n++;
          const recs=(window.__AUD||[]).slice(before);
          const a=recs[0];
          const done=(a && a.el && (a.el.currentTime>0.05 || a.el.error));
          if(n>40 || done){
            res(JSON.stringify({
              vk:b.dataset.vk, before:before, syncNewAudio:sync,
              newN:recs.length, waited_ms:n*250,
              aud:recs.map(x=>({src:String(x.src||''),
                                events:x.events||[],
                                cur:x.el?+x.el.currentTime.toFixed(2):null,
                                paused:x.el?x.el.paused:null,
                                readyState:x.el?x.el.readyState:null,
                                netState:x.el?x.el.networkState:null,
                                errCode:x.el&&x.el.error?x.el.error.code:null,
                                errMsg:x.el&&x.el.error?String(x.el.error.message||'').slice(0,100):null,
                                fullSrc:x.el?String(x.el.src||'').slice(-70):null}))
            }));
            return;
          }
          setTimeout(tick,250);
        };
        setTimeout(tick,250);
      }catch(e){res(JSON.stringify({err:String(e.message)}));}
    });})()""", 80)
    print('  %s' % str(r4)[:1600])

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())