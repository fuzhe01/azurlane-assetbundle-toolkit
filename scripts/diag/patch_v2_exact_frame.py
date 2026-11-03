# -*- coding: utf-8 -*-
"""patch_v2_exact_frame.py — 把 gate_v2_baseline 的轮询改成精确设帧。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = os.path.join(ROOT, "scripts", "diag", "gate_v2_baseline.py")

NEW_BLOCK = '''        # 只播一次（不先播 idle —— 减少一次 startMotion）
        # 🔴 2026-11-04 关键修正（基线不可复现的最终原因）：
        #   初版「轮询到执行时间 ≥ 1.7s 就冻结」 ⇒ 实测 ct=2 vs 2.017
        #   ⇒ 差 0.017s ≈ 1 帧 @60fps ⇒ 动作曲线值全不同 ⇒ 一切都不一致。
        #   **修法：直接设 `_stateTimeSeconds = _startTimeSeconds + 目标`**，
        #   把帧位置精确锚定到同一时间点，再冻结。
        #   真源依据（vendor + 页面 `_timingOf`）：
        #     elapsed = _stateTimeSeconds - _startTimeSeconds
        if self.group != "idle":
            self.ev("(()=>{ try{ window.__l2play&&window.__l2play(%s); }catch(e){} return true; })()"
                    % json.dumps(self.group))
            time.sleep(0.45)          # 等动作入场（只影响是否已 startMotion）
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
        else:
            time.sleep(2.2)

'''

def main():
    with open(P, encoding="utf-8") as f:
        s = f.read()
    i = s.find('        # 只播一次')
    j = s.find('        fz = self.ev(FREEZE_JS)')
    if i < 0 or j < 0:
        print("!! 找不到替换区间")
        return 1
    print(f"替换区间 [{i}, {j})，原长 {j-i} 字符")
    s = s[:i] + NEW_BLOCK + s[j:]
    with open(P, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)
    import ast
    ast.parse(s)
    print("✅ 已替换并用 ast 校验通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())