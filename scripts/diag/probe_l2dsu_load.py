"""probe_l2dsu_load.py — 点 l2d.su 的皮肤卡片，抓它加载的真实资源 URL。

先关下拉、再点 resource-costume-tile，全程监听 Network。
"""
import argparse, base64, json, os, sys, time, urllib.request
import websocket
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.stdout.reconfigure(encoding='utf-8')


def get_ws(port):
    tabs = json.load(urllib.request.urlopen('http://127.0.0.1:%d/json' % port, timeout=8))
    for t in tabs:
        if t.get('type') == 'page' and 'l2d.su/azurlane' in (t.get('url') or ''):
            return t['webSocketDebuggerUrl']
    raise RuntimeError('no tab')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=9334)
    ap.add_argument('--wait', type=float, default=25)
    ap.add_argument('--shot', default='.diag/l2dsu_loaded2.png')
    a = ap.parse_args()
    ws = websocket.create_connection(get_ws(a.port), timeout=30,
                                     suppress_origin=True, header={'Origin': 'http://127.0.0.1'})
    mid = [0]
    def cmd(method, params=None):
        mid[0] += 1
        ws.send(json.dumps({'id': mid[0], 'method': method, 'params': params or {}}))
        while True:
            m = json.loads(ws.recv())
            if m.get('id') == mid[0]:
                return m

    cmd('Network.enable'); cmd('Runtime.enable')
    # 关闭所有下拉（点 body 空白处 / Escape）
    cmd('Runtime.evaluate', {'expression': "(function(){document.body.click();return 'closed';})()", 'returnByValue': True})
    time.sleep(0.4)
    # 确认 tile 数量
    r = cmd('Runtime.evaluate', {'expression':
        "(function(){var t=document.querySelectorAll('.resource-costume-tile');return JSON.stringify({n:t.length,txt:t[0]?(t[0].textContent||'').slice(0,40):null});})()",
        'returnByValue': True})
    print('tiles:', r['result']['result'].get('value'))
    n = json.loads(r['result']['result'].get('value') or '{}').get('n', 0)
    if not n:
        print('没有 tile；先点一个角色行展开')
        cmd('Runtime.evaluate', {'expression':
            "(function(){var b=document.querySelector('.resource-character-row');if(b)b.click();return 'ok';})()",
            'returnByValue': True})
        time.sleep(1.5)
        r = cmd('Runtime.evaluate', {'expression':
            "(function(){document.body.click();return document.querySelectorAll('.resource-costume-tile').length;})()",
            'returnByValue': True})
        n = int(r['result']['result'].get('value') or 0)
        print('展开后 tiles:', n)
    if not n:
        ws.close(); return 1

    # 点第一个 tile
    r = cmd('Runtime.evaluate', {'expression':
        "(function(){var t=document.querySelector('.resource-costume-tile');if(!t)return 'none';var txt=(t.textContent||'').slice(0,40);t.click();return 'clicked:'+txt;})()",
        'returnByValue': True})
    print(r['result']['result'].get('value'))

    urls = []; errors = []
    deadline = time.time() + a.wait
    ws.settimeout(0.8)
    while time.time() < deadline:
        try:
            m = json.loads(ws.recv())
        except Exception:
            continue
        if m.get('method') == 'Network.requestWillBeSent':
            u = m['params']['request']['url']
            if any(k in u for k in ('model3', '.moc3', 'motion', 'texture', '.png', 'l2d.su', 'wasm')):
                urls.append(u)
        elif m.get('method') == 'Network.loadingFailed':
            errors.append(m['params'].get('errorText'))
        elif m.get('method') == 'Runtime.exceptionThrown':
            d = m['params']['exceptionDetails']
            errors.append('JS: ' + str(d.get('text'))[:80])
    ws.settimeout(30)

    print('\n=== 资源请求 %d 条 ===' % len(urls))
    for u in dict.fromkeys(urls):
        print('  ', u[:200])
    if errors:
        print('\n错误:', list(dict.fromkeys(errors))[:8])

    try:
        r = cmd('Page.captureScreenshot', {'format': 'png'})
        out = a.shot if os.path.isabs(a.shot) else os.path.join(ROOT, a.shot)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, 'wb').write(base64.b64decode(r['result']['data']))
        print('\n截图:', out)
    except Exception as e:
        print('截图失败:', str(e)[:80])
    ws.close(); return 0


if __name__ == '__main__':
    sys.exit(main())
