#!/usr/bin/env python3
"""§319 治本：把三个「外部值源」改成**提供值**，由 `stateApply` 统一入队 → `commit` 唯一写 core。

## 为什么这是治本而 §317 的闸门不是
```
§317/§318 的闸门 = 登记制（多写者还在，只是拦住新增）  ⇒ 治标
本改动       = 消除多写者（口型/视线/反应 不再直接写 core，只提供值）⇒ 治本
```

## 目标架构（真源 pull 的等价物）
```
afterMotionUpdate（唯一写入时刻）
  ① flush 外部值源：视线 → P_LOOK / 反应 → P_REACT / 口型 → P_MOUTH
  ② stateApply 原有逻辑（装扮 pin / state_sets / relation / smooth…）
  ③ paramExec.commit ← **唯一写 core 点**
```

## 开关（先 A/B，验证通过才改默认 —— 今天的教训）
```
默认       = 原行为（三个值源直写 core）
?unify=1   = 治本路径（值源只提供值，stateApply 统一入队）
```

## ⚠️ TDZ 约束（本项目已踩 8 次）
```
`P_COSTUME` 等常量定义在 L7300，而口型 ticker 在 L4444
⇒ **不能引用那些常量**，所以本段用**字面量 + 注释**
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
    if '_lookVals' in text:
        print('⊘ 已存在')
        return 0

    # ── A：在口型 ticker 之前插入「值表 + 开关」 ──
    A_ANCHOR = ("    /* ---------- 口型写入（2026-11-03）----------")
    A_NEW = """    /* ═══ 🔴 2026-11-06（§319）**外部值源（治本）** ═══
       ## 目标
       ```
       把「口型 / 视线 / 反应」这三个每帧自动值源，从「直接写 core」
       改成「只提供值」，由 `stateApply` 在 `afterMotionUpdate` 里统一入队，
       再由 `paramExec.commit` **唯一写 core**。
       ⇒ 这才是「消除多写者」，§317 的闸门只是「登记 + 拦新增」（治标）
       ```
       ## 开关（先 A/B，通过才改默认）
       ```
       默认      = 原行为（三个值源直写 core）
       ?unify=1  = 治本路径
       ```
       ## ⚠️ TDZ：不能用 P_* 常量
       ```
       P_COSTUME 等定义在 L~7300，本段在 L~4444 ⇒ 引用会抛 ReferenceError
       ⇒ 这里用**字面量**，并与 P_* 保持同一套层级：
          P_COSTUME 40 > P_STATE 30 > P_REL 26 > P_REVERT 25 > P_SMOOTH 20
          > **P_MOUTH 18** > **P_REACT 16** > **P_LOOK 15** > P_BASE 10
       ``` */
    const _unify=/[?&]unify=1/.test(location.search);
    const _lookVals=Object.create(null);    /* 视线：pid → v */
    const _reactVals=Object.create(null);   /* 反应：pid → v */
    let _mouthV=0;                          /* 口型：单一值，写两个参数名 */
    try{ window.__l2Unify=()=>_unify; window.__l2ExtVals=()=>({look:_lookVals,react:_reactVals,mouth:_mouthV}); }catch(e){}

    /* ---------- 口型写入（2026-11-03）----------"""

    if A_ANCHOR not in text:
        print('✗ 找不到口型锚点')
        return 1
    text = text.replace(A_ANCHOR, A_NEW, 1)

    # ── B：口型 ticker 的分派 ──
    B_OLD = """        const v=Math.max(0,Math.min(1,_vMouth));
        try{ core.setParameterValueById('ParamMouthOpenY', v); }catch(e){}
        try{ core.setParameterValueById('ParamMouthOpen', v); }catch(e){}"""
    B_NEW = """        const v=Math.max(0,Math.min(1,_vMouth));
        /* §319：治本路径只提供值，由 stateApply 统一入队（P_MOUTH=18） */
        if(_unify){ _mouthV=v; }
        else{
          try{ core.setParameterValueById('ParamMouthOpenY', v); }catch(e){}
          try{ core.setParameterValueById('ParamMouthOpen', v); }catch(e){}
        }"""
    if B_OLD not in text:
        print('✗ 找不到口型写入块')
        return 1
    text = text.replace(B_OLD, B_NEW, 1)

    # ── C：视线两处 → 提供值 ──
    C1_OLD = "          _lookWrite(core, it.param, v);   /* §318：单通道分派（A/B 由 ?lookviape=1 切） */"
    C1_NEW = ("          /* §319：治本路径只提供值（视线 ticker 与 beforeModelUpdate 两处都写表，\r\n"
              "             表是 Object.create(null) ⇒ 同一 pid 后写覆盖先写，等价于原「两处都写、后者赢」） */\r\n"
              "          if(_unify){ _lookVals[it.param]=v; }\r\n"
              "          else{ _lookWrite(core, it.param, v); }")
    if C1_OLD not in text:
        print('✗ 找不到视线 ticker 分派')
        return 1
    text = text.replace(C1_OLD, C1_NEW, 1)

    C2_OLD = "              _lookWrite(core, it.param, v);   /* §318：单通道分派 */"
    C2_NEW = "              if(_unify){ _lookVals[it.param]=v; } else { _lookWrite(core, it.param, v); }"
    if C2_OLD not in text:
        print('✗ 找不到视线 beforeModelUpdate 分派')
        return 1
    text = text.replace(C2_OLD, C2_NEW, 1)

    # ── D：反应 → 提供值 ──
    D_OLD = "          try{ core2.setParameterValueById(it.param, v); }catch(e){}"
    D_NEW = ("          if(_unify){ _reactVals[it.param]=v; }\r\n"
             "          else{ try{ core2.setParameterValueById(it.param, v); }catch(e){} }")
    if D_OLD not in text:
        print('✗ 找不到反应写入')
        return 1
    text = text.replace(D_OLD, D_NEW, 1)

    # ── E：stateApply 开头 flush ──
    E_ANCHOR = "    const stateApply=()=>{\r\n      const cg0=mm.state&&mm.state.currentGroup;"
    E_NEW = """    const stateApply=()=>{
      /* ═══ 🔴 2026-11-06（§319）外部值源 flush —— 治本的关键一步 ═══
         ## 为什么必须在这里（而不是在各值源自己写）
         ```
         各值源（口型/视线/反应）的调用时机分散：
           口型 → app.ticker（独立 rAF）
           视线 → app.ticker + beforeModelUpdate
           反应 → app.ticker
         而 paramExec 的 commit 在**本事件**（afterMotionUpdate）
         ⇒ 若值源在 commit 之后再入队，值会**晚一帧**（§318 实测：幅度 25.21→8.403）
         ⇒ 所以它们只能「提供值」，由这里统一入队 ⇒ 同一帧、同一入口
         ```
         ## 优先级（与 P_* 同一套层级）
         ```
         P_COSTUME 40 > P_STATE 30 > P_REL 26 > P_REVERT 25 > P_SMOOTH 20
         > P_MOUTH 18 > P_REACT 16 > P_LOOK 15 > P_BASE 10
         ```
         ## react 活跃时视线必须让路（沿用 §318 之前的判据）
         ```
         原实现：`if(__l2ReactActive().length) return;` 本帧跳过视线写入
         ⇒ 这里等价处理：react 活跃 ⇒ 清空 _lookVals，否则旧值会盖过反应
         ```
         ⚠️ 出口缺失（paramExec 未就绪）时静默跳过，不能因此中断 stateApply。 */
      if(_unify){
        try{
          let _reactOn=false;
          try{ _reactOn=!!(window.__l2ReactActive&&window.__l2ReactActive().length); }catch(e){}
          if(_reactOn){
            for(const k in _lookVals) delete _lookVals[k];
          }else{
            for(const k in _lookVals) paramExec.put(k, _lookVals[k], 15);
          }
          for(const k in _reactVals) paramExec.put(k, _reactVals[k], 16);
          paramExec.put('ParamMouthOpenY', _mouthV, 18);
          paramExec.put('ParamMouthOpen', _mouthV, 18);
        }catch(e){ try{ window.__l2UnifyErr=String(e).slice(0,120); }catch(e2){} }
      }
      const cg0=mm.state&&mm.state.currentGroup;"""
    if E_ANCHOR not in text:
        print('✗ 找不到 stateApply 锚点')
        return 1
    text = text.replace(E_ANCHOR, E_NEW, 1)

    if md5(P) != before:
        print('✗ 写前文件变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已改  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())