#!/usr/bin/env python3
"""S490 按审核补三条加固（当前 headClick 已 5/5 通过，但判据仍有可失败性缺口）。

## 审核指出的三条缺口（我逐条核实并采纳）
```
🔴 漏2（最严重）装扮支没有阴性对照
   现状：装扮支条件是 `if(S0.costume)`；若 `__costumeHitV` 恒为 null
        ⇒ 装扮支永不执行 ⇒ **装扮侧仍无法失败**
        （这正是"误用 __l2CostumeAreaOf 导致恒 null"那个坑的同型残留）
   ⇒ 加：显式断言某个**已知样本**必须命中装扮（aersasi_3 ⇒ ParamNeckZ）
     若它变 null ⇒ 判红（说明几何/出口坏了）

⚠️ 漏1 ④档位判据：合法集合不唯一
   审核查了 `costumeTarget`（L6104-6120）：
     目标 = `hi` 或 `offV`，而 offV = (dv>mn && dv<hi) ? dv : mn
   ⇒ 合法档位 = {hi, offV}，**不是** {lo, hi}
   ⇒ 正确判据：断言"切到了另一端"，比"落在集合里"更严

⚠️ 漏3 ③「动作区没播」太宽
   现状：`S1.inIdle`（单次采样）
   ⇒ 任何结算后都会回 idle ⇒ 太宽
   ⇒ 改：点击后短窗口内**连续 3 次**采样都 ∈ idle（间隔 ≥150ms）
     中途出现动作组 ⇒ 判红（说明两边都播了）
```

## 本脚本改动
```
① 加 `EXPECT` 表：`{model: expectedCostumeId}`，夹具里显式声明
   —— aersasi_3 ⇒ 'ParamNeckZ'；其余 ⇒ None
② 装扮支 ④ 改为"切到另一端"判据（读 mn/hi/dv 现场算 offV）
③ 装扮支 ③ 改为连续 3 次采样
④ 动作支加 `costumeNull` 显式断言（已有，保留）
```
"""
import hashlib
import io
import os
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'
NODE = (r'C:\Users\liuyangdang\.dsh\dsh-runtimes\dsh-next-primary-runtime'
        r'\dependencies\node\bin\node.exe')
Q3 = chr(34) * 3


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def node_check(js, tag):
    tmp = os.path.join(r'D:\azurlane-assetbundle-toolkit', '.diag',
                       'chk_%s_%d.js' % (tag, os.getpid()))
    io.open(tmp, 'w', encoding='utf-8', newline='\n').write(js)
    r = subprocess.run([NODE, '--check', tmp], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=90,
                       creationflags=0x08000000)
    try:
        os.remove(tmp)
    except OSError:
        pass
    return r.returncode == 0, (r.stderr or '').strip()


# ① 决策表：显式声明每个夹具的期望装扮命中（阴性对照的数据源）
EXPECT_BLOCK = '''  /* ═══ S490 夹具期望表（审核「漏2」：让装扮支本身可失败）═══
     ## 为什么必须显式声明
     ```
     装扮支的条件是 `if(S0.costume)`；若 `__costumeHitV` 恒为 null
     （几何未构建 / pickGeo 返回空 / 出口改名）⇒ 装扮支永不执行
     ⇒ **装扮侧仍然无法失败**（这正是"误用出口导致恒 null"的同型残留）
     ⇒ 只有把"某个样本必须命中装扮"写成断言，装扮支才真正可失败
     ```
     ## 表
     ```
     aersasi_3 ⇒ 'ParamNeckZ'（取证 S481：costumeHit={id:'ParamNeckZ',label:'项圈'}）
     其余 4 个 ⇒ null（阴性对照：该点不该命中装扮）
     ``` */
  const EXPECT_COSTUME={aersasi_3:'ParamNeckZ'};
  const expectCostume=(Object.prototype.hasOwnProperty.call(EXPECT_COSTUME,key))
      ? EXPECT_COSTUME[key] : null;
'''

OLD_ASSERT = """    if(S0.missing){
      out.headClick.mode='BROKEN';
      out.headClick.ok=false;
      out.headClick.note='missing outlet: '+S0.missing;
    } else if(S0.costume){
      const a1=!!S0.inIdle;
      const a2=(S0.costumeVal!==null && S1.costumeVal!==null)
               ? (S1.costumeVal!==S0.costumeVal) : false;
      const a3=!!S1.inIdle;
      out.headClick.mode='costume-priority';
      out.headClick.assert={startIdle:a1,paramChanged:a2,actionAreaSilent:a3};
      out.headClick.ok=a1&&a2&&a3;
    } else {
      out.headClick.mode='action-area';
      out.headClick.assert={costumeNull:true,playedInCand:candG.includes(played)};
      out.headClick.ok=candG.length? candG.includes(played) : false;
    }"""

NEW_ASSERT = """    /* ═══ S490 判据（按审核三条加固）═══ */
    /* 前置断言：出口必须可用（缺 ⇒ FAIL 且报出口名，不静默降级） */
    if(S0.missing){
      out.headClick.mode='BROKEN';
      out.headClick.ok=false;
      out.headClick.note='missing outlet: '+S0.missing;
    } else if(expectCostume){
      /* ── 装扮支（该样本必须命中装扮 ⇒ 让本支可失败）── */
      const gotCostume=S0.costume;
      const aExp=(gotCostume===expectCostume);
      const a1=!!S0.inIdle;
      const a2=(S0.costumeVal!==null && S1.costumeVal!==null)
               ? (S1.costumeVal!==S0.costumeVal) : false;
      /* ④ 改「切到另一端」：offV=(dv>mn && dv<hi)?dv:mn（与 costumeTarget 同判据）
         合法档位 = {hi, offV}，**不是** {lo, hi} */
      let a4=false, mnV=null, hiV=null, dvV=null, offV=null;
      try{
        const c2=window.__l2CoreRef();
        const ix2=c2.getParameterIndex(S0.costume);
        if(ix2>=0){
          mnV=+c2.getParameterMinimumValue(ix2);
          hiV=+c2.getParameterMaximumValue(ix2);
          dvV=+c2.getParameterDefaultValue(ix2);
          offV=(dvV>mnV && dvV<hiV)? dvV : mnV;
          a4=((Math.abs(S1.costumeVal-hiV)<0.01 && Math.abs(S0.costumeVal-offV)<0.01) ||
              (Math.abs(S1.costumeVal-offV)<0.01 && Math.abs(S0.costumeVal-hiV)<0.01));
        }
      }catch(e){}
      /* ③ 窗口判定：点击后连续 3 次采样都必须在 idle（防"两边都播"）*/
      const win=[];
      for(let w=0;w<3;w++){ await t(180);
        const mm3=(window.__l2ModelRef().internalModel.motionManager);
        const c3=String((mm3&&mm3.state&&mm3.state.currentGroup)||'');
        const id3=(window.__l2IdleSet()||[]).map(String);
        win.push({g:c3, inIdle:id3.indexOf(c3)>=0});
      }
      const a3=win.every(x=>x.inIdle);
      out.headClick.mode='costume-priority';
      out.headClick.expectCostume=expectCostume;
      out.headClick.gotCostume=gotCostume;
      out.headClick.range={mn:mnV, hi:hiV, dv:dvV, off:offV};
      out.headClick.window=win;
      out.headClick.assert={costumeAsExpected:aExp, startIdle:a1,
        paramChanged:a2, cutToOtherEnd:a4, actionAreaSilentWindow:a3};
      out.headClick.ok=aExp&&a1&&a2&&a4&&a3;
    } else {
      /* ── 动作支（阴性对照：该点不该命中装扮）── */
      const aExp=(S0.costume===null);
      out.headClick.mode='action-area';
      out.headClick.expectCostume=null;
      out.headClick.gotCostume=S0.costume;
      out.headClick.assert={costumeNull:aExp, playedInCand:candG.includes(played)};
      out.headClick.ok=aExp&&(candG.length? candG.includes(played) : false);
    }"""


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S490' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    n = 0

    # ① 插 EXPECT 表（放在 `const hi=core.getDrawableIndex` 之前）
    anchor = '  const hi=core.getDrawableIndex((im.settings.hitAreas||[])[0]?.Id);'
    if anchor in text.replace('\r\n', '\n'):
        text = text.replace(anchor.replace('\n', nl),
                            EXPECT_BLOCK.replace('\n', nl) + anchor, 1)
        n += 1
    else:
        print('WARN: hi anchor not found')

    # ② 替换判据
    if OLD_ASSERT in text.replace('\r\n', '\n'):
        text = text.replace(OLD_ASSERT.replace('\n', nl),
                            NEW_ASSERT.replace('\n', nl), 1)
        n += 1
    else:
        print('FAIL: assert block anchor not found')
        return 1

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK patched %d point(s)' % n)

    # ③ 立即用 node 验语法（提取 `JS = r"""` 到结束）
    lines = text.split(nl)
    a = b = None
    for i, l in enumerate(lines):
        if 'JS = r' in l and Q3 in l:
            a = i
            break
    for j in range((a or 0) + 1, len(lines)):
        if Q3 in lines[j]:
            b = j
            break
    if a is not None and b is not None:
        js = lines[a].split(Q3, 1)[1] + '\n' + '\n'.join(lines[a + 1:b])
        ok, err = node_check(js, 's490')
        print('node --check: %s' % ('✅ 合法' if ok else '❌'))
        if not ok:
            print(err[:600])
            return 3
    return 0


if __name__ == '__main__':
    sys.exit(main())