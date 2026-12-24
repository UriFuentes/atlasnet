"""Scripts and research files of the monthly politics refresh as one JSON file ({path: text}), kept in the artifact as
tools/politics/state.json: the scheduled run starts without this repo, and the artifact holds at most 512 files.
Usage (from the repo root): python pipelines/politics/state_bundle.py pack <state.json> | unpack <state.json>
After a monthly run, `unpack` the live copy here to bring the repo up to date."""
import json, pathlib, sys
GLOBS = ('pipelines/politics/state_bundle.py', 'pipelines/worldpol/*.py', 'pipelines/worldpol/*.md', 'pipelines/worldpol/*.json', 'pipelines/worldpol/helper_out/*.json',
         'pipelines/calendar/calendar_status.py', 'pipelines/calendar/v2/build.py', 'pipelines/calendar/v2/validate.py', 'pipelines/calendar/v2/*.md', 'pipelines/calendar/v2/out/*.json')


def pack(root):
    return {p.relative_to(root).as_posix(): p.read_text(encoding='utf-8') for g in GLOBS for p in sorted(root.glob(g))}


def unpack(state, root):
    for rel, text in state.items():
        p = (root / rel).resolve()
        if not p.is_relative_to((root / 'pipelines').resolve()): raise ValueError(rel)
        p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding='utf-8')


if __name__ == '__main__':
    root, f = pathlib.Path.cwd(), pathlib.Path(sys.argv[2])
    if sys.argv[1] == 'pack': f.write_text(json.dumps(pack(root), ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    else: unpack(json.loads(f.read_text(encoding='utf-8')), root)
    print(sys.argv[1], f, f.stat().st_size, 'bytes')
