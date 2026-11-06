#!/usr/bin/env python3
"""§319c：修正视线优先级 —— P_LOOK 必须高于 P_REACT。

## 根因（本轮实测确定）
```
计算是对的：`_lookValsNow()` 返回 ParamAngleX = 25.209
但 `_reactVals` 里残留 ParamAngleX = 8.403（= eyeT.x * 10，身体增益）
我的 flush 里 视线 prio=15、react prio=16 ⇒ **react 赢** ⇒ core 里是 8.403

原实现靠 ticker 顺序解决：react 在 LOW(-25) 先写、视线在 UTILITY(-50) 后写 ⇒ 视线赢
⇒ 我把优先级设反了（15 < 16）
```

## 修法
```
视线 prio 15 → **17**（高于 P_REACT=16）
保持 react 的 16 不变
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\r\n'

OLD = "            for(const k in lv) paramExec.put(k, lv[k], 15);"

NEW = N.join([
    "            /* §319c 修：P_LOOK 必须 **高于** P_REACT(16)",
    "               原实现靠 ticker 顺序：react(LOW=-25) 先写、视线(UTILITY=-50) 后写 ⇒ 视线赢；",
    "               若 prio 设反（15<16）⇒ react_pos 跟随(ParamAngleX=eyeT.x*10=8.403)",
    "               会盖掉三层视线(ParamAngleX=eyeT.x*30=25.21) ⇒ 实测幅度只剩 1/3。 */",
    "            for(const k in lv) paramExec.put(k, lv[k], 17);",
])


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'P_LOOK 必须 **高于**' in text:
        print('⊘ 已修')
        return 0
    if OLD not in text:
        print('✗ 锚点不存在')
        return 1
    if text.count(OLD) != 1:
        print(f'✗ 锚点出现 {text.count(OLD)} 次')
        return 1
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text.replace(OLD, NEW, 1))
    print(f'✅ 已修  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())