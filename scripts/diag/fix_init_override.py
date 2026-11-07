#!/usr/bin/env python3
"""S461 实现「初始化 Override」：补上真源 live2d.lua:496-527 的缺口。

## 缺陷（独立核实，非采信）
```
mode=1 且 start_value != 0 : **4 行**，全部 revert=-1
  id=19904114  qiershazhi_2  touch_drag7   start_value=1
  id=30229154  mingji_2      ParamBox      start_value=1
  id=30311701  gaoxiong_7    Touch_drag9   start_value=2
  id=39904208  wuqi_3        touch_drag7   start_value=180
⇒ 前端唯一用 start_value 的是 l2dRevertStart，而它 L8020 要求 `rv > 0`
⇒ **这 4 行的 start_value 从未被应用**（参数停在 moc3 默认值）
```

## 真源语义（审核定位到 live2d.lua:85-89 + :496-527）
```lua
uv3 = { Override, Additive, Multiply }
for slot5, slot6 in ipairs(slot0.live2dData.shipL2dId) do      -- 初始化循环
  slot0.liveCom:AddParameterValue(name, start_value, uv3[mode])
end
⇒ 模型初始化时对每条 drag 执行**一次** Blend(start_value)
```

## 数据前提（为什么只实现 Override）
```
mode=2（Additive）195 行 start_value **全为 0** ⇒ x+0 = x ⇒ 与 Override 逐位相同
mode=3（Multiply）**0 行**
⇒ 只实现 Override；数据若变由 verify_blend_equivalence.py 报失效
```

## 为什么用 P_BASE(10) + 只写一次
```
这 4 个参数的曲线全是 const（仅 gaoxiong_7/Touch_drag9 在 idle3 有一个 anim）
⇒ 三分门「const ⇒ pin 赢」⇒ 最低优先级 P_BASE 即可压住，且不抢上层
⇒ anim 组（idle3）会让路 ⇒ 与真源「初始化一次后交给曲线」一致
真源是初始化时执行一次 ⇒ 用 sk.key 去重；进 paramExec 后进快照 ⇒ 之后保住
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

# ① 去重表定义（放在 stateApply 定义之前）
DEDUP = [
    '    /* S461 初始化 Override 的去重表（每模型只执行一次，对齐真源"初始化时一次"） */',
    '    const _initOvDone=Object.create(null);',
    '',
]
ANCHOR_DEDUP = '    const stateApply=()=>{'

# ② 初始化块（插在 stateApply 内、_unify 块之后、动作状态判断之前）
INIT_BLOCK = '''      /* ═══ 🔴 2026-11-07（S461）**初始化 Override** —— 补真源 live2d.lua:496-527 的缺口 ═══
         ## 真源语义
         ```lua
         uv3 = { Override, Additive, Multiply }
         for slot5, slot6 in ipairs(slot0.live2dData.shipL2dId) do
           slot0.liveCom:AddParameterValue(parameterName, startValue, uv3[mode])
         end
         ```
         ⇒ 模型初始化时对每条 drag 执行**一次** `Blend(start_value)`

         ## 缺陷（本轮独立核实）
         ```
         mode=1 且 start_value != 0 : **4 行**（revert 全为 -1）
           qiershazhi_2/touch_drag7 = 1
           mingji_2/ParamBox        = 1
           gaoxiong_7/Touch_drag9   = 2
           wuqi_3/touch_drag7       = 180
         前端唯一用 start_value 的是 `l2dRevertStart`，而它要求 `revert > 0`
         ⇒ **这 4 行的 start_value 从未被应用**（参数停在 moc3 默认值）
         ```

         ## 数据前提（为什么只实现 Override）
         ```
         mode=2（Additive）195 行 start_value **全部为 0** ⇒ x+0 = x ⇒ 与 Override 逐位相同
         mode=3（Multiply）**0 行**
         ```
         ⇒ 只实现 Override。若数据出现非 0 的 mode=2，
           `scripts/diag/verify_blend_equivalence.py` 会报失效。

         ## 为什么用 P_BASE(10) 且只写一次
         ```
         这 4 个参数的曲线**全是 const**（仅 gaoxiong_7/Touch_drag9 在 idle3 有一个 anim）
         ⇒ 三分门「const ⇒ pin 赢」⇒ 最低优先级即可压住，且不抢上层
         ⇒ anim 组会让路 ⇒ 与真源"初始化一次后交给曲线"一致
         真源是初始化时执行一次 ⇒ 用 sk.key 去重；进 paramExec 后进快照 ⇒ 之后保住
         ```
         ⚠️ 项目规则「写参数前若该参数可能被装扮 pin 管必须先撤 pin」：
            实测这 4 个参数**都不被 actionStatePins 管**（`check_pin_managed.py`），
            故此处无需撤 pin；但保留注释以备将来。 */
      if(!_initOvDone[sk.key]){
        _initOvDone[sk.key]=1;
        try{
          const _rows=(typeof window.__l2Rows==='function')? window.__l2Rows() : null;
          let _n=0;
          for(const _r of (_rows||[])){
            const _m=Number(_r.mode);
            const _sv=Number(_r.start_value);
            const _pid=String(_r.parameter||_r.param||'');
            if(_m===1 && isFinite(_sv) && _sv!==0 && _pid){
              paramExec.put(_pid, _sv, P_BASE);
              _n++;
            }
          }
          if(_n){
            try{ window.__l2InitOverrideN=_n;
                 window.__l2InitOverrideModel=sk.key; }catch(e){}
          }
        }catch(e){ try{ window.__l2InitOverrideErr=String(e).slice(0,140); }catch(e2){} }
      }
'''

ANCHOR_INIT = '      const cg0=mm.state&&mm.state.currentGroup;'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S461' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'

    # ① 去重表
    if ANCHOR_DEDUP not in text:
        print('FAIL: stateApply anchor not found')
        return 1
    text = text.replace(ANCHOR_DEDUP,
                        '\n'.join(DEDUP).replace('\n', nl) + ANCHOR_DEDUP, 1)

    # ② 初始化块
    if ANCHOR_INIT not in text:
        print('FAIL: cg0 anchor not found')
        return 1
    text = text.replace(ANCHOR_INIT,
                        INIT_BLOCK.replace('\n', nl) + ANCHOR_INIT, 1)

    if md5(P) != before:
        print('FAIL: file changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())