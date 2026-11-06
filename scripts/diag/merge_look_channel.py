#!/usr/bin/env python3
"""§318 阶段 2 第二步：视线跟随**合并成单通道**，用 `?lookviape=1` 做 A/B。

## 现状（本次实测确认的真缺陷）
```
两处代码做同一件事，**每次跟随写两遍 core**：
  L4643  app.ticker 回调内：core.setParameterValueById(it.param,v) + 手写 core._savedParameters[ix]=v
  L4693  beforeModelUpdate 内：同上（另一份拷贝）
⇒ 记账钩子实测：视线两次各占 11 次采样（共 22），而 commit 也只有 11
⇒ 注释自己写着「两处都写是刻意的（项目既有教训：单一写入点会被别的写者抢）」
   ⇒ 这是「因为不信任写入点所以重复写」——多写者文化的典型
```

## 更要紧的冲突
```
视线写：ParamAngleX/Y / ParamBodyAngleX/Y / ParamEyeBallX/Y
呼吸层也写：ParamAngleX/Y / ParamBodyAngleX/Y
⇒ **交集 4 个参数**（`find_param_overlap.py` 实测）
⇒ 两条通道之间无统一调度 ⇒ 谁后写谁赢
```

## 本改动（A/B 两路，默认保持原行为）
```
默认（不加参数）      = 原行为（两处直写 + 手写存档）
?lookviape=1         = 合并成 paramExec.put(pid, v, P_LOOK=15)，
                        不再手写 _savedParameters（由 commit 统一进快照）
```

## 为什么 P_LOOK=15
```
现有层级：P_COSTUME=40 > P_STATE=30 > P_REL=26 > P_REVERT=25 > P_SMOOTH=20 > P_BASE=10
视线是「引擎级自动行为」，应压过呼吸（P_BASE=10），但被玩家操作（装扮/状态）压过
⇒ P_LOOK = 15
```

## 为什么必须走 window 出口
```
`paramExec` 定义在 L~7000，而本段在 L4600 附近 ⇒ **TDZ**
⇒ 必须用 `window.__l2ParamExecPut`（L7840 注册，已在 diag_exits 里确认为 fn）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

MARKER = "    app.ticker.add(()=>{\r\n      try{\r\n        const g=gyroTable(); if(!g) return;"

HELPER = """    /* ═══ 🔴 2026-11-06（§318）视线跟随**单通道分派器** ═══
       ## 为什么需要它（实测确认的真缺陷）
       ```
       两处代码做同一件事、**每次跟随写两遍 core**：
         L4643  app.ticker 内：直写 + 手写 core._savedParameters[ix]
         L4693  beforeModelUpdate 内：同上（另一份拷贝）
       记账钩子实测：视线两处各占 11 次采样（共 22），而 paramExec.commit 也只有 11
       ```
       ## 更严重的：与呼吸层写同一批参数
       ```
       视线 ∩ 呼吸 = ParamAngleX/Y / ParamBodyAngleX/Y（4 个）
       ⇒ 两条通道之间无统一调度 ⇒ 谁后写谁赢（顺序取决于 ticker 优先级，从未被证明）
       ```
       ## A/B 开关
       ```
       默认            = 原行为（两处直写 + 手写存档）
       ?lookviape=1    = 合并成 paramExec.put(pid, v, P_LOOK=15)，
                         不再手写 _savedParameters（由 commit 统一进快照）
       ```
       ## 为什么 P_LOOK=15
       ```
       P_COSTUME 40 > P_STATE 30 > P_REL 26 > P_REVERT 25 > P_SMOOTH 20 > P_BASE 10
       视线是引擎级自动行为：应压过呼吸(10)，但被玩家操作(装扮/状态)压过
       ```
       ## 为什么走 window 出口
       ```
       paramExec 定义在 L~7000，本段在 L4600 附近 ⇒ TDZ
       ⇒ 用 window.__l2ParamExecPut（L7840 注册，diag_exits 已确认是 fn）
       ```
       ⚠️ 出口缺失时**退回直写 + 手写存档**（不能因为开关就静默不写）。 */
    const _lookViaPE=/[?&]lookviape=1/.test(location.search);
    const _lookWrite=(core,pid,v)=>{
      if(_lookViaPE && typeof window.__l2ParamExecPut==='function'){
        try{ window.__l2ParamExecPut(pid, v, 15); return; }catch(e){}
      }
      try{ core.setParameterValueById(pid, v); }catch(e){}
      try{
        const ix=core.getParameterIndex(pid);
        if(ix>=0 && core._savedParameters && ix<core._savedParameters.length){
          core._savedParameters[ix]=v;
          window.__l2LookSavedWrites=(window.__l2LookSavedWrites||0)+1;
        }
      }catch(e){}
    };
    try{ window.__l2LookViaPE=()=>_lookViaPE; }catch(e){}
"""

NEW_TICKER = """    app.ticker.add(()=>{\r\n      try{\r\n        const g=gyroTable(); if(!g) return;"""


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '_lookWrite' in text:
        print('⊘ 分派器已存在')
        return 0
    if MARKER not in text:
        print('✗ 找不到 ticker 锚点')
        return 1

    text = text.replace(MARKER, HELPER + MARKER, 1)

    # 替换 L4643 那处（ticker 分支）：直写 + 手写存档 → _lookWrite
    OLD1 = ("          core.setParameterValueById(it.param, v);\r\n"
            "          /* 🔴 2026-11-03：**必须同时写存档值 `_savedParameters`**。")
    if OLD1 not in text:
        print('✗ 找不到 ticker 分支直写')
        return 1
    # 只替换直写那一行，保留后面注释与手写存档（由 _lookWrite 内部处理）
    # 但为了不重复写存档，需要整段替换到 catch 结束
    i1 = text.find(OLD1)
    # 找该块结束：连续 try{...}catch(e){} 之后
    END1 = "          }catch(e){}\r\n        }\r\n      }catch(e){ if(window.__l2LookErr"
    j1 = text.find(END1, i1)
    if j1 < 0:
        print('✗ 找不到 ticker 分支结束')
        return 1
    block1 = text[i1:j1 + len("          }catch(e){}")]
    new1 = "          _lookWrite(core, it.param, v);   /* §318：单通道分派（A/B 由 ?lookviape=1 切） */"
    text = text[:i1] + new1 + text[i1 + len(block1):]

    # 替换 L4693 那处（beforeModelUpdate 分支）
    OLD2 = ("              core.setParameterValueById(it.param, v);\r\n"
            "              try{\r\n"
            "                const ix=core.getParameterIndex(it.param);\r\n"
            "                if(ix>=0 && core._savedParameters && ix<core._savedParameters.length){\r\n"
            "                  core._savedParameters[ix]=v;\r\n"
            "                }\r\n"
            "              }catch(e){}\r\n")
    if OLD2 not in text:
        print('✗ 找不到 beforeModelUpdate 分支直写')
        return 1
    NEW2 = "              _lookWrite(core, it.param, v);   /* §318：单通道分派 */\r\n"
    text = text.replace(OLD2, NEW2, 1)

    if md5(P) != before:
        print('✗ 写前文件变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已改  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())