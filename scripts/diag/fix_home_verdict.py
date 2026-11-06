# S431 update the verdict text of diag_home_vs_ship.py: it still says
# "曲线懒加载/分段导航 仍无症状 => 不做", which is obsolete because S430 HAS made the
# curve tables lazy (measured: detail page 137MB -> 34.8MB).
# Also add the new assertion: the two big curve tables must NOT appear on the home page.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\diag_home_vs_ship.py'

OLD = """    else:
        print(f'  ✅ 纯首页**不**加载语音表（words=0 voice=0），总计 {a.get("totalKB")}KB')
        print('     ⇒ 之前测到的 11.2MB 是 `?ship=` 触发的详情页，**不是首页性能问题**')
        print('     ⇒ 阶段5 的「曲线懒加载/分段导航」仍无症状 ⇒ 不做')
    return 0"""
NEW = """    else:
        print(f'  ✅ 纯首页**不**加载语音表（words=0 voice=0），总计 {a.get("totalKB")}KB')
        print('     ⇒ 之前测到的 11.2MB 是 `?ship=` 触发的详情页，**不是首页性能问题**')

    # S431 新增判据：两个大曲线表（合计 100.2MB）**不应该**出现在首页
    names = (a.get('names') or [])
    big = [n for n in names if n in ('motion_curve_sets.json', 'curve_nature.json')]
    if big:
        print('  ❌ 纯首页仍加载大曲线表: %s（合计 100.2MB，首页用不到）' % big)
    else:
        print('  ✅ 纯首页不加载两个大曲线表（motion_curve_sets 36.7MB + '
              'curve_nature 63.5MB = 100.2MB 已改为打开模型才加载，S430）')

    # 详情页应当加载它们（否则懒加载把功能弄坏了）
    detail_big = [n for n in (b.get('names') or [])
                  if n in ('motion_curve_sets.json', 'curve_nature.json')]
    print('  %s 详情页加载的大曲线表: %s'
          % ('✅' if detail_big else '⚠️', detail_big or '无（可能尚未触发 openShip）'))
    print('     首页 %s KB / 详情页 %s KB'
          % (a.get('totalKB'), b.get('totalKB')))
    return 0"""
PLACEHOLDER_DEF = 'def parse(s):'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S431' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: verdict anchor not found')
        return 1
    text = text.replace(OLD.replace('\n', nl), NEW.replace('\n', nl), 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK updated verdict + added curve-table assertions')
    return 0


if __name__ == '__main__':
    _sys.exit(main())