#!/usr/bin/env python3
"""阶段 2 第一步（零风险）：给 `core.setParameterValueById` 装**记账钩子**。

## 为什么不直接收编（今天的教训）
```
17 处直写点分布在：ticker 每帧 / 事件回调 / 面板滑块 / 拖拽收尾 / 诊断开关
若直接改成「入队 → 下一帧 commit」⇒ **行为会延迟一帧**
⇒ 可能引入一批新缺陷（今天已经因为「想当然」犯过 7 次错）

⇒ 先记账：只数「谁在什么时候写了多少次」，不改任何行为
⇒ 有了数据，才知道哪些是「真冲突」、哪些是「各管各的时段、根本不冲突」
```

## 实现（`?census` 开关注入，正常模式零开销）
```
· 用 URL 参数 `?census=1` 启用
· 包装 core.setParameterValueById，记录调用栈的第 2 帧（调用者）
· 只累加计数，不改行为、不改返回值
· 出口 window.__l2WriteCensus() 读结果
```

## 判据（必须能自证）
```
① 启用后必须能看到「paramExec.commit」出现在清单里
   （它是唯一合法写入口，必须在）⇒ 证明钩子真的拦得到
② 总计数必须与 __l2CommitTotal 量级一致（差太多说明漏拦）
③ 未启用时必须零开销（不装钩子）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

# 锚点：core 创建后、第一次使用前。找 `const core=` 那行
ANCHOR = "      const L2M=PIXI.live2d.Live2DModel;"

INJECT = """      const L2M=PIXI.live2d.Live2DModel;
      /* 🔴 2026-11-06（§317）**写者记账钩子**（阶段 2 第一步，零风险）
         ## 为什么只记账不改行为
         ```
         17 处直写 core 的点分布在 ticker/事件/面板/拖拽收尾/诊断开关
         若直接收编成「入队 → 下一帧 commit」⇒ **行为延迟一帧** ⇒ 会引入新缺陷
         ⇒ 先数「谁在什么时候写」 ⇒ 有数据再决定收编哪些
         ```
         ## 启用方式（正常模式零开销）
         ```
         index.html?ship=ougen_8&census=1
         ```
         ## 判据
         ```
         ① 清单里必须出现 `paramExec.commit` 的调用点（唯一合法入口）
         ② 总计数与 __l2CommitTotal 同量级（差太多 = 漏拦）
         ③ 未启用时不装钩子（零开销）
         ``` */
      if(/[?&]census=1/.test(location.search)){
        try{
          const _census=window.__l2WriteCensus={byCaller:{}, total:0, byParam:{}};
          const _origSet=core.setParameterValueById.bind(core);
          core.setParameterValueById=(pid,v)=>{
            try{
              _census.total++;
              _census.byParam[pid]=(_census.byParam[pid]||0)+1;
              /* 调用栈第 2 帧 = 直接调用者。每 20 次采一次，避免每帧 new Error 的开销 */
              if((_census.total % 20)===1){
                const st=(new Error()).stack||'';
                const lines=st.split('\\n');
                let key='?';
                for(let i=2;i<lines.length;i++){
                  const l=lines[i].trim();
                  if(l.indexOf('setParameterValueById')>=0) continue;
                  key=l.replace(/\\s+/g,' ').slice(0,110);
                  break;
                }
                _census.byCaller[key]=(_census.byCaller[key]||0)+1;
              }
            }catch(e){}
            return _origSet(pid,v);
          };
          window.__l2WriteCensusRead=()=>{
            const o=_census;
            const top=Object.entries(o.byCaller).sort((a,b)=>b[1]-a[1]).slice(0,30);
            const tp=Object.entries(o.byParam).sort((a,b)=>b[1]-a[1]).slice(0,20);
            return {total:o.total, topCallers:top, topParams:tp};
          };
        }catch(e){ try{ window.__l2WriteCensusErr=String(e).slice(0,120); }catch(_){} }
      }"""


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if '__l2WriteCensus' in text:
        print('⊘ 已存在')
        return 0
    if ANCHOR not in text:
        print('✗ 找不到锚点')
        return 1
    if text.count(ANCHOR) != 1:
        print(f'✗ 锚点出现 {text.count(ANCHOR)} 次')
        return 1
    if md5(P) != before:
        print('✗ 写前文件变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text.replace(ANCHOR, INJECT, 1))
    print(f'✅ 已注入  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())