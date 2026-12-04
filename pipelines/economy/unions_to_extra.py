import json
u = json.load(open('/home/claude/econ/rate_out_unions.json')); banks = {'XOF': 'BCEAO (West African CFA franc)', 'XAF': 'BEAC (Central African CFA franc)', 'XCD': 'Eastern Caribbean Central Bank'}
json.dump({k: {'rate': v['rate'], 'asOf': v.get('since'), 'bank': banks.get(k), 'src': v.get('source')} for k, v in u.items() if v.get('rate') is not None}, open('/home/claude/econ/rates_extra.json', 'w'), indent=1)
