"""How the browser tests and timing scripts draw the globe: ARGS for chromium.launch().
On Windows and macOS they use the graphics card. SwiftShader draws on the CPU and takes every core, so it is the default only on Linux
(the cloud sessions have no graphics card). Choose one with `gpu` or `swiftshader` on a script's command line, or ATLAS_GL=gpu|swiftshader."""
import os
import sys

MODE = next((a for a in sys.argv[1:] if a in ('gpu', 'swiftshader')), None) or os.environ.get('ATLAS_GL') \
    or ('swiftshader' if sys.platform.startswith('linux') else 'gpu')
ARGS = {'gpu': ['--enable-gpu', '--ignore-gpu-blocklist'] + {'win32': ['--use-angle=d3d11'], 'darwin': ['--use-angle=metal']}.get(sys.platform, []),
        'swiftshader': ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist']}[MODE]


def low_priority():
    """the tests and the browsers they start give way to everything else on the computer"""
    if os.name == 'nt':
        import ctypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x4000)  # BELOW_NORMAL_PRIORITY_CLASS, inherited by child processes
    else:
        os.nice(10)
