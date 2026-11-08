#!/usr/bin/env python3
"""S782 查第 6 步 kubo_2 的失败：`audN=0` 但 `newAudio=2`。

## 实测数据（wf16_s780）
```
kubo_2: audN=0  buttons=[]  slot=complete  newAudio=2  waited_ms=(截断)
  expect="迎接委托队？小事一桩！看我的吧！"
  l2voice="语音 12 组 · 台词 24 条 · 正文 22 条"
⇒ **点击后确实创建了 2 个 Audio**（newAudio=2）
⇒ 但 audN=0（点击**前** __AUD 长度为 0）
⇒ 而 buttons=[] ⇒ **槽位按钮一个都没有**
```

## 三个候选
```
(a) `buttons=[]` ⇒ `b=btns[0]` 为 undefined ⇒ 走了 err 分支？
    但 res.newAudio=2 说明点击发生了 ⇒ 可能是别处点的
(b) 音频元素创建了但 **currentTime 一直 <=0.05**（未真正播放）
    ⇒ `playing=false` ⇒ 断言红
    ⇒ 根因可能：headless 无音频设备 / 自动播放策略
(c) waited_ms 窗口不够（28×250ms=7s）
```

## 本脚本
```
① 实际打开 kubo_2，dump 槽位按钮、__AUD 状态、音频元素细节
② 判断是"没播"还是"播了没检测到"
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


def main():
    import chrome_tree as CT
    import websocket
    import paths as P
    import cdp_wait
    import json as _j

    port = 13800
    prof = os.path.join(ROOT, '.diag', 's782_%d' % os.getpid())
    os.makedirs(prof, exist_ok=True)
    proc = CT.launch([P.chrome_or_die(), '--headless=new',
                      '--remote-debugging-port=%d' % port, '--remote-allow-origins=*',
                      '--user-data-dir=%s' % prof, '--no-first-run',
                      '--no-default-browser-check',
                      '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                      '--autoplay-policy=no-user-gesture-required',
                      '--window-size=1400,1000',
                      '--disable-background-timer-throttling',
                      URL + '?ship=' + MODEL],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    ws = None
    for _ in range(80):
        try:
            tabs = _j.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port,
                                                  timeout=5))
            tt = [x['webSocketDebuggerUrl'] for x in tabs
                  if 'gallery_v2' in x.get('url', '')
                  and x.get('webSocketDebuggerUrl')]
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

    def ev(expr, t=120):
        mid[0] += 1
        ws.send(_j.dumps({'id': mid[0], 'method': 'Runtime.evaluate',
                          'params': {'expression': expr, 'returnByValue': True,
                                     'awaitPromise': True}}))
        end = time.time() + t
        while time.time() < end:
            m = _j.loads(ws.recv())
            if m.get('id') == mid[0]:
                r = m.get('result', {})
                if r.get('exceptionDetails'):
                    d = (r['exceptionDetails'] or {}).get('exception') or {}
                    return 'EXC:' + str(d.get('description') or '')[:240]
                return r.get('result', {}).get('value')
        return 'TIMEOUT'

    ok, _, _ = cdp_wait.wait_ready(ev, URL + '?ship=' + MODEL, budget=220)
    print('[ready] %s' % ok)
    for _ in range(140):
        time.sleep(0.7)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            break
    time.sleep(8.0)

    print('')
    print('=' * 96)
    print('S782 kubo_2 音频检测诊断')
    print('=' * 96)

    print('\n[① 页面状态]')
    r = ev("""(()=>{try{
      const out={};
      out.audLen=(window.__AUD||[]).length;
      out.hasAUD=!!window.__AUD;
      /* 槽位按钮 */
      const b1=document.querySelectorAll('.vbox button[data-vk]');
      out.vkBtns=[...b1].map(b=>b.dataset.vk);
      /* 所有 tab 下的按钮 */
      const b2=document.querySelectorAll('button[data-vk]');
      out.allVk=[...b2].map(b=>({vk:b.dataset.vk, txt:(b.textContent||'').slice(0,18)}));
      /* voice 面板是否打开 */
      out.vbox=!!document.querySelector('.vbox');
      out.vboxText=(document.querySelector('.vbox')||{}).textContent;
      /* 语音相关元素 */
      out.l2voice=(document.getElementById('l2Voice')||{}).textContent;
      out.l2curr=(document.getElementById('l2Curr')||{}).textContent;
      /* AudioContext 状态（判断是否允许播放） */
      try{
        const C=window.AudioContext||window.webkitAudioContext;
        if(C){ const ctx=new C(); out.audioCtx=ctx.state; ctx.close&&ctx.close(); }
      }catch(e){ out.audioCtx='ERR:'+e.message; }
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()""", 60)
    print('  %s' % str(r)[:900])

    print('\n[② 模拟点击（找 voice 面板 / 点立绘）]')
    r2 = ev("""(()=>{try{
      const out={};
      const before=(window.__AUD||[]).length;
      /* 尝试 1：点 voice 按钮打开面板 */
      const vb=document.getElementById('l2Voice');
      if(vb){ out.clickedVoice=true; vb.click(); }
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()""", 30)
    print('  %s' % str(r2)[:300])
    time.sleep(2.5)

    r3 = ev("""(()=>{try{
      const out={};
      out.vkBtns=[...document.querySelectorAll('button[data-vk]')].map(b=>b.dataset.vk);
      out.vbox=!!document.querySelector('.vbox');
      out.vboxHTML=((document.querySelector('.vbox')||{}).innerHTML||'').slice(0,400);
      out.audLen=(window.__AUD||[]).length;
      return JSON.stringify(out);
    }catch(e){return 'ERR:'+e.message;}})()""", 40)
    print('  面板打开后: %s' % str(r3)[:700])

    print('\n[③ 实际点一个槽位按钮，看音频元素]')
    r4 = ev("""(()=>{return new Promise(function(res){
      try{
        const btns=[...document.querySelectorAll('button[data-vk]')];
        if(!btns.length){ res(JSON.stringify({err:'无槽位按钮'})); return; }
        const before=(window.__AUD||[]).length;
        const b=btns[0];
        b.click();
        let n=0;
        const tick=function(){
          n++;
          const recs=(window.__AUD||[]).slice(before);
          const a=recs[0];
          if(n>36 || (a && a.el && (a.el.currentTime>0.05 || a.el.error))){
            res(JSON.stringify({
              vk:b.dataset.vk, before:before, newN:recs.length,
              waited_ms:n*250,
              aud:recs.map(x=>({src:String(x.src||'').slice(0,60),
                                cur:x.el?+x.el.currentTime.toFixed(2):null,
                                paused:x.el?x.el.paused:null,
                                readyState:x.el?x.el.readyState:null,
                                netState:x.el?x.el.networkState:null,
                                errCode:x.el&&x.el.error?x.el.error.code:null,
                                errMsg:x.el&&x.el.error?String(x.el.error.message||'').slice(0,80):null})),
              ev:b.dataset.vk? null:null
            }));
            return;
          }
          setTimeout(tick,250);
        };
        setTimeout(tick,250);
      }catch(e){res(JSON.stringify({err:String(e.message)}));}
    });})()""", 70)
    print('  %s' % str(r4)[:1100])

    ws.close()
    CT.kill_tree(proc.pid, profile=prof)
    time.sleep(1.0)
    return 0


if __name__ == '__main__':
    sys.exit(main())