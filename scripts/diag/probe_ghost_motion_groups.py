# -*- coding: utf-8 -*-
"""probe_ghost_motion_groups.py — 列出本模型的动作组，并标出哪些组会真正改变画面。

## 为什么要这一步
`probe_ghost_rect_grid.py` 逐档写 `touch_drag28` 实测：7 档画面**几乎完全不变**
（col 0.039~0.042、row 0.261~0.264、亮度极差 113~117 恒定）⇒ 这个参数在当前页面状态下
不驱动可见画面。所以「部分动作播放时出现缩小版角色矩形」不可能靠它找出来。

必须先拿到「动作组清单」，再逐个播、逐帧裁画布量画面，才能找到出现矩形的那一帧。

## 三路取清单（互相印证）
```
A  model3.json 的 Motions 组名（页面已加载 ⇒ 从 __l2ModelRef 拿不到路径，改从 core 拿组状态）
B  window.__l2ActionListState / __l2ActionListIdx 的返回值（页面自己的动作表）
C  motionManager.definitions 的键（vendor 内部结构）
```
本探针只报告，不判定。

用法：py -3 scripts/diag/probe_ghost_motion_groups.py
"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

import ghost_lab as GL  # noqa: E402

JS = r"""JSON.stringify((function(){try{
  var out={};
  var m=window.__l2ModelRef(), im=m.internalModel;
  /* C: definitions */
  try{ var mm=im.motionManager; var defs=mm.definitions||{};
       out.defGroups = Object.keys(defs);
       out.defCounts = {}; out.defGroups.forEach(function(g){ out.defCounts[g]=(defs[g]||[]).length; });
  }catch(e){ out.defErr=String(e); }
  /* A: current group / playing */
  try{ out.curGroup = mm.state&&mm.state.currentGroup; out.curGroup2 = mm.currentGroup; }catch(e){}
  /* B: 页面动作表出口 */
  ['__l2ActionListState','__l2ActionListIdx','__l2ActionMapInfo','__l2AutoPlayLog'].forEach(function(n){
    try{ out[n] = (typeof window[n]==='function')? window[n]() : (typeof window[n]); }catch(e){ out[n]='ERR '+e; }
  });
  /* COSTUME_DRAG 行（分屏线配置） */
  try{ out.splitDbg = window.__l2SplitDbg? window.__l2SplitDbg(300): 'no'; }catch(e){ out.splitDbg='ERR '+e; }
  return out;
}catch(e){return {err:String(e)}}})())"""


def main():
    ship = sys.argv[1] if len(sys.argv) > 1 else 'feiteliekaer_4'
    pg = GL.open_ship(ship, tag='gmot')
    try:
        d = json.loads(pg.ev(JS) or '{}')
        print(json.dumps(d, ensure_ascii=False, indent=1)[:7000])
        names = GL.drawable_names(pg)
        print('\ndrawableCount =', len(names))
        # 打印 g19 提到的两个名字的索引，方便对照（名字≠索引）
        for want in ('ArtMesh26', 'ArtMesh0'):
            hit = [i for i, n in names if n == want]
            print('  %s -> idx %s' % (want, hit))
    finally:
        pg.close()


if __name__ == '__main__':
    main()
