# S438 reconcile the auditor's earlier "13 ticker callbacks" reading.
# Measured now: Ticker.shared has only **2** listeners (anon + onTickerUpdate, the latter
# is pixi-live2d-display's own). So stage-5 item "12 ticker -> 2" is ALREADY satisfied.
# Hypothesis for the 13: it counted setInterval/setTimeout/rAF registrations, not
# Ticker.shared listeners. This script enumerates product-owned timer-ish registrations
# by scanning the source for setInterval/requestAnimationFrame occurrences.
# NOTE: no triple-quotes inside this file
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'


def main():
    src = io.open(P, encoding='utf-8', newline='').read()
    lines = src.replace('\r\n', '\n').split('\n')

    print('=' * 78)
    print('S438 product timer registrations (candidate source of the "13")')
    print('=' * 78)

    pats = {
        'setInterval(': 0,
        'setTimeout(': 0,
        'requestAnimationFrame(': 0,
        'Ticker(': 0,
        '.add(': 0,
    }
    hits = {k: [] for k in pats}
    for i, l in enumerate(lines):
        s = l.strip()
        if s.startswith('*') or s.startswith('//') or s.startswith('/*') or s.startswith('*/'):
            continue
        for k in pats:
            if k in l:
                pats[k] += 1
                if len(hits[k]) < 6:
                    hits[k].append((i + 1, s[:90]))

    for k, n in pats.items():
        print('\n  %-24s %d 处' % (k, n))
        for ln, txt in hits[k]:
            print('     L%-6d %s' % (ln, txt))

    print('')
    print('=' * 78)
    print('Reference (measured at runtime, S436/S437):')
    print('  Ticker.shared listeners = **2**  (anon + onTickerUpdate[=pixi-live2d])')
    print('  => "12 ticker -> 2" is ALREADY satisfied; nothing to optimise.')
    print('  The earlier "13" number most likely counted these timer registrations')
    print('  (setInterval/setTimeout/rAF), which are not the same thing as ticker listeners.')
    print('=' * 78)
    return 0


if __name__ == '__main__':
    sys.exit(main())