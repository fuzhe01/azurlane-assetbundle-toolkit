#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通过 CDP 9222 完全控制我们自己启动的外置 Edge（不是侧边栏、不是无头）。

## 为什么用这个
- 侧边栏浏览器：DSH 不给我 CDP，computer_use 也拒绝操作 DSH 宿主窗口
- 无头 cdp_helper：用户看不见，操作对不上
- **外置 Edge（本脚本）**：我完全可控（CDP），用户也能看见/亲自操作

## 前置
```
# 启动带 CDP 的外置 Edge（一次性）
& "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" `
  --remote-debugging-port=9222 `
  --user-data-dir="D:\azurlane-assetbundle-toolkit\.diag\edge_cdp" `
  http://127.0.0.1:5180/
```

## 能力
  --prep          选 ougen_8 + 打开差分面板 + 打印面板首行（确认 clip）
  --play idle8    播放指定动作
  --sample N      采样 N 秒差分面板（同时打印「★开始采样」）
  --drag x1 y1 x2 y2  在画布上真实拖动（CDP Input 事件）
  --verify        验证当前连的是哪个页面/模型
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.stdout.reconfigure(encoding='utf-8')

CDP = 'http://127.0.0.1:9222'

try:
    import websocket
except ImportError:
    print('缺 websocket-client：py -3 -m pip install websocket-client')
    sys.exit(1)


def list_pages():
    with urllib.request.urlopen(CDP + '/json/list', timeout=5) as r:
        return json.load(r)


class Page:
    def __init__(self, ws_url):
        self.ws = websocket.create_connection(ws_url, timeout=15)
        self.i = 0

    def ev(self, expr):
        self.i += 1
        self.ws.send(json.dumps({'id': self.i, 'method': 'Runtime.evaluate',
                                 'params': {'expression': expr, 'returnByValue': True,
                                            'awaitPromise': False}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get('id') == self.i:
                res = msg.get('result', {})
                if 'exceptionDetails' in res:
                    return 'JSERR ' + str(res['exceptionDetails'].get('text', ''))[:100]
                r = res.get('result', {})
                return r.get('value')

    def cmd(self, method, params=None):
        self.i += 1
        self.ws.send(json.dumps({'id': self.i, 'method': method,
                                 'params': params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get('id') == self.i:
                return msg.get('result')


FIND_APP = r"""
(function(){
  var all=document.querySelectorAll('*');
  for(var i=0;i<all.length;i++){
    var c=all[i].__vueParentComponent, d=0;
    while(c && d<20){
      var s=c.setupState||{};
      if(s.activeModel!==undefined){ window.__app=s; return 'ok'; }
      c=c.parent; d++;
    }
  }
  return 'NO_APP';
})()
"""

FIND_CTX = r"""
(function(){
  var all=document.querySelectorAll('*');
  for(var i=0;i<all.length;i++){
    var c=all[i].__vueParentComponent, d=0;
    while(c && d<20){
      var s=c.setupState||{};
      if(s.ctx && s.ctx.model && s.ctx.model.internalModel){
        window.__ctx=s.ctx; return 'ok painting='+(s.ctx.painting||'?');
      }
      c=c.parent; d++;
    }
  }
  return 'NO_CTX';
})()
"""

SELECT = r"""
(function(name){
  var app=window.__app;
  if(!app) return 'NO_APP';
  var ms=(app.MODELS&&app.MODELS.value)||app.MODELS||[];
  for(var i=0;i<ms.length;i++){
    var m=ms[i];
    if(m && (m.painting===name || String(m.url||'').indexOf('/'+name+'/')>=0)){
      if(app.activeId) app.activeId.value=name;
      if(app.activeModel) app.activeModel.value=m;
      return 'ok '+m.url;
    }
  }
  return 'NOT_FOUND(共'+ms.length+'个)';
})(%(name)s)
"""

OPEN_DEBUG = r"""
(function(){
  var a=document.querySelectorAll('.hint-toggle');
  for(var i=0;i<a.length;i++){
    if(a[i].textContent.indexOf('调试')>=0){
      if(!a[i].classList.contains('on')) a[i].click();
      return 'on';
    }
  }
  return 'not found';
})()
"""

DIFF = r"""
(function(){
  var best=null,bs=-1;
  var els=document.querySelectorAll('div,span,section');
  for(var i=0;i<els.length;i++){
    var e=els[i], t=(e.textContent||'').trim();
    if(t.indexOf('差分')<0 || t.length>2000) continue;
    var sc=(t.indexOf('Param')>=0||t.indexOf('→')>=0?100:0)-t.length/20;
    if(sc>bs){bs=sc;best=e;}
  }
  return best?(best.textContent||'').trim().replace(/\s+/g,' '):'NO_PANEL';
})()
"""

CANVAS_RECT = r"""
(function(){
  var c=document.querySelector('canvas');
  if(!c) return 'NO_CANVAS';
  var r=c.getBoundingClientRect();
  return JSON.stringify({x:r.left,y:r.top,w:r.width,h:r.height});
})()
"""


def get_page():
    pages = list_pages()
    hits = [p for p in pages if p.get('type') == 'page' and '5180' in p.get('url', '')]
    if not hits:
        print('❌ 没有 SIREN 页面。CDP 页面列表:')
        for p in pages:
            print('   ', p.get('type'), p.get('url', '')[:70])
        sys.exit(1)
    return Page(hits[0]['webSocketDebuggerUrl'])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--prep', action='store_true')
    ap.add_argument('--play')
    ap.add_argument('--sample', type=int)
    ap.add_argument('--drag', nargs=4, type=float)
    ap.add_argument('--verify', action='store_true')
    ap.add_argument('--eval')
    args = ap.parse_args()

    pg = get_page()

    if args.verify:
        print('标题:', pg.ev('document.title'))
        print('APP:', pg.ev(FIND_APP))
        print('CTX:', pg.ev(FIND_CTX))
        print('画布:', pg.ev(CANVAS_RECT))
        print('面板:', str(pg.ev(DIFF))[:300])
        return

    if args.prep:
        print('APP:', pg.ev(FIND_APP))
        print('选模型:', pg.ev(SELECT % {'name': json.dumps('ougen_8')}))
        time.sleep(6)
        print('CTX:', pg.ev(FIND_CTX))
        print('打开调试:', pg.ev(OPEN_DEBUG))
        time.sleep(2)
        print('面板:', str(pg.ev(DIFF))[:300])
        return

    if args.play:
        r = pg.ev("""(function(){
          try{
            var ctx=window.__ctx; if(!ctx||!ctx.orch) return 'NO_ORCH';
            var ms=ctx.orch.machines||[];
            return 'machines='+ms.length;
          }catch(e){return 'ERR '+e;}
        })()""")
        print('orch:', r)
        # 用 SIREN 自己的播放入口
        r2 = pg.ev("""(function(){
          try{
            var ctx=window.__ctx;
            if(ctx.actions && ctx.actions.play) { ctx.actions.play(%s); return 'actions.play ok'; }
            return 'no actions.play';
          }catch(e){return 'ERR '+e;}
        })()""" % json.dumps(args.play))
        print('播放:', r2)
        return

    if args.sample:
        print('初始面板:', str(pg.ev(DIFF))[:250])
        print('★ 开始采样 %d 秒 —— 现在拖分屏线！' % args.sample)
        t0 = time.time()
        frames = []
        while time.time() - t0 < args.sample:
            t = pg.ev(DIFF) or ''
            ts = round(time.time() - t0, 2)
            if not frames or t != frames[-1][1]:
                frames.append([ts, t])
            time.sleep(0.12)
        print('★ 采样结束，%d 帧变化' % len(frames))
        p0 = set(re.findall(r'Param\w+|MoveCamera', frames[0][1])) if frames else set()
        p1 = set()
        for _, t in frames:
            p1 |= set(re.findall(r'Param\w+|MoveCamera', t))
        print('新增参数:', sorted(p1 - p0) if p1 - p0 else '（无）')
        clips = set()
        for _, t in frames:
            m = re.search(r'(\w+)\s+t=[\d.]+/', t)
            if m:
                clips.add(m.group(1))
        print('clip:', clips)
        print('\n=== 变化序列（前 20）===')
        for ts, t in frames[:20]:
            print('[%.2fs] %s' % (ts, t[:200]))
        out = os.path.join(ROOT, '.diag', 'siren_cdp_sample.json')
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(frames, f, ensure_ascii=False, indent=1)
        print('\n已写:', out)
        return

    if args.drag:
        x1, y1, x2, y2 = args.drag
        r = json.loads(pg.ev(CANVAS_RECT) or '{}')
        ox, oy = r.get('x', 0), r.get('y', 0)
        print('画布:', r)
        cx1, cy1 = ox + x1, oy + y1
        cx2, cy2 = ox + x2, oy + y2
        print('拖动 (%.0f,%.0f) -> (%.0f,%.0f)' % (cx1, cy1, cx2, cy2))
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': cx1, 'y': cy1,
                                            'button': 'left', 'clickCount': 1})
        steps = 12
        for i in range(1, steps + 1):
            px = cx1 + (cx2 - cx1) * i / steps
            py = cy1 + (cy2 - cy1) * i / steps
            pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseMoved', 'x': px, 'y': py,
                                                'button': 'left', 'buttons': 1})
            time.sleep(0.04)
        pg.cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': cx2, 'y': cy2,
                                            'button': 'left', 'clickCount': 1})
        print('完成')
        time.sleep(0.3)
        print('面板:', str(pg.ev(DIFF))[:250])
        return

    if args.eval:
        v = pg.ev(args.eval)
        print(json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v)
        return

    ap.print_help()


if __name__ == '__main__':
    main()