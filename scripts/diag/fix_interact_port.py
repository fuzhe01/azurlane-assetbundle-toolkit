#!/usr/bin/env python3
"""S467 修 interact_verify 的默认端口：8777 → 8778。

## 根因（本轮定位）
```
interact_verify.py L20:
  GALLERY_URL = os.environ.get('INTV_URL', 'http://127.0.0.1:8777/gallery_v2/index.html')
⇒ 默认连 **8777**，而画廊实际运行在 **8778**（本项目约定）
⇒ WF-16 未设 INTV_URL ⇒ 页面 240 秒未就绪 ⇒ exit 1
⇒ 这与 §356 修 talk_verify 时是同一类问题（默认端口错，环境跳过被当成判据失败）
```

## 修法（两处）
```
① interact_verify 默认端口 8777 → 8778
② WF-16 在调用时显式传 `--port`（不透传时至少默认值是对的）
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S467' in text:
        print('already patched')
        return 0
    old = "GALLERY_URL = os.environ.get('INTV_URL', 'http://127.0.0.1:8777/gallery_v2/index.html')"
    new = ("# S467 默认端口必须是画廊实际端口 8778（原为 8777 ⇒ WF-16 里 240 秒未就绪 ⇒ 假红）\n"
           "GALLERY_URL = os.environ.get('INTV_URL', 'http://127.0.0.1:8778/gallery_v2/index.html')")
    if old not in text:
        print('FAIL: anchor not found')
        return 1
    nl = '\r\n' if '\r\n' in text else '\n'
    text = text.replace(old, new.replace('\n', nl), 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK 8777 -> 8778')
    return 0


if __name__ == '__main__':
    sys.exit(main())