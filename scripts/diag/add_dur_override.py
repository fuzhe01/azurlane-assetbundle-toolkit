#!/usr/bin/env python3
"""S715 给影子层加「测试专用时长覆盖」出口（否则 headless 验不了中间值）。

## 决定性（S714 实测）
```
headless 的帧间隔实测 ~285ms（rAF ~3.5Hz）
而真源 smooth 中位数 = 100ms
⇒ **帧间隔 > 平滑时长** ⇒ elapsed 一帧就满 ⇒ 采不到中间值
⇒ 这不是算法错，是**环境限制**：headless 帧率太低
```

## 判据
```
headless 里验平滑，必须满足：**平滑时长 >> 帧间隔**
  smooth=100ms vs 帧间隔 285ms ⇒ 不可验
  smooth=2000ms vs 帧间隔 285ms ⇒ 可验（约 7 个采样点）
⇒ 做法：加 `window.__l2SmoothDurOverride={param:ms}`（**测试专用**，产品路径不设）
   测试时把时效拉长到 1500~2000ms ⇒ 能采到中间值 ⇒ 验算法
```

## 同时记录这条环境限制（重要）
```
**headless 帧率 ~3.5Hz ⇒ 任何 <=285ms 的平滑行为都无法在 headless 里验中间过程**
⇒ 涉及短时平滑的验收，必须：
   ① 用时长覆盖拉长；或
   ② 用非 headless（有头）跑；或
   ③ 手动驱动 commit（不靠真实帧）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S715' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """      const _smDurOf=(pid)=>{ try{
        const rows=(KEY2ROWS_CACHE&&KEY2ROWS_CACHE[sk.key])||[];
        for(const r of rows){
          if(String(r.param||'')===String(pid)) return +r.smooth||0;
        }
      }catch(e){} return 0; };"""

    NEW = """      const _smDurOf=(pid)=>{ try{
        /* ═══ S715 测试专用时长覆盖（产品路径永不设置）═══
           ## 为什么需要（S714 实测的环境限制）
           ```
           headless 帧间隔实测 **~285ms**（rAF ~3.5Hz），而真源 smooth 中位数 = 100ms
           ⇒ 帧间隔 > 平滑时长 ⇒ elapsed 一帧就满 ⇒ **采不到中间值** ⇒ 验不了算法
           ⇒ 判据：headless 里验平滑必须满足「时长 >> 帧间隔」
              smooth=100ms（帧间隔 285ms）⇒ 不可验
              smooth=2000ms（帧间隔 285ms）⇒ 可验（约 7 点）
           ⇒ 做法：测试时用本出口把时效拉长，**只影响测试，不改产品数据**
           ```
           ⚠️ 涉及短时平滑的验收，三条路（本出口是第①条）：
             ① 用时长覆盖拉长（本出口）
             ② 用有头浏览器跑
             ③ 手动驱动 commit（不靠真实帧） */
        const ov=window.__l2SmoothDurOverride;
        if(ov && ov[pid]!==undefined) return +ov[pid]||0;
      }catch(e){}
      try{
        const rows=(KEY2ROWS_CACHE&&KEY2ROWS_CACHE[sk.key])||[];
        for(const r of rows){
          if(String(r.param||'')===String(pid)) return +r.smooth||0;
        }
      }catch(e){} return 0; };"""

    if OLD not in t:
        print('FAIL: _smDurOf 锚点未找到')
        return 1
    t = t.replace(OLD, NEW, 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())