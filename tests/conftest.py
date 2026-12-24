"""Puts the repo root on sys.path. GLOBE_GL=<globe.gl.min.js> serves globe.gl from a local file in every browser suite (for places
where jsDelivr is blocked)."""
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

if os.environ.get('GLOBE_GL'):
    from playwright.sync_api import Browser
    _new = Browser.new_context

    def new_context(self, **kw):
        c = _new(self, **kw)
        c.route('**/globe.gl.min.js', lambda r: r.fulfill(path=os.environ['GLOBE_GL'], content_type='application/javascript'))
        return c

    Browser.new_context = new_context
