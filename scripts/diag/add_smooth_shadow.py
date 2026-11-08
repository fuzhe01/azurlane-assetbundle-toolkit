#!/usr/bin/env python3
"""S713 平滑影子层**第 1 步**：只计算不生效（按审核纠正的算法）。

## 审核纠正的算法（我原方案错了）
```
❌ 我原方案：「每帧用 CustomSmoothValue 从当前值向目标值平滑」（指数逼近）
✅ 真源（`live2dextend.lua:156-164` 逐字）：
     slot3 = min(max((slot3 or 0) + (slot4 or Time.deltaTime), 0), slot2)
     return slot0 + (slot1 - slot0) * slot3 / slot2, slot3
   ⇒ **从固定起点向目标线性插值**（用累计时间）
   ⇒ 在 T 时刻**精确到达**，且与帧率无关
```

## 另外三条我漏的（审核指出）
```
① **两套时长**：推进用 `smooth`，回弹用 `smoothRevert`（L285）
② **`parameterSmooth` 是「已用时间」累加器，setTargetValue 时清零**（L574）
③ **起点 = 旧目标**（不是当前渲染值）⇒ **会产生跳变，这是真源行为**
```

## 数据侧已确认（S711）
```
smooth 单位 = **毫秒**（中位数 100；100 出现 2222 次；revert 同域已取证为毫秒）
⇒ 用时 /1000 转秒，与 dt 匹配

**同一参数多行且 smooth 不同 = 48 个**（touch_drag1 有 12 个值 10~3000）
⇒ **必须按行配置，不能按参数** ⇒ 白名单键用 param 但时长取自**行**
   （本步从 `KEY2ROWS_CACHE[sk.key]` 按 param 匹配取该行的 smooth）
```

## 本步（第1步）只做
```
· 实现线性插值算法
· 对**白名单**参数额外算一份平滑值 ⇒ 写 `window.__l2SmoothShadow`
· **仍然写原值到 core**（不改行为）
· 白名单默认**关闭**（`window.__l2SmoothCfg={on:false}`）
⇒ 验收：跑 WF-16 必须仍 18/19（证明影子不影响行为）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


STATE = '''
      /* ═══ 🔴 S713 平滑影子层 · 第1步（只计算不生效）═══
         ## 算法（审核纠正后，真源 `live2dextend.lua:156-164` 逐字）
         ```
         slot3 = min(max((slot3 or 0) + (slot4 or Time.deltaTime), 0), slot2)
         return slot0 + (slot1 - slot0) * slot3 / slot2, slot3
         ```
         ⇒ **从固定起点向目标线性插值**（累计时间），不是"每帧向目标逼近"
         ⇒ 在 T 时刻**精确到达**；与帧率无关（用真实经过时间）

         ## 数据（S711 实测）
         ```
         smooth 单位 = **毫秒**（中位数 100；100 出现 2222 次）
         同一参数多行且 smooth 不同 = 48 个 ⇒ 时长按**行**取，不按参数
         ```

         ## 本步范围
         ```
         · 只计算 ⇒ 写 __l2SmoothShadow（供离线对照真源公式）
         · **仍写原值到 core**（第3步才切换）
         · 默认关闭（__l2SmoothCfg.on=false）
         ``` */
      const _smSt=Object.create(null);      /* param → {start,target,dur,elapsed} */
      let _smLastT=0;
      const _smAllow=(pid)=>{ try{
        const c=window.__l2SmoothCfg;
        if(!c || !c.on) return false;
        if(c.all) return true;
        return !!(c.params && Object.prototype.hasOwnProperty.call(c.params,pid));
      }catch(e){ return false; } };
      const _smDurOf=(pid)=>{ try{
        const rows=(KEY2ROWS_CACHE&&KEY2ROWS_CACHE[sk.key])||[];
        for(const r of rows){
          if(String(r.param||'')===String(pid)) return +r.smooth||0;
        }
      }catch(e){} return 0; };
      const _smReset=()=>{ for(const k in _smSt) delete _smSt[k]; _smLastT=0; };
      try{
        window.__l2SmoothShadow={};
        window.__l2SmoothReset=_smReset;
        window.__l2SmoothCfg=window.__l2SmoothCfg||{on:false};
      }catch(e){}

'''

DT_LINE = '''
        /* S713 每帧一次的时间基准（与帧率解耦：用**真实经过时间**） */
        const __smNow=performance.now();
        const __smDt=_smLastT? Math.max(0,__smNow-_smLastT):0;
        _smLastT=__smNow;
'''

SHADOW = '''
            /* ═══ S713 影子：算一份平滑值，**不改变写入值** ═══ */
            if(_smAllow(pid)){
              const _dur=_smDurOf(pid);
              if(_dur>0){
                let _cur=null;
                try{
                  const _ix=(core.getParameterIndex?core.getParameterIndex(pid):-1);
                  if(_ix>=0) _cur=+core.getParameterValueByIndex(_ix);
                }catch(e){}
                let _st=_smSt[pid];
                if(!_st){
                  _st={start:(_cur===null?v:_cur), target:v, dur:_dur, elapsed:0};
                  _smSt[pid]=_st;
                }else if(_st.target!==v){
                  /* 真源 setTargetValue（`live2ddrag.lua:574-576`）：
                     起点 = **旧目标**（不是当前渲染值）⇒ 会产生跳变，这是真源行为 */
                  _st.start=_st.target; _st.target=v; _st.dur=_dur; _st.elapsed=0;
                }
                _st.elapsed=Math.min(_st.elapsed+__smDt, _st.dur);
                const _k=(_st.dur>0)? (_st.elapsed/_st.dur) : 1;
                const _sv=_st.start+(_st.target-_st.start)*_k;
                try{
                  if(!window.__l2SmoothShadow) window.__l2SmoothShadow={};
                  window.__l2SmoothShadow[pid]={val:_sv, start:_st.start,
                    target:_st.target, dur:_st.dur, elapsed:_st.elapsed,
                    k:_k, dt:__smDt, t:__smNow};
                }catch(e){}
              }
            }
'''


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S713' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    # ① 状态定义：插在 `const _delay=Object.create(null);` 之后
    anchor = "      const _delay=Object.create(null);   /* param → {until} */\n"
    if anchor not in t:
        print('FAIL: _delay 锚点未找到')
        return 1
    t = t.replace(anchor, anchor + STATE.lstrip('\n'), 1)

    # ② 每帧时间：插在 commit 开头
    a2 = "      const commit=(core)=>{\n        lastSnap=snap();"
    a2b = "      const commit=(core)=>{\n"
    if a2 in t:
        t = t.replace(a2, "      const commit=(core)=>{" + DT_LINE + "        lastSnap=snap();", 1)
    elif a2b in t:
        t = t.replace(a2b, "      const commit=(core)=>{" + DT_LINE, 1)
    else:
        print('FAIL: commit 锚点未找到')
        return 1

    # ③ 影子计算：插在 `core.setParameterValueById(pid, v);` 之前
    a3 = "            core.setParameterValueById(pid, v);\n"
    idx = t.find(a3)
    if idx < 0:
        print('FAIL: setParameterValueById 锚点未找到')
        return 1
    t = t[:idx] + SHADOW.lstrip('\n') + t[idx:]

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())