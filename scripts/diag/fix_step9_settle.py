# S398 step 9: wait for param stable before sampling (same root cause as step 15)
# Adds: (1) one-line JS for snap (CRLF-safe), (2) settle wait, (3) constWins check
# NOTE: no triple-quotes inside this file
import hashlib
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_visible_assert.py'
TRIPLE = chr(34) * 3

# 单行 JS：取 opacity + 参数值 + constWins
Snap_BLOCK = [
    "    def snap(tag):",
    "        # S398 one-line JS (CRLF-safe) + constWins so we can prove the pin path ran",
    "        _JS = (\"(()=>{try{\"",
    "                \"var c=window.__l2ModelRef().internalModel.coreModel;\"",
    "                \"var idx=\" + json.dumps(driven) + \";var o=[];\"",
    "                \"for(var k=0;k<idx.length;k++){try{o.push(+c.getDrawableOpacity(idx[k]).toFixed(3));}\"",
    "                \"catch(e){o.push(null);}}\"",
    "                \"var pi=c.getParameterIndex(\" + json.dumps(a.param) + \");\"",
    "                \"var pv=(pi>=0)?+c.getParameterValueByIndex(pi).toFixed(4):null;\"",
    "                \"return JSON.stringify({op:o,pv:pv,cw:window.__l2PinsConstWins||0});\"",
    "                \"}catch(e){return 'ERR';}})()\")",
    "        r = ev(_JS, 40)",
    "        try:",
    "            d = json.loads(r) if isinstance(r, str) else {}",
    "        except Exception:",
    "            d = {}",
    "        vals = (d.get('op') or []) if isinstance(d, dict) else []",
    "        pv = d.get('pv') if isinstance(d, dict) else None",
    "        mx = max([v for v in vals if isinstance(v, (int, float))] or [0])",
    "        print(f'  {tag}: max opacity = {mx}   param({a.param})={pv}   constWins={d.get(\"cw\")}   全量={vals}')",
    "        return mx, vals, pv",
]

# 在基线采样之前插入稳定等待
WAIT_HELPER = [
    "    def _settle(max_s=15.0):",
    "        # S398 wait until param value is stable (3 identical samples, >=100ms apart)",
    "        # Rationale: vendor sets currentGroup to idle in the SAME frame the curve is",
    "        # still interpolating; a single snap() right after reads a TRANSITION value.",
    "        prev = None",
    "        same = 0",
    "        t0 = time.time()",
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
    if 'S398' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 替换 snap 定义
    si = ei = None
    for i, l in enumerate(lines):
        if l.strip().startswith('def snap(tag):'):
            si = i
            break
    if si is None:
        print('FAIL: cannot find def snap')
        return 1
    for k in range(si, min(si + 30, len(lines))):
        if 'return mx, vals, pv' in lines[k]:
            ei = k
            break
    if ei is None:
        print('FAIL: cannot find snap tail')
        return 1
    print('replace snap L%d~L%d' % (si + 1, ei + 1))
    lines[si:ei + 1] = Snap_BLOCK

    # 在 snap 之后插入 _settle
    ins_at = si + len(Snap_BLOCK)
    lines[ins_at:ins_at] = [''] + WAIT_HELPER

    # 在每个固定 sleep+snap 前插入 _settle()
    repl = 0
    i = 0
    while i < len(lines):
        l = lines[i]
        if l.strip().startswith('time.sleep(') and i + 1 < len(lines) and 'snap(' in lines[i + 1]:
            ind = l[:len(l) - len(l.lstrip())]
            lines.insert(i, ind + '_settle()   # S398 wait for stable before sampling')
            repl += 1
            i += 1
        i += 1
    print('inserted _settle() before %d sampling points' % repl)

    out = nl.join(lines)
    if md5(P) != before:
        print('FAIL: file changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    _sys.exit(main())