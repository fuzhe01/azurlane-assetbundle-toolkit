# S435 the two warm hooks still never fire. Verified at runtime:
#   __l2WarmCurves defined = true,  __l2WarmCurvesDone = 0,  curve_nature fetch count = 0
#   and calling __l2WarmCurves() MANUALLY makes it ready in 2s (models=264).
# => the hook is fine; nobody CALLS it early enough.
# Why: `?ship=` path runs setSkin/renderView->renderLive2D while later script blocks
# (which define __l2WarmCurves at L6425) have not executed yet. openShip's guarded call
# short-circuits (`window.__l2WarmCurves && ...` is undefined at that moment).
# Fix: at the very END of the last script block (after every definition exists), warm
# the tables if a model is already being opened. Idempotent via the Done flag, so on the
# pure home page nothing happens (no model => no need).
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    import hashlib
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S435' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 找最后一个 </script> 之前的插入点：定位 `window.__l2WarmCurves=function(){` 之后
    # 的整个函数结束处，直接在其后追加一次「若有模型已打开则预热」的调用。
    si = None
    for i, l in enumerate(lines):
        if l.strip().startswith('window.__l2WarmCurves=function(){'):
            si = i
            break
    if si is None:
        print('FAIL: cannot find __l2WarmCurves definition')
        return 1
    # 找该函数结束（`};` 行）
    ei = si
    while ei < len(lines) and lines[ei].strip() != '};':
        ei += 1
    if ei >= len(lines):
        print('FAIL: cannot find function end')
        return 1
    block = [
        '',
        '  /* 🔴 2026-11-07（S435）**所有定义齐备后补一次触发**',
        '     ## 实测（决定性）',
        '     ```',
        '     defined:true  done:**0**  curve_nature fetch 次数:**0**',
        '     手动调用 __l2WarmCurves() 后 **2 秒**就绪（models=264）',
        '     ⇒ 钩子本身没问题，是**没人调它**',
        '     ⇒ `?ship=` 路径下 renderLive2D 在后续 script 块执行前就跑完了，',
        '        openShip 的 `window.__l2WarmCurves && ...` 当时还是 undefined ⇒ 短路',
        '     ```',
        '     ## 修法：在这里（最后一个 script 块、所有定义之后）补一次',
        '     纯首页没有已打开模型 ⇒ 不触发 ⇒ 仍然 0 KB */',
        '  try{',
        '    if(window.__l2WarmCurves && !window.__l2WarmCurvesDone',
        '        && typeof curShip!=="undefined" && curShip){',
        '      window.__l2WarmCurves();',
        '    }',
        '  }catch(e){}',
    ]
    lines[ei + 1:ei + 1] = block
    print('inserted post-definition warm call at L%d' % (ei + 2))

    out = nl.join(lines)
    before = md5(P)
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    _sys.exit(main())