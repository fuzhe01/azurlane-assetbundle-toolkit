"""G1 验证：`state_sets(键=区名)` 区名形态的**载荷级**判据。

## 背景
`_zoneStateFor(drawName)` 是页面解析「区名键 state_sets」的入口。
修复前它有 `!e.param` 前置，把 feiteliekaer_4 两条 `param_was_action:true`
的行挡掉（参数名被搬到 `action` 字段）。修复后按 moc3 参数表回退。

## 判据（DoD 6.5：读返回值，不读状态标签）
阳性：`__l2ZoneStateFor('TouchDrag7')` 必须返回
       `{touch_drag49: 1}`（该行 action=touch_drag49，ss={TouchDrag7:1,...}）
阴性①：传入不在任何 state_sets 键里的区名必须返回 `null`（证明不是恒返回）
阴性②：一个**不含** param_was_action 回退必要的样本（普通 e.param 行）
        必须仍返回原值（证明修复没破坏既有 43 行）
消融：把 `window.__MOC3_PARAMS` 临时清空 ⇒ 回退必须失效（证明判据真的
      依赖 moc3 而不是硬放行）

## 数据（已核）
feiteliekaer_4 两条 param 空行：
  action=touch_drag49  ss={TouchDrag7:1, TouchIdle22:0, TouchIdle32:0, TouchIdle37:0}
  action=touch_drag50  ss={TouchDrag8:1, TouchIdle22:0, ...}
两者都在 moc3_params.json 的 feiteliekaer_4 列表里（实测 True）。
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


def main():
    pg = cdp_helper.open_page(BASE + '/index.html', win=(1400, 1000), tag='g1')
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

        # 打开 feiteliekaer_4
        js_open = """(async()=>{ try{
          const key='feiteliekaer_4';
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
        r = evj(pg, js_open)
        print('  打开:', json.dumps(r, ensure_ascii=False)[:180])
        chk('D1 模型打开', not r.get('err') and r.get('ok') is True, str(r)[:120])
        if r.get('err'):
            return 1

        # 出口存在性（只是前置，不是判据）
        has = pg.ev("typeof window.__l2ZoneStateFor")
        chk('D1b 出口可调用', has == 'function', 'typeof=%s' % has)
        if has != 'function':
            return 1

        # ── 阳性：param_was_action 回退必须解析出目标参数 ──
        pos = evj(pg, "window.__l2ZoneStateFor('TouchDrag7')")
        print('  阳性 TouchDrag7:', json.dumps(pos, ensure_ascii=False)[:220])
        val7 = (pos or {}).get('val')
        chk('D2 阳性：TouchDrag7 → touch_drag49=1',
            isinstance(val7, dict) and val7.get('touch_drag49') == 1,
            'val=%s' % val7)

        pos8 = evj(pg, "window.__l2ZoneStateFor('TouchDrag8')")
        val8 = (pos8 or {}).get('val')
        chk('D2b 阳性：TouchDrag8 → touch_drag50=1',
            isinstance(val8, dict) and val8.get('touch_drag50') == 1,
            'val=%s' % val8)

        # ── 阴性①：不存在的区名必须 null（证明不是恒返回）──
        neg = evj(pg, "window.__l2ZoneStateFor('__NO_SUCH_ZONE__')")
        chk('D3 阴性①：未知区名 → null',
            (neg or {}).get('val') is None, 'val=%s' % (neg or {}).get('val'))

        # ── 阴性②：既有 e.param 行不受影响（TouchIdle22 在两条回退行里也有，
        #    取一个只在原有非空 param 行出现的键做对照）──
        #    实测：找一行 e.param 非空且 ss 含该键的区名
        ctrl = evj(pg, """(()=>{try{
          const rr=(window.__l2Rows&&window.__l2Rows())||[];
          for(const e of rr){
            if(e.state_sets && e.param && e.state_type===2){
              for(const k in e.state_sets){
                if(typeof e.state_sets[k]==='number')
                  return JSON.stringify({k:k, expectParam:e.param, expectVal:e.state_sets[k]});
              }
            }
          }
          return JSON.stringify({k:null});
        }catch(e){return JSON.stringify({err:String(e)});}})()""")
        print('  对照行:', json.dumps(ctrl, ensure_ascii=False)[:180])
        if ctrl.get('k'):
            c = evj(pg, "window.__l2ZoneStateFor(%s)" % json.dumps(ctrl['k']))
            cv = (c or {}).get('val')
            chk('D4 阴性②：既有 e.param 行仍返回原参数',
                isinstance(cv, dict) and cv.get(ctrl['expectParam']) == ctrl['expectVal'],
                'val=%s' % cv)
        else:
            chk('D4 阴性②：既有 e.param 行仍返回原参数', False, '找不到对照行')

        # ── 消融：清掉 moc3 表 ⇒ 回退必须失效（证明判据真的依赖 moc3）──
        # ⚠️ __MOC3_PARAMS 是 Object.defineProperty 定义的 **getter**，
        #    直接 `window.__MOC3_PARAMS={}` 是无效赋值（第一版消融因此假绿）。
        #    必须用 defineProperty 临时覆写成 {}，再 defineProperty 恢复 getter。
        abl = evj(pg, """(()=>{try{
          const d=Object.getOwnPropertyDescriptor(window,'__MOC3_PARAMS');
          const savedGet=d&&d.get;
          Object.defineProperty(window,'__MOC3_PARAMS',{get(){return {};},configurable:true});
          let v=null;
          try{ v=JSON.parse(window.__l2ZoneStateFor('TouchDrag7')).val; }catch(e){}
          Object.defineProperty(window,'__MOC3_PARAMS',{get:savedGet,configurable:true});
          const back=JSON.parse(window.__l2ZoneStateFor('TouchDrag7')).val;
          return JSON.stringify({val:v, back:back});
        }catch(e){return JSON.stringify({err:String(e)});}})()""")
        print('  消融:', json.dumps(abl, ensure_ascii=False)[:180])
        av = abl.get('val') or {}
        chk('D5 消融：moc3 清空后回退行消失（不硬放行）',
            'touch_drag49' not in av and av.get('touch_drag32') == 1,
            'val=%s' % av)
        chk('D5b 消融恢复 getter 后回退回来',
            ((abl.get('back') or {}).get('touch_drag49') == 1),
            'back=%s' % abl.get('back'))

        # ── 恢复后仍可用（证明消融没留副作用）──
        back = evj(pg, "window.__l2ZoneStateFor('TouchDrag7')")
        chk('D6 消融恢复后仍解析',
            ((back or {}).get('val') or {}).get('touch_drag49') == 1,
            'val=%s' % (back or {}).get('val'))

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
