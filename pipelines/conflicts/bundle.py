"""Pack / unpack the pipeline's state (helper and control outputs, overrides, UN seats, frozen seeds, generated regions,
last month's UCDP candidates) into one JSON file, so the cloud monthly run can keep it in the artifact as
tools/conflicts/state.json (the artifact holds at most 512 files).

Usage: python -m pipelines.conflicts.bundle pack <out.json> | unpack <state.json>"""
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DIRS = ('helper_out', 'control_out')
FILES = ('overrides.json', 'un_seats.json', 'frozen_seed.json', 'generated_regions.json', 'prev_candidates.json')


def pack(here=HERE):
    rd = lambda p: json.load(open(p, encoding='utf-8'))
    S = {d: {os.path.basename(p): rd(p) for p in sorted(glob.glob(f'{here}/{d}/*.json'))} for d in DIRS}
    S['files'] = {f: rd(f'{here}/{f}') for f in FILES if os.path.exists(f'{here}/{f}')}
    return S


def unpack(S, here=HERE):
    w = lambda p, o: json.dump(o, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for d in DIRS:
        os.makedirs(f'{here}/{d}', exist_ok=True)
        for name, o in S.get(d, {}).items():
            w(f'{here}/{d}/{name}', o)
    for name, o in S.get('files', {}).items():
        w(f'{here}/{name}', o)


if __name__ == '__main__':
    if sys.argv[1] == 'pack':
        json.dump(pack(), open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    else:
        unpack(json.load(open(sys.argv[2], encoding='utf-8')))
