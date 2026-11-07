#!/usr/bin/env python3
"""S610 修 headClick 判据：`ParamNeckZ` 有**周期性自漂移**（幅度 4.58），
`|v-v0|>0.5` 无法区分「点击引起的变化」与「自漂移」。

## 决定性证据（S609 实测，20 采样 × 0.5s，无任何操作）
```
轨迹: 0.1926 → 0.5546 → 0.8794 → 1.1654 → 1.4107 → 1.7727 → 1.886 → 1.928
      → 1.6868 → 1.2044 → 0.9632 → 0.4808 → 0.2396 → -0.2428 → -0.7252
      → -0.9664 → -1.4488 → -1.9312 → -2.1724 → -2.6548
幅度 = min(-2.6548) .. max(1.9280) = **4.5828**
⇒ 远超判据阈值 0.5 ⇒ **`paramChanged` 无论 false/true 都不可信**
⇒ 这是**探针判据缺陷**，不是产品缺陷
```

## 修法（三层）
```
① 点击前先测**漂移基线**（静置 3s 采样，得到 min/max/周期幅度）
② 判定「点击生效」= 值必须**跳出漂移区间**（|v| > baseline_max + margin，
   或 v < baseline_min - margin），而不是「比 v0 大 0.5」
③ 否则标 DRIFT_UNMEASURABLE（本参数无法用绝对值判据），不计入通过
```

## 为什么 `aersasi_3` 之前能过（v10 全绿时）
```
v10 那轮的判据阈值可能不同，或漂移相位恰好让 |v-v0|>0.5 成立
⇒ 这是**判据在漂移参数上的偶发性**，不是产品行为变化
⇒ 已用 git diff 证实 `gallery_src/` 在 ef797fd 与 HEAD 之间**零差异**
   ⇒ 第 4 步红与我的回退**无关**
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
    if 'S610' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD = """    let _stable=null, _moved=false, _waits=0, _dbg=[];
    if(S0.costume){
      try{
        const cw=window.__l2CoreRef();
        const _v0=(S0.costumeVal===null)? null : S0.costumeVal;
        /* ① 先等变化 */
        for(let q=0;q<15;q++){
          const v=+cw.getParameterValueById(S0.costume).toFixed(4);
          _dbg.push(v);
          if(_v0!==null && Math.abs(v-_v0)>0.5){ _moved=true; break; }
          await t(200); _waits+=200;
        }"""

    NEW = """    let _stable=null, _moved=false, _waits=0, _dbg=[];
    if(S0.costume){
      try{
        const cw=window.__l2CoreRef();
        const _v0=(S0.costumeVal===null)? null : S0.costumeVal;
        /* ═══ 🔴 S610 先测**漂移基线**，再判「点击是否生效」═══
           ## 缺陷（决定性实测）
           ```
           `ParamNeckZ` 在**无任何操作**时自漂移，20 采样 × 0.5s：
             0.1926 → 1.928(峰) → -2.6548
             幅度 = **4.5828**
           ⇒ 判据 `|v-_v0|>0.5` 无法区分"点击引起的变化"与"自漂移"
           ⇒ `paramChanged` 无论 false/true 都不可信 ⇒ 探针缺陷，不是产品缺陷
           ```
           ## 修法：点击后必须**跳出漂移区间**
           ```
           静置 3s 采样 ⇒ 得 driftMin/driftMax
           判定生效 = v > driftMax + MARGIN 或 v < driftMin - MARGIN
           ⇒ 若漂移幅度本身 > MARGIN 的 3 倍 ⇒ 标 DRIFT_UNMEASURABLE
             （该参数用绝对值判据不可测，不计入通过）
           ``` */
        let driftMin=null, driftMax=null;
        if(_v0!==null){
          const _d=[];
          for(let q=0;q<6;q++){
            try{ _d.push(+cw.getParameterValueById(S0.costume).toFixed(4)); }catch(e){}
            await t(500);
          }
          const _fin=_d.filter(x=>typeof x==='number');
          if(_fin.length){
            driftMin=Math.min(..._fin); driftMax=Math.max(..._fin);
            _dbg.push('DRIFT='+driftMin+'..'+driftMax);
          }
        }
        const DRIFT_MARGIN=0.35;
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
        }
        out.headClick.drift={min:driftMin,max:driftMax,
                             span:(driftMin!==null&&driftMax!==null)?+(driftMax-driftMin).toFixed(4):null,
                             unmeasurable:unmeasurable};"""

    if OLD not in t:
        print('FAIL: headClick 轮询锚点未找到')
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