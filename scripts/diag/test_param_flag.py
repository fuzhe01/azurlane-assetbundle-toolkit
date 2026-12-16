# -*- coding: utf-8 -*-
"""方案①单测：l2d_param_flag.js 的 8 分支判定（node 直接跑模块，不依赖浏览器）。

真源依据 docs/LIVE2D_MECHANISM_SPEC.md §1.16 / §1.20：
  flag=true  的 type: 2 / 8 / 7 / 10 / 13 / 14 / 15（+5 动态）
  flag=false 的 type: 1/3/4/6/9/11/12/16/nil，以及拖动态无 offset 早退
8 个分支覆盖：
  1 拖动态有 offset        → true
  2 拖动态无 offset 早退   → false
  3 type=2 点击恒 true     → true
  4 type=5 不在播          → true
  5 type=5 在播不在名单    → true
  6 type=5 在播命中名单    → false + detachCom
  7 type 白名单(8/7/10/13/14/15) → true
  8 其余/nil              → false
另测 writesParam / isWriterAction（方案②③共用判定）。
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / "gallery_src" / "l2d_param_flag.js"

# node 侧：加载模块 -> 跑全部断言 -> 输出 JSON 结果
NODE_SCRIPT = r"""
const assert = require('assert');
const M = require(process.argv[1]);
const out = [];
function t(name, fn) {
  try { fn(); out.push({name, ok:true}); }
  catch(e){ out.push({name, ok:false, err:String(e && e.message || e)}); }
}
const F = M.computeParameterUpdateFlag;

t('1 拖动态有offset -> true', () => assert.strictEqual(F({dragging:true, hasOffset:true}).flag, true));
t('2 拖动态无offset早退 -> false', () => {
  assert.strictEqual(F({dragging:true, hasOffset:false}).flag, false);
  assert.strictEqual(F({dragging:true, hasOffset:false}).reason, 'drag_no_offset_early_return');
});
t('3 type2点击恒true', () => {
  assert.strictEqual(F({type:2, playing:true, playingAction:'main_3', removeComList:['main_3']}).flag, true);
});
t('4 type5不在播 -> true', () => assert.strictEqual(F({type:5, playing:false}).flag, true));
t('5 type5在播不在名单 -> true', () => {
  assert.strictEqual(F({type:5, playing:true, playingAction:'touch_idle1', removeComList:['main_3']}).flag, true);
});
t('6 type5命中名单 -> false + detachCom', () => {
  const r = F({type:5, playing:true, playingAction:'main_3', removeComList:['main_3']});
  assert.strictEqual(r.flag, false);
  assert.strictEqual(r.detachCom, true);
});
t('7 type白名单全true', () => {
  for (const tp of [8,7,10,13,14,15]) assert.strictEqual(F({type:tp}).flag, true, 'type'+tp);
});
t('8 其余+nil全false', () => {
  for (const tp of [1,3,4,6,9,11,12,16]) assert.strictEqual(F({type:tp}).flag, false, 'type'+tp);
  assert.strictEqual(F({type:null}).flag, false);
  assert.strictEqual(F({}).flag, false);
});

// writesParam（方案③白名单）
t('writesParam type白名单', () => {
  for (const tp of [2,8,7,10,13,14,15,5]) assert.strictEqual(M.writesParam({type:tp}), true, 'w'+tp);
  for (const tp of [3,4,6,9,11,12]) assert.strictEqual(M.writesParam({type:tp}), false, 'w'+tp);
});
t('writesParam 数据回退', () => {
  assert.strictEqual(M.writesParam({origin:'motion_curve'}), true);
  assert.strictEqual(M.writesParam({endValues:{touch_drag8:1.0}}), true);
  assert.strictEqual(M.writesParam({writtenBy:['touch_drag7']}), true);
  assert.strictEqual(M.writesParam({}), false);
});
t('isWriterAction', () => {
  assert.strictEqual(M.isWriterAction({touch_drag7:1, touch_drag8:1}, 'touch_drag8'), true);
  assert.strictEqual(M.isWriterAction({touch_drag7:1}, 'main_3'), false);
  assert.strictEqual(M.isWriterAction(null, 'touch_drag7'), false);
});

console.log(JSON.stringify(out));
"""


def main():
    if not MOD.exists():
        print(f"FAIL 模块不存在: {MOD}")
        return 2
    p = subprocess.run(
        ["node", "-e", NODE_SCRIPT, str(MOD)],
        capture_output=True, text=True, encoding="utf-8",
    )
    if p.returncode != 0:
        print("FAIL node 退出码", p.returncode)
        print(p.stderr[:4000])
        return 1
    try:
        results = json.loads(p.stdout.strip())
    except Exception as e:
        print("FAIL 无法解析 node 输出:", e)
        print(p.stdout[:2000])
        return 1
    bad = [r for r in results if not r["ok"]]
    for r in results:
        flag = "PASS" if r["ok"] else "FAIL"
        print(f"[{flag}] {r['name'] if 'name' in r else r['name']}" if 'name' in r else f"[{flag}]", end="")
        if not r["ok"]:
            print(" <-", r.get("err", ""))
        else:
            print()
    print(f"\n合计 {len(results)} 项，失败 {len(bad)} 项")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
