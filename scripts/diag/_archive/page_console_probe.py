#!/usr/bin/env python3
"""抓画廊页的控制台报错与 DOM 状态。

用途：页面「一片空白」时，不要靠猜 —— 直接读 JS 异常、GALLERY 是否就绪、
grid/main 容器里到底有没有子节点。判据全部落在**页面自己的状态**上。

用法：py -3 scripts/diag/page_console_probe.py [--ship ougen_8]
"""
import sys, os, json, time, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import websocket, urllib.request
import chrome_tree
import paths as P

PORT = 9391
URL = 'http://127.0.0.1:8777/gallery_v2/index.html'
CHROME = P.CHROME


def main():
    ship = None
    args = sys.argv[1:]
    for i, a in enumerate(args):
        if a == '--ship' and i + 1 < len(args):
            ship = args[i + 1]
    url = URL + (('?ship=' + ship) if ship else '')

    prof = os.path.join(P.ROOT, '.diag', 'chrome_consp')
    proc = chrome_tree.launch([CHROME, '--headless=new', f'--remote-debugging-port={PORT}',
                               '--remote-allow-origins=*', f'--user-data-dir={prof}',
                               '--no-first-run', '--no-default-browser-check',
                               '--disable-background-timer-throttling',
                               '--enable-unsafe-swiftshader', '--use-angle=swiftshader',
                               '--window-size=1600,1000', url])
    try:
        time.sleep(2)
        tabs = json.loads(urllib.request.urlopen(f'http://127.0.0.1:{PORT}/json').read())
        ws_url = next(t['webSocketDebuggerUrl'] for t in tabs if t.get('type') == 'page')
        ws = websocket.create_connection(ws_url, timeout=20)
        n = [0]
        errs = []

        def send(method, params=None):
            n[0] += 1
            ws.send(json.dumps({'id': n[0], 'method': method, 'params': params or {}}))
            while True:
                m = json.loads(ws.recv())
                if m.get('method') == 'Runtime.exceptionThrown':
                    d = m['params']['exceptionDetails']
                    errs.append(d.get('text', '') + ' | ' + str(d.get('exception', {}).get('description', ''))[:200])
                if m.get('method') == 'Runtime.consoleAPICalled' and m['params'].get('type') == 'error':
                    errs.append('console.error: ' + str([a.get('value') or a.get('description') for a in m['params'].get('args', [])])[:200])
                if m.get('id') == n[0]:
                    return m

        send('Runtime.enable')
        time.sleep(3)

        JS = r'''(async()=>{
  const out={};
  out.GALLERY = typeof window.GALLERY;
  out.galleryShips = (window.GALLERY&&window.GALLERY.ships)?window.GALLERY.ships.length:'n/a';
  out.openShip = typeof window.openShip;
  out.renderGrid = typeof window.renderGrid;
  const main=document.getElementById('main');
  out.mainFound = !!main;
  out.mainChildren = main ? main.children.length : -1;
  out.mainFirstChild = main && main.firstElementChild ? main.firstElementChild.tagName : null;
  out.mainHtmlLen = main ? main.innerHTML.length : -1;
  const cnt=document.getElementById('count');
  out.countText = cnt ? cnt.textContent : null;
  out.viewLen = (typeof view!=='undefined'&&view)?view.length:'undef';
  out.emptyEl = !!(main && main.querySelector('.empty'));
  out.cards = document.querySelectorAll('.card').length;
  out.scripts = [...document.scripts].map(s=>s.src?('src:'+s.src.split('/').pop()):'inline').join(',');
  return JSON.stringify(out,null,1);
})()'''
        r = send('Runtime.evaluate', {'expression': JS, 'awaitPromise': True, 'returnByValue': True})
        print('=== 页面状态 ===')
        print(r['result']['result'].get('value', r['result'].get('result')))
        print()
        print('=== JS 异常 ===')
        if errs:
            for e in errs[:10]:
                print('  ', e)
        else:
            print('  (无)')
        ws.close()
    finally:
        chrome_tree.kill_tree(proc)


if __name__ == '__main__':
    main()
