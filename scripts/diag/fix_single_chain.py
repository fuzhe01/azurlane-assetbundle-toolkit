#!/usr/bin/env python3
"""S661 按真源**单链**结构修：装扮对象由「命中区」决定，不由坐标独立扫描。

## 审核的框架纠正（我核实成立）
```
真源 live2d.lua:585-604 onPointDown：
    slot2 = liveCom:GetDragPart()        -- 返回**一个下标**（下标最大者胜）
    slot3 = dragParts[slot2]             -- 下标 → **一个区名**
    for drags: if drag.drawAbleName == slot3 then drag:startDrag() end
⇒ **真源只有一条链：射线 → 单下标 → 单区名 → 只激活那一个区**
⇒ 不存在"装扮抢动作"这种冲突
⇒ 而产品有**两条独立链**（costumeHitV 与 hitAll），各算一次 ⇒ 跨区抢占的根源
```

## 我 S651/S656 的错（审核指出，成立）
```
我加"有 action ⇒ 动作优先"的**仲裁规则**
⇒ 只修了"有 action 被抢"这一半
⇒ **修不了"无 action 被别的区抢"**：costumeHitV(坐标) 可能命中**别的区**的装扮
   ⇒ 此时仍会切错参数
```

## 修法（单链）
```
产品已有 `name = localHit(clientX,clientY)` = 单链命中区（真源 GetDragPart 等价）
⇒ 装扮必须**只服务这一个区**：
   查该区自己的装扮 param（真源 draw→param，kind==='circle'）
   · 若 cb.id == 该区自己的 param ⇒ 保留（同区双语义，真源如此）
   · 若 cb.id != 该区自己的 param ⇒ **cb=null**（跨区 ⇒ 让位）
   · 若该区没有装扮条目 ⇒ cb=null（它本来就不该切参数）
⇒ 用 `window.__l2Rows()`（产品出口，内部处理 sk.key）
```

## 附带：TouchBody/TouchSpecial 走 _std 兜底（审核判 b，前提已验证）
```
S661 实测 ougen_8 motion 有 touch_body / touch_head / touch_special 三组
⇒ 产品 L11432-11435 的 `_std` 兜底映射**能生效**（前提满足）
⇒ 但当前这两区被装扮抢先进了 costumeToggle ⇒ 永远到不了 _std 分支
⇒ 单链修完后若它们 cb=null ⇒ 会走到 _std ⇒ 播 touch_body/touch_special ✅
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
    if 'S661' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # 定位 S656 那个判据块（整段替换成单链版）
    st = t.find('        if(cb && (function(){')
    if st < 0:
        print('FAIL: S656 块未找到')
        return 1
    en = t.find('        if(cb){', st)
    if en < 0:
        print('FAIL: if(cb) 未找到')
        return 1
    print('替换范围: %d 字符' % (en - st))

    NEW = """        /* ═══ 🔴 S661 按真源**单链**结构：装扮只服务「命中区」═══
           ## 审核的框架纠正（我核实成立）
           ```
           真源 live2d.lua:585-604 onPointDown：
               slot2 = liveCom:GetDragPart()      -- 一个下标（下标最大者胜）
               slot3 = dragParts[slot2]           -- 一个区名
               for drags: if drawAbleName==slot3 then startDrag() end
           ⇒ **真源只有一条链**，不存在"装扮抢动作"这种冲突
           ⇒ 而产品有两条独立链（costumeHitV / hitAll）⇒ 跨区抢占的根源
           ```
           ## 我 S651/S656 的错（审核指出）
           ```
           加"有 action ⇒ 动作优先"的仲裁规则 ⇒ 只修了"有 action 被抢"
           ⇒ **修不了"无 action 被别的区抢"**
           ```
           ## 本版（单链）
           ```
           产品已有 `name = localHit(...)` = 单链命中区（= 真源 GetDragPart）
           ⇒ 装扮只服务这一个区：
             · cb.id == 该区自己的装扮参数 ⇒ 保留（同区双语义，真源如此）
             · cb.id != 该区自己的装扮参数 ⇒ cb=null（跨区 ⇒ 让位）
             · 该区无装扮条目 ⇒ cb=null
           ⇒ 用 `window.__l2Rows()`（产品出口，内部处理 sk.key）
           ```
           ## 为什么这样能同时修好两半
           ```
           · TouchIdle1（有 action）：
               cb=Stock2，该区自己的装扮=null ⇒ cb=null ⇒ 走动作 ⇒ touch_idle1 ✅
           · TouchDrag15（无 action，parameter=Stock1）：
               cb=Stock1，该区自己的装扮=Stock1 ⇒ 保留 ⇒ 切 Stock1 ✅
           · TouchBody（无 action、无装扮条目）：
               cb=Stock1（别的区）⇒ cb=null ⇒ 走 _std ⇒ touch_body ✅
               （S661 实测 ougen_8 motion 有 touch_body/head/special 三组，前提满足）
           ``` */
        if(cb && (function(){
          try{
            const _nm661=String(name||'').toLowerCase();
            if(!_nm661) return false;                 /* 无命中区 ⇒ 不快照装扮 */
            const _rows661=(typeof window.__l2Rows==='function')
                           ? (window.__l2Rows()||[]) : [];
            if(!_rows661.length) return false;        /* 拿不到数据 ⇒ 保守让位 */
            /* 该区自己的装扮参数（真源 draw→param，kind==='circle'） */
            let _own661=null;
            for(const _r661 of _rows661){
              if(String(_r661.draw||'').toLowerCase()!==_nm661) continue;
              if(_r661.kind==='circle' && _r661.param){
                _own661=String(_r661.param); break;
              }
            }
            /* cb 是不是该区自己的装扮 */
            const _cb661=String(cb.id||'');
            if(_own661 && _own661===_cb661) return false;   /* 同区 ⇒ 保留 */
            return true;                                    /* 跨区/无条目 ⇒ 清空 */
          }catch(e){ return false; }
        })()){ cb=null; }
"""
    t = t[:st] + NEW + t[en:]
    t = t.replace('\r\n', '\n')

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())