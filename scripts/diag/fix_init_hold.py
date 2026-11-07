#!/usr/bin/env python3
"""S536 修 P_STATE 冲突的**真根因**：曲线每帧写 0，而 S461 只写一次。

## 决定性证据（verify_pstate_correct.py）
```
mingji_2/ParamBox（ignore_action:true, start_value=1）
  ① 初始: v=1 saved=1 inInitOv=**True**   ✅
  ② 播 touch_idle1 后: v=**0** saved=0     ❌
  ③ 最终: v=0
  wdvErr: none      ← **_writeDefaults 没报错（不是它干的）**
⇒ 所以不是 S517/_writeDefaults 的问题
```

## 真根因
```
ParamBox 的 curve_nature **23 组全 const**（常值 0）
⇒ 曲线层**每帧**把它写 0
而 S461 的 `_initOvDone` 只在**第一次 stateApply** `put` 一次
⇒ P_STATE(30) 那一次写入，被后续每帧的曲线写入盖掉
⇒ **这就是"初始正确、播动作后变 0"的机制**
```

## 正确修法（必须分类，不能一刀切）
```
真源语义（ship_l2d.json 的行字段）：
  · `ignore_action: true`  ⇒ **动作不该动它** ⇒ 应"每帧重申初值"（压过曲线）
  · `kind: "drag"` / `state_sets` ⇒ **动作/拖拽会改它** ⇒ 只初始化一次，之后交给动作

⇒ 修法：
  ① `ignore_action===true` 的参数 ⇒ 每帧 `paramExec.put(pid, sv, P_STATE)`
     （不用 _initOvDone 去重）
  ② 其余（drag / state_sets）⇒ 保持"只写一次"
⇒ 这样 `mingji_2/ParamBox` 会被每帧重申 ⇒ 稳定在 1
   而 `wuqi_3/touch_drag7`（drag 类）仍可被拖动 ⇒ 不破坏玩家操作
```

## 为什么 P_STATE 够（不用更高优先级）
```
P_STATE(30) = "明确表态"，本来就该压过曲线（曲线是"默认表现"）
⇒ 只需**每帧**表态，而不是只表态一次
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
    if 'S536' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    lines = text.replace('\r\n', '\n').split('\n')

    # 定位 S461 的初始化块
    si = None
    for i, l in enumerate(lines):
        if 'if(!_initOvDone[sk.key]){' in l:
            si = i
            break
    if si is None:
        print('FAIL: cannot find _initOvDone block')
        return 1
    print('初始化块起点 L%d' % (si + 1))

    # 找块尾（配对大括号）
    depth = 0
    ei = si
    while ei < len(lines):
        depth += lines[ei].count('{') - lines[ei].count('}')
        if depth <= 0 and ei > si:
            break
        ei += 1
    print('初始化块终点 L%d（共 %d 行）' % (ei + 1, ei - si + 1))

    NEW_BLOCK = '''      /* ═══ 🔴 S536 初始化 Override：**按 ignore_action 分类重申** ═══
         ## 真根因（实测，决定性）
         ```
         mingji_2/ParamBox（ignore_action:true, start_value=1）
           ① 初始 v=1  ✅（S461 写过一次）
           ② 播 touch_idle1 后 v=**0**  ❌
           wdvErr: none   ← 不是 _writeDefaults 干的
         ⇒ 真因：ParamBox 的 curve_nature **23 组全 const（常值 0）**
           曲线层**每帧**写 0，而 S461 只在**第一次 stateApply** put 一次
           ⇒ 那一次写入被后续每帧曲线盖掉
         ```
         ## 正确分类（真源 ship_l2d.json 的行字段）
         ```
         · ignore_action === true  ⇒ **动作不该动它** ⇒ 每帧重申初值（压过曲线）
         · kind === "drag" / 有 state_sets ⇒ 动作/拖拽会改它 ⇒ 只初始化一次
         ```
         ## 为什么 P_STATE(30) 够
         ```
         P_STATE = "明确表态"，本来就该压过曲线（曲线是"默认表现"）
         ⇒ 只需**每帧**表态，而不是只表态一次
         ``` */
      try{
        const _rows=(typeof window.__l2Rows==='function')? window.__l2Rows() : null;
        if(_rows && _rows.length){
          /* ① 一次性：收集两类参数 */
          if(!_initOvDone[sk.key]){
            _initOvDone[sk.key]=1;
            let _n=0, _nHold=0;
            for(const _r of _rows){
              const _m=Number(_r.mode), _sv=Number(_r.start_value);
              const _pid=String(_r.parameter||_r.param||'');
              if(!(_m===1 && isFinite(_sv) && _sv!==0 && _pid)) continue;
              const _ignoreAct=!!_r.ignore_action;
              try{ _initOvParams.add(String(_pid)); }catch(e){}
              if(_ignoreAct){
                /* 每帧重申（不记 _initOvDone，交给下面的每帧分支） */
                _initOvHold.add(String(_pid), _sv);
                _nHold++;
              }else{
                paramExec.put(_pid, _sv, P_STATE);
                _n++;
              }
            }
            try{ window.__l2InitOverrideN=_n+_nHold;
                 window.__l2InitOverrideModel=sk.key;
                 window.__l2InitOvHoldN=_nHold; }catch(e){}
          }
          /* ② 每帧重申：ignore_action 的参数（压过 const 曲线） */
          if(_initOvHold.size){
            _initOvHold.forEach((sv,pid)=>{ paramExec.put(pid, sv, P_STATE); });
            try{ window.__l2InitOvHoldTicks=(window.__l2InitOvHoldTicks||0)+1; }catch(e){}
          }
        }
      }catch(e){ try{ window.__l2InitOverrideErr=String(e).slice(0,140); }catch(e2){} }'''

    lines[si:ei + 1] = NEW_BLOCK.split('\n')

    # 加 _initOvHold（Map）定义（放在 _initOvParams 旁边）
    for i, l in enumerate(lines):
        if 'const _initOvParams=new Set();' in l:
            lines.insert(i + 1,
                         '    /* S536 ignore_action 类参数的初值（每帧重申用） */\n'
                         '    const _initOvHold=new Map();')
            print('加 _initOvHold')
            break

    out = nl.join(lines)
    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(out)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())