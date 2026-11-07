#!/usr/bin/env python3
"""S668 DoD 补完：PROJECT_STATUS 就地更新 + 清理 .diag + 提交。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
PS = os.path.join(ROOT, 'PROJECT_STATUS.md')


def main():
    text = io.open(PS, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')
    hits = 0

    # ① 顶部生成时间
    t2 = re.sub(r'\*\*生成时间\*\*[：:]\s*\S+', '**生成时间**：2026-11-08', t, count=1)
    if t2 != t:
        t = t2
        hits += 1
        print('已更新生成时间')

    # ② 2.10.1 补一条：判定区点击行为已对齐真源
    anchor = '#### 2.10.1'
    if anchor in t and 'S666' not in t:
        i = t.find(anchor)
        # 找该小节的位置，插在其后
        j = t.find('\n### ', i)
        if j < 0:
            j = len(t)
        BLOCK = '''
#### 2.10.2 判定区点击行为已与真源对齐（2026-11-08，用户报「点判定区效果不对」）

**用户原文**：「点击一个判定区，触发的效果与游戏里的不一样。ougen_8 中很多判定区都这样」

**三层根因（全部实测取证，详见 `docs/TROUBLESHOOTING.md` §S636-S666）**

| 层 | 问题 | 影响 |
|---|---|---|
| 1 | `costumeHitV(坐标)` 与 `hitAll(几何)` 是**两条独立判定链** ⇒ 装扮热区跨区抢占动作区 | `TouchIdle1/7/20` 点它去切**别人的**装扮参数 |
| 2 | `actionFor(sk.key, name)` 恒 `null`（该作用域取不到 `sk.key`）⇒ 动作分支永不执行 | 所有「非标准三区 + 依赖 ACTION_MAP」的区都不播动作 |
| 3 | `cb` 是 `const`，`cb=null` 抛 TypeError 被外层 `catch` **静默吞掉** | 修复①②后仍不生效，且无任何报错 |

**真源结构（`live2d.lua:585-604` `onPointDown`）**
```
射线 → GetDragPart() 返回**一个下标** → dragParts[下标] = **一个区名**
     → 只对 drawAbleName==该区名 的那一个 drag 执行
⇒ 真源只有一条链，不存在「装扮抢动作」冲突
⇒ 正确修法是让装扮对象由命中区决定，不由坐标独立算出
```

**修复（三处最小改动）**
```
S661 单链：装扮只服务「命中区」（__l2Rows 判该区自己的 circle 参数）
S664     am 改用 window.__l2ActionFor(name)（内部处理 key）
S665     const cb → let cb（否则上面两处写入都会抛 TypeError）
```

**验收（`ougen_8`，真实 pointer 点击，每区当场算坐标）**

| 区 | 真源 | 修复前 | 修复后 |
|---|---|---|---|
| TouchBody | SDK 标准三区 | 切 Stock1 ❌ | **touch_body** ✅ |
| TouchSpecial | SDK 标准三区 | 切 Param26 ❌ | **touch_special** ✅ |
| TouchIdle1 | touch_idle1 | idle ❌ | **touch_idle1** ✅ |
| TouchIdle14 | touch_idle14 | idle ❌ | **touch_idle14** ✅ |
| TouchIdle20 | touch_idle20 | idle ❌ | **touch_idle20** ✅ |
| TouchIdle7 | **touch_idle8**（不是 7） | idle ❌ | **touch_idle8** ✅ |
| TouchDrag15/17 | circle 参数型 | 切自己参数 | 切自己参数 ✅ |

```
⇒ 播对 4 / 播错 0
```

'''
        t = t[:j] + BLOCK + t[j:]
        hits += 1
        print('已插入 2.10.2')

    if hits == 0:
        print('WARN: 未做任何更新（可能已更新过）')

    io.open(PS, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    n = len(t.split('\n'))
    print('PROJECT_STATUS 行数: %d' % n)
    return 0


if __name__ == '__main__':
    sys.exit(main())