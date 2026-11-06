#!/usr/bin/env python3
"""§329 修 `_wdvSkipIdx` 的「永久挡住」—— 方案 A：每次待机切换重建集合。

## 缺陷（子代理 4f4dbb48 实测，五阶段证据链）
```
S0 冷启动（阳性对照）      跟随     skip0/total0
S1 建 pin(=1)              跟随     render 1 / sp 1
S2 切 idle3（无该曲线）    **BLOCKED**  `skip1/total7` ← +1 就是我们这条
S3 删 pin 后回 idle        **BLOCKED**  末段 sp≠render **6/6（|Δ|=1.0）**
S4 再切 idle3              **BLOCKED**  `skip2/total8`（集合只增）
S5 真实点 trigger          **BLOCKED**  末段 sp≠render **7/7** ⇒ 合法写入的值进不了快照

⇒ `_wdvSkipIdx` **只有 add、无 delete/clear** ⇒ S2 之后每阶段都 BLOCKED
⇒ 连「真实收回让渡之后」也 BLOCKED ⇒ 读回值 stale
```

## 为什么这是 §320 的同型缺陷
```
§320 删掉了 `costumeToggle` 里的 add（那个是"用户点过就永久守住"）
但 `_writeDefaults` 里还有一处 add（`for(const i of _skip) _wdvSkipIdx.add(i)`）
同样是 add-only ⇒ 一旦某参数被并进 skip，就**永久退出 saveParameters**
```

## 修法（方案 A，最小且判据明确）
```
`_wdvSkipIdx.clear()` 后再 add
⇒ 语义恢复成「本次待机切换的残留保护区」，而不是永久黑名单
```

## ⚠️ 子代理明确的前提
```
方案 B（整块删钩子）机制上被 §311 的落点覆盖，但删除前必须补 T3 残留回归。
本改动走方案 A（先 A 后 B）。
改后必跑：
  ① ② 探针应变 S2 BLOCKED / S3·S4·S5 **跟随**
  ② ramp 对照仍全 0（T3 摇酒器残留不回退）
  ③ §321 的 A/B 两模式仍全绿
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

OLD = "        for(const i of _skip) _wdvSkipIdx.add(i);"

NEW = ("        /* 🔴 2026-11-06（§329）**每次重建，不是永久累加**\r\n"
       "           ## 缺陷（实测五阶段，证据链完整）\r\n"
       "           ```\r\n"
       "           `_wdvSkipIdx` 只有 add、无 delete/clear\r\n"
       "           S2 切 idle3（无该参数曲线）⇒ `_writeDefaults` 把它并进 skip（skip1/total7）\r\n"
       "           S3 删 pin 后回 idle ⇒ BLOCKED，末段 sp≠render **6/6（|Δ|=1.0）**\r\n"
       "           S4 再切 idle3        ⇒ BLOCKED，skip2/total8（集合只增）\r\n"
       "           S5 真实点 trigger    ⇒ BLOCKED，末段 7/7 ⇒ **合法写入的值进不了快照**\r\n"
       "           ⇒ 一旦进来就永久退出 saveParameters ⇒ 读回值 stale\r\n"
       "           ```\r\n"
       "           ## 语义应当是什么\r\n"
       "           ```\r\n"
       "           skip 集是「**本次待机切换的残留保护区**」——用来在切换瞬间保护刚写的值\r\n"
       "           不该是永久黑名单 ⇒ 每次切换重建\r\n"
       "           ```\r\n"
       "           ## 改后必跑（子代理给的判据）\r\n"
       "           ```\r\n"
       "           · ② 探针应变 S2 BLOCKED / S3·S4·S5 **跟随**\r\n"
       "           · ramp 对照仍全 0（T3 摇酒器残留不回退）\r\n"
       "           · §321 的 A/B 两模式仍全绿\r\n"
       "           ``` */\r\n"
       "        _wdvSkipIdx.clear();\r\n"
       "        for(const i of _skip) _wdvSkipIdx.add(i);")


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_wdvSkipIdx.clear()' in text:
        print('⊘ 已修')
        return 0
    if OLD not in text:
        print('✗ 锚点不存在')
        return 1
    n = text.count(OLD)
    if n != 1:
        print(f'✗ 锚点出现 {n} 次')
        return 1
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text.replace(OLD, NEW, 1))
    print(f'✅ 已修  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())