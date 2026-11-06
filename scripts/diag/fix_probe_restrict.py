# S413b restrict the probe to aerbien_3 only (and print its full costume table)
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\probe_stogs_failing.py'
Q = chr(39)


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    old = "MODELS = [" + Q + "aerbien_3" + Q + ", " + Q + "aersasi_2" + Q + ", " + Q + "aersasi_3" + Q + "]"
    new = "MODELS = [" + Q + "aerbien_3" + Q + "]"
    if old in text:
        text = text.replace(old, new, 1)
        io.open(P, 'w', encoding='utf-8', newline='').write(text)
        print('restricted to aerbien_3')
        return 0
    print('FAIL: anchor not found')
    return 1


if __name__ == '__main__':
    _sys.exit(main())