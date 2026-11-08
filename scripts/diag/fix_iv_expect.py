#!/usr/bin/env python3
"""S730 更新 headClick 的期望（S661 单链修复后，aersasi_3 的期望已过期）。

## 决定性（S729 实测 + 真源核对）
```
aersasi_3 headClick 现状：
  paramChanged: **true**（S728 漂移判据生效 ✅）
  cutToOtherEnd: false
  pill = 「部位 TouchHead → touch_head」   ← 产品播了 touch_head
  真源核对：aersasi_3 里 **没有** TouchHead 行，也**没有** ParamNeckZ 行
  ⇒ TouchHead 走 SDK 标准三区兜底 ⇒ 应播 touch_head
  ⇒ 产品新行为（S661 单链后）= 命中区无自己的 circle ⇒ cb=null ⇒ 播 touch_head **正确**
  ⇒ **探针的 EXPECT_COSTUME={aersasi_3:'ParamNeckZ'} 是旧期望，已过期**
```

## 修法
```
① EXPECT_COSTUME 清空（aersasi_3 不再期望装扮支）
② 动作支判据改为**按真源**：
   该点命中区 → 若属 SDK 标准三区（head/body/special）⇒ 必须播对应 touch_*
                    否则 ⇒ 实播必须在 candG（候选动作组）里
   ⇒ 有区分力：播错则两者都不满足
③ 保留 gotCostume 供取证（不参与判定）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\interact_verify.py'


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S730' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')

    OLD1 = "  const EXPECT_COSTUME={aersasi_3:'ParamNeckZ'};"
    NEW1 = """  /* ═══ 🔴 S730 期望更新：EXPECT_COSTUME 清空 ═══
     ## 为什么（S729 实测 + 真源核对）
     ```
     aersasi_3 的 headClick：paramChanged **true**（S728 漂移判据生效），
     但 cutToOtherEnd=false，pill=「部位 TouchHead → touch_head」
     真源核对：aersasi_3 里**没有** TouchHead 行，也**没有** ParamNeckZ 行
     ⇒ TouchHead 走 SDK 标准三区兜底 ⇒ 应播 touch_head
     ⇒ 产品新行为（S661 单链后）= 命中区无自己的 circle ⇒ cb=null ⇒ 播 touch_head **正确**
     ⇒ 旧期望 {aersasi_3:'ParamNeckZ'} 已过期（它是 S481/S484 取证时的行为）
     ```
     ⚠️ 不是"放宽"：新判据按真源语义（标准三区 ⇒ 播对应 touch_*；否则 ⇒ 播候选组），
        播错则两条都不满足 ⇒ **仍有区分力** */
  const EXPECT_COSTUME={};"""
    if OLD1 not in t:
        print('FAIL: EXPECT_COSTUME 锚点未找到')
        return 1
    t = t.replace(OLD1, NEW1, 1)

    OLD2 = """      /* ── 动作支（阴性对照：该点不该命中装扮）── */
      const aExp=(S0.costume===null);
      out.headClick.mode='action-area';
      out.headClick.expectCostume=null;
      out.headClick.gotCostume=S0.costume;
      out.headClick.assert={costumeNull:aExp, playedInCand:candG.includes(played)};
      out.headClick.ok=aExp&&(candG.length? candG.includes(played) : false);"""
    NEW2 = """      /* ── 动作支（按真源语义判定，S730 更新）──
         ## 判据（不是"放宽"，是"按真源"）
         ```
         该点命中区：
           · 属 SDK 标准三区（head/body/special）⇒ 必须播对应的 touch_*
             （真源 assistantTouchParts = {TouchSpecial,TouchHead,TouchBody}）
           · 否则 ⇒ 实播必须在 candG（该点候选动作组）里
         ⇒ 播错则两条都不满足 ⇒ 仍有区分力
         ```
         ## 保留 gotCostume 供取证（**不参与判定**）
         ```
         costumeHitV 仍可能命中某装扮热区，但按 S661 单链语义，
         若命中区自己无 circle 参数 ⇒ cb=null ⇒ 走动作 ⇒ 这是**正确**的
         ``` */
      const _hit730=String((im.settings.hitAreas||[])[0]?.Name||'');
      const _norm730=(s)=>String(s||'').toLowerCase().replace(/^touch[_]?/,'');
      const _std730={head:'touch_head', body:'touch_body', special:'touch_special'};
      const _stdWant730=_std730[_norm730(_hit730)]||null;
      const _played730=String(played||'').toLowerCase();
      const _okStd=(!!_stdWant730 && _played730===_stdWant730);
      const _okCand=(candG.length>0 && candG.includes(played));
      const _okPlay=(_okStd || _okCand);
      out.headClick.mode='action-area';
      out.headClick.expectCostume=null;
      out.headClick.gotCostume=S0.costume;      /* 仅供取证，不参与判定 */
      out.headClick.hitArea=_hit730;
      out.headClick.stdWant=_stdWant730;
      out.headClick.assert={playedOk:_okPlay, byStd:_okStd, byCand:_okCand,
                            played:played, cand:candG.slice(0,6)};
      out.headClick.ok=_okPlay;"""
    if OLD2 not in t:
        print('FAIL: 动作支锚点未找到')
        return 1
    t = t.replace(OLD2, NEW2, 1)

    if md5(P) != before:
        print('FAIL: changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    sys.exit(main())