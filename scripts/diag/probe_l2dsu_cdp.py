"""probe_l2dsu_cdp.py — 通过 CDP 观察 l2d.su 加载模型时的真实资源请求。

用 Edge headless + --proxy-server 启动（见调用处），本脚本连它的 CDP：
1. 列出页面 DOM 里的模型按钮
2. 点击一个（默认选 feiteliekaer_4 / 腓特烈·卡尔，或第一个可见项）
3. 监听 Network.requestWillBeSent，打印所有 model3/moc3/motion/texture URL
4. 截图渲染结果

用法：
  py -3 scripts/diag/probe_l2dsu_cdp.py --port 9333 [--click "腓特烈"] [--dump]
"""
import argparse
import base64
import json
import os
import sys
import time
import urllib.request

import websocket

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')


def get_ws(port, url_contains='l2d.su/azurlane'):
    tabs = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port, timeout=8))
    for t in tabs:
        if t.get('type') == 'page' and url_contains in (t.get('url') or ''):
            return t['webSocketDebuggerUrl']
    raise RuntimeError('no matching tab')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=9333)
    ap.add_argument('--click', default=None, help='按钮文本子串；不指定则点第一个模型项')
    ap.add_argument('--wait', type=float, default=12.0)
    ap.add_argument('--shot', default=None)
    ap.add_argument('--dump', action='store_true', help='打印整个 DOM 摘要')
    a = ap.parse_args()

    ws = websocket.create_connection(get_ws(a.port), timeout=30,
                                     suppress_origin=True,
                                     header={'Origin': 'http://127.0.0.1'})
    mid = [0]

    def cmd(method, params=None):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': method, 'params': params or {}}))
        while True:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                return m

    cmd('Network.enable')
    cmd('Runtime.enable')

    # 找模型按钮（优先 resource-character-row = 真实的模型条目）
    expr = r"""(function(){
      const els=[...document.querySelectorAll('.resource-skin-card,[class*=skin-card],.resource-character-row,button,[role=button],li,[data-ship],[class*=item]')];
      const out=[];
      els.forEach(function(e,i){
        const t=(e.textContent||'').trim().slice(0,60);
        if(t && out.length<40) out.push({i:i, tag:e.tagName, cls:(e.className||'').toString().slice(0,40), text:t});
      });
      return JSON.stringify(out);
    })()"""
    r = cmd('Runtime.evaluate', {'expression': expr, 'returnByValue': True})
    items = json.loads(r['result']['result'].get('value') or '[]')
    print('可点击项 %d 个' % len(items))
    for it in items[:12]:
        print('  #%-3d %-6s %-30s %s' % (it['i'], it['tag'], it['cls'][:28], it['text']))

    if a.dump:
        d = cmd('Runtime.evaluate', {'expression': 'document.body.innerText.slice(0,3000)',
                                     'returnByValue': True})
        print('\n--- body text ---\n%s' % d['result']['result'].get('value'))

    # 选目标：只在 resource-character-row（真实模型条目）里选
    # 优先皮肤卡片（点它才真正加载模型），其次角色行
    rows = [it for it in items if 'resource-costume-tile' in it['cls']]
    if not rows:
        rows = [it for it in items if 'resource-character-row' in it['cls'] or '#' in it['text']]
    target = None
    if a.click:
        for it in rows:
            if a.click in it['text']:
                target = it; break
    if target is None:
        target = rows[0] if rows else None
    if not target:
        print('没有可点击项')
        return 1
    print('\n点击: #%d %s' % (target['i'], target['text']))

    # 点击（按 DOM 序号重新定位）
    click_js = r"""(function(i){
      const els=[...document.querySelectorAll('.resource-skin-card,[class*=skin-card],.resource-character-row,button,[role=button],li,[data-ship],[class*=item]')];
      const e=els[i]; if(!e) return 'no-el';
      e.click(); return 'clicked:'+e.tagName;
    })(%d)""" % target['i']
    print(cmd('Runtime.evaluate', {'expression': click_js, 'returnByValue': True})['result']['result'].get('value'))

    # 收集网络
    urls = []
    deadline = time.time() + a.wait
    buf = []
    ws.settimeout(1.0)
    while time.time() < deadline:
        try:
            m = json.loads(ws.recv())
        except Exception:
            continue
        if m.get('method') == 'Network.requestWillBeSent':
            u = m['params']['request']['url']
            if any(k in u for k in ('model3', '.moc3', 'motion', 'texture', '.png', 'static.l2d')):
                urls.append(u)
        elif m.get('method') == 'Runtime.consoleAPICalled':
            buf.append(m)
    ws.settimeout(30)

    print('\n=== 捕获的资源请求 %d 条 ===' % len(urls))
    seen = set()
    for u in urls:
        if u in seen: continue
        seen.add(u)
        print('  ', u[:180])

    if a.shot:
        r = cmd('Page.captureScreenshot', {'format': 'png'})
        data = base64.b64decode(r['result']['data'])
        out = a.shot if os.path.isabs(a.shot) else os.path.join(ROOT, a.shot)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, 'wb').write(data)
        print('\n截图: %s (%d B)' % (out, len(data)))
    ws.close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
