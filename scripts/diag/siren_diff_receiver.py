#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""接收 SIREN 页面（用户在侧边栏浏览器控制台注入 JS）上报的差分面板文字。

## 原理
侧边栏浏览器没有对外的 CDP 端口，我无法直接读它。
但页面里的 JS 可以 fetch 到本机 HTTP 服务 —— 让页面主动上报即可。

## 用法
1. 先启动本服务：`py -3 scripts/diag/siren_diff_receiver.py`
2. 在 SIREN 页面（侧边栏浏览器）控制台粘贴下面的代码并回车：
   ```
   setInterval(()=>{
     var els=document.querySelectorAll('div,span,section');
     var best=null,bs=-1;
     for(var e of els){var t=(e.textContent||'').trim();
       if(t.indexOf('差分')<0||t.length>1500)continue;
       var sc=(t.indexOf('Param')>=0?100:0)-t.length/10;
       if(sc>bs){bs=sc;best=e;}}
     fetch('http://127.0.0.1:8899/diff',{method:'POST',
       headers:{'Content-Type':'text/plain'},
       body:best?(best.textContent||'').trim():'NO_PANEL'});
   },150);
   ```
3. 用户拖分屏线，本服务实时记录到 .diag/siren_diff_received.jsonl
4. Ctrl+C 停止，脚本打印「新增参数」分析
"""
import json
import os
import re
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = r'D:\azurlane-assetbundle-toolkit'
OUT = os.path.join(ROOT, '.diag', 'siren_diff_received.jsonl')

records = []


class H(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(n).decode('utf-8', 'replace')
        rec = {'t': round(time.time(), 3), 'text': body}
        records.append(rec)
        with open(OUT, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(b'ok')

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def log_message(self, *a):
        pass


def analyze():
    if not records:
        print('没有收到数据')
        return
    print('\n=== 收到 %d 条 ===' % len(records))
    # 首条作基线
    p0 = set(re.findall(r'Param\w+', records[0]['text']))
    p1 = set()
    for r in records:
        p1 |= set(re.findall(r'Param\w+', r['text']))
    print('初始参数:', sorted(p0))
    print('全部参数:', sorted(p1))
    print('★ 新增:', sorted(p1 - p0) if p1 - p0 else '（无）')
    clips = set()
    for r in records:
        m = re.search(r'(\w+)\s+t=[\d.]+/', r['text'])
        if m:
            clips.add(m.group(1))
    print('出现过的 clip:', clips)
    print('\n最后一条面板:', records[-1]['text'][:300].replace('\n', ' | '))


def main():
    if os.path.exists(OUT):
        os.remove(OUT)
    srv = HTTPServer(('127.0.0.1', 8899), H)
    print('接收服务已启动 http://127.0.0.1:8899/diff')
    print('请把上面 docstring 里的 setInterval 代码粘贴到 SIREN 页面控制台')
    print('拖完后按 Ctrl+C 查看分析')
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        srv.shutdown()
        analyze()


if __name__ == '__main__':
    main()