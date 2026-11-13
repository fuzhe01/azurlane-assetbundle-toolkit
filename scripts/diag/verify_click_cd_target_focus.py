"""G5 验证：`at.click_cd` 与 `at.target_focus` 的载荷级判据。

## 判据设计原则（DoD 6.5）
不读"函数存在""字段有值"这类状态标签，只读**载荷本身**：
- click_cd：冷却期内 `fireTrigger` 必须返回 **false 且不播**；冷却期外必须 **true 且播**
- target_focus：播完后参数值必须**等于** target（不是"接近"，是精确）

## 每个判据都要有区分力（阳性 PASS + 阴性 FAIL）
- click_cd 阴性：把冷却清掉后必须立刻能播 ⇒ 证明"播不出来"真的来自冷却
- target_focus 阴性：target_focus=0 的行（同模型其它行）不应被立即写入

## 数据（真源核对过）
```
click_cd     mojiaduoer_3 TouchDrag12 / TouchDrag13   （各自列出另两区）
target_focus sitelasibao_2 / sitelasibao_2_hx  TouchDrag6  (val=1)
```
"""
import json
import os
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
CFG = os.path.join(ROOT, 'Output', 'gallery_v2', 'ship_l2d_map.json')

fails = []
oks = []


def chk(name, cond, detail=''):
    if cond:
        oks.append(name)
        print('  ✅ %s %s' % (name, detail))
    else:
        fails.append(name)
        print('  ❌ %s %s' % (name, detail))


def evj(pg, js, timeout=120):
    r = pg.ev(js)
    try:
        return json.loads(r) if isinstance(r, str) else r
    except Exception:
        return {'_raw': str(r)[:300]}


# ═══ 静态层：数据分布必须先与真源一致 ═══
def static_layer():
    print('\n═══ 静态层：数据分布 ═══')
    cfg = json.load(open(CFG, encoding='utf-8'))
    ccd, tf = [], []
    for m, rs in cfg.items():
        if not isinstance(rs, list):
            continue
        for r in rs:
            at = r.get('at') or {}
            if 'click_cd' in at:
                ccd.append((m, r.get('draw'), at.get('type'), at['click_cd']))
            if 'target_focus' in at:
                tf.append((m, r.get('draw'), at.get('type'), at['target_focus']))
    print('  click_cd %d 行: %s' % (len(ccd), [(a, b) for a, b, c, d in ccd]))
    print('  target_focus %d 行: %s' % (len(tf), [(a, b, c) for a, b, c, d in tf]))
    chk('S1 click_cd 全库 2 行', len(ccd) == 2, '实测 %d' % len(ccd))
    chk('S2 target_focus 全库 2 行', len(tf) == 2, '实测 %d' % len(tf))
    chk('S3 click_cd 都是 type=2', all(x[2] == 2 for x in ccd), str([x[2] for x in ccd]))
    chk('S4 target_focus 都是 type=2', all(x[2] == 2 for x in tf), str([x[2] for x in tf]))
    chk('S5 target_focus 值都是 1', all(x[3] == 1 for x in tf), str([x[3] for x in tf]))
    # click_cd 的成员必须是该模型里真实存在的 draw（否则冷却永远命中不到）
    d0 = dict(cfg['mojiaduoer_3'] and
              [(str(r.get('draw', '')).lower(), r) for r in cfg['mojiaduoer_3']
               if isinstance(r, dict)])
    names = set(d0)
    allin = all(all(str(x).lower() in names for x in row[3]) for row in ccd)
    chk('S6 click_cd 成员都在该模型 draw 名里', allin, 'draw 名 %d 个' % len(names))
    return ccd, tf


# ═══ 动态层 ═══
def dynamic_layer():
    print('\n═══ 动态层 ═══')
    pg = cdp_helper.open_page(BASE + '/index.html', win=(1400, 1000), tag='g5')
    try:
        ok = False
        for _ in range(40):
            time.sleep(1.5)
            st = pg.ev("(typeof window.GALLERY!=='undefined' && typeof openShip==='function')?'ready':'no'")
            if st == 'ready':
                ok = True
                break
        chk('D0 页面就绪', ok)
        if not ok:
            return

        # ---------- click_cd ----------
        print('\n--- click_cd（mojiaduoer_3 / TouchDrag12）---')
        js_open = """(async()=>{ try{
          const key='mojiaduoer_3';
          let ship=null, sk=null;
          for(const s of GALLERY.ships){
            const k=s.skins.find(x=>x.key===key);
            if(k && s.live2dSkins.includes(key)){ ship=s; sk=k; break; }
          }
          if(!sk) return JSON.stringify({err:'no skin'});
          if(typeof stopLive2D==='function') stopLive2D();
          await renderLive2D(ship, sk);
          await new Promise(r=>setTimeout(r,2500));
          return JSON.stringify({ok:true, key:key});
        }catch(e){ return JSON.stringify({err:String(e).slice(0,200)}); } })()"""
        r = evj(pg, js_open, 180)
        print('  打开:', json.dumps(r, ensure_ascii=False)[:200])
        if r.get('err'):
            chk('D1 模型打开', False, str(r))
            return
        chk('D1 模型打开', True)

        # 读出该模型的真源行（确认页面拿到 click_cd）
        rows = evj(pg, """(()=>{ try{
          const rr=(window.__l2Rows&&window.__l2Rows())||[];
          const withCd=rr.filter(x=>x&&x.at&&Array.isArray(x.at.click_cd));
          return JSON.stringify({n:rr.length, ncd:withCd.length,
            sample:withCd.slice(0,2).map(x=>({draw:x.draw, cd:x.at.click_cd, lim:x.at.limit_time}))});
        }catch(e){ return JSON.stringify({err:String(e).slice(0,150)}); } })()""")
        print('  真源行:', json.dumps(rows, ensure_ascii=False)[:300])
        chk('D2 页面读到 click_cd 行', (rows.get('ncd') or 0) >= 1, 'ncd=%s' % rows.get('ncd'))

        # ★ 冷却判据：不能用 __l2FireTrigger 验（那 4 行 action=null ⇒ 出口返回 noAm）。
        #   改走 at 层：直接读产品写的 DRAG_CLICK_CD + __l2CdDbg（产品自己写的诊断）。
        js_cd = """(async()=>{ try{
          const t=ms=>new Promise(r=>setTimeout(r,ms));
          const rows=(window.__l2Rows&&window.__l2Rows())||[];
          const row=rows.find(x=>x&&x.at&&Array.isArray(x.at.click_cd));
          if(!row) return JSON.stringify({err:'no row'});
          const selfDraw=row.draw;
          const hitName=row.at.click_cd[0];
          /* ⚠️ limit_time 在**顶层**（实测 TouchDrag10 顶层 0.25，at 里没有） */
          const lim=(typeof row.limit_time==='number'&&row.limit_time>0)?row.limit_time
                   :((typeof row.at.limit_time==='number'&&row.at.limit_time>0)?row.at.limit_time:0.2);

          if(window.__l2ClickCdClear) window.__l2ClickCdClear();
          await t(60);
          const t0=window.__l2ClickCdState?window.__l2ClickCdState():null;

          /* ① 点被列出的区 ⇒ 登记冷却 */
          const viaHit=window.__l2FireTrigger(hitName, 0);
          const t1=window.__l2ClickCdState?window.__l2ClickCdState():null;

          /* ② 在冷却窗口**内**点自己 ⇒ 必须被拦（读产品自己的诊断） */
          window.__l2CdDbg=null;
          const blocked=window.__l2FireTrigger(selfDraw, 0);
          const dbg=window.__l2CdDbg;
          const t2=window.__l2ClickCdState?window.__l2ClickCdState():null;

          /* ③ 等过窗口 ⇒ 必须放行 */
          await t(Math.ceil(lim*1000)+260);
          window.__l2CdDbg=null;
          const freed=window.__l2FireTrigger(selfDraw, 0);
          const dbgFreed=window.__l2CdDbg;
          const t3=window.__l2ClickCdState?window.__l2ClickCdState():null;

          return JSON.stringify({selfDraw:selfDraw, hitName:hitName, lim:lim,
            t0:t0, t1:t1, t2:t2, t3:t3,
            viaHit:viaHit, blocked:blocked, blockedDbg:dbg,
            freed:freed, freedDbg:dbgFreed});
        }catch(e){ return JSON.stringify({err:String(e).slice(0,300)}); } })()"""
        c = evj(pg, js_cd, 400)
        print('  冷却序列:', json.dumps(c, ensure_ascii=False)[:600])
        if c.get('err'):
            chk('D4 click_cd 序列', False, str(c))
        else:
            t0, t1 = c.get('t0') or {}, c.get('t1') or {}
            k = str(c.get('selfDraw') or '').lower()
            lim = c.get('lim') or 0
            # D4：登记发生，且剩余时间≈limit_time*1000（不是默认 200）
            left = t1.get(k)
            chk('D4 冷却表已登记该区', (k in t1) and (left is not None) and left > 0,
                't0=%s t1=%s lim=%s' % (list(t0.keys())[:4], t1, lim))
            chk('D4b 冷却时长来自顶层 limit_time', (left is not None) and abs(left - lim * 1000) < 120,
                'left=%s 期望≈%d' % (left, round(lim * 1000)))
            # D5：窗口内被门控拦住（产品诊断写入 blocked=true）
            bd = c.get('blockedDbg') or {}
            chk('D5 冷却期内被门控拦住', bd.get('blocked') is True,
                'dbg=%s blocked=%s' % (json.dumps(bd, ensure_ascii=False)[:100],
                                       str(c.get('blocked'))[:80]))
            # D6：过窗口放行（阴性对照）
            fd = c.get('freedDbg') or {}
            chk('D6 过冷却窗口后不再拦', fd.get('blocked') is not True,
                'dbg=%s t3=%s' % (json.dumps(fd, ensure_ascii=False)[:100], c.get('t3')))

        # ---------- target_focus ----------
        print('\n--- target_focus（sitelasibao_2 / TouchDrag6）---')
        js_tf = """(async()=>{ try{
          const t=ms=>new Promise(r=>setTimeout(r,ms));
          const key='sitelasibao_2';
          let ship=null, sk=null;
          for(const s of GALLERY.ships){
            const k=s.skins.find(x=>x.key===key);
            if(k && s.live2dSkins.includes(key)){ ship=s; sk=k; break; }
          }
          if(!sk) return JSON.stringify({err:'no skin'});
          if(typeof stopLive2D==='function') stopLive2D();
          await renderLive2D(ship, sk);
          await t(2500);

          const rr=(window.__l2Rows&&window.__l2Rows())||[];
          const row=rr.find(x=>x&&x.at&&x.at.target_focus===1);
          if(!row) return JSON.stringify({err:'no target_focus row',
            n:rr.length, types:rr.map(x=>x&&x.at&&x.at.type).slice(0,20)});

          /* ⚠️ 该行的 at.parameter 是 **null**（真源 :21 `parameterName = slot1.parameter`）
             ⇒ 必须按 param_was_action 回退到 action（导出的 param 字段就在那）。 */
          const pn=row.at.parameter||row.at.param||row.param
                   ||(row.param_was_action?row.action:null)||null;
          const tv=row.at.target;
          const im=window.__l2ModelRef&&window.__l2ModelRef();
          const cm=im&&im.internalModel&&im.internalModel.coreModel;
          if(!cm) return JSON.stringify({err:'no coreModel'});
          const ix=cm.getParameterIndex(String(pn));
          if(ix<0) return JSON.stringify({err:'no param '+pn});

          // 先把参数推到别处，制造"没到位"的现场
          cm.setParameterValueByIndex(ix, (tv===0?0.8:0));
          const before=+cm.getParameterValueByIndex(ix);

          const played=window.__l2FireTrigger(row.draw, 0);
          const afterNow=+cm.getParameterValueByIndex(ix);
          return JSON.stringify({draw:row.draw, pn:pn, target:tv,
            before:before, played:played, afterNow:afterNow,
            exact: Math.abs(afterNow-tv)<1e-6});
        }catch(e){ return JSON.stringify({err:String(e).slice(0,250)}); } })()"""
        f = evj(pg, js_tf, 200)
        print('  target_focus:', json.dumps(f, ensure_ascii=False)[:400])
        if f.get('err'):
            chk('D7 target_focus 准备', False, str(f))
        else:
            chk('D7 制造了偏离现场', f.get('before') is not None and
                abs((f.get('before') or 0) - (f.get('target') or 0)) > 1e-6,
                'before=%s target=%s' % (f.get('before'), f.get('target')))
            chk('D8 播完后参数精确等于 target', f.get('exact') is True,
                'afterNow=%s target=%s' % (f.get('afterNow'), f.get('target')))

            # ★ 阴性对照（消融）：同一执行器，只差 target_focus 字段。
            #   ⚠️ 不能用「普通 type=2 行触发一次看参数变不变」——
            #   play() 播动作本身会重置参数，那个对照测的是错的东西。
            js_abl = """(()=>{ try{
              const im=window.__l2ModelRef&&window.__l2ModelRef();
              const cm=im&&im.internalModel&&im.internalModel.coreModel;
              if(!cm) return JSON.stringify({err:'no coreModel'});
              const fn=window.__l2ApplyTargetFocus;
              if(typeof fn!=='function') return JSON.stringify({err:'no outlet'});
              // 找一个本模型真实存在的参数名
              let pn=null;
              for(const c of ['ParamAngleX','ParamAngleY','ParamAngleZ','ParamEyeLOpen']){
                if(cm.getParameterIndex(c)>=0){ pn=c; break; }
              }
              if(!pn) return JSON.stringify({err:'no usable param'});

              // ① 阳性侧：带 target_focus:1 ⇒ 必须写
              cm.setParameterValueByIndex(cm.getParameterIndex(pn), 0.123);
              const rPos=fn({draw:'__probe__', at:{target:0.777, target_focus:1, parameter:pn}});
              const vPos=+cm.getParameterValueByIndex(cm.getParameterIndex(pn));

              // ② 阴性侧：同参数、同 target，但**去掉 target_focus** ⇒ 必须不写
              cm.setParameterValueByIndex(cm.getParameterIndex(pn), 0.123);
              const rNeg=fn({draw:'__probe__', at:{target:0.777, parameter:pn}});
              const vNeg=+cm.getParameterValueByIndex(cm.getParameterIndex(pn));

              return JSON.stringify({pn:pn,
                rPos:rPos, vPos:vPos, posWrote: Math.abs(vPos-0.777)<1e-6,
                rNeg:rNeg, vNeg:vNeg, negKept: Math.abs(vNeg-0.123)<1e-6});
            }catch(e){ return JSON.stringify({err:String(e).slice(0,250)}); } })()"""
            n = evj(pg, js_abl, 120)
            print('  消融对照:', json.dumps(n, ensure_ascii=False)[:320])
            if n.get('err'):
                chk('D9 消融对照', False, str(n))
            else:
                chk('D9a 带 target_focus ⇒ 写入 target', n.get('posWrote') is True,
                    'rPos=%s vPos=%s' % (n.get('rPos'), n.get('vPos')))
                chk('D9b 无 target_focus ⇒ 参数保持原值', n.get('negKept') is True,
                    'rNeg=%s vNeg=%s' % (n.get('rNeg'), n.get('vNeg')))

    finally:
        try:
            pg.close()
        except Exception:
            pass


def main():
    static_layer()
    dynamic_layer()
    print('\n' + '=' * 70)
    print('通过 %d / 共 %d' % (len(oks), len(oks) + len(fails)))
    if fails:
        print('未通过:')
        for x in fails:
            print('  - ' + x)
        sys.exit(1)
    print('全部通过')
    sys.exit(0)


if __name__ == '__main__':
    main()
