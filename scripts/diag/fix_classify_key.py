# S407b fix the observed key: 'after_value' -> 'after' (the eval result uses 'after')
# Justification (verified from the real eval JSON):
#   observed = {"baseline":0.0, "after":0.0, "want":1.0, "play_ret":true, ...}
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\classify_spec_failures.py'
TARGET = 'after_value'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    n = text.count(TARGET)
    if n == 0:
        print('nothing to replace')
        return 0
    text = text.replace(TARGET, 'after')
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('replaced %d occurrence(s) of %s' % (n, TARGET))
    return 0


if __name__ == '__main__':
    _sys.exit(main())