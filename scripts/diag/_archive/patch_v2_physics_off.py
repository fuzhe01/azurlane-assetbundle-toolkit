# -*- coding: utf-8 -*-
"""patch_v2_physics_off.py — 给 gate_v2_baseline 的 FREEZE_JS 加物理关闭。"""
import ast
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
P = os.path.join(ROOT, "scripts", "diag", "gate_v2_baseline.py")


def main():
    with open(P, encoding="utf-8") as f:
        s = f.read()

    anchor = """  try{ if(im.focusController&&!im.focusController.__off){
    im.focusController.__off=im.focusController.update;
    im.focusController.update=function(){}; info.focusOff=true; } }catch(e){}
  return info;
})()\"\"\""""

    add = """  try{ if(im.focusController&&!im.focusController.__off){
    im.focusController.__off=im.focusController.update;
    im.focusController.update=function(){}; info.focusOff=true; } }catch(e){}
  /* 🔴 物理：实测跨会话残留 2~16 个 drawable 的千分位差异
     （d105 0.48→0.481、d547 0.208→0.202），全部落在物理驱动的 Part
     （Part45/47/123/146/173）。物理是阻尼系统，有累积状态 ⇒ 必须关。 */
  try{ if(im.physics&&!im.physics.__off){
    im.physics.__off=im.physics.evaluate; im.physics.evaluate=function(){};
    info.physicsOff=true; } }catch(e){}
  return info;
})()\"\"\""""

    if anchor not in s:
        print("!! 锚点未命中。当前 FREEZE_JS 尾部：")
        i = s.find("FREEZE_JS =")
        j = s.find("SNAP_JS =")
        print(s[i:j][-400:])
        return 1

    s = s.replace(anchor, add, 1)
    with open(P, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)
    ast.parse(s)
    print("✅ 已给 FREEZE_JS 加入物理关闭，ast 校验通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())