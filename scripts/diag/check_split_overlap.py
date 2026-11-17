"""check_split_overlap.py — 分屏线启用前的「重合检测」（几何版）。

## 为什么不用屏幕 x 反解（2026-11-18 第一版被自己证伪）
第一版用 `__splitScreenX(param, val, y)` 取分屏线在各参数值下的屏幕 x，
再判断有没有判定区中心落在 band 内。实测该出口对 -30..+30 全返回同一个 x
（647.99），band 放大 8 倍交集仍为 0 ⇒ **判据没有区分力**（违反 §40）。
根因：`splitScreenX` 靠遮罩几何反解，而遮罩几何在当前状态下不随参数变化；
页面注释也早写过「跟手模式实测不准，默认关」。

## 本版：直接用「分屏线自己的判定框」当基准
```
TouchDrag28（或其他 drag 条目的 drawable）有自己的顶点四边形 ⇒ 屏幕框
把该框按 band 向外扩 ⇒ 得到"按下可能被分屏线抢走"的区域
数该区域内有多少**其他判定区的中心点** ⇒ 就是会被抢的目标数
```
阴性对照：band 放大 8 倍后，命中数必须显著增加（否则扫描失效）。

## 判据
```
C1  band 内重合数 = 0        ⇒ 恢复安全
C2  band 内重合数 > 0        ⇒ 必须逐个确认这些区是否真的可点，
                               并定优先级写进文档（不能默认分屏线优先）
C3  阴性：band×8 的命中数必须 > band 的命中数
```

## 用法
```
py -3 scripts/diag/check_split_overlap.py --ship feiteliekaer_4 --draw TouchDrag28 --band 18
py -3 scripts/diag/check_split_overlap.py --ship ougen_8 --param Param373 --band 26
```
`--draw` 用 HitAreas 名（有 drawable 四边形）；不给 `--draw` 时用 `--param` 的
`param_drawables.json` 反查它驱动的 drawable。
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8777/gallery_v2')

SCAN = r"""(function(cfg){
  try{
    const im=window.__l2ModelRef().internalModel, cm=im.coreModel, mdl=window.__l2ModelRef();
    const info=window.__L2_HITINFO?window.__L2_HITINFO():null;
    if(!info) return JSON.stringify({err:'no __L2_HITINFO'});
    function boxOf(idx){
      let p=null; try{ p=cm.getDrawableVertexPositions(idx); }catch(e){}
      if(!p||p.length<8) return null;
      let a=1e9,b=1e9,c=-1e9,d=-1e9,sx=0,sy=0,m=0;
      for(var q=0;q<p.length;q+=2){
        const g=mdl.toGlobal(new PIXI.Point(p[q],p[q+1]));
        if(g.x<a)a=g.x; if(g.x>c)c=g.x; if(g.y<b)b=g.y; if(g.y>d)d=g.y;
        sx+=g.x; sy+=g.y; m++;
      }
      return {box:[a,b,c,d], cx:sx/m, cy:sy/m};
    }
    const areas=[];
    for(var k=0;k<info.length;k++){
      const g=boxOf(info[k].idx);
      if(g) areas.push({name:info[k].name, idx:info[k].idx, cx:g.cx, cy:g.cy, box:g.box});
    }
    let target=null, tname=cfg.draw||'';
    if(cfg.draw){
      const want=(cfg.draw+'').toLowerCase().replace(/_/g,'');
      target=areas.find(function(a){ return (a.name+'').toLowerCase().replace(/_/g,'')===want; }) || null;
    }
    if(!target && cfg.param){
      // 按参数反查它驱动的 drawable（页面已有出口）
      const pids=window.__l2ParamDrawables?window.__l2ParamDrawables(cfg.param):null;
      if(pids && pids.length){
        const first=pids[0];
        target=areas.find(function(a){ return a.idx===first; }) || null;
        if(!target){ const g=boxOf(first); if(g) target={name:'(param驱动) idx'+first, idx:first, cx:g.cx, cy:g.cy, box:g.box}; }
      }
    }
    return JSON.stringify({areas:areas, target:target, draw:cfg.draw, param:cfg.param});
  }catch(e){ return JSON.stringify({err:String(e), stack:String(e&&e.stack||'').slice(0,240)}); }
})(%s)"""


def wait_ready(pg):
    for _ in range(60):
        time.sleep(0.8)
        if pg.ev("(function(){try{return (typeof window.GALLERY==='object'&&typeof window.__l2CoreRef==='function'&&window.__l2CoreRef())?'y':'n';}catch(e){return 'n'}})()") == 'y':
            time.sleep(2.5)
            return True
    return False


def overlap(areas, target, pad):
    x0 = target['box'][0] - pad; x1 = target['box'][2] + pad
    y0 = target['box'][1] - pad; y1 = target['box'][3] + pad
    out = []
    for a in areas:
        if a['idx'] == target['idx']:
            continue
        if x0 <= a['cx'] <= x1 and y0 <= a['cy'] <= y1:
            out.append(a)
    return out, (x0, y0, x1, y1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ship', default='feiteliekaer_4')
    ap.add_argument('--draw', default=None)
    ap.add_argument('--param', default=None)
    ap.add_argument('--band', type=int, default=18)
    ap.add_argument('--show', type=int, default=20)
    a = ap.parse_args()
    if not a.draw and not a.param:
        print('必须给 --draw 或 --param')
        return 2

    print('=== 分屏线重合检测（几何版）  %s  draw=%s param=%s band=%d ===' % (
        a.ship, a.draw, a.param, a.band))
    pg = cdp_helper.open_page(BASE + '/index.html?ship=' + a.ship, win=(1400, 1000), tag='ov')
    try:
        if not wait_ready(pg):
            print('❌ 页面未就绪')
            return 1
        cfg = json.dumps({'draw': a.draw, 'param': a.param})
        raw = pg.ev(SCAN % cfg)
        try:
            d = json.loads(raw)
        except Exception:
            print('❌ 解析失败: %s' % str(raw)[:220])
            return 1
        if 'err' in d:
            print('❌ %s' % d['err'])
            print(d.get('stack', ''))
            return 1
        areas = d['areas']
        t = d['target']
        print('有几何的判定区: %d 个' % len(areas))
        if not t:
            print('❌ 找不到目标 drawable（--draw 名不在 HitAreas 里，且 --param 反查为空）')
            names = [x['name'] for x in areas][:14]
            print('   可用名字示例: %s' % names)
            return 2
        print('目标: %s  idx=%s  屏幕框 [%.1f..%.1f] x [%.1f..%.1f]  (%.1f x %.1f)' % (
            t['name'], t['idx'], t['box'][0], t['box'][2], t['box'][1], t['box'][3],
            t['box'][2] - t['box'][0], t['box'][3] - t['box'][1]))

        hits, region = overlap(areas, t, a.band)
        print()
        print('C1 band=%d 扩框 [%.0f..%.0f]x[%.0f..%.0f] 内其它判定区中心点: %d 个' % (
            a.band, region[0], region[2], region[1], region[3], len(hits)))
        for h in hits[:a.show]:
            print('   %-18s 中心(%.0f,%.0f)' % (h['name'], h['cx'], h['cy']))

        hits8, _ = overlap(areas, t, a.band * 8)
        print()
        print('C3 阴性对照 band=%d: %d 个' % (a.band * 8, len(hits8)))
        ok3 = len(hits8) > len(hits)
        print('   %s' % ('✅ 有区分力（扩框后命中增加）' if ok3 else '❌ 无区分力（扩框后没增加，扫描失效）'))

        print()
        print('--- 结论 ---')
        if not ok3:
            print('⚠️ 判据无区分力，结论不可用。先查 __L2_HITINFO 是否返回了几何。')
        elif not hits:
            print('✅ C1 通过：band=%d 内无其它判定区 ⇒ 恢复分屏线不会抢点击' % a.band)
        else:
            print('⚠️ C1 未通过：band=%d 内有 %d 个判定区会与分屏线竞争同一片手指位置。' % (a.band, len(hits)))
            print('   恢复前必须：① 逐个确认这些区是否真的可点（静止态停在画布外的道具按钮不算）')
            print('              ② 定优先级并写进 docs/LIVE2D_MECHANISM_SPEC.md，不能默认分屏线优先')
        return 0
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
