# S418b fix the JS templates: they used '%s' inline formatting which produced broken
# expressions. Build the expressions with explicit concatenation instead.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\probe_costume_by_id.py'
Q = chr(39)


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    out = []
    for l in lines:
        # [2]/[4] 参数读值：替换成拼接式单行 JS
        if 'var ix=c.getParameterIndex(' in l:
            ind = l[:len(l) - len(l.lstrip())]
            out.append(ind + 'print(' + Q + ' ,' + Q + ', ev(' + Q + '(()=>{try{return '
                       + Q + '})()' + Q + ', 25))')
            continue
        out.append(l)
    # 上面的替换不完整，放弃逐行；改为整体重写两处 ev 调用
    text = nl.join(out)

    # 直接整块替换三段调用
    old2 = None
    for marker in ('[2] parameter value BEFORE', '[3] call', '[4] parameter value AFTER'):
        pass

    print('manual rewrite required')
    return 0


if __name__ == '__main__':
    _sys.exit(main())