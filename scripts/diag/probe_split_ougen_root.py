#!/usr/bin/env python3
"""根因定位：ougen_8 的分屏线在**当前时刻**到底落在屏幕哪个 x，以及 Param373 为什么停在 0。

判据全读载荷：
  · Param373 的时间序列（play idle8 前后）
  · 每次采样时 __splitHitAt 的 sx（页面自己算的线位置）
  · 截图里「被揭开区间」的左端（像素）

只读。输出 .diag/split_ougen_root.json
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper  # noqa: E402

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=ougen_8'

SAMPLE = r"""(()=>{try{
  const c=window.__l2ModelRef().internalModel.coreModel;
  const i=c.getParameterIndex('Param373');
  const v=+c.getParameterValueByIndex(i).toFixed(4);
  const d=window.__l2SplitDbg(500);
  const row=(d&&d[1])||{};
  const pin=(window.__costumePinsByModel||{})['ougen_8']||{};
  const dt=(window.__l2DragTarget||{});
  const mm=window.__l2ModelRef().internalModel.motionManager;
  return JSON.stringify({
    v:v, sx:(row.sx!==undefined?+row.sx.toFixed(1):null),
    pin373:(pin['Param373']===undefined?null:pin['Param373']),
    dragTgt373:(dt['Param373']===undefined?null:dt['Param373']),
    cg:(mm&&mm._currentGroup)||null,
    hmm:(mm&&mm.currentGroup)||null
  });
}catch(e){return JSON.stringify({err:String(e)})}})()"""

HITSCAN = r"""(()=>{try{
  const r=document.querySelector('canvas').getBoundingClientRect();
  const res={};
  for(const cy of [300,500,700]){
    const hits=[];
    for(let x=Math.round(r.left); x<r.left+r.width; x+=2){
      const q=window.__splitHitAt(x, cy); if(q) hits.push(x);
    }
    res[cy]= hits.length? [hits[0], hits[hits.length-1], hits.length] : null;
  }
  return JSON.stringify(res);
}catch(e){return JSON.stringify({err:String(e)})}})()"""


def open_ok(tag):
    for attempt in range(4):
        try:
            pg = cdp_helper.open_page(URL, win=(1400, 1000), tag=tag + str(attempt))
            t0 = time.time()
            while time.time() - t0 < 45:
                if pg.ev("String(window.__l2ShipParamOk===true)") == 'true':
                    time.sleep(2.5)
                    return pg
                time.sleep(0.5)
            raise RuntimeError('模型未就位')
        except Exception as e:  # noqa: BLE001
            print('  开页尝试 %d 失败: %s' % (attempt + 1, str(e)[:110]))
            time.sleep(2.5)
    raise RuntimeError('开页失败')


def main():
    pg = open_ok('splroot')
    print('== 加载后（未播 idle8）==')
    for k in range(3):
        print(' ', pg.ev(SAMPLE))
        time.sleep(0.6)
    print('  hitScan:', pg.ev(HITSCAN))

    print('\n== 播 idle8 ==')
    print('  play ->', pg.ev("String(window.__l2play&&window.__l2play('idle8'))"))
    for k in range(8):
        time.sleep(0.4)
        print(' ', pg.ev(SAMPLE))
    print('  hitScan:', pg.ev(HITSCAN))

    print('\n== 手动设 Param373=9.42（idle8 末值）后扫描 ==')
    pg.ev("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
          "c.setParameterValueById('Param373',9.42);c.update();return 'ok'}catch(e){return 'ERR'}})()")
    time.sleep(0.4)
    print(' ', pg.ev(SAMPLE))
    print('  hitScan:', pg.ev(HITSCAN))

    print('\n== 逐个候选值扫描 sx 是否落在画布内 ==')
    for v in (0, 3, 6, 9.42, 12, 16, 20):
        pg.ev("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
              "c.setParameterValueById('Param373',%s);c.update();return 'ok'}catch(e){return 'ERR'}})()" % v)
        time.sleep(0.25)
        print('  v=%-6s %s' % (v, pg.ev(SAMPLE)))

    pg.ev("(()=>{try{const c=window.__l2ModelRef().internalModel.coreModel;"
          "c.setParameterValueById('Param373',0);c.update();return 'ok'}catch(e){return 'ERR'}})()")


if __name__ == '__main__':
    main()
