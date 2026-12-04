import json
TT='https://www.10things.news/p/10-things-global-news-3rd-december-48b'
EU='https://www.euronews.com/video/2026/12/03/latest-news-bulletin-december-3rd-2026-morning'
S=[]
def s(**k): S.append(k)
s(id='nato-rubio',cat='diplomacy',level=2,place='Brussels, Belgium',lat=50.88,lng=4.42,
  countries=['United States','Poland','Ukraine','Germany','Russia'],
  headline='Rubio warns Ukraine war could spread as NATO splits over shooting down Russian missiles',
  summary='At a NATO foreign ministers’ meeting in Brussels, US Secretary of State Marco Rubio said Russia’s war risks spilling into other countries, pointing to airspace incursions and suspected sabotage. He signalled openness to a Polish-backed idea letting allies intercept missiles and drones over Ukraine in coordination with Kyiv. Germany was hesitant, and Secretary General Mark Rutte said allies have no consensus yet.',
  why='Shooting down Russian missiles over Ukraine itself would draw NATO members more directly into the war.',
  sources=[['Al Jazeera','https://www.aljazeera.com/tag/ukraine-russia-crisis/'],['Euronews',EU],['Guardian & PBS via 10 Things',TT]])
s(id='kyiv-strikes',cat='conflict',level=3,place='Kyiv, Ukraine',lat=50.45,lng=30.52,
  countries=['Ukraine','Russia','Germany'],
  headline='Russian strikes on Kyiv and Kharkiv kill dozens and damage the German embassy',
  summary='A wave of Russian drone and missile strikes hit Kyiv, Kharkiv and other cities on Wednesday. A drone exploded outside the German embassy in central Kyiv, setting cars on fire, a day after the British ambassador’s residence was damaged; Ukraine’s National Opera was also hit. Death tolls from Ukrainian officials rose through the day, with later counts at 25 or more nationwide, including at least 10 in Kyiv. Germany says its embassy will keep operating.',
  why='Repeated damage to Western diplomatic sites raises pressure on European governments to respond directly.',
  sources=[['AP via The Hill','https://thehill.com/homenews/ap/ap-international/'],['Kyiv Independent','https://kyivindependent.com/'],['The Standard (HK)','https://www.thestandard.com.hk/news/article/350310/Morning-Recap-December-3-2026']])
s(id='estonia-border',cat='conflict',level=2,place='Narva, Estonia',lat=59.37,lng=27.95,
  countries=['Estonia','Russia','Latvia'],
  headline='Estonia’s border shutdown with Russia takes hold as trucks back up at Latvia',
  summary='Estonia closed all its road crossings with Russia on December 1 for at least six months. Tallinn cites an attempted arson attack on drone maker Threod Systems that its security service attributes to Russian military intelligence. Moscow has called the move a “new Iron Curtain” and promised a response. Freight is now queuing at the Russian–Latvian border instead.',
  why='It removes one of the last EU land routes to Russia and shifts pressure onto Latvia’s crossings.',
  sources=[['Al Jazeera','https://aljazeera.com/news/2026/11/20/russia-complains-of-new-iron-curtain-as-estonia-shuts-its-borders'],['Euronews',EU]])
s(id='kim-xi',cat='diplomacy',level=2,place='Beijing, China',lat=39.91,lng=116.39,
  countries=['North Korea','China','South Korea','United States'],
  headline='Kim Jong Un wraps up his first state visit to China after two days of talks with Xi',
  summary='North Korean leader Kim Jong Un met Chinese President Xi Jinping on two consecutive days at Zhongnanhai, and the two agreed to deepen cooperation. Kim toured the industrial city of Tianjin before heading home. South Korea says Beijing has not accepted North Korea as a nuclear-armed state, and US Secretary of State Rubio said President Trump is not desperate for a summit with Kim.',
  why='Closer Beijing–Pyongyang ties give Kim political and economic backing while US talks stay frozen.',
  sources=[['SBS News','https://news.sbs.co.kr/english/article.do?news_id=N1008875138'],['AP via The Hill','https://thehill.com/homenews/ap/ap-international/'],['Reuters bulletin via Yahoo','https://sg.news.yahoo.com/latest-news-bulletin-december-3rd-060032347.html']])
s(id='china-japan',cat='conflict',level=2,place='East China Sea',lat=25.9,lng=124.6,
  countries=['China','Japan','Philippines'],
  headline='China flies combat-readiness patrols over the East China Sea as Japan tensions rise',
  summary='China announced air combat-readiness patrols over the East China Sea, calling them a response to Japanese “provocations”; Japan rejected the accusation on Thursday. The patrols follow a 35-hour standoff between the two coast guards near the Japanese-administered Senkaku Islands, which China calls Diaoyu. Beijing also criticised Japan–Philippines defence ties and Tokyo’s planned defence build-up.',
  why='Military signalling around the Senkakus raises the risk of an incident between Asia’s two largest economies.',
  sources=[['SCMP & Bloomberg via 10 Things',TT]])
s(id='iran-blockade',cat='trade',level=3,place='Strait of Hormuz',lat=26.57,lng=56.25,
  countries=['Iran','United States','Qatar','Pakistan'],
  headline='Iran vows to break the US naval blockade as inflation hits 85.8%',
  summary='Iran’s parliament speaker Mohammad Bagher Ghalibaf said Tehran will raise the cost of the US naval blockade unless Washington meets its negotiating demands. Annual inflation reached 85.8% and the dollar traded above 305,000 tomans on Tehran’s open market. Tehran has proposed reopening the Strait of Hormuz in exchange for lifting the blockade and oil sanctions, while Qatari and Pakistani mediation has stalled.',
  why='Hormuz carries a large share of the world’s oil, so any escalation moves global energy prices.',
  sources=[['Times of Israel & Guardian via 10 Things',TT]])
s(id='uae-sudan-quad',cat='diplomacy',level=2,place='Abu Dhabi, UAE',lat=24.45,lng=54.38,
  countries=['United Arab Emirates','Sudan','United States','Saudi Arabia','Egypt'],
  headline='UAE quits the US-led Sudan peace group',
  summary='The United Arab Emirates announced an immediate withdrawal from the Quad mediation group on Sudan, which also includes the US, Saudi Arabia and Egypt, citing disagreements over a ceasefire and a civilian transition. Sudan’s army-backed government welcomed the move; it has accused Abu Dhabi of backing the paramilitary RSF, which the UAE denies. Rubio urged regional powers to keep pushing for a humanitarian ceasefire.',
  why='The main diplomatic track for ending Sudan’s war, now in its fourth year, loses a key member.',
  sources=[['AP & Al Jazeera via 10 Things',TT]])
s(id='russia-petrol',cat='trade',level=2,place='Moscow, Russia',lat=55.75,lng=37.62,
  countries=['Russia','Ukraine','Belarus'],
  headline='Russian petrol output falls 24% after Ukrainian drone strikes on refineries',
  summary='Industry estimates put Russia’s November petrol production 24% below October, about 2.5 million tonnes, as drone attacks forced major refineries offline. That is roughly 20% short of normal domestic demand. Russia has been importing fuel by sea and possibly from Belarus, and Gazprom Neft has limited purchases at its filling stations.',
  why='Fuel shortages are one of the clearest signs of Ukraine’s long-range strikes hurting Russia’s home economy.',
  sources=[['Reuters & Moscow Times via 10 Things',TT]])
s(id='spain-election',cat='elections',level=1,place='Madrid, Spain',lat=40.42,lng=-3.70,
  countries=['Spain'],
  headline='Spain swings right: PP and Vox win a majority and Sánchez quits as Socialist leader',
  summary='In the November 29 snap election, Alberto Núñez Feijóo’s People’s Party won 132 seats and far-right Vox 52, together 184 of 350 seats, above the 176 needed for a majority. Pedro Sánchez’s Socialists fell to 116 seats, and Sánchez stepped down as party leader within a day. Turnout was about 79.5%.',
  why='A PP–Vox government would bring a far-right party into Spain’s national government for the first time since the Franco era.',
  sources=[['CNBC','https://www.cnbc.com/2026/11/30/spain-election-feijoo-sanchez.html'],['LSE EUROPP','https://blogs.lse.ac.uk/europpblog/2026/12/01/what-happened-in-spains-2026-general-election/']])
s(id='israel-coalition',cat='elections',level=2,place='Jerusalem',lat=31.77,lng=35.21,
  countries=['Israel'],
  headline='Eisenkot races a December 6 deadline to form Israel’s next government',
  summary='Gadi Eisenkot, whose Yashar party leads the anti-Netanyahu bloc after October’s election, has until December 6 to form a government, with a possible 14-day extension. He has signed deals with Yisrael Beytenu and The Democrats, giving him 36 of the Knesset’s 120 seats. Unity talks with Benjamin Netanyahu’s Likud have stalled, and the two sides accuse each other of blocking a deal; a minority government is also on the table.',
  why='The outcome decides whether Netanyahu’s long tenure ends or Israel heads toward another election.',
  sources=[['Times of Israel','https://timesofisrael.com/eisenkot-vows-to-form-government-within-8-days-accuses-likud-of-stalling-unity-talks/'],['Al Jazeera','https://aljazeera.com/news/2026/11/22/netanyahus-likud-eisenkots-yashar-end-coalition-talks-without-deal'],['AP via The Hill','https://thehill.com/homenews/ap/ap-international/']])
s(id='png-bougainville',cat='elections',level=2,place='Port Moresby, Papua New Guinea',lat=-9.44,lng=147.18,
  countries=['Papua New Guinea'],
  headline='Papua New Guinea’s parliament rejects Bougainville’s independence bid',
  summary='PNG’s parliament voted 81 to 25 on Bougainville’s independence, short of the required three-quarters majority, even though 97.7% of Bougainville voters backed independence in 2019. Prime Minister James Marape proposed another 15 years of self-government before a new vote. Bougainville’s president says he will keep pursuing independence through legal channels, while some regional leaders pledged a unilateral declaration next year.',
  why='The vote reopens the risk of instability in a region where a 1990s civil war killed up to 15,000 people.',
  sources=[['ABC News & Guardian via 10 Things',TT]])
s(id='china-space-weapon',cat='conflict',level=2,place='Low-Earth orbit',lat=38.87,lng=-77.06,space=True,
  countries=['United States','China'],
  headline='Pentagon confirms China tested a weapon in low-Earth orbit',
  summary='The Pentagon confirmed that China tested a space-based weapon in low-Earth orbit in October and called it a threat to US national security, without giving technical details. China’s foreign ministry said Beijing opposes weaponising space and called for arms-control talks. Washington acknowledged in September that it has deployed weapons in orbit too.',
  why='The 1967 Outer Space Treaty bans weapons of mass destruction in orbit but not conventional weapons, leaving this race largely unregulated.',
  sources=[['BBC & CNN via 10 Things',TT]])
s(id='nvidia-china',cat='trade',level=1,place='Washington, D.C.',lat=38.90,lng=-77.04,
  countries=['United States','China'],
  headline='Nvidia faces Congress over how its AI chips reached China',
  summary='Nvidia CEO Jensen Huang and the company’s general counsel met lawmakers on Capitol Hill who want to know how its restricted AI chips ended up in China. A source told reporters the Justice Department has subpoenaed Nvidia for help with chip-smuggling investigations.',
  why='Leaks of advanced chips undercut US export controls meant to slow China’s AI and military progress.',
  sources=[['The Standard (HK)','https://www.thestandard.com.hk/news/article/350310/Morning-Recap-December-3-2026']])
s(id='uk-china-embassy',cat='diplomacy',level=1,place='London, United Kingdom',lat=51.51,lng=-0.13,
  countries=['United Kingdom','China'],
  headline='UK summons China’s ambassador over stun-gun threats at its London embassy',
  summary='Britain summoned China’s ambassador after reports that guards at the Chinese embassy in London threatened protesters with stun guns, which are illegal in the UK.',
  why='Embassy security incidents test how firmly London is willing to push back on Beijing.',
  sources=[['Just Security','https://www.justsecurity.org/166508/early-edition-december-2-2026/']])
s(id='osce-lugano',cat='diplomacy',level=1,place='Lugano, Switzerland',lat=46.0,lng=8.95,
  countries=['Switzerland','Ukraine','Russia','United States'],
  headline='OSCE foreign ministers meet in Lugano with the forum’s future in doubt',
  summary='Top diplomats from Europe and North America gather in Lugano, Switzerland, on Thursday for the annual OSCE ministerial meeting. They are trying to keep one of the world’s largest security forums working while the Ukraine war remains deadlocked.',
  why='The OSCE is one of the few bodies where Russia and the West still sit at the same table.',
  sources=[['Reuters bulletin via Yahoo','https://sg.news.yahoo.com/latest-news-bulletin-december-3rd-060032347.html']])
s(id='cyprus-schengen',cat='diplomacy',level=1,place='Nicosia, Cyprus',lat=35.17,lng=33.36,
  countries=['Cyprus'],
  headline='Brussels backs Cyprus’s bid to join the Schengen area',
  summary='The EU gave Cyprus the green light in its bid to join Schengen, Europe’s passport-free travel zone, Euronews reported. Joining still requires the agreement of all EU member states.',
  why='Cyprus’s entry has long been complicated by the island’s division.',
  sources=[['Euronews',EU]])
s(id='duterte-icc',cat='elections',level=1,place='The Hague, Netherlands',lat=52.07,lng=4.30,
  countries=['Philippines','Netherlands'],
  headline='Duterte pleads not guilty as his ICC trial gets under way',
  summary='Former Philippine president Rodrigo Duterte pleaded not guilty to crimes against humanity over killings in his “war on drugs” as his trial opened this week at the International Criminal Court. He is the first former Asian head of state to be tried there. Prosecution witnesses are scheduled through December 15.',
  why='The case tests whether international courts can hold former leaders to account for state violence.',
  sources=[['ICC','https://www.icc-cpi.int/news/duterte-case-trial-open-30-november-2026'],['Philstar','https://www.philstar.com/bansa/2026/11/28/2573123/duterte-enter-plea-first-day-trial']])
s(id='buffett',cat='other',level=1,place='Omaha, United States',lat=41.26,lng=-95.94,
  countries=['United States'],
  headline='Warren Buffett dies at 96',
  summary='Berkshire Hathaway said its chairman emeritus Warren Buffett died peacefully on December 1, aged 96. He built Berkshire from a failing textile mill into a roughly $1 trillion conglomerate and stepped down as chairman in September. Most of his fortune, estimated at $150–160 billion, is set to go to family foundations.',
  why='Buffett’s value-investing approach shaped generations of investors worldwide.',
  sources=[['Berkshire Hathaway','https://www.berkshirehathaway.com/dec0126.pdf'],['ABC News','https://abcnews.com/US/warren-buffett-legendary-investor-philanthropist-dies-age-96/story?id=138581758'],['Al Jazeera','https://www.aljazeera.com/news/2026/12/2/what-happens-to-warren-buffetts-160bn-fortune-after-his-death']])
s(id='famine-warning',cat='other',level=3,place='Darfur, Sudan',lat=13.6,lng=25.3,
  countries=['Sudan','South Sudan','Somalia'],
  headline='UN chief warns of rising famine risk in Sudan, South Sudan and Somalia',
  summary='UN Secretary-General Antonio Guterres warned that famine risk is rising in Sudan, South Sudan and Somalia, driven by conflict, El Niño-linked climate shocks and food prices. More than 19 million people in Sudan face acute food insecurity. Aid programmes are less than half funded, a gap of about $2.8 billion.',
  why='UN food agencies say aid to the worst-hit countries fell by nearly two-thirds between 2022 and 2025.',
  sources=[['Al Jazeera & UN via 10 Things',TT],['Reuters via Al-Monitor','https://www.al-monitor.com/originals/2026/11/un-warns-famine-risks-rising-hunger-hotspots-increase']])
s(id='us-upf',cat='other',level=1,place='Washington, D.C.',lat=38.88,lng=-77.02,
  countries=['United States'],
  headline='US proposes its first federal definition of ultra-processed foods',
  summary='The US government proposed its first official definition of ultra-processed foods, covering products with artificial colours, chemical preservatives and some sweeteners, thickeners and flavourings. Infant formula and foods meeting federal nutrition standards are exempt. A 30-day public comment period follows, and any rules would need separate rulemaking.',
  why='A common definition could shape future food labels, school meals and research.',
  sources=[['Reuters & NYT via 10 Things',TT]])
for x in S:
    x['sources']=[{'name':a,'url':b} for a,b in x['sources']]
    x.setdefault('space',False); x['thread']=[]
doc={'updated':'2026-12-03T08:00:00-04:00','note':'Summaries written by Claude from the linked reporting.','days':[{'date':'2026-12-03','stories':S}]}
json.dump(doc,open('/home/claude/atlas/data/news.json','w'),ensure_ascii=False,indent=1)
names=set(f['properties']['n'] for f in json.load(open('/home/claude/atlas/data/countries.json'))['features'])
bad=[c for x in S for c in x['countries'] if c not in names]
print(len(S),'stories; unknown countries:',bad)
from collections import Counter; print(Counter(x['cat'] for x in S))
