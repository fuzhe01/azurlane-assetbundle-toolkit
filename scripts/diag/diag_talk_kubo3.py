#!/usr/bin/env python3
"""S784 用 talk_verify 的真实路径测 kubo_2 音频（选「（语音）」组 + dispatch change）。

## 真实路径（从 talk_verify.py L159-164 逐行抄）
```js
sel = document.getElementById('l2Motion')
轮询到至少一个 option 文本含「（语音）」
withv = 过滤出带（语音）的 option.value
pickG = withv.find(g => w[g]) || withv[0]
sel.value = pickG; sel.dispatchEvent(new Event('change'))
⇒ 这一步会触发产品自己的 play() → speak() → new Audio()
⇒ 然后读 window.__AUD
```

## 要判什么
```
kubo_2 slot=complete, expect="迎接委托队？小事一桩！看我的吧！"
wf16_s780 实测：newAudio=2, playing=false（推断）
⇒ 要确认：
  ① 2 个 Audio 的 src 是什么（是否 ownTier）
  ② currentTime 是否真的为 0（headless 不播？还是被立刻 pause）
  ③ error 是什么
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
    const rec = {src: String(src||'').split('/').pop(), events: [], el: el,
                 createdAt: Date.now()};
    window.__AUD.push(rec);
    el.addEventListener('play', ()=>rec.events.push('play@'+Math.round(el.currentTime*100)/100));
    el.addEventListener('pause', ()=>rec.events.push('pause@'+Math.round(el.currentTime*100)/100));
    el.addEventListener('error', ()=>rec.events.push('error'));
    el.addEventListener('ended', ()=>rec.events.push('ended'));
    el.addEventListener('playing', ()=>rec.events.push('playing'));
    el.addEventListener('canplay', ()=>rec.events.push('canplay'));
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

    port = 13840
    prof = os.path.join(ROOT, '.diag', 's784_%d' % os.getpid())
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
        ws.send(_j.dumps({'id': mid[0], 'method': method, 'params': params or {}}))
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

    cmd('Page.enable')
    cmd('Page.addScriptToEvaluateOnNewDocument', {'source': HOOK})
    cmd('Page.navigate', {'url': URL + '?ship=' + MODEL})
    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=240)
    print('[ready] %s' % ok)
    for _ in range(160):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.GALLERY!=='undefined';})()", 20) is True:
            break
    ev("""(async()=>{try{
      await Promise.all([window.__l2LoadVoiceMap&&window.__l2LoadVoiceMap(),
                         window.__l2LoadWords&&window.__l2LoadWords()]);
    }catch(e){} return 1;})()""", 60)
    time.sleep(8.0)

    print('')
    print('=' * 96)
    print('S784 kubo_2 真实路径音频测试')
    print('=' * 96)

    R = """(()=>{return new Promise(function(res){
      try{
        const t=ms=>new Promise(r=>setTimeout(r,ms));
        (async()=>{
          const sel=document.getElementById('l2Motion');
          if(!sel){ res(JSON.stringify({err:'no l2Motion'})); return; }
          /* 等（语音）标记 */
          for(let i=0;i<60 && ![...sel.options].some(o=>/（语音）/.test(o.textContent));i++) await t(250);
          const withv=[...sel.options].filter(o=>/（语音）/.test(o.textContent)).map(o=>o.value);
          const w=(typeof wordsOf==='function')?(wordsOf(%KEY%)||{}):{};
          const pickG=withv.find(g=>w[g]) || withv[0];
          if(!pickG){ res(JSON.stringify({err:'没有带（语音）标记的组'})); return; }
          const before=(window.__AUD||[]).length;
          sel.value=pickG; sel.dispatchEvent(new Event('change'));
          const syncNew = (window.__AUD||[]).length - before;
          /* 采样 40 × 250ms = 10s */
          let n=0;
          const tick=function(){
            n++;
            const recs=(window.__AUD||[]).slice(before);
            const a=recs[0];
            const done=(a && a.el && (a.el.currentTime>0.05 || a.el.error));
            if(n>40 || done){
              const sub=document.getElementById('mSub');
              res(JSON.stringify({
                slot:pickG, syncNewAudio:syncNew, newN:recs.length,
                waited_ms:n*250,
                aud:recs.map(x=>({src:String(x.src||''),
                                  events:x.events||[],
                                  cur:x.el?+x.el.currentTime.toFixed(2):null,
                                  paused:x.el?x.el.paused:null,
                                  readyState:x.el?x.el.readyState:null,
                                  netState:x.el?x.el.networkState:null,
                                  vol:x.el?x.el.volume:null,
                                  muted:x.el?x.el.muted:null,
                                  errCode:x.el&&x.el.error?x.el.error.code:null,
                                  errMsg:x.el&&x.el.error?String(x.el.error.message||'').slice(0,100):null,
                                  fullSrc:x.el?String(x.el.src||'').slice(-80):null})),
                sub:sub?{on:sub.classList.contains('on'),
                         who:(sub.querySelector('.who')||{}).textContent||'',
                         text:[...sub.querySelectorAll('span')].filter(x=>!x.classList.contains('who')).map(x=>x.textContent).join('')}:null
              }));
              return;
            }
            setTimeout(tick,250);
          };
          setTimeout(tick,250);
        })();
      }catch(e){res(JSON.stringify({err:String(e.message)}));}
    });})()""".replace('%KEY%', json.dumps(MODEL))

    raw = ev(R, 90)
    try:
        d = json.loads(raw) if isinstance(raw, str) else {}
    except Exception:
        print('解析失败:', str(raw)[:400])
        d = {}
    print('\n  slot=%s  syncNewAudio=%s  newN=%s  waited=%sms'
          % (d.get('slot'), d.get('syncNewAudio'), d.get('newN'), d.get('waited_ms')))
    if d.get('err'):
        print('  ⚠️ %s' % d['err'])
    for i, a in enumerate(d.get('aud') or []):
        print('  aud[%d]: src=%s' % (i, a.get('src')))
        print('          cur=%-6s paused=%-6s readyState=%s netState=%s vol=%s muted=%s'
              % (a.get('cur'), a.get('paused'), a.get('readyState'),
                 a.get('netState'), a.get('vol'), a.get('muted')))
        print('          events=%s' % (a.get('events') or [])[:14])
        if a.get('errCode') is not None:
            print('          errCode=%s errMsg=%s' % (a.get('errCode'), a.get('errMsg')))
        print('          fullSrc=%s' % a.get('fullSrc'))
    if d.get('sub'):
        print('\n  字幕: on=%s who=%r text=%r'
              % (d['sub'].get('on'), d['sub'].get('who'), d['sub'].get('text')))

    print('')
    print('=' * 96)
    aud = d.get('aud') or []
    if not aud:
        print('⇒ ❌ 没有创建 Audio ⇒ 产品没走到 speak()（或 ownTier 判定失败）')
    else:
        a0 = aud[0]
        if a0.get('errCode') is not None:
            print('⇒ ❌ Audio **解码/加载错误** errCode=%s ⇒ headless 音频资源问题'
                  % a0.get('errCode'))
        elif a0.get('cur') is not None and a0['cur'] > 0.05:
            print('⇒ ✅ Audio 在播放 cur=%s' % a0['cur'])
        else:
            print('⇒ ⚠️ Audio 创建了但 currentTime=%s（未播放）' % a0.get('cur'))
            print('   paused=%s readyState=%s ⇒ 若 readyState>=2 且 paused=true，'
                  '说明被产品立即 pause 或 autoplay 被拒' % (a0.get('paused'), a0.get('readyState')))
    print('=' * 96)

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())