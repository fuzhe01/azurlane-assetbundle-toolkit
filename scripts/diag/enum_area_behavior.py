"""feiteliekaer_4 判定区实测：哪些区点了没反应，分别属于哪一类。

## 用户诉求
「任意一个 live2d 模型（无视画廊机制）的互动效果都应与游戏中该皮肤在秘书舰满好感下的效果一致」

## 本脚本只做一件事：**把「点了没反应」变成可分类的清单**
对每个判定区：
  ① 用产品出口 `__l2ActionFor(draw)` 看会播什么（action / type）
  ② 用 `__l2RelLive()` 看是不是 relation 联动行
  ③ 用 `__l2Rows()` 看该行原始字段（param / at / relation / action_list）
  ⇒ 归类：
     OK_ACTION   有 action ⇒ 点击播动作（正常）
     OK_RELATION 有 relation.xy ⇒ 拖动改参数（正常，但**点击不该有动作**）
     OK_PARAM    有 param 且 kind=drag/circle ⇒ 拖动改参数（正常）
     DEAD        action/param/relation 全无 ⇒ **真·点了没反应**（需分类：真源就没有 vs 我们漏了）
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
MODEL = os.environ.get('M', 'feiteliekaer_4')

JS = r"""(()=>{try{
  const rows=(window.__l2Rows&&window.__l2Rows())||[];
  const out=[];
  for(const r of rows){
    const d=r.draw;
    if(!d) continue;
    let am=null;
    try{ am=window.__l2ActionFor?window.__l2ActionFor(d):null; }catch(e){}
    out.push({
      draw:d, kind:r.kind, type:r.type,
      param:r.param||null,
      action:(r.action&&String(r.action))||null,
      action_list:Array.isArray(r.action_list)? r.action_list.length : null,
      at_type:(r.at&&r.at.type)||null,
      at_keys:r.at?Object.keys(r.at).join(','):'',
      has_rel:!!(r.relation&&r.relation.xy),
      rel:r.relation&&r.relation.xy? r.relation.xy : null,
      ignore_action:r.ignore_action,
      am_action:(am&&am.action)||null,
      am_type:(am&&am.type)!=null?am.type:null
    });
  }
  return JSON.stringify({n:rows.length, rows:out});
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def jl(s, d=None):
    try:
        return json.loads(s) if isinstance(s, str) else (s if s is not None else d)
    except Exception:
        return d


def main():
    pg = cdp_helper.open_page(BASE + '?ship=' + MODEL, win=(1400, 1000), tag='enum')
    try:
        ok = False
        for _ in range(40):
            time.sleep(1.2)
            st = pg.ev("(typeof window.__l2Rows==='function')?'y':'n'")
            if st == 'y':
                ok = True
                break
        print('模型 %s 就绪: %s' % (MODEL, ok))
        if not ok:
            return 1
        time.sleep(2.5)

        d = jl(pg.ev(JS), {})
        rows = d.get('rows') or []
        print('行数 %d' % len(rows))
        print()

        buckets = {'OK_ACTION': [], 'OK_RELATION': [], 'OK_PARAM': [], 'DEAD': [], 'OTHER': []}
        for r in rows:
            if r.get('action') or r.get('action_list') or r.get('am_action'):
                buckets['OK_ACTION'].append(r)
            elif r.get('has_rel'):
                buckets['OK_RELATION'].append(r)
            elif r.get('param') and r.get('kind') in ('drag', 'circle'):
                buckets['OK_PARAM'].append(r)
            elif not r.get('param') and not r.get('has_rel') and not r.get('action'):
                buckets['DEAD'].append(r)
            else:
                buckets['OTHER'].append(r)

        for name in ('OK_ACTION', 'OK_RELATION', 'OK_PARAM', 'OTHER', 'DEAD'):
            lst = buckets[name]
            print('=== %-12s %3d 个 ===' % (name, len(lst)))
            for r in lst:
                print('  %-14s kind=%-7s type=%-4s param=%-16s rel=%-22s at=%s'
                      % (r['draw'], r.get('kind'), r.get('type'), str(r.get('param'))[:16],
                         (json.dumps(r.get('rel'), ensure_ascii=False)[:22] if r.get('rel') else '-'),
                         str(r.get('at_keys'))[:40]))
            print()

        # 判据：DEAD 必须是**真源就没有任何行为**的行
        print('=' * 96)
        print('结论：')
        print('  DEAD（action/param/relation 全无）= %d 个' % len(buckets['DEAD']))
        if buckets['DEAD']:
            print('  ⇒ 这些区在真源里本来就没配行为（点不动是**正确**的）')
            print('  ⇒ 需要与真源 ship_l2d.json 逐行核对确认（本脚本只列清单）')
        hn = [r for r in buckets['OK_RELATION'] if not r['param']]
        if hn:
            print('  ⚠️ 有 %d 个 relation 联动行 **param 为空**：' % len(hn))
            print('     这些行进不了 dragForAll（它要求 param 非空）')
            print('     ⇒ 只能走 relDown 路径（拖动改参数），**点击不会有动作** —— 与真源一致吗？需核')
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
