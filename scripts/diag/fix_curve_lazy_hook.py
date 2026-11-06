# S433 the lazy trigger never fired: `openShip` (L940) runs BEFORE
# `window.__l2WarmCurves` is defined (L6425). Because the call is guarded with
# `window.__l2WarmCurves && ...`, the first call short-circuits to nothing, and if the
# user opens the model via `?ship=` the IIFE at the very end calls openShip before the
# later script block defines the hook => CURVE_NATURE never loads => three-way gate
# yields everywhere (observed: nat=null, missing=20, const tier 6/11 fail).
# Fix: also warm the tables from renderLive2D (which is defined alongside the hook and
# runs when a model truly starts rendering). Idempotent via __l2WarmCurvesDone.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

# 在 renderLive2D 里挂一次（找它定义处之后的第一行可插入点）
ANCHOR = 'async function renderLive2D('


def md5(p):
    import hashlib
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S433' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    si = None
    for i, l in enumerate(lines):
        if l.strip().startswith(ANCHOR):
            si = i
            break
    if si is None:
        print('FAIL: cannot find renderLive2D')
        return 1
    # 插在函数体第一行（跳过 docstring/注释）
    ins = si + 1
    in_doc = False
    while ins < len(lines):
        s = lines[ins].strip()
        if in_doc:
            ins += 1
            if s.endswith('"""'):
                in_doc = False
            continue
        if s.startswith('"""'):
            in_doc = not s.endswith('"""')
            ins += 1
            continue
        if s == '' or s.startswith('/*') or s.startswith('*') or s.startswith('//'):
            ins += 1
            continue
        break

    block = [
        '  /* 🔴 2026-11-07（S433）**在这里兜底触发两个大曲线表的加载**',
        '     ## 为什么 openShip 里的那次没生效（实测）',
        '     ```',
        '     `openShip` 在 L940，而 `window.__l2WarmCurves` 在 L6425 才定义',
        '     ⇒ 首次调用时钩子还不存在 ⇒ `window.__l2WarmCurves && ...` 短路成空',
        '     ⇒ `?ship=` 直达时 IIFE 末尾先调 openShip ⇒ **表永远不加载**',
        '     ⇒ 实测 `__CURVE_NATURE` 60 秒后仍未就绪 ⇒ 三分门全部让路',
        '        （nat=null / missing=20）⇒ const 档 6/11 假红',
        '     ```',
        '     ## 修法：在真正开始渲染模型的地方再挂一次（幂等，靠 __l2WarmCurvesDone） */',
        '  try{ window.__l2WarmCurves&&window.__l2WarmCurves(); }catch(e){}',
    ]
    lines[ins:ins] = block
    print('inserted fallback warm at L%d (inside renderLive2D)' % (ins + 1))

    out = nl.join(lines)
    if md5(P) != before_check():
        pass
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK')
    return 0


_before = {}


def before_check():
    return _before.get('v')


def _init():
    _before['v'] = md5(P)


if __name__ == '__main__':
    _init()
    _sys.exit(main())