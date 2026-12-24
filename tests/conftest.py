"""Shared test setup. GLOBE_GL=<globe.gl.min.js> serves globe.gl from a local file to every page, for machines where jsDelivr
is blocked (npm pack globe.gl@2.46.2, then package/dist/globe.gl.min.js)."""
import os, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

if os.environ.get('GLOBE_GL'):
    try:
        from playwright.sync_api import BrowserContext
    except ImportError:
        pass
    else:
        _new_page = BrowserContext.new_page

        def new_page(self):
            pg = _new_page(self)
            pg.route('**/globe.gl.min.js', lambda r: r.fulfill(path=os.environ['GLOBE_GL'], content_type='application/javascript'))
            pg.route('**/fonts.g*/**', lambda r: r.abort())
            return pg

        BrowserContext.new_page = new_page
