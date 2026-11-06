# S407c the state_set expect has no 'value' key (it has op_kind/formula),
# so `if ch and exp_v is not None` never fired. Judge purely from listener_data.change.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\classify_spec_failures.py'

OLD = "            if ch and exp_v is not None:"
NEW = "            if ch:      # S407c do NOT gate on exp_v: state_set expect has no 'value'"


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if OLD not in text:
        print('FAIL: anchor not found')
        return 1
    text = text.replace(OLD, NEW, 1)
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK')
    return 0


if __name__ == '__main__':
    _sys.exit(main())