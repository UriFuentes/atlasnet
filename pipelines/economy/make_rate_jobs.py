"""Split countries needing a policy-rate lookup (not covered by BIS, ECB or a currency anchor) into 6 Haiku jobs."""
import json, os
B = '/home/claude/econ/'; os.makedirs(B + 'rate_jobs', exist_ok=True); os.makedirs(B + 'rate_out', exist_ok=True)
rows = json.load(open(B + 'countries_iso.json'))
import csv
bis = {x['REF_AREA'] for x in csv.DictReader(open(B + 'raw/bis_cbpol.csv', encoding='utf-8-sig')) if x.get('OBS_VALUE') not in (None, '', 'NaN')}
todo = [r for r in rows if r['iso2'] and r['iso2'] not in bis and r['currency'] not in ('EUR','USD','XOF','XAF','XCD','AUD','NZD','GBP','DKK','CHF','INR','ZAR','XPF')]
for i in range(6):
    json.dump([{'country': r['name'], 'iso3': r['iso3'], 'currency': r['currency']} for r in todo[i::6]], open(B + f'rate_jobs/R{i}.json', 'w'), ensure_ascii=False, indent=0)
json.dump([{'country': 'BCEAO (West African CFA franc, XOF)', 'iso3': 'XOF', 'currency': 'XOF'}, {'country': 'BEAC (Central African CFA franc, XAF)', 'iso3': 'XAF', 'currency': 'XAF'}, {'country': 'ECCB (Eastern Caribbean dollar, XCD)', 'iso3': 'XCD', 'currency': 'XCD'}], open(B + 'rate_jobs/R6.json', 'w'))
print(len(todo), 'countries in R0-R5; currency unions in R6')
