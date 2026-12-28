"""Puts the repo root on sys.path. GLOBE_GL=<globe.gl.min.js> serves globe.gl from a local file in every browser suite (for places
where jsDelivr is blocked). Every context starts without the boot power-on (BOOT in index.html), so the suites don't wait for it or race
it: pass new_context(boot_fx=True) to see it, or set BOOT_FX=1 to run any suite with it.
The globe is drawn on the graphics card (browser_gl.py) and the tests run at low priority. Run one suite at a time."""
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from browser_gl import low_priority  # noqa: E402

low_priority()

try:
    from playwright.sync_api import Browser
except ImportError:  # the pipeline suites run without playwright
    Browser = None

if Browser:
    _new = Browser.new_context

    def new_context(self, boot_fx=bool(os.environ.get('BOOT_FX')), **kw):
        c = _new(self, **kw)
        if not boot_fx:
            c.add_init_script("window.__atlasBoot='skip'")
        if os.environ.get('GLOBE_GL'):
            c.route('**/globe.gl.min.js', lambda r: r.fulfill(path=os.environ['GLOBE_GL'], content_type='application/javascript'))
        return c

    Browser.new_context = new_context
