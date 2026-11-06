# S396 rewrite verify_heart_not_pinned's inline wait to use cdp_wait.wait_settled
# (dedup with step 9 once step 9 adopts the same helper)
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_heart_not_pinned.py'

JS_READ = [
    "        _JS_WAIT = (\"(()=>{try{\"",
    "                    \"var m=window.__l2ModelRef();\"",
    "                    \"var mm=m.internalModel.motionManager;\"",
    "                    \"var s2=mm.state||{};\"",
    "                    \"var c=m.internalModel.coreModel;\"",
    "                    \"var ix=c.getParameterIndex('ButtHeart1');\"",
    "                    \"var raw=c._model.parameters.values;\"",
    "                    \"return JSON.stringify({cur:String(s2.currentGroup||''),\"",
    "                    \"playing:!!s2.playing,prio:s2.currentPriority,\"",
    "                    \"v:(ix>=0)?+raw[ix].toFixed(4):null,\"",
    "                    \"cw:window.__l2PinsConstWins||0});\"",
    "                    \"}catch(e){return 'ERR';}})()\")",
]

NEW_WAIT = JS_READ + [
    "        # S396 use the shared helper (same logic as before, one implementation)",
    "        _settled = cdp_wait.wait_settled(ev, _JS_WAIT, max_s=20.0, settle_n=3,",
    "                                        step_s=0.15, idle_vs=[a.on], need_cw=True)",
    "        settled = _settled",
    "        cur = str(_settled.get('cur') or '')",
    "        s1 = {'v': _settled.get('v')}",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'cdp_wait.wait_settled' in text:
        print('already uses helper')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 定位旧的等待块：从 `_JS_WAIT = (` 所在行到 `if settled is None:` 块结束
    si = None
    for i, l in enumerate(lines):
        if '_JS_WAIT = (' in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find _JS_WAIT')
        return 1
    ei = None
    for k in range(si, min(si + 60, len(lines))):
        if lines[k].strip().startswith('settled = dict(d or'):
            ei = k
            break
    if ei is None:
        print('FAIL: cannot find settled tail')
        return 1
    # 还要吞掉其后的 print(⚠️...) 行
    j = ei + 1
    while j < len(lines) and lines[j].strip().startswith("print(f'  ⚠️"):
        j += 1
    print('replace L%d~L%d (%d lines) with shared helper call' % (si + 1, j, j - si))
    lines[si:j] = NEW_WAIT

    # 确保 import cdp_wait 存在
    has_import = any('import cdp_wait' in l for l in lines)
    if not has_import:
        for i, l in enumerate(lines):
            if l.startswith('import '):
                lines.insert(i, 'sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))')
                lines.insert(i + 1, 'import cdp_wait')
                print('added import cdp_wait')
                break

    # 后面的 constWins 独立证据判据里若引用 settled.get('cw') 仍可用
    out = nl.join(lines)
    if md5(P) != before:
        print('FAIL: file changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())