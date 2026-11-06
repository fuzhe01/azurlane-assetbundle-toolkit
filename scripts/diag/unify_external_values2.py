#!/usr/bin/env python3
"""§319 治本（CRLF 版）：外部值源改成提供值，由 stateApply 统一入队。

⚠️ 本文件的行尾一律 CRLF —— `gallery_src/index.html` 是 CRLF，混用会导致锚点匹配失败。
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\r\n'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def crlf(lines):
    return N.join(lines)


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_lookVals' in text:
        print('⊘ 已存在')
        return 0

    steps = []

    # ── A：口型 ticker 之前插入值表 + 开关 ──
    A_OLD = crlf(["    /* ---------- 口型写入（2026-11-03）----------"])
    A_NEW = crlf([
        "    /* ═══ 🔴 2026-11-06（§319）**外部值源（治本）** ═══",
        "       ## 目标",
        "       ```",
        "       把「口型 / 视线 / 反应」这三个每帧自动值源，从「直接写 core」改成「只提供值」，",
        "       由 `stateApply` 在 `afterMotionUpdate` 里统一入队，再由 `paramExec.commit` **唯一写 core**。",
        "       ⇒ 这才是「消除多写者」；§317 的闸门只是「登记 + 拦新增」（治标）。",
        "       ```",
        "       ## 开关（先 A/B，通过才改默认）",
        "       ```",
        "       默认      = 原行为（三个值源直写 core）",
        "       ?unify=1  = 治本路径",
        "       ```",
        "       ## ⚠️ TDZ：不能用 P_* 常量",
        "       ```",
        "       P_COSTUME 等定义在 L~7300，本段在 L~4444 ⇒ 引用会抛 ReferenceError",
        "       ⇒ 这里用**字面量**，与 P_* 同一套层级：",
        "          P_COSTUME 40 > P_STATE 30 > P_REL 26 > P_REVERT 25 > P_SMOOTH 20",
        "          > **P_MOUTH 18** > **P_REACT 16** > **P_LOOK 15** > P_BASE 10",
        "       ``` */",
        "    const _unify=/[?&]unify=1/.test(location.search);",
        "    const _lookVals=Object.create(null);    /* 视线：pid → v */",
        "    const _reactVals=Object.create(null);   /* 反应：pid → v */",
        "    let _mouthV=0;                          /* 口型：单一值，写两个参数名 */",
        "    try{ window.__l2Unify=()=>_unify; window.__l2ExtVals=()=>({look:_lookVals,react:_reactVals,mouth:_mouthV}); }catch(e){}",
        "",
        "    /* ---------- 口型写入（2026-11-03）----------",
    ])
    steps.append(('A 值表', A_OLD, A_NEW))

    # ── B：口型 ticker 分派 ──
    B_OLD = crlf([
        "        const v=Math.max(0,Math.min(1,_vMouth));",
        "        try{ core.setParameterValueById('ParamMouthOpenY', v); }catch(e){}",
        "        try{ core.setParameterValueById('ParamMouthOpen', v); }catch(e){}",
    ])
    B_NEW = crlf([
        "        const v=Math.max(0,Math.min(1,_vMouth));",
        "        /* §319：治本路径只提供值，由 stateApply 统一入队（P_MOUTH=18） */",
        "        if(_unify){ _mouthV=v; }",
        "        else{",
        "          try{ core.setParameterValueById('ParamMouthOpenY', v); }catch(e){}",
        "          try{ core.setParameterValueById('ParamMouthOpen', v); }catch(e){}",
        "        }",
    ])
    steps.append(('B 口型', B_OLD, B_NEW))

    # ── C：视线 ticker（§318 的分派） ──
    C_OLD = crlf(["          _lookWrite(core, it.param, v);   /* §318：单通道分派（A/B 由 ?lookviape=1 切） */"])
    C_NEW = crlf([
        "          /* §319：治本路径只提供值（两处都写表 ⇒ 同一 pid 后写覆盖先写，等价于原「两处都写、后者赢」） */",
        "          if(_unify){ _lookVals[it.param]=v; }",
        "          else{ _lookWrite(core, it.param, v); }",
    ])
    steps.append(('C 视线ticker', C_OLD, C_NEW))

    # ── D：视线 beforeModelUpdate ──
    D_OLD = crlf(["              _lookWrite(core, it.param, v);   /* §318：单通道分派 */"])
    D_NEW = crlf(["              if(_unify){ _lookVals[it.param]=v; } else { _lookWrite(core, it.param, v); }"])
    steps.append(('D 视线bmu', D_OLD, D_NEW))

    # ── E：反应 ──
    E_OLD = crlf(["          try{ core2.setParameterValueById(it.param, v); }catch(e){}"])
    E_NEW = crlf([
        "          if(_unify){ _reactVals[it.param]=v; }",
        "          else{ try{ core2.setParameterValueById(it.param, v); }catch(e){} }",
    ])
    steps.append(('E 反应', E_OLD, E_NEW))

    # ── F：stateApply 开头 flush ──
    F_OLD = crlf([
        "    const stateApply=()=>{",
        "      const cg0=mm.state&&mm.state.currentGroup;",
    ])
    F_NEW = crlf([
        "    const stateApply=()=>{",
        "      /* ═══ 🔴 2026-11-06（§319）外部值源 flush —— 治本的关键一步 ═══",
        "         ## 为什么必须在这里（而不是在各值源自己写）",
        "         ```",
        "         各值源时机分散：口型→app.ticker / 视线→app.ticker+beforeModelUpdate / 反应→app.ticker",
        "         而 paramExec 的 commit 在**本事件**（afterMotionUpdate）",
        "         ⇒ 值源若在 commit 之后再入队，值会**晚一帧**（§318 实测：幅度 25.21→8.403）",
        "         ⇒ 所以它们只能「提供值」，由这里统一入队 ⇒ 同一帧、同一入口",
        "         ```",
        "         ## 优先级（与 P_* 同一套层级）",
        "         ```",
        "         P_COSTUME 40 > P_STATE 30 > P_REL 26 > P_REVERT 25 > P_SMOOTH 20",
        "         > P_MOUTH 18 > P_REACT 16 > P_LOOK 15 > P_BASE 10",
        "         ```",
        "         ## react 活跃时视线必须让路（沿用原判据）",
        "         ```",
        "         原实现：`if(__l2ReactActive().length) return;` 本帧跳过视线写入",
        "         ⇒ 这里等价：react 活跃 ⇒ 清空 _lookVals，否则旧值会盖过反应",
        "         ```",
        "         ⚠️ 出口缺失时静默跳过，不能中断 stateApply。 */",
        "      if(_unify){",
        "        try{",
        "          let _reactOn=false;",
        "          try{ _reactOn=!!(window.__l2ReactActive&&window.__l2ReactActive().length); }catch(e){}",
        "          if(_reactOn){",
        "            for(const k in _lookVals) delete _lookVals[k];",
        "          }else{",
        "            for(const k in _lookVals) paramExec.put(k, _lookVals[k], 15);",
        "          }",
        "          for(const k in _reactVals) paramExec.put(k, _reactVals[k], 16);",
        "          paramExec.put('ParamMouthOpenY', _mouthV, 18);",
        "          paramExec.put('ParamMouthOpen', _mouthV, 18);",
        "        }catch(e){ try{ window.__l2UnifyErr=String(e).slice(0,120); }catch(e2){} }",
        "      }",
        "      const cg0=mm.state&&mm.state.currentGroup;",
    ])
    steps.append(('F flush', F_OLD, F_NEW))

    # 逐个应用（全部先校验存在，避免半改）
    for name, old, new in steps:
        if old not in text:
            print(f'✗ {name}: 锚点不存在（中止，未写盘）')
            return 1
        if text.count(old) != 1:
            print(f'✗ {name}: 锚点出现 {text.count(old)} 次（中止）')
            return 1

    for name, old, new in steps:
        text = text.replace(old, new, 1)
        print(f'  ✅ {name}')

    if md5(P) != before:
        print('✗ 写前文件变了（并发改写）')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 全部应用  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())