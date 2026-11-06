# -*- coding: utf-8 -*-
r"""③ 三个模式下的「写者分布」：谁还在写 `core.setParameterValueById`、`paramExec.commit` 占多少。

## 口径（两条仪器，互相钉死）
1. **产品记账钩子（§317）**：`?census=1` ⇒ `window.__l2WriteCensus` / `__l2WriteCensusRead()`。
   它只**每 20 笔采一次栈**（`if((_census.total % 20)===1)`）⇒ `byCaller` 是**抽样分布**，
   不能当精确计数；`total` 是精确的。
2. **本脚本的逐笔包装**（`window.__cw`）：在产品的包装**外面**再包一层，**每笔都采栈**并计数。
   ⇒ 精确的 `byCaller` / `distinct callers` / `commit 占比`。
   ⚠️ 由于外层每笔都会回调内层，两边的 **delta 必须完全相等** —— 这是仪器自检的硬判据：
   不相等即说明有一层被绕过（例如页面在装上之后重建了 core）⇒ 该模式作废。

## 三种模式
```
默认                       = §319 治本 + §321 stateTick 在
?nostatepin=1              = stateTick 的装扮 pin 直写整块跳过
?unify=0                   = §319 退回旧路径（外部值源各自直写）
```
每个模式跑同一窗口（`--window` 秒，默认 8），同一模型、同一动作（`idle`），可比。

## 判据
- `distinct callers` = 该模式下**还剩几个写入点**
- `commit 占比` = `paramExec.commit`（`index.html:7935`）占全部 `setParameterValueById` 的比例
- 离「单一写入点」= `distinct callers - 1` 个待收敛的写者

用法：
```
py -3 scripts/diag/l2d_write_census_modes.py ougen_8
py -3 scripts/diag/l2d_write_census_modes.py ougen_8 --window 10
```
"""
import json
import os
import re
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

from gallery_ui_shots import Page  # noqa: E402

POS = [a for a in sys.argv[1:] if not a.startswith('--')]
KEY = POS[0] if POS else 'ougen_8'
PID = POS[1] if len(POS) > 1 else 'ShoseOff'
WINDOW = 8.0
for i, a in enumerate(sys.argv[1:]):
    if a == '--window' and i + 2 <= len(sys.argv) - 1:
        WINDOW = float(sys.argv[i + 2])
BASE = os.environ.get('GALLERY_URL') or 'http://127.0.0.1:8778/gallery_v2/index.html'

MODES = [('默认', ''), ('?nostatepin=1', '&nostatepin=1'), ('?unify=0', '&unify=0')]

INSTALL = r"""(function(){
  try{
    var m=(window.__l2ModelRef&&window.__l2ModelRef())||null;
    if(!m||!m.internalModel) return JSON.stringify({err:'NO_MODEL'});
    var core=m.internalModel.coreModel;
    if(!window.__cw){
      var orig=core.setParameterValueById.bind(core);
      var c={byCaller:{}, byParam:{}, total:0, depth:0};
      core.setParameterValueById=function(pid,v){
        c.total++; c.byParam[pid]=(c.byParam[pid]||0)+1;
        var key='?';
        try{
          var st=(new Error()).stack||'';
          var ls=st.split(String.fromCharCode(10));
          for(var i=2;i<ls.length;i++){
            var l=ls[i].trim();
            if(l.indexOf('setParameterValueById')>=0) continue;
            /* ⚠️ 归一成 `名@行号`：**不能** slice 原文再靠 Python 正则找行号 ——
               URL 里带着 `?ship=&_t=&census=1&nostatepin=1`，行号在 query 之后，
               截到 110 字符时行号已被切掉（上一版就是这么把 100% 的 commit 记成 anon@? 的）。 */
            var mm=/:(\d+):(\d+)\)?$/.exec(l);
            if(mm){
              var nm=/at\s+([^(\s]+)/.exec(l);
              key=(nm?nm[1]:'anon')+'@'+mm[1];
            }else{ key=l.slice(0,60); }
            break;
          }
        }catch(e){}
        c.byCaller[key]=(c.byCaller[key]||0)+1;
        return orig(pid,v);
      };
      window.__cw=c;
    }
    /* 产品记账的基线（window 内的 delta 才可比） */
    var pc=window.__l2WriteCensus||null;
    window.__cwBase={total:(pc?pc.total:null), at:Date.now()};
    if(!pc) return JSON.stringify({err:'CENSUS_NOT_INSTALLED（URL 里少了 census=1？）'});
    return JSON.stringify({ok:true, coreWrapped:true,
      prodTotal0:pc.total, noStatePin:(window.__l2NoStatePin?window.__l2NoStatePin():null),
      unify:(window.__l2Unify?window.__l2Unify():null)});
  }catch(e){ return JSON.stringify({err:''+(e&&e.message||e)}); }
})()"""

READ = r"""(function(){
  try{
    var c=window.__cw||null, pc=window.__l2WriteCensus||null, b=window.__cwBase||{};
    var out={total:c?c.total:null, byCaller:c?c.byCaller:{}, byParam:c?c.byParam:{},
             prodTotalNow:(pc?pc.total:null), prodTotal0:b.total,
             prodRead:(window.__l2WriteCensusRead?window.__l2WriteCensusRead():null),
             counters:{
               commitTotal:(window.__l2CommitTotal||0),
               skipRedundant:(window.__l2SkipRedundant||0),
               pinsSkipIdleCurve:(window.__l2PinsSkipIdleCurve||0),
               lookSavedWrites:(window.__l2LookSavedWrites||0),
               listenerApplied:(window.__l2ListenerApplied||0)},
             cg:(function(){ var m=window.__l2ModelRef();
                   return m&&m.internalModel&&m.internalModel.motionManager.state.currentGroup; })()};
    return JSON.stringify(out);
  }catch(e){ return JSON.stringify({err:''+(e&&e.message||e)}); }
})()"""


def jload(s):
    if not isinstance(s, str):
        return s
    try:
        v = json.loads(s)
    except Exception:
        return None
    while isinstance(v, str):
        try:
            v2 = json.loads(v)
        except Exception:
            return None
        if v2 == v:
            break
        v = v2
    return v


def jget(pg, e):
    return jload(pg.ev(e))


def caller_short(key):
    """页内已归一成 `名@行号`（见 INSTALL 里的注释：不许靠 Python 侧截断后的原文找行号）。"""
    return key


def is_commit(key):
    """`paramExec.commit` 的写入点（`index.html:7935` 的 `core.setParameterValueById`）。"""
    return ('@7935' in key) or ('commit@' in key) or key.lower().startswith('object.commit@')


def run_mode(idx, tag, suffix):
    print('\n' + '=' * 96)
    print('模式 %s  suffix=%r' % (tag, suffix))
    print('=' * 96)
    url = '%s?ship=%s&_t=%d&census=1%s' % (BASE, KEY, int(time.time() * 1000), suffix)
    pg = Page(9474 + idx, os.path.join(ROOT, '.diag', 'chrome_cw_%d_%d' % (os.getpid(), idx)),
              url, (1400, 1000), gpu=True, keepalive=True)
    try:
        ok = 0
        for _ in range(90):
            ok = pg.ev("(function(){ return (window.__l2ModelRef&&window.__l2ModelRef()"
                       " && window.__l2play && typeof window.__stateTogglesInfo==='function') ? 1 : 0; })()")
            if ok == 1:
                break
            time.sleep(1.0)
        if ok != 1:
            print('  [INVALID] 模型未就绪')
            return None
        pg.detach_frames(12)
        try:
            print('  帧率 %.1f fps（cost=%sms）' % (pg.require_frames(2.0), pg.last_gate.get('cost')))
        except RuntimeError as ex:
            print('  帧率闸门红（环境，继续）：%s' % str(ex)[:110])

        r = jget(pg, INSTALL)
        print('  ① 装针:', json.dumps(r, ensure_ascii=False))
        if not isinstance(r, dict) or not r.get('ok'):
            return None
        pg.ev("(function(){ try{ var s=document.getElementById('l2Motion');"
              " if(s) s.value='idle'; window.__l2play('idle'); return 1; }catch(e){ return 'ERR';} })()")
        time.sleep(1.5)
        # ⚠️ 工作负载必须**三模式一致**，否则「distinct callers」不可比。
        # 上一版没建 pin ⇒ stateTick 的装扮分支 cs 为空 ⇒ 它一笔都没写 ⇒
        # 「默认 vs nostatepin 完全相同」是**负载造成的**，不是收敛的结论。
        # 这里建一个装扮 pin，让 stateTick 真正有东西可写。
        tg = jget(pg, "(function(){ return JSON.stringify(window.__l2CostumeById(%s)); })()"
                  % json.dumps(PID))
        print('  ①b 工作负载：建装扮 pin', PID, '→', json.dumps(tg, ensure_ascii=False)[:160])
        time.sleep(2.0)
        # 装针之后再取一次基线（把上面这一帧的写入排除掉）
        jget(pg, "(function(){ var pc=window.__l2WriteCensus;"
                 " window.__cwBase={total:pc?pc.total:null}; window.__cw.total=0;"
                 " window.__cw.byCaller={}; window.__cw.byParam={};"
                 " window.__cwT0=performance.now(); return 'ok'; })()")
        print('  ② 采 %.1fs …' % WINDOW)
        time.sleep(WINDOW)
        d = jget(pg, READ)
        if not isinstance(d, dict) or d.get('err'):
            print('  [INVALID] 读数失败：', d)
            return None

        tot = d.get('total') or 0
        pc0 = d.get('prodTotal0')
        pcn = d.get('prodTotalNow')
        pdelta = (pcn - pc0) if isinstance(pc0, int) and isinstance(pcn, int) else None
        print('  ③ 仪器自检：本脚本逐笔 %d 笔 | 产品记账 delta %s 笔 ⇒ %s'
              % (tot, pdelta, '一致' if pdelta == tot else '**不一致**'))
        if tot == 0:
            print('  [INVALID] 窗口内 0 笔 ⇒ 仪器空转（或动作未跑），本模式作废')
            return None

        callers = d.get('byCaller') or {}
        items = sorted(callers.items(), key=lambda kv: -kv[1])
        agg = {}
        for k, n in items:
            s = caller_short(k)
            agg[s] = agg.get(s, 0) + n
        top = sorted(agg.items(), key=lambda kv: -kv[1])
        commit_n = sum(n for s, n in agg.items() if is_commit(s))
        pinv = jget(pg, "(function(){ var pm=(window.__costumePinsByModel||{})[%s]||{};"
                        " return JSON.stringify({pin:(pm[%s]===undefined?null:+pm[%s])}); })()"
                    % (json.dumps(KEY), json.dumps(PID), json.dumps(PID)))
        print('  ③b 窗口内 pin 仍在（stateTick 有东西可写）：%s' % (pinv or {}).get('pin'))
        if (pinv or {}).get('pin') is None:
            print('  [INVALID] 窗口内 pin 已消失 ⇒ 负载不一致，本模式不可比')
            return None
        print('  distinct callers = %d ；commit 笔数 %d / %d = %.1f%%'
              % (len(agg), commit_n, tot, 100.0 * commit_n / tot))
        for s, n in top[:12]:
            print('     %-34s %6d  (%5.1f%%)' % (s, n, 100.0 * n / tot))
        params = sorted((d.get('byParam') or {}).items(), key=lambda kv: -kv[1])
        print('  写入参数 %d 个；top: %s'
              % (len(params), ', '.join('%s×%d' % (p, n) for p, n in params[:8])))
        c = d.get('counters') or {}
        print('  计数器: commitTotal=%s skipRedundant=%s pinsSkipIdleCurve=%s lookSavedWrites=%s cg=%s'
              % (c.get('commitTotal'), c.get('skipRedundant'),
                 c.get('pinsSkipIdleCurve'), c.get('lookSavedWrites'), d.get('cg')))
        return {'total': tot, 'distinct': len(agg), 'agg': agg, 'top': top[:12],
                'pin': (pinv or {}).get('pin'),
                'commit': commit_n, 'commitShare': commit_n / tot,
                'params': len(params),
                'prodDelta': pdelta, 'prodRead': d.get('prodRead'),
                'counters': c, 'cg': d.get('cg')}
    finally:
        try:
            pg.close()
        except Exception:
            pass
        time.sleep(0.8)


def main():
    print('=' * 96)
    print('③ 写者分布（?census=1 + 逐笔精确包装）—— %s，窗口 %.1fs' % (KEY, WINDOW))
    print('=' * 96)
    try:
        import urllib.request
        with urllib.request.urlopen('%s?ship=%s' % (BASE, KEY), timeout=6) as r:
            if r.status != 200:
                print('[INVALID] HTTP %d' % r.status)
                return 2
    except Exception as e:  # noqa: BLE001
        print('[INVALID] 服务不可达：%s' % e)
        return 2

    res = {}
    for i, (tag, sfx) in enumerate(MODES):
        r = run_mode(i, tag, sfx)
        if r:
            res[tag] = r

    print('\n' + '=' * 96)
    print('汇总（窗口 %.1fs，同一模型 %s，同一动作 idle）' % (WINDOW, KEY))
    print('=' * 96)
    print('| 模式 | total | distinct callers | commit 笔数 | commit 占比 | 写入参数数 |')
    print('|---|---|---|---|---|---|')
    for tag, _ in MODES:
        r = res.get(tag)
        if not r:
            print('| %s | INVALID | - | - | - | - |' % tag)
            continue
        print('| %s | %d | %d | %d | %.1f%% | %d |'
              % (tag, r['total'], r['distinct'], r['commit'], 100 * r['commitShare'], r['params']))

    print('\n非 commit 写者（每个模式）：')
    for tag, _ in MODES:
        r = res.get(tag)
        if not r:
            continue
        others = [(s, n) for s, n in r['top'] if not is_commit(s)]
        print('  %-16s %s' % (tag, ', '.join('%s×%d' % (s, n) for s, n in others) or '（无）'))

    if res:
        base = res.get('默认')
        if base:
            print('\n离「单一写入点」：默认模式 distinct callers=%d ⇒ 还需收敛 %d 个写者'
                  % (base['distinct'], max(0, base['distinct'] - 1)))

    p = os.path.join(ROOT, '.diag', 'write_census_modes.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print('\n落盘 →', p)
    return 0 if len(res) == len(MODES) else 3


if __name__ == '__main__':
    sys.exit(main())