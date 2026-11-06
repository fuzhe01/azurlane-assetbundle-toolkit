# fix the multiline JS in verify_heart_not_pinned.py by line numbers
# NOTE: never put triple-double-quote inside this docstring - it breaks Python parsing
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_heart_not_pinned.py'

# 单行 JS 写法（用 ; 分隔，避免 CRLF 把 CR 带进表达式）
JS_BLOCK = [
    "        # 2026-11-07 (S394) JS must be ONE LINE - a multi-line triple-quoted",
    "        # block in a CRLF file injects CR into the expression, so ev() returns",
    "        # None (observed: cur= prio=None v=None constWins=None). Other probes",
    "        # in this project all use the one-line form; align with them.",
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
    "        st = ev(_JS_WAIT, 25)",
]

TRIPLE = chr(34) * 3


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_JS_WAIT' in text:
        print('already fixed')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    si = ei = None
    for i, l in enumerate(lines):
        if l.strip().startswith('st = ev(' + TRIPLE):
            si = i
            break
    if si is None:
        print('FAIL: cannot find multiline JS start')
        return 1
    for k in range(si, min(si + 14, len(lines))):
        if '}})' + TRIPLE + ', 25)' in lines[k]:
            ei = k
            break
    if ei is None:
        print('FAIL: cannot find multiline JS end')
        return 1
    print('replace L%d~L%d (%d lines) -> one-line form' % (si + 1, ei + 1, ei - si + 1))
    lines[si:ei + 1] = JS_BLOCK

    for i, l in enumerate(lines):
        if l.strip().startswith('settled = d') and 'dict' not in l:
            lines[i] = l.replace('settled = d', 'settled = dict(d or {})')
            print('guarded settled assignment')

    out = nl.join(lines)
    if md5(P) != before:
        print('FAIL: file changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())