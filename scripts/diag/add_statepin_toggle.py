#!/usr/bin/env python3
"""§321：给 `stateTick` 的装扮 pin 直写加 A/B 开关 `?nostatepin=1`。

## 为什么要这个开关
```
stateTick 挂在 LOW(-25) ticker，跑在 loadParameters **之后**
⇒ 这是「靠 ticker 槽位抢最后写入」的老模式（§317 揭示的跨 ticker 问题）
⇒ §311 落点 + §319 统一之后，stateApply 里的 P_COSTUME 应该已经够
⇒ 但子代理实测：stateTick 是**现在唯一真正生效的装扮 pin 写入**（118 笔）
⇒ 所以不能直接删，必须先 A/B 证明 stateApply 路径足够
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\r\n'

A_OLD = "    const stateTick=()=>{" + N
A_NEW = N.join([
    "    /* §321：A/B 开关 —— `?nostatepin=1` 禁用 stateTick 的装扮 pin 直写。",
    "       目的：验证 §311/§319 之后 stateTick 这条「LOW ticker 抢最后写入」是否已冗余。",
    "       stateTick 跑在 loadParameters 之后（LOW=-25 晚于 vendor 的 NORMAL），",
    "       是「靠 ticker 槽位抢最后写入」的老模式；若 stateApply 的 P_COSTUME 已足够，",
    "       这条就是第三写者（子代理实测：它是现在唯一真正生效的装扮 pin 写入，118 笔）。 */",
    "    const _noStatePin=/[?&]nostatepin=1/.test(location.search);",
    "    try{ window.__l2NoStatePin=()=>_noStatePin; }catch(e){}",
    "    const stateTick=()=>{",
])

B_OLD = N.join([
    "            for(const k in cs){",
    "              const v=cs[k];",
    "              if(typeof v==='number'&&isFinite(v)) try{",
    "                c2.setParameterValueById(k, v);",
])
B_NEW = N.join([
    "            /* §321：A/B —— `?nostatepin=1` 时本段整块跳过 */",
    "            if(!_noStatePin) for(const k in cs){",
    "              const v=cs[k];",
    "              if(typeof v==='number'&&isFinite(v)) try{",
    "                c2.setParameterValueById(k, v);",
])


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_noStatePin' in text:
        print('⊘ 已存在')
        return 0
    for name, old in (('A stateTick', A_OLD), ('B 直写块', B_OLD)):
        if old not in text:
            print(f'✗ {name}: 锚点不存在')
            return 1
        if text.count(old) != 1:
            print(f'✗ {name}: 出现 {text.count(old)} 次')
            return 1
    text = text.replace(A_OLD, A_NEW, 1).replace(B_OLD, B_NEW, 1)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已加开关  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())