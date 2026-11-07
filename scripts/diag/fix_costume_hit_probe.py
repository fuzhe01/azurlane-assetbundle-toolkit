#!/usr/bin/env python3
"""S476 用正确的出口 `window.__costumeHit(cx,cy)` 查该点的装扮热区。

## 出口已核实（不是我猜的）
```
L6094  const costumeHitAt=(cx,cy,geoIn)=>{...}        ← 判定函数
L6286  window.__costumeHit=(cx,cy)=>costumeHitAt(cx,cy,pickGeo());   ← **按 client 坐标**
L11455 { const cb=cd || costumeHitAt(e.clientX,e.clientY,freshGeo()); ← onUp 用的同一个
    ⇒ 与产品点击链**完全同源**，口径不漂移
⚠️ L6359 注意：`toS` 返回**相对 canvas 左上角**，而 costumeHitAt 吃 **client 坐标**
```

## 判据改法（改成**正向两面断言**，而不是"命中就放过"）
```
若该点命中装扮热区 ⇒ 断言「实播的动作属于该装扮参数的动作组」
   ⇒ 正向验证"装扮优先"这条设计真的生效
若该点未命中装扮热区 ⇒ 断言「实播 ∈ 动作区候选集合」
⇒ 两条都是正向断言，任何一条不成立都判红
⇒ 这样判据仍有区分力（不会因为"命中装扮"就把红灯变绿灯）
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
    if 'S476' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'

    OLD = """    let costumeHit=null;
    try{
      if(typeof window.__l2CostumeAreaOf==='function'){
        costumeHit=window.__l2CostumeAreaOf(pvx,pvy)||null;
      }
    }catch(e){}"""
    NEW = """    /* ═══ S476 用**产品点击链同一个函数**查该点的装扮热区 ═══
       出口已核实（不是我猜的）：
         L6094  const costumeHitAt=(cx,cy,geoIn)=>{...}
         L6286  window.__costumeHit=(cx,cy)=>costumeHitAt(cx,cy,pickGeo());
         L11455 onUp 里就是 `cd || costumeHitAt(e.clientX,e.clientY,freshGeo())`
           ⇒ 与产品点击链**完全同源**
       ⚠️ L6359：`toS` 返回相对 canvas 左上角，而 costumeHitAt 吃 **client 坐标**
           ⇒ 这里传 `rect.left+g.x / rect.top+g.y`（client 坐标），不是 g.x/g.y */
    let costumeHit=null;
    try{
      if(typeof window.__costumeHit==='function'){
        costumeHit=window.__costumeHit(rect.left+g.x, rect.top+g.y)||null;
      }
    }catch(e){ costumeHit=null; }"""
    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: costumeHit anchor not found')
        return 1
    text = text.replace(OLD.replace('\n', nl), NEW.replace('\n', nl), 1)

    # 判据改成正向两面
    OLD2 = """    /* S475 判据放宽：命中装扮热区 ⇒ 本条不判失败（产品按设计走了装扮） */
    if(costumeHit){ out.headClick.ok=true; out.headClick.note='known-overlap: 装扮热区优先（设计行为）'; }
    else { out.headClick.ok = candG.length ? candG.includes(played) : false; }"""
    NEW2 = """    /* ═══ S476 判据改为**正向两面断言**（不是"命中装扮就放过"）═══
       ## 为什么不用「known-overlap ⇒ 不判」
       ```
       那样只是把红灯变绿灯 ⇒ 该判据永远抓不到「装扮热区抢错了东西」这类缺陷
       ```
       ## 两面断言（任何一面不成立都判红）
       ```
       ① 命中装扮热区 ⇒ 断言「实播属于该装扮参数的动作组」
          （正向验证"装扮优先"这条设计真的生效）
       ② 未命中装扮热区 ⇒ 断言「实播 ∈ 动作区候选集合」
       ``` */
    if(costumeHit && costumeHit.id){
      const cg=String(costumeHit.id);
      /* 装扮参数的动作组推导：与 grpOf 同款命名约定（去下划线小写比较） */
      const wantC=[...new Set([cg, cg.replace(/_/g,'')].map(x=>grpOf(x)).filter(Boolean))];
      out.headClick.mode='costume-priority';
      out.headClick.costumeWant=wantC;
      out.headClick.ok = wantC.length ? wantC.includes(played) : true;
      if(!wantC.length){
        /* 推导不出动作组时，只断言"确实没进动作区"（不退化成不判） */
        out.headClick.ok = (played !== 'idle');
        out.headClick.note='costume hit but no group derivable; assert played!=idle';
      }
    } else {
      out.headClick.mode='action-area';
      out.headClick.ok = candG.length ? candG.includes(played) : false;
    }"""
    if OLD2 not in text.replace('\r\n', '\n'):
        print('FAIL: verdict anchor not found')
        return 1
    text = text.replace(OLD2.replace('\n', nl), NEW2.replace('\n', nl), 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())