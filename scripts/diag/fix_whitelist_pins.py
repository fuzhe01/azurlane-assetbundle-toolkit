# S446 last unclassified write L9781 is the `_pinT` layer whose yield rule sits right
# above it: `if(drove && drove.has(k)) continue;`. My pins regex used \bpins\b which does
# not match `_pins[` (underscore prefix breaks the word boundary). Add `_pins` /
# `_pinT` / `drove.has` to the pins rule.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_core_whitelist.py'

OLD = r"if re.search(r'\bc2\.|\bcore2\.|\bpins\b', ctx):"
NEW = (r"if re.search(r'\bc2\.|\bcore2\.|\bpins\b|_pins\b|_pinT|drove\.has', ctx):"
       r"   # S446 `_pins[` / `_pinT` / `drove.has` are the posture-pin layer")


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S446' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    if OLD not in text.replace('\r\n', '\n'):
        print('FAIL: pins rule anchor not found')
        return 1
    text = text.replace(OLD.replace('\n', nl), NEW.replace('\n', nl), 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK added _pins/_pinT/drove.has to pins rule')
    return 0


if __name__ == '__main__':
    _sys.exit(main())