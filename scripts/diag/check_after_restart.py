#!/usr/bin/env python3
"""DSH 重启后的状态核实：关键改动是否都在、git 是否干净、服务器/Chrome 状态。"""
import hashlib
import io
import json
import os
import subprocess
import sys
import urllib.request

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, 'gallery_src', 'index.html')

CHECKS = {
    '§311 on(afterMotionUpdate)': "on('afterMotionUpdate', stateApply)",
    '§323 off(afterMotionUpdate)': "off('afterMotionUpdate', stateApply)",
    '§323 残留 off(beforeModelUpdate, stateApply)': "off('beforeModelUpdate', stateApply)",
    '§320 残留 _wdvSkipIdx.add(ix)（应为 0）': '_wdvSkipIdx.add(ix);',
    '§324 armIdleAutoTimer() 调用': 'armIdleAutoTimer();',
    '§319 _unify 默认开': '_unify=!/[?&]unify=0/',
}


def main():
    print('=' * 90)
    print('① 文件与改动')
    print('=' * 90)
    b = io.open(P, 'rb').read()
    t = b.decode('utf-8')
    print(f'  md5: {hashlib.md5(b).hexdigest()}')
    print(f'  行数: {len(t.split(chr(10)))}')
    for k, v in CHECKS.items():
        print(f'  {k:<44} {t.count(v)}')

    print('\n' + '=' * 90)
    print('② git')
    print('=' * 90)
    for cmd in (['git', 'log', '--oneline', '-2'],
                ['git', 'status', '--short', 'gallery_src/index.html']):
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding='utf-8', cwd=ROOT)
        print(f'  $ {" ".join(cmd[1:])}')
        print('   ' + (r.stdout or '(空)').strip().replace('\n', '\n   '))

    print('\n' + '=' * 90)
    print('③ 服务器')
    print('=' * 90)
    try:
        r = urllib.request.urlopen('http://127.0.0.1:8778/gallery_v2/index.html', timeout=3)
        print(f'  8778: HTTP {r.status}  {len(r.read())} B')
    except Exception as e:
        print(f'  8778: 挂了 ({str(e)[:60]})')

    print('\n' + '=' * 90)
    print('④ Chrome 残留')
    print('=' * 90)
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe' or Name='chrome.exe'\" | "
          "Where-Object { $_.CommandLine -match '\\.diag' } | Measure-Object).Count")
    r = subprocess.run(['powershell.exe', '-NoProfile', '-Command',
                        f"({ps})"], capture_output=True, text=True, encoding='utf-8')
    print(f'  残留: {(r.stdout or "?").strip()}')
    return 0


if __name__ == '__main__':
    sys.exit(main())