#!/usr/bin/env python3
"""S494 修 `cutToOtherEnd` 过严：不要求 v0 恰好停在另一端。

## 失败明细（S491/S493 实测）
```
range  = {mn:-30, hi:30, dv:0, off:0}
valTrace = [0.5546, 0.5546, 0.5546, 14.1859, 14.1859, **30**, 30, 30]
stable = 30  moved = true
v1 = **30 = hi**    ← 产品正确到达目标端 ✅
v0 = **0.5546**     ← 但点击前不是恰好 offV(0)
assert.cutToOtherEnd = **false**
其余 4 条全 true
```

## 我的判据错在哪
```
我写：(v1==hi && v0==offV) || (v1==offV && v0==hi)
⇒ 额外要求「点击前必须恰好停在另一端」
⇒ 但点击前参数可能是**中间值**（idle 曲线 / physics / 上次 tween 残留）
   0.5546 就是这种情况：它稳定在 0.5546，不是 0
⇒ 这是**我加了一个产品不保证的前提**，不是产品缺陷
```

## 正确判据（保留区分力，去掉过严前提）
```
① v1 必须是**真实两端之一**：|v1-hi|<0.01 或 |v1-offV|<0.01
   ⇒ 这一条就足以抓「停在 tween 中途」（28.5199 那种）
② v1 != v0（已在 paramChanged 里）
⇒ 去掉「v0 必须在另一端」这个产品不保证的前提
```
"""
import hashlib
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'
NODE = (r'C:\Users\liuyangdang\.dsh\dsh-runtimes\dsh-next-primary-runtime'
        r'\dependencies\node\bin\node.exe')
Q3 = chr(34) * 3

OLD = """          a4=((Math.abs(S1.costumeVal-hiV)<0.01 && Math.abs(S0.costumeVal-offV)<0.01) ||
              (Math.abs(S1.costumeVal-offV)<0.01 && Math.abs(S0.costumeVal-hiV)<0.01));"""

NEW = """          /* S494 去掉过严前提：**只要求 v1 落在真实两端之一**
             ## 为什么去掉「v0 必须在另一端」
             ```
             实测 v0=0.5546（稳定在中间值），v1=30=hi
             ⇒ 产品正确到达目标端，但我的旧判据要求 v0 恰好 == offV(0) ⇒ 误判
             ⇒ 点击前参数可能是中间值（idle 曲线 / physics / 上次 tween 残留）
                这是产品不保证的前提，不能写进判据
             ```
             ## 保留的区分力
             ```
             v1 必须是真实两端之一 ⇒ 足以抓「停在 tween 中途」（实测抓到 28.5199）
             再加 paramChanged（v1!=v0）⇒ 抓「根本没动」
             ``` */
          a4=(Math.abs(S1.costumeVal-hiV)<0.01 || Math.abs(S1.costumeVal-offV)<0.01);"""


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S494' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: a4 anchor not found')
        return 1
    text = text.replace(OLD.replace('\n', nl), NEW.replace('\n', nl), 1)

    # 同时把 v0 也记进输出（便于人事后判）
    old2 = "      out.headClick.range={mn:mnV, hi:hiV, dv:dvV, off:offV};"
    new2 = ("      out.headClick.range={mn:mnV, hi:hiV, dv:dvV, off:offV};\n"
            "      out.headClick.v0IsAnEnd=((S0.costumeVal!==null) &&\n"
            "        (Math.abs(S0.costumeVal-hiV)<0.01 || Math.abs(S0.costumeVal-offV)<0.01));")
    if old2 in text.replace('\r\n', '\n'):
        text = text.replace(old2.replace('\n', nl), new2.replace('\n', nl), 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK a4 relaxed to "v1 is one of the two real ends"')

    lines = text.split(nl)
    a = b = None
    for i, l in enumerate(lines):
        if 'JS = r' in l and Q3 in l:
            a = i
            break
    for j in range((a or 0) + 1, len(lines)):
        if Q3 in lines[j]:
            b = j
            break
    if a is not None and b is not None:
        js = lines[a].split(Q3, 1)[1] + '\n' + '\n'.join(lines[a + 1:b])
        tmp = os.path.join(r'D:\azurlane-assetbundle-toolkit', '.diag', 'chk_s494.js')
        io.open(tmp, 'w', encoding='utf-8', newline='\n').write(js)
        r = subprocess.run([NODE, '--check', tmp], capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=90,
                           creationflags=0x08000000)
        print('node --check: %s' % ('✅' if r.returncode == 0 else '❌'))
        if r.returncode != 0:
            print((r.stderr or '')[:600])
            return 3
        try:
            os.remove(tmp)
        except OSError:
            pass
    return 0


if __name__ == '__main__':
    sys.exit(main())