# S467b 恢复端口修复（8777 -> 8778）
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'
OLD = "os.environ.get('INTV_URL', 'http://127.0.0.1:8777/gallery_v2/index.html')"
NEW = ("# S467 默认端口必须是画廊实际端口 8778（原为 8777 ⇒ WF-16 里 240 秒未就绪 ⇒ 假红）\n"
       "GALLERY_URL = os.environ.get('INTV_URL', "
       "'http://127.0.0.1:8778/gallery_v2/index.html')")


def main():
    t = io.open(P, encoding='utf-8', newline='').read()
    if 'S467' in t:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in t else '\n'
    line = 'GALLERY_URL = ' + OLD
    if line not in t.replace('\r\n', '\n'):
        print('FAIL: anchor not found')
        return 1
    t = t.replace(line, NEW.replace('\n', nl), 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(t)
    print('OK 8777 -> 8778')
    return 0


if __name__ == '__main__':
    _sys.exit(main())