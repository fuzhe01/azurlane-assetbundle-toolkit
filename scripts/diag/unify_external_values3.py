#!/usr/bin/env python3
"""§319b 治本（真正的）：把视线的**计算**也搬进 `stateApply`，不只搬入队。

## 上一版为什么失败（§319 实测 8.403 仍不变）
```
我在 stateApply（afterMotionUpdate）里 flush `_lookVals`
但 `_lookVals` 是在 **beforeModelUpdate 和 app.ticker 里填的**
⇒ 顺序：afterMotionUpdate(flush) → … → beforeModelUpdate(填表)
⇒ **flush 用的永远是上一帧的值** ⇒ 还是晚一帧
```

## 本版做法
```
① 抽出**纯计算**函数 `_lookValsNow()` / `_gyroValsNow()`（不写 core，只返回值表）
② stateApply 开头：算 + 立即 put（同一帧、同一时刻）
③ ticker 保留但只在 `!__unify` 时直写（保留原路径 + 保留 UI 指示器）
```

## 判据（合格线）
```
`?unify=1` 下 ParamAngleX 幅度 ≈ 默认模式（差 <20%）
§318/§319a 的失败形态是 25.21 → 8.403（只剩 1/3）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
N = '\r\n'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_lookValsNow' in text:
        print('⊘ 已存在')
        return 0

    steps = []

    # ── A：在 _lookWrite 定义之后插入两个纯计算函数 ──
    A_OLD = N.join([
        "    try{ window.__l2LookViaPE=()=>_lookViaPE; }catch(e){}",
        "    app.ticker.add(()=>{",
        "      try{",
        "        const g=gyroTable(); if(!g) return;",
    ])
    A_NEW = N.join([
        "    try{ window.__l2LookViaPE=()=>_lookViaPE; }catch(e){}",
        "    /* ═══ 🔴 2026-11-06（§319b）**纯计算函数**：只返回值表，不写 core ═══",
        "       ## 为什么必须抽出来（上一版失败的教训）",
        "       ```",
        "       上一版只在 stateApply 里 flush `_lookVals`，但表是在 beforeModelUpdate 里填的",
        "       ⇒ 顺序：afterMotionUpdate(flush) → … → beforeModelUpdate(填表)",
        "       ⇒ **flush 用的永远是上一帧的值** ⇒ 实测仍 8.403（晚一帧）",
        "       ⇒ 治本必须把「计算」也搬到同一时刻，不能只搬「入队」",
        "       ```",
        "       ## 为什么可以搬（不依赖帧内时序）",
        "       ```",
        "       视线值只依赖 `eyeT`（鼠标位置，DOM 事件里更新）与 look 表（模型元数据）",
        "       gyro 值只依赖 `eyeT` 与 gyro 表",
        "       ⇒ 都是纯函数，放在任何时刻算都一样 ⇒ 搬到 stateApply 里算没有副作用",
        "       ``` */",
        "    const _lookValsNow=()=>{",
        "      const out=Object.create(null);",
        "      try{",
        "        const tab=(window.__l2LookTableNow?window.__l2LookTableNow():LOOK_DEFAULT);",
        "        for(let i=0;i<tab.length;i++){",
        "          const it=tab[i]; if(!it||!it.param) continue;",
        "          const raw=(it.axis==='Y') ? -eyeT.y : eyeT.x;",
        "          const f=(typeof it.factor==='number'&&it.factor>0)?it.factor:1;",
        "          const rg=(window.__l2LookRange?window.__l2LookRange(it.param,f):[-f,f]);",
        "          let v=raw*f;",
        "          if(v<rg[0]) v=rg[0]; else if(v>rg[1]) v=rg[1];",
        "          out[it.param]=v;",
        "        }",
        "      }catch(e){}",
        "      return out;",
        "    };",
        "    const _gyroValsNow=()=>{",
        "      const out=Object.create(null);",
        "      try{",
        "        const g=gyroTable(); if(!g) return out;",
        "        for(let i=0;i<g.length;i++){",
        "          const it=g[i]; if(!it||!it.param) continue;",
        "          const rg=(Array.isArray(it.range)&&it.range.length===2)?it.range:[-1,1];",
        "          const ax=it.axis||'XY';",
        "          let n;",
        "          if(ax==='X') n=eyeT.x;",
        "          else if(ax==='Y') n=-eyeT.y;",
        "          else n=(Math.abs(eyeT.x)>Math.abs(eyeT.y))?eyeT.x:(-eyeT.y);",
        "          const mid=(rg[0]+rg[1])/2, half=(rg[1]-rg[0])/2;",
        "          out[it.param]=mid+n*half;",
        "        }",
        "      }catch(e){}",
        "      return out;",
        "    };",
        "    try{ window.__l2LookValsNow=_lookValsNow; window.__l2GyroValsNow=_gyroValsNow; }catch(e){}",
        "    app.ticker.add(()=>{",
        "      try{",
        "        const g=gyroTable(); if(!g) return;",
    ])
    steps.append(('A 纯计算函数', A_OLD, A_NEW))

    # ── B：gyro ticker 分派 ──
    B_OLD = N.join([
        "          const mid=(rg[0]+rg[1])/2, half=(rg[1]-rg[0])/2;",
        "          core.setParameterValueById(it.param, mid+n*half);",
        "        }",
    ])
    B_NEW = N.join([
        "          const mid=(rg[0]+rg[1])/2, half=(rg[1]-rg[0])/2;",
        "          /* §319b：治本路径由 stateApply 统一入队（P_GYRO=14） */",
        "          if(_unify){ _gyroVals[it.param]=mid+n*half; }",
        "          else{ core.setParameterValueById(it.param, mid+n*half); }",
        "        }",
    ])
    steps.append(('B gyro分派', B_OLD, B_NEW))

    # ── C：视线 ticker 分派（改成存表，治本路径下不再算/写） ──
    C_OLD = N.join([
        "        const tab=(window.__l2LookTableNow?window.__l2LookTableNow():LOOK_DEFAULT);",
        "        for(let i=0;i<tab.length;i++){",
        "          const it=tab[i]; if(!it||!it.param) continue;",
        "          const raw=(it.axis==='Y') ? -eyeT.y : eyeT.x;",
        "          const f=(typeof it.factor==='number'&&it.factor>0)?it.factor:1;",
        "          const rg=(window.__l2LookRange?window.__l2LookRange(it.param,f):[-f,f]);",
        "          let v=raw*f;",
        "          if(v<rg[0]) v=rg[0]; else if(v>rg[1]) v=rg[1];",
        "          /* §319：治本路径只提供值（两处都写表 ⇒ 同一 pid 后写覆盖先写，等价于原「两处都写、后者赢」） */",
        "          if(_unify){ _lookVals[it.param]=v; }",
        "          else{ _lookWrite(core, it.param, v); }",
        "        }",
    ])
    C_NEW = N.join([
        "        /* §319b：治本路径下**本 ticker 不再算/写视线** —— 由 stateApply 统一算 + 入队",
        "           （因为本 ticker 在 afterMotionUpdate 之后跑，写表会晚一帧；详见 _lookValsNow 注释） */",
        "        if(!_unify){",
        "          const tab=(window.__l2LookTableNow?window.__l2LookTableNow():LOOK_DEFAULT);",
        "          for(let i=0;i<tab.length;i++){",
        "            const it=tab[i]; if(!it||!it.param) continue;",
        "            const raw=(it.axis==='Y') ? -eyeT.y : eyeT.x;",
        "            const f=(typeof it.factor==='number'&&it.factor>0)?it.factor:1;",
        "            const rg=(window.__l2LookRange?window.__l2LookRange(it.param,f):[-f,f]);",
        "            let v=raw*f;",
        "            if(v<rg[0]) v=rg[0]; else if(v>rg[1]) v=rg[1];",
        "            _lookWrite(core, it.param, v);",
        "          }",
        "        }",
    ])
    steps.append(('C 视线ticker', C_OLD, C_NEW))

    # ── D：stateApply 的 flush 改成「算 + put」 ──
    D_OLD = N.join([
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
    ])
    D_NEW = N.join([
        "      if(_unify){",
        "        try{",
        "          let _reactOn=false;",
        "          try{ _reactOn=!!(window.__l2ReactActive&&window.__l2ReactActive().length); }catch(e){}",
        "          /* ★ 视线：**在这里现算**（不能读 ticker 填的表，那会晚一帧） */",
        "          if(!_reactOn && !window.__l2Paused){",
        "            const lv=_lookValsNow();",
        "            for(const k in lv) paramExec.put(k, lv[k], 15);",
        "          }",
        "          /* ★ gyro：同理现算（P_GYRO=14，低于视线） */",
        "          const gv=_gyroValsNow();",
        "          for(const k in gv) paramExec.put(k, gv[k], 14);",
        "          /* ★ 反应：ticker 里填的表（它本来就是每帧自算，且 react 由点击触发） */",
        "          for(const k in _reactVals) paramExec.put(k, _reactVals[k], 16);",
        "          /* ★ 口型 */",
        "          paramExec.put('ParamMouthOpenY', _mouthV, 18);",
        "          paramExec.put('ParamMouthOpen', _mouthV, 18);",
        "        }catch(e){ try{ window.__l2UnifyErr=String(e).slice(0,120); }catch(e2){} }",
        "      }",
    ])
    steps.append(('D stateApply', D_OLD, D_NEW))

    # ── E：加 _gyroVals 表 ──
    E_OLD = N.join(["    const _reactVals=Object.create(null);   /* 反应：pid → v */"])
    E_NEW = N.join([
        "    const _reactVals=Object.create(null);   /* 反应：pid → v */",
        "    const _gyroVals=Object.create(null);    /* gyro：pid → v（治本路径下由 stateApply 现算，此表仅兼容） */",
    ])
    steps.append(('E gyro表', E_OLD, E_NEW))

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
        print('✗ 写前文件变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 全部应用  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())