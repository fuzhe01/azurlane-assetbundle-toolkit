# -*- coding: utf-8 -*-
"""patch_v2_freeze_order.py — 修正冻结顺序：先停 ticker，再设帧。

实测证据（`.diag/gate/v2_f1.json` vs `v2_f2.json` 跨会话比对）：
```
complete: ✅ 一致
effect:   🔴 d393 0.25→1（差 53 个）
home:     🔴 7 个
idle:     🔴 13 个
```
⇒ 同一个动作组有时一致有时不一致 ⇒ **非确定性**，不是系统性错误。

根因：当前顺序是「设 `_stateTimeSeconds` → 停 ticker → update」，
但**设值之后、停 ticker 之前，页面 ticker 仍在跑**，可能又推进/复写了时间，
甚至在同一帧内调用了 motion update，把参数算成另一帧的样子。

正确顺序必须是：
  ① 停 ticker（冻结时钟）
  ② 关非确定性层（呼吸/眨眼/视线/物理）
  ③ 设 `_stateTimeSeconds` 到精确目标
  ④ core.update()（用设好的时间求值一次）
  ⑤ 读快照
"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = os.path.join(ROOT, "scripts", "diag", "gate_v2_baseline.py")

# 旧的误序块（设帧 → freeze）
OLD = '''            time.sleep(0.45)          # 等动作入场（只影响是否已 startMotion）
            target = self.wait_ms / 1000
            self.ev("""(()=>{
              const a=l2State&&l2State.app;
              const im=a.stage.children[0].internalModel;
              const mm=im.motionManager;
              const qm=mm.queueManager||null;
              const arr=(qm&&(qm._motions||qm.motions))||[];
              const e=arr[0]||null;
              if(!e) return {err:'no entry'};
              const st=e._startTimeSeconds;
              if(typeof st!=='number') return {err:'no start'};
              try{ e._stateTimeSeconds = st + %s; }catch(x){}
              return {ok:true, start:st, target:%s};
            })()""" % (target, target))
            time.sleep(0.1)
'''

NEW = '''            time.sleep(0.45)          # 等动作入场（只影响是否已 startMotion）
        else:
            time.sleep(2.2)

        # ① 先停 ticker（冻结时钟）——必须在设帧**之前**，否则 ticker 会继续推进时间
        fz = self.ev(FREEZE_JS)
        time.sleep(0.12)

        # ② 设精确帧（此时 ticker 已停，值不会被覆盖）
        target = self.wait_ms / 1000
        self.ev("""(()=>{
          const a=l2State&&l2State.app;
          const im=a.stage.children[0].internalModel;
          const mm=im.motionManager;
          const qm=mm.queueManager||null;
          const arr=(qm&&(qm._motions||qm.motions))||[];
          const e=arr[0]||null;
          if(!e) return {err:'no entry'};
          const st=e._startTimeSeconds;
          if(typeof st!=='number') return {err:'no start'};
          try{ e._stateTimeSeconds = st + %s; }catch(x){}
          return {ok:true, start:st, target:%s};
        })()""" % (target, target))
        time.sleep(0.1)

        # ③ 用设好的时间求值一次，然后读快照
'''

def main():
    with open(P, encoding="utf-8") as f:
        s = f.read()
    if OLD not in s:
        print("!! 找不到旧块（可能已打过补丁）")
        # 打印当前该区域帮助定位
        i = s.find('        # 只播一次')
        j = s.find('        fz = self.ev(FREEZE_JS)')
        print(f"  区间 [{i}, {j})")
        print(s[i:j][:900])
        return 1
    s = s.replace(OLD, NEW, 1)
    # 删掉原来后面的那行 fz（因为现在提前了）
    old_tail = '        fz = self.ev(FREEZE_JS)\n        time.sleep(0.18)'
    if old_tail in s:
        s = s.replace(old_tail, '        time.sleep(0.18)', 1)
    with open(P, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)
    import ast
    ast.parse(s)
    print("✅ 已改为「先停 ticker → 关层 → 设帧 → update」")
    return 0


if __name__ == "__main__":
    sys.exit(main())