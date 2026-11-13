"""G5c3(const_fit) / G5c4(delta) 载荷级判据（DoD 6.5）。

## 真源（D:\AzurLaneLuaScripts\CN\view\ship\live2ddrag.lua）
- :1097-1104  type=5 DRAG_RELATION_IDLE：`l2dIdleIndex == cf[i].idle && !l2dIsPlaying`
              ⇒ `setTargetValue(cf[i].target)`
- :1113-1118  type=8 DRAG_DOWN_TOUCH：`_active` 期间每帧
              `parameterTargetValue += Time.deltaTime / delta`，再 fixParameterTargetValue

## 判据（读 `__l2G5cDbg()` 的载荷，不读状态标签）
const_fit（ailunsamuna_3 / Param90 / cf=[{idle:0→0},{idle:1→1}]）:
  C1 阳性：idle 号 = 1 ⇒ cf.put == {pid:'Param90', val:1, idle:1}
  C2 阴性：idle 号 = 0 ⇒ cf.put.val == 0
  C3 消融：把 `at.const_fit` 临时抹掉 ⇒ cf.hit=false（证明不是恒写）
  C4 反向：播动作期间（!idleSet）⇒ cf.hit=false（真源 `not l2dIsPlaying`）

delta（wuzang_3 / TouchDrag2 / delta=5 ⇒ 0.2/秒）:
  D1 阴性：未按住 ⇒ dl.hit=false
  D2 阳性：注入按住 ⇒ dl.hit=true 且 dl.put.val > 0，且两帧间单调增
  D3 消融：把 `at.delta` 临时抹掉 ⇒ dl.hit=false
  D4 松手：__l2DragClear() ⇒ dl.hit=false

⚠️ 消融改的是 KEY2ROWS_CACHE 里该行 `at` 对象（运行时真源行），不改产品代码，
   跑完恢复（不留副作用）。
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')
fails, oks = [], []


def chk(name, cond, detail=''):
    (oks if cond else fails).append(name)
    print('  %s %s %s' % ('✅' if cond else '❌', name, detail))


def evj(pg, js):
    r = pg.ev(js)
    try:
        return json.loads(r) if isinstance(r, str) else r
    except Exception:
        return {'_raw': str(r)[:400]}


OPEN = """(async()=>{ try{
  const key=%s;
  let ship=null, sk=null;
  for(const s of GALLERY.ships){
    const k=s.skins.find(x=>x.key===key);
    if(k && s.live2dSkins.includes(key)){ ship=s; sk=k; break; }
  }
  if(!sk) return JSON.stringify({err:'no skin'});
  if(typeof stopLive2D==='function') stopLive2D();
  await renderLive2D(ship, sk);
  await new Promise(r=>setTimeout(r,2200));
  return JSON.stringify({ok:true, key:key});
}catch(e){ return JSON.stringify({err:String(e).slice(0,200)}); } })()"""


def open_model(pg, key):
    return evj(pg, OPEN % json.dumps(key))


def main():
    pg = cdp_helper.open_page(BASE + '/index.html', win=(1400, 1000), tag='g5c')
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
            return 1

        # ═══ const_fit（ailunsamuna_3）═══
        # ⚠️ `__l2G5cDbg` 定义在 `renderLive2D` 内部（与 __l2FireTrigger 同类），
        #    页面刚加载时不存在 ⇒ 出口检查必须放在**打开模型之后**（第一版放早了，假红）。
        r = open_model(pg, 'ailunsamuna_3')
        chk('C0 模型打开', r.get('ok') is True, str(r)[:100])
        if not r.get('ok'):
            return 1
        has = pg.ev("typeof window.__l2G5cDbg")
        chk('C0b 出口可调用', has == 'function', 'typeof=%s' % has)
        if has != 'function':
            return 1

        # 切到 idle1（组名 idle / idle1 视模型而定；用页面出口读实际组名）
        grp = evj(pg, """(()=>{try{
          const g=(mm.state&&mm.state.currentGroup)||'';
          const s=(window.__l2IdleSet&&window.__l2IdleSet())||[];
          return JSON.stringify({cur:g, idle:s.slice(0,8)});
        }catch(e){return JSON.stringify({err:String(e)});}})()""")
        print('  待机组:', json.dumps(grp, ensure_ascii=False)[:200])

        # 用 __l2play 播到 idle1（若存在），再读 dbg
        evj(pg, """(async()=>{try{
          if(window.__l2play) window.__l2play('idle1');
          await new Promise(r=>setTimeout(r,900));
          return 'ok';
        }catch(e){return String(e);}})()""")
        d1 = evj(pg, "window.__l2G5cDbg()")
        print('  idle1 dbg:', json.dumps(d1, ensure_ascii=False)[:260])
        cf1 = (d1 or {}).get('cf') or {}
        chk('C1 阳性：idle1 ⇒ Param90=1',
            cf1.get('hit') is True and (cf1.get('put') or {}).get('val') == 1
            and (cf1.get('put') or {}).get('pid') == 'Param90',
            'cf=%s' % cf1)

        # 切 idle0
        evj(pg, """(async()=>{try{
          if(window.__l2play) window.__l2play('idle');
          await new Promise(r=>setTimeout(r,900));
          return 'ok';
        }catch(e){return String(e);}})()""")
        d0 = evj(pg, "window.__l2G5cDbg()")
        cf0 = (d0 or {}).get('cf') or {}
        chk('C2 阴性：idle0 ⇒ Param90=0',
            cf0.get('hit') is True and (cf0.get('put') or {}).get('val') == 0,
            'cf=%s' % cf0)

        # 消融：产品自带的 __l2G5cDisable 总开关（不碰数据对象，§237）
        pg.ev("window.__l2G5cDisable=true")
        time.sleep(0.5)
        da = evj(pg, "window.__l2G5cDbg()")
        cfa = (da or {}).get('cf') or {}
        chk('C3 消融：关掉总开关 ⇒ 不再写',
            cfa.get('hit') is False and da.get('disabled') is True,
            'cf=%s disabled=%s' % (cfa, da.get('disabled')))
        pg.ev("window.__l2G5cDisable=false")

        # C4 反向：播非 idle 动作期间应不命中
        # 组名从 #l2Motion 的 options 取（页面真实下拉，不是探针自造）
        c4 = evj(pg, """(async()=>{try{
          const s2=document.getElementById('l2Motion');
          const opts=s2?Array.from(s2.options||[]).map(o=>o.value).filter(Boolean):[];
          const non=opts.find(g=>!/^idle/i.test(g));
          if(non && window.__l2play) window.__l2play(non);
          await new Promise(r=>setTimeout(r,700));
          return JSON.stringify({non:non||null, n:opts.length});
        }catch(e){return JSON.stringify({err:String(e)});}})()""")
        print('  C4 非待机组:', json.dumps(c4, ensure_ascii=False)[:120])
        dc = evj(pg, "window.__l2G5cDbg()")
        cfc = (dc or {}).get('cf') or {}
        chk('C4 反向：非待机动作期间不写', cfc.get('hit') is False, 'cf=%s' % cfc)

        # ═══ delta（wuzang_3）═══
        r = open_model(pg, 'wuzang_3')
        chk('D0 模型打开', r.get('ok') is True, str(r)[:100])
        if not r.get('ok'):
            return 1

        d_neg = evj(pg, "window.__l2G5cDbg()")
        dl0 = (d_neg or {}).get('dl') or {}
        chk('D1 阴性：未按住 ⇒ delta 不生效', dl0.get('hit') is False, 'dl=%s' % dl0)

        inj = pg.ev("window.__l2DragInject('TouchDrag2')")
        print('  注入:', inj)
        time.sleep(0.8)
        d_pos = evj(pg, "window.__l2G5cDbg()")
        dl1 = (d_pos or {}).get('dl') or {}
        v1 = (dl1.get('put') or {}).get('val')
        chk('D2 阳性：按住 ⇒ delta=5 每帧写且 val>0',
            dl1.get('hit') is True and isinstance(v1, (int, float)) and v1 > 0
            and (dl1.get('put') or {}).get('pid') == 'touch_drag1',
            'dl=%s' % dl1)

        time.sleep(0.8)
        d_pos2 = evj(pg, "window.__l2G5cDbg()")
        v2 = ((d_pos2 or {}).get('dl') or {}).get('put', {}).get('val')
        chk('D2b 值随帧单调增', isinstance(v2, (int, float)) and isinstance(v1, (int, float))
            and v2 >= v1, 'v1=%s v2=%s' % (v1, v2))

        # 消融 delta：同一个产品总开关
        pg.ev("window.__l2G5cDisable=true")
        time.sleep(0.5)
        da2 = evj(pg, "window.__l2G5cDbg()")
        dla = (da2 or {}).get('dl') or {}
        chk('D3 消融：关掉总开关 ⇒ 不再写',
            dla.get('hit') is False and da2.get('disabled') is True,
            'dl=%s disabled=%s' % (dla, da2.get('disabled')))
        pg.ev("window.__l2G5cDisable=false")

        pg.ev("window.__l2DragClear()")
        time.sleep(0.4)
        d_rel = evj(pg, "window.__l2G5cDbg()")
        dlr = (d_rel or {}).get('dl') or {}
        chk('D4 松手 ⇒ delta 不生效', dlr.get('hit') is False, 'dl=%s' % dlr)

        print('\n' + '=' * 60)
        print('通过 %d / 共 %d' % (len(oks), len(oks) + len(fails)))
        if fails:
            print('失败:', ', '.join(fails))
            return 1
        print('全部通过')
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
