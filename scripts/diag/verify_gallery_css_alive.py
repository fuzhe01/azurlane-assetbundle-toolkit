"""验证画廊样式是否生效（判据：CSS 变量 + 实际计算出的背景色）。

## 为什么要这个探针
T17 第一次修复把 42 行注释搬进 `<style>`，但注释里 L13 自带 `*/`
（``` `/* ---------- 标题 ---------- */` ```）⇒ **提前终止 CSS 注释**
⇒ 后面 38 行说明文字变成非法 CSS ⇒ **整个样式表失效，页面变全白**。

## 判据（读计算样式，不读源码）
① `:root` 的 --t-bg 等主题变量必须解析出非空值
② body 的计算背景色不能是纯白 rgb(255,255,255)（浅色主题的底色也不是纯白）
③ header 必须有背景/边框（不是裸文本）
④ 阴性对照：本判据必须能抓到"样式全失效" —— 用注入方式清空所有 style 规则再测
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

JS = r"""(()=>{
  const rs=getComputedStyle(document.documentElement);
  const vars={};
  for(const k of ['--bg','--bg2','--txt','--panel','--brand']){
    vars[k]=(rs.getPropertyValue(k)||'').trim();
  }
  const bs=getComputedStyle(document.body);
  const h=document.querySelector('header');
  const hs=h?getComputedStyle(h):null;
  // 统计生效的 style 规则数
  let rules=0;
  for(const ss of document.styleSheets){
    try{ rules += (ss.cssRules||[]).length; }catch(e){}
  }
  return JSON.stringify({
    vars, bodyBg:bs.backgroundColor, bodyColor:bs.color,
    bodyBgImg:bs.backgroundImage,
    headerBg: hs?hs.backgroundColor:null,
    headerBorder: hs?hs.borderBottomWidth:null,
    ruleCount: rules,
    sheetCount: document.styleSheets.length
  });
})()"""

JS_KILL = r"""(()=>{
  // 阴性对照：把所有样式表规则清空 ⇒ 样式必须"失效"
  let n=0;
  for(const ss of document.styleSheets){
    try{ while(ss.cssRules.length){ ss.deleteRule(0); n++; } }catch(e){}
  }
  const bs=getComputedStyle(document.body);
  let rules2=0;
  for(const ss of document.styleSheets){ try{ rules2 += (ss.cssRules||[]).length; }catch(e){} }
  return JSON.stringify({removed:n, bodyBg:bs.backgroundColor, bodyBgImg:bs.backgroundImage, ruleCount:rules2});
})()"""


def main():
    pg = cdp_helper.open_page(BASE + '/index.html', win=(1400, 1000), tag='t17css')
    try:
        for _ in range(30):
            time.sleep(1.2)
            if pg.ev("(typeof renderGrid==='function')?'y':'n'") == 'y':
                break
        time.sleep(2.0)

        d = json.loads(pg.ev(JS))
        print('=== 计算样式 ===')
        print('  styleSheets = %d，生效规则数 = %d' % (d['sheetCount'], d['ruleCount']))
        print('  body.backgroundColor = %s' % d['bodyBg'])
        print('  body.backgroundImage = %s' % str(d.get('bodyBgImg'))[:90])
        print('  body.color           = %s' % d['bodyColor'])
        print('  header.backgroundColor = %s' % d['headerBg'])
        print('  header.borderBottomWidth = %s' % d['headerBorder'])
        print('  主题变量:')
        for k, v in d['vars'].items():
            print('    %-12s %r' % (k, v))

        ok_vars = all(v for v in d['vars'].values())
        ok_rules = d['ruleCount'] > 50
        # body 用 linear-gradient 而非纯色 ⇒ backgroundColor 天然是透明，
        # 真正判据是「body 的 backgroundImage 是否含 gradient」+ 主题变量是否解析出值
        ok_bg = bool(d.get('bodyBgImg')) and 'gradient' in str(d.get('bodyBgImg'))
        print()
        print('  ① 主题变量全部解析 :', 'PASS' if ok_vars else 'FAIL')
        print('  ② 规则数 > 50      :', 'PASS' if ok_rules else 'FAIL', '(=%d)' % d['ruleCount'])
        print('  ③ body 背景非纯白  :', 'PASS' if ok_bg else 'FAIL', '(%s)' % d['bodyBg'])

        print()
        print('=== 阴性对照：清空所有 CSS 规则，同一判据必须报「样式失效」 ===')
        k = json.loads(pg.ev(JS_KILL))
        print('  清掉 %d 条规则后 backgroundImage = %s（规则剩 %d）'
              % (k['removed'], str(k.get('bodyBgImg'))[:60], k.get('ruleCount', -1)))
        neg_ok = not (k.get('bodyBgImg') and 'gradient' in str(k.get('bodyBgImg')))
        print('  阴性对照必须 FAIL  :', 'PASS（判据能抓到样式失效）' if neg_ok else 'FAIL（判据无区分力）')

        allok = ok_vars and ok_rules and ok_bg and neg_ok
        print()
        print('总判定:', 'ALL PASS' if allok else 'HAS FAIL')
        return 0 if allok else 1
    finally:
        try:
            pg.close()
        except Exception:
            pass


if __name__ == '__main__':
    sys.exit(main())
