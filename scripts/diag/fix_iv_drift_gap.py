#!/usr/bin/env python3
"""S728 修 headClick 判据的两层缺陷（漂移 + 间隔）。

## 缺陷① 漂移让 `|v-v0|>0.5` 失效（S609 实测）
```
`ParamNeckZ` 无操作时自漂移幅度 **4.58**（20 采样 × 0.5s：0.19 → 1.93 → -2.65）
⇒ 判据 `|v - _v0| > 0.5` 无法区分"点击引起的变化"与"自漂移"
⇒ paramChanged 无论 false/true 都不可信
```

## 缺陷② 采样间隔 < 帧间隔（审核 P0-①，本轮确认）
```
headless 实测帧间隔中位数 **294.8ms**（rAF ~3.39Hz，审核独立复测一致）
而本探针用 `t(200)` 与 `t(150)`
⇒ **间隔 < 帧间隔** ⇒ 连续两次采样**可能落在同一帧** ⇒ "连续 2 次相同"判据不稳
⇒ 正确间隔必须 >= 2 × 帧间隔 = **600ms**
```

## 修法
```
① 点击**前**测漂移基线（静置 4 次 × 650ms）
② 判定"点击生效"= 值**跳出漂移区间** [driftMin-margin, driftMax+margin]
   margin = max(0.35, span*1.5)
③ 采样间隔全部提到 >=600ms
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
    if 'S728' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # ① 点击前测漂移基线
    OLD1 = """    const candG=[...new Set((S0.cand||[]).map(grpOf).filter(Boolean))];
    /* ═══ 🔴 S727 几何可测性门控"""
    NEW1 = """    /* ═══ 🔴 S728 漂移基线（**点击前**测，必须在点击之前）═══
       ## 缺陷① 漂移让 `|v-v0|>0.5` 失效（S609 实测）
       ```
       `ParamNeckZ` 无操作时自漂移幅度 **4.58**
       （20 采样 × 0.5s：0.19 → 1.93 → -2.65 周期性摆动）
       ⇒ 判据 `|v - _v0| > 0.5` 无法区分"点击引起的变化"与"自漂移"
       ⇒ paramChanged 无论 false/true 都不可信
       ```
       ## 缺陷② 采样间隔 < 帧间隔（审核 P0-①，本轮确认）
       ```
       headless 实测帧间隔中位数 **294.8ms**（rAF ~3.39Hz）
       而本探针用 t(200)/t(150) ⇒ 间隔 < 帧间隔
       ⇒ 连续两次采样可能落在**同一帧** ⇒ "连续 2 次相同"判据不稳
       ⇒ 正确间隔必须 >= 2 × 帧间隔 = **600ms**
       ``` */
    let _driftMin=null, _driftMax=null;
    if(S0.costume){
      try{
        const _cw0=window.__l2CoreRef();
        const _dsamp=[];
        for(let q=0;q<4;q++){
          _dsamp.push(+_cw0.getParameterValueById(S0.costume).toFixed(4));
          await t(650);                 /* S728 >= 2 x 帧间隔(295ms) */
        }
        const _f=_dsamp.filter(x=>typeof x==='number' && isFinite(x));
        if(_f.length){ _driftMin=Math.min(..._f); _driftMax=Math.max(..._f); }
      }catch(e){}
    }
    const _driftSpan=(_driftMin!==null&&_driftMax!==null)?(_driftMax-_driftMin):0;
    /* 阈值自适应（S613 口径）：漂移越大，判定窗口越宽 */
    const _driftMargin=Math.max(0.35, _driftSpan*1.5);
    const candG=[...new Set((S0.cand||[]).map(grpOf).filter(Boolean))];
    /* ═══ 🔴 S727 几何可测性门控"""
    if OLD1 not in t:
        print('FAIL: 漂移基线锚点未找到')
        return 1
    t = t.replace(OLD1, NEW1, 1)

    # ② 判定改用漂移区间 + 间隔 650ms
    OLD2 = """        /* ① 先等变化 */
        for(let q=0;q<15;q++){
          const v=+cw.getParameterValueById(S0.costume).toFixed(4);
          _dbg.push(v);
          if(_v0!==null && Math.abs(v-_v0)>0.5){ _moved=true; break; }
          await t(200); _waits+=200;
        }
        /* ② 再等稳定（仅在确实变化之后） */
        if(_moved){
          let _prev=null, _sameN=0;
          for(let q=0;q<20;q++){
            const v=+cw.getParameterValueById(S0.costume).toFixed(4);
            _dbg.push(v);
            if(_prev!==null && Math.abs(v-_prev)<0.01){
              _sameN++;
              if(_sameN>=2){ _stable=v; break; }
            } else { _sameN=0; }
            _prev=v;
            await t(150); _waits+=150;
          }
        }"""
    NEW2 = """        /* ① 先等变化：**跳出漂移区间**（S728，不用 |v-v0|>0.5） */
        const _unmeas=(_driftSpan>3.0);   /* 漂移过大 ⇒ 绝对值判据不可测 */
        for(let q=0;q<12;q++){
          const v=+cw.getParameterValueById(S0.costume).toFixed(4);
          _dbg.push(v);
          if(_driftMin!==null && _driftMax!==null){
            if(_unmeas){
              const _sp2=_driftSpan*2;
              if(v>_driftMax+_sp2 || v<_driftMin-_sp2){ _moved=true; break; }
            }else{
              if(v>_driftMax+_driftMargin || v<_driftMin-_driftMargin){ _moved=true; break; }
            }
          }else if(_v0!==null && Math.abs(v-_v0)>0.5){
            _moved=true; break;             /* 无基线数据 ⇒ 退回旧口径 */
          }
          /* S728 间隔 >= 2 x 帧间隔（实测 295ms）⇒ 确保跨帧 */
          await t(650); _waits+=650;
        }
        /* ② 再等稳定（仅在确实变化之后） */
        if(_moved){
          let _prev=null, _sameN=0;
          for(let q=0;q<12;q++){
            const v=+cw.getParameterValueById(S0.costume).toFixed(4);
            _dbg.push(v);
            if(_prev!==null && Math.abs(v-_prev)<0.01){
              _sameN++;
              if(_sameN>=2){ _stable=v; break; }
            } else { _sameN=0; }
            _prev=v;
            /* S728 间隔必须**跨帧**（同帧两次相同不能算"已稳定"） */
            await t(650); _waits+=650;
          }
        }"""
    if OLD2 not in t:
        print('FAIL: 判定段锚点未找到')
        return 1
    t = t.replace(OLD2, NEW2, 1)

    # ③ 把漂移数据写进 out.headClick（供取证）
    OLD3 = """    out.headClick={wantName:(im.settings.hitAreas[0].Name),
      want:candG, played, waited, grpBefore:S0.cur, grpAfter:S1.cur,"""
    NEW3 = """    out.headClick={wantName:(im.settings.hitAreas[0].Name),
      drift:{min:_driftMin, max:_driftMax, span:+_driftSpan.toFixed(4),
             margin:+_driftMargin.toFixed(4)},
      want:candG, played, waited, grpBefore:S0.cur, grpAfter:S1.cur,"""
    if OLD3 in t:
        t = t.replace(OLD3, NEW3, 1)
        print('  ✅ 漂移数据已写入 out.headClick')
    else:
        print('  ⚠️ out.headClick 锚点未找到（漂移数据未写入）')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())