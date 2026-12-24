"""Print helper outputs in short form for review: python3 pipelines/calendar/v2/show.py ISO3 ..."""
import json
import sys
from pathlib import Path

for i in sys.argv[1:]:
    d = json.loads((Path(__file__).resolve().parent / 'out' / f'{i}.json').read_text())
    print('##', d['country'], '|', d.get('none_reason') or '')
    for e in d['elections']:
        n, l = e['next'], e.get('last') or {}
        print(f'  {e["type"]} | {e["body"]} | {"direct" if e["direct"] else "INDIRECT: " + str(e.get("system_note"))} | term {e.get("term_years")} | last {l.get("date")} cert {l.get("certified")}')
        print(f'    -> {n["status"]} {n.get("date") or n.get("latest")} | {n.get("rule")} | {n.get("sourceType")} {n.get("source")}' + (f' | postponed {n["postponed"]}' if n.get('postponed') else ''))
        if e.get('note'):
            print('    note:', e['note'])
    for r in d.get('review') or []:
        print('   *', r)
