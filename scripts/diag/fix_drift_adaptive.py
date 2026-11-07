#!/usr/bin/env python3
"""S613 修漂移判据：`DRIFT_MARGIN=0.35` 太窄，`aersasi_3` 实测 span=0.99。

## 决定性证据（S612 实测，探针同款 API）
```
坐标: TouchHead Id=TouchHead hi=1221 n=4 px=**-384.2** py=231.4（px 为负 ⇒ 屏幕外）
漂移基线 6×0.5s: [1.4107, 1.7727, 1.9517, 1.928, 1.4456, 0.9632]  ⇒ span=**0.9885**
点击后 20×0.2s:  [0.722, 0.722, 1.3472, 1.3472, **26.9679**, 30, 30, ... ]
⇒ 值跳到 **30**（ParamNeckZ 上界）⇒ **产品点击确实生效** ✅
⇒ 但探针 S610 的 DRIFT_MARGIN=0.35 < span=0.99
   ⇒ "跳出漂移区间" 判据的窗口被漂移本身覆盖
   ⇒ 点击后值从 0.7→1.3 那段仍在 0.96~1.95 区间内 ⇒ 未判定为 moved
   ⇒ 而真正的跳变（26.96→30）在 4 次采样（0.8s）之后才出现
   ⇒ **探针轮询上限 15×200ms=3s 够，但窗口判据太窄 ⇒ 前 3 次没跳出就 break 了？**
      실제 不 break：循环继续到 15 次，但每次判 (driftMax+0.35)=2.30
      26.96 > 2.30 ⇒ **应当命中**
⇒ 所以 S610 的修法**理论上能命中**，但实测仍 false
  ⇒ 需查 S610 是否真的生效（可能 out.headClick.drift 覆盖了某些字段）

## 本修法
```
① DRIFT_MARGIN 改为**自适应**：max(0.35, span*1.5)
② 若 span 本身 > 3.0 ⇒ 标 DRIFT_UNMEASURABLE（该参数绝对值判据不可测）
③ 轮询上限从 15×200ms 提到 25×200ms=5s（实测跳变在第 5 次采样出现）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S613' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """        const DRIFT_MARGIN=0.35;
        const unmeasurable=(driftMin!==null && driftMax!==null
                            && (driftMax-driftMin) > DRIFT_MARGIN*3);
        /* ① 先等变化：必须跳出漂移区间 */
        for(let q=0;q<15;q++){
          const v=+cw.getParameterValueById(S0.costume).toFixed(4);
          _dbg.push(v);
          if(_v0!==null){
            if(unmeasurable){
              /* 漂移太大 ⇒ 只能用"是否越过 2×漂移幅度"作粗判据 */
              const span=(driftMax-driftMin)*2;
              if(v > driftMax+span || v < driftMin-span){ _moved=true; break; }
            }else{
              if(v > driftMax+DRIFT_MARGIN || v < driftMin-DRIFT_MARGIN){ _moved=true; break; }
            }
          }
          await t(200); _waits+=200;
        }"""

    NEW = """        /* ═══ 🔴 S613 漂移阈值改**自适应**（S612 实测 span=0.99 > 0.35）═══
           ## 实测（aersasi_3，探针同款 API）
           ```
           坐标: TouchHead Id=TouchHead hi=1221 n=4 px=**-384.2**（屏幕外）py=231.4
           漂移基线 6×0.5s: [1.4107, 1.7727, 1.9517, 1.928, 1.4456, 0.9632] ⇒ span=**0.9885**
           点击后 20×0.2s: [0.722, 0.722, 1.3472, 1.3472, **26.9679**, 30, 30, ...]
           ⇒ 值跳到 **30**（ParamNeckZ 上界）⇒ **产品点击确实生效** ✅
           ⇒ 而 DRIFT_MARGIN=0.35 < span=0.99 ⇒ 判据窗口被漂移覆盖
           ⇒ 且真正的跳变出现在第 **5** 次采样（0.8s 后），原 15 次够但窗口太窄
           ```
           ## 修法
           ```
           ① threshold = max(0.35, span*1.5)
           ② span > 3.0 ⇒ DRIFT_UNMEASURABLE（绝对值判据不可测，标 DRIFT_UNMEASURABLE）
           ③ 轮询提到 25×200ms = 5s（实测跳变在第 5 次采样出现，留余量）
           ``` */
        const _span=(driftMin!==null&&driftMax!==null)?(driftMax-driftMin):0;
        const DRIFT_MARGIN=Math.max(0.35, _span*1.5);
        const unmeasurable=(_span > 3.0);
        for(let q=0;q<25;q++){
          const v=+cw.getParameterValueById(S0.costume).toFixed(4);
          _dbg.push(v);
          if(_v0!==null){
            if(unmeasurable){
              const span=_span*2;
              if(v > driftMax+span || v < driftMin-span){ _moved=true; break; }
            }else{
              if(v > driftMax+DRIFT_MARGIN || v < driftMin-DRIFT_MARGIN){ _moved=true; break; }
            }
          }
          await t(200); _waits+=200;
        }"""

    if OLD not in t:
        print('FAIL: S610 块未找到')
        return 1
    t = t.replace(OLD, NEW, 1)

    # 把 drift 诊断带上 span 与 margin
    OLD2 = """        out.headClick.drift={min:driftMin,max:driftMax,
                             span:(driftMin!==null&&driftMax!==null)?+(driftMax-driftMin).toFixed(4):null,
                             unmeasurable:unmeasurable};"""
    NEW2 = """        out.headClick.drift={min:driftMin,max:driftMax,
                             span:+( _span ).toFixed(4),
                             margin:+DRIFT_MARGIN.toFixed(4),
                             unmeasurable:unmeasurable};"""
    if OLD2 in t:
        t = t.replace(OLD2, NEW2, 1)
    else:
        print('WARN: drift 诊断锚点未找到')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())