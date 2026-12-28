"""Arcs in News have no ring at the story's location when they launch (it ran into the marker's own ripple and ping); the ripple where
they land stays, and so does the launch ring of the other modes. Needs the local server: python -m http.server 8765 --directory site."""
import json

from test_stack_ui import FIX, browser, boot  # noqa: F401  (browser is the shared fixture)

# which ends of the arcs have a ring: aQ.x is 0 at the origin, 1 at the target; one entry per quad
ENDS = '''()=>{const A=__atlas.ARC,q=A.meshes[1].geometry.attributes.aQ,o=[];for(let i=0;i<q.count;i+=4)o.push(q.array[i*4]);
  return {arcs:A.list.length,origin:o.filter(x=>x===0).length,target:o.filter(x=>x===1).length,index:A.meshes[1].geometry.index.count}}'''


def test_no_launch_ring_in_news(browser):  # noqa: F811
    st = next(s for s in FIX['days'][0]['stories'] if s['id'] == 'jer')
    old, st['countries'] = st['countries'], ['Israel', 'Iran', 'Egypt', 'Turkey']
    try:
        pg = boot(browser)
    finally:
        st['countries'] = old
    pg.evaluate("__atlas.openStory(__atlas.MK.L.find(m=>m.s.id==='jer').s)")
    pg.wait_for_function('__atlas.ARC.list.length>1&&__atlas.ARC.meshes.length===2', timeout=10000)
    e = pg.evaluate(ENDS)
    assert e['origin'] == 0 and e['target'] == e['arcs'] and e['index'] == 6 * e['arcs'], json.dumps(e)
    # the other modes call ARC.set without the switch and keep the ring
    pg.evaluate('__atlas.ARC.set(__atlas.ARC.list)')
    e = pg.evaluate(ENDS)
    assert e['origin'] == e['target'] == e['arcs'], json.dumps(e)
    assert not pg.errors
