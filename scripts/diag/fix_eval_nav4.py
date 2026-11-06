# S409d nav_to_model needs base_url without touching `args`:
# attach the base url onto the Obs instance once in main (ob.base_url = a.url),
# and read it inside the functions.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\eval_behavior_spec.py'
CALL = 'nav_to_model(ob, args.url, sp.get("model") or "")'
NEWCALL = 'nav_to_model(ob, getattr(ob, "base_url", DEFAULT_URL), sp.get("model") or "")'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    n = text.count(CALL)
    if n == 0:
        print('nothing to change')
        return 0
    text = text.replace(CALL, NEWCALL)
    # 在 main 里 ob 构造之后设置 base_url
    old = 'ob = Obs(pg)'
    if old in text and 'ob.base_url' not in text:
        text = text.replace(old, old + '\n    ob.base_url = a.url   # S409d used by nav_to_model', 1)
        print('set ob.base_url in main')
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('replaced %d call(s)' % n)
    return 0


if __name__ == '__main__':
    _sys.exit(main())