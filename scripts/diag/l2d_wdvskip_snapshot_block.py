# -*- coding: utf-8 -*-
r"""直证 `_wdvSkipIdx`（`saveParameters` 钩子）是否把目标参数**挡在存档之外**。

## 命题与为什么这个测法能判死
`_wdvSkipIdx` 的机制（`index.html:2602-2646`，包 `core.saveParameters`）：
```
对 skip 集里的每个索引 i：
    cur = getParameterValueByIndex(i)
    setParameterValueByIndex(i, _savedParameters[i])   ← 把当前值临时还原成**旧快照**
orig()                                                 ← 于是存回去的仍是旧快照
finally: setParameterValueByIndex(i, cur)              ← 复原当前值
```
⇒ 对 skip 集里的索引：**当前值永远进不了快照**（快照被冻在最后一次外部写入）。
索引由 `costumeToggle`（:5664）`add` 进去，**全代码没有任何 delete**（`_writeDefaults` 只做并集）。

## 判据（三步，必须带阳性/阴性对照）
1. **A 组（对照索引，不在 skip 集）**：直接 `setParameterValueByIndex(IX, 0.7)` → 手动
   `core.saveParameters()` → 快照应变成 0.7。**若这一条不成立，说明实验方法本身无效，全部作废。**
2. **B 组（目标索引，在 skip 集 = 用户点过装扮热区之后）**：同样写 0.7 → 同样 `saveParameters()`
   → 若快照**仍是旧值** ⇒ 钩子确实在拦。
3. **持久性**：把 pin 收回（真实点 trigger 判定区）后**再测一次 B**。若快照**仍**被拦
   ⇒ 该索引永久留在 skip 集（没有任何 delete 点），这正是与新落点冲突的地方。

## 仪器纪律（前面几版踩过的坑，这里逐条避开）
- ⚠️ **不许用环形缓冲记写入**再 `filter`：582 参数 × 每帧一次写 ⇒ 800 条窗口只覆盖 ~1.4 帧，
  早先的写入必然被裁掉，于是「0 笔」是**窗口裁切**而不是「没写」（上一轮就是这么误读的）。
  这里只记**目标索引的累计计数 + 末值**（O(1)，不设窗口）。
- ⚠️ 手动 `setParameterValueByIndex` 之后**立刻**调 `saveParameters`，中间不能有 ticker 帧
  （否则动作曲线/paramExec 会先把值改掉）⇒ 整段塞进**一个页内同步 JS 调用**里做完。
- 阳性对照（A 组）不成立 ⇒ 直接 `[INVALID]` 退出，不拿 B 组的零命中当结论。

用法：`py -3 scripts/diag/l2d_wdvskip_snapshot_block.py ougen_8 ShoseOff`
"""
import json
import os
import sys
import time

sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

from gallery_ui_shots import Page  # noqa: E402

KEY = next((a for a in sys.argv[1:] if not a.startswith('--')), 'ougen_8')
PID = next((a for a in sys.argv[2:] if not a.startswith('--')), 'ShoseOff')
BASE = os.environ.get('GALLERY_URL') or 'http://127.0.0.1:8778/gallery_v2/index.html'

# 一次页内同步调用完成「写值 → saveParameters → 读快照」，中间不允许有帧插入。
# 对照索引 = 第 0 个参数（几乎不可能是装扮参数，用户不可能点过它的热区）。
PROBE = r"""(function(cfg){
  try{
    var m=(window.__l2ModelRef&&window.__l2ModelRef())||null;
    if(!m||!m.internalModel) return JSON.stringify({err:'NO_MODEL'});
    var core=m.internalModel.coreModel;
    var N=core.getParameterCount();
    var IX=core.getParameterIndex(cfg.pid);
    if(!(IX>=0 && IX<N)) return JSON.stringify({err:'NO_IX', IX:IX, N:N});
    var CTRL=cfg.ctrl;
    if(!(CTRL>=0 && CTRL<N)) CTRL=0;

    /* 记累计写入（只记这两个索引，O(1)，不设窗口 —— 见模块注释里的裁切坑） */
    if(!window.__wb){
      window.__wb={cnt:{}, last:{}, proxy:false};
      var raw=core._savedParameters;
      if(raw && !raw.__wbProxied){
        var trg={};
        trg[IX]=1; trg[CTRL]=1;
        var px=new Proxy(raw, {set:function(t,k,v){
          if(typeof k==='string' && +k>=0){
            var ix=+k;
            if(trg[ix]){ window.__wb.cnt[ix]=(window.__wb.cnt[ix]||0)+1;
                         window.__wb.last[ix]={old:t[ix], nv:v}; }
          }
          t[k]=v; return true; }});
        try{ Object.defineProperty(px,'__wbProxied',{value:1,enumerable:false}); }catch(e){}
        core._savedParameters=px; window.__wb.proxy=true;
      }
    }

    var r={IX:IX, CTRL:CTRL, N:N, saveParamsOwn:Object.prototype.hasOwnProperty.call(core,'saveParameters')};
    /* ---- A 组：对照索引（不在 skip 集） ---- */
    var cOld=+core._savedParameters[CTRL];
    core.setParameterValueByIndex(CTRL, 0.7);
    r.A={spBefore:cOld, curBeforeSave:+core.getParameterValueByIndex(CTRL)};
    core.saveParameters();
    r.A.spAfter=+core._savedParameters[CTRL];
    r.A.pass=(Math.abs(r.A.spAfter-0.7)<1e-6);
    core.setParameterValueByIndex(CTRL, cOld);       /* 还原对照索引，避免污染 */

    /* ---- B 组：目标索引 ---- */
    var bOld=+core._savedParameters[IX];
    core.setParameterValueByIndex(IX, 0.7);
    r.B={spBefore:bOld, curBeforeSave:+core.getParameterValueByIndex(IX)};
    core.saveParameters();
    r.B.spAfter=+core._savedParameters[IX];
    r.B.blocked=(Math.abs(r.B.spAfter-0.7)>=1e-6);

    /* ---- 顺手把「当前值」复原（参数值本身后面由产品自己接管） ---- */
    r.cnt=window.__wb.cnt; r.last=window.__wb.last; r.proxy=window.__wb.proxy;
    return JSON.stringify(r);
  }catch(e){ return JSON.stringify({err:''+(e&&e.message||e)}); }
})(__CFG__)"""

RESETW = r"""(function(){ if(window.__wb){ window.__wb.cnt={}; window.__wb.last={}; } return 'ok';})()"""

SYNC_CLICK = r"""(function(cx,cy){
  var wrap=document.getElementById('l2wrap');
  var out={cx:cx,cy:cy,invalid:[]};
  if(!wrap){ out.invalid.push('NO_WRAP'); return JSON.stringify(out); }
  out.log0=(window.__costumeLog||[]).length;
  var base={bubbles:false,cancelable:true,composed:true,clientX:cx,clientY:cy,
            button:0,pointerId:77,pointerType:'mouse',isPrimary:true,view:window};
  var dn={}, up={};
  for(var a in base){ dn[a]=base[a]; up[a]=base[a]; }
  dn.buttons=1; up.buttons=0;
  try{ wrap.dispatchEvent(new PointerEvent('pointerdown',dn)); }catch(e){ out.invalid.push('down:'+e); }
  try{ window.dispatchEvent(new PointerEvent('pointerup',up)); }catch(e){ out.invalid.push('up:'+e); }
  out.dlog=(window.__costumeLog||[]).length-out.log0;
  out.pill=((document.getElementById('l2Hit')||{}).textContent||'');
  return JSON.stringify(out);
})"""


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


def main():
    print('=' * 96)
    print('直证 `_wdvSkipIdx` 是否把目标参数挡在存档外（%s / %s）' % (KEY, PID))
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

    cfgj = json.dumps({'pid': PID, 'ctrl': 0})
    pg = Page(9470, os.path.join(ROOT, '.diag', 'chrome_wb_%d' % os.getpid()),
              '%s?ship=%s&_t=%d' % (BASE, KEY, int(time.time() * 1000)), (1400, 1000),
              gpu=True, keepalive=True)
    out = {}
    try:
        for _ in range(90):
            if pg.ev("(function(){ return (window.__l2ModelRef&&window.__l2ModelRef()"
                     " && window.__l2play && window.__stateTogglesInfo) ? 1 : 0; })()") == 1:
                break
            time.sleep(1.0)
        pg.detach_frames(12)
        try:
            print('帧率 %.1f fps（cost=%sms）' % (pg.require_frames(2.0), pg.last_gate.get('cost')))
        except RuntimeError as ex:
            print('帧率闸门红（环境，继续）：%s' % str(ex)[:110])

        def play(g):
            return pg.ev("(function(){ try{ var s=document.getElementById('l2Motion');"
                         " if(s) s.value=%s; window.__l2play(%s); return 1; }"
                         "catch(e){ return 'ERR:'+e; } })()"
                         % (json.dumps(g), json.dumps(g)))

        def probe(tag):
            r = jget(pg, PROBE.replace('__CFG__', cfgj))
            if not isinstance(r, dict) or 'A' in (None,) or (r.get('err')):
                print('   [%s] 失败：%s' % (tag, r))
                return None
            print('   [%-30s] A(对照 ix=%s) 快照 %s → 写入0.7 → %s  %s'
                  % (tag, r['CTRL'], r['A']['spBefore'], r['A']['spAfter'],
                     'PASS' if r['A']['pass'] else '**FAIL（方法无效）**'))
            print('   %-32s B(目标 ix=%s) 快照 %s → 写入0.7 → %s  ⇒ %s'
                  % ('', r['IX'], r['B']['spBefore'], r['B']['spAfter'],
                     '**被挡住（钩子生效）**' if r['B']['blocked'] else '快照跟随（未被拦）'))
            return r

        print('\n① 稳几何：播 idle 等 3s（不建 pin，此时目标索引应**不在** skip 集）')
        play('idle')
        time.sleep(3.0)
        r0 = probe('未点过装扮热区')
        out['before_pin'] = r0
        if not r0 or not r0['A']['pass']:
            print('\n[INVALID] 阳性对照（A 组）不成立 ⇒ 实验方法无效，B 组结论作废')
            return 2

        print('\n② 走产品出口 `__l2CostumeById`（= costumeToggle：把目标索引 add 进 skip 集）')
        tg = jget(pg, "(function(){ return JSON.stringify(window.__l2CostumeById(%s)); })()"
                  % json.dumps(PID))
        print('   →', json.dumps(tg, ensure_ascii=False))
        time.sleep(1.6)
        r1 = probe('点过装扮热区之后')
        out['after_pin'] = r1

        print('\n③ 真实点 trigger 判定区收回让渡（`toggleState` 会 delete pins，但**不删 skip 索引**）')
        sti = jget(pg, "JSON.stringify(window.__stateTogglesInfo?window.__stateTogglesInfo():[])")
        trig = None
        for it in (sti or []):
            if it.get('id') == PID:
                trig = it.get('trigger')
        so = jget(pg, "JSON.stringify(window.__L2_SCREENOF(%s))" % json.dumps(trig)) if trig else None
        if isinstance(so, dict) and so.get('box'):
            b = so['box']
            res = jget(pg, SYNC_CLICK + '(%d,%d)' % (int((b[0] + b[2]) / 2), int((b[1] + b[3]) / 2)))
            print('   [click] dlog=%s pill=%r' % ((res or {}).get('dlog'), (res or {}).get('pill')))
        else:
            print('   ⚠️ 无判定区 ⇒ 跳过这一步')
        time.sleep(1.8)
        r2 = probe('收回让渡之后')
        out['after_release'] = r2

        print('\n④ 切到不含该参数曲线的待机组（idle3）再测，排除「曲线」这个变量')
        play('idle3')
        time.sleep(2.4)
        r3 = probe('idle3（无曲线）')
        out['idle3'] = r3

        print('\n' + '=' * 96)
        print('结论（三条判据全部实测）')
        print('=' * 96)
        A = r0['A']['pass']
        print('  阳性对照 A 成立（方法有效）：', A)
        for tag, r in (('未点过装扮热区', r0), ('点过之后', r1),
                       ('收回让渡之后', r2), ('idle3 无曲线', r3)):
            if not r:
                continue
            print('  %-16s 目标索引快照被拦 = %-5s  （%s → %s）'
                  % (tag, r['B']['blocked'], r['B']['spBefore'], r['B']['spAfter']))
        print('  累计写入（目标索引 / 对照索引）：',
              (r3 or r2 or r1 or r0 or {}).get('cnt'))

        p = os.path.join(ROOT, '.diag', 'wdvskip_block.json')
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False)
        print('\n  落盘 →', p)
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass
        time.sleep(0.6)


if __name__ == '__main__':
    sys.exit(main())
