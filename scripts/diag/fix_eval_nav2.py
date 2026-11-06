# S409b nav_to_model must use ob.p.cmd('Page.navigate', {...}) - the Page class
# exposes `cmd(m, p)` (gallery_ui_shots.py L313), not `send_cmd`.
# Verified: Page methods are __init__/detach_frames/reattach_frames/frames_alive/
# require_frames/_heartbeat/cmd/ev/shot/close.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if "ob.p.cmd(" in text:
        print('already fixed')
        return 0
    old = 'ob.send_cmd("Page.navigate", {"url": target})'
    new = ("ob.p.cmd('Page.navigate', {'url': target})"
           "   # S409b Page exposes cmd(m,p), not send_cmd")
    if old not in text:
        print('FAIL: anchor not found')
        return 1
    text = text.replace(old, new, 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())