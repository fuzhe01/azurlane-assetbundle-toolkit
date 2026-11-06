# S399d rebuild the _settle function body cleanly (L174-207), then keep _wait_visible
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_visible_assert.py'

SETTLE_BLOCK = [
    "    def _settle(max_s=15.0):",
    "        # S398 wait until param value is stable (3 identical samples, >=100ms apart)",
    "        # Rationale: vendor sets currentGroup to idle in the SAME frame the curve is",
    "        # still interpolating; a single snap() right after reads a TRANSITION value.",
    "        prev = None",
    "        same = 0",
    "        t0 = time.time()",
    "        d = {}",
    "        while time.time() - t0 < max_s:",
    "            r = ev(\"(()=>{try{\"",
    "                     \"var c=window.__l2ModelRef().internalModel.coreModel;\"",
    "                     \"var pi=c.getParameterIndex(\" + json.dumps(a.param) + \");\"",
    "                     \"var pv=(pi>=0)?+c.getParameterValueByIndex(pi).toFixed(4):null;\"",
    "                     \"var mm=window.__l2ModelRef().internalModel.motionManager;\"",
    "                     \"var s2=mm.state||{};\"",
    "                     \"return JSON.stringify({pv:pv,cur:String(s2.currentGroup||''),\"",
    "                     \"prio:s2.currentPriority,cw:window.__l2PinsConstWins||0});\"",
    "                     \"}catch(e){return 'ERR';}})()\", 25)",
    "            d = {}",
    "            if isinstance(r, str) and r.startswith('{'):",
    "                try:",
    "                    d = json.loads(r)",
    "                except Exception:",
    "                    d = {}",
    "            pv = d.get('pv')",
    "            if pv is not None:",
    "                if prev is not None and abs(pv - prev) < 0.01:",
    "                    same += 1",
    "                    if same >= 2:",
    "                        return d",
    "                else:",
    "                    same = 0",
    "                prev = pv",
    "            time.sleep(0.15)",
    "        return d",
]


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    si = ei = None
    for i, l in enumerate(lines):
        if l.strip().startswith('def _settle('):
            si = i
            break
    if si is None:
        print('FAIL: cannot find _settle')
        return 1
    for k in range(si, min(si + 40, len(lines))):
        if k > si and lines[k].strip().startswith('def _wait_visible('):
            ei = k - 1
            break
    if ei is None:
        print('FAIL: cannot find _wait_visible boundary')
        return 1
    # 回退到最后一个非空行
    while ei > si and lines[ei].strip() == '':
        ei -= 1
    print('rebuild _settle L%d~L%d (%d lines)' % (si + 1, ei + 1, ei - si + 1))
    lines[si:ei + 1] = SETTLE_BLOCK

    out = nl.join(lines)
    if md5(P) != before:
        print('FAIL: file changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    _sys.exit(main())