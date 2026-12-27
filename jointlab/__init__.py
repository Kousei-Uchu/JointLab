"""JointLab: importable API for 3MF joint analysis and the standalone viewer server.

This package is a thin facade over the existing JointLab modules so the project can be
imported as a module while remaining usable in standalone/script form.

Example:
    from jointlab import analyze, serve, __version__

    result = analyze("model.3mf", "out_dir", choice="")
    serve(open_browser=True)
"""
from __future__ import annotations

import os
import sys

# Ensure the project root (where the solver modules live) is importable.
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from runlog import VERSION as __version__  # noqa: E402

__all__ = ["analyze", "serve", "create_server", "__version__"]


def analyze(model_path: str, out_dir: str, choice: str = "", run_log: str | None = None) -> dict:
    """Analyze a 3MF model and write rig.json/model.glb/joints.json to out_dir.

    Returns the rig/result dict. This does not change solver behavior; it exposes the
    existing analyze pipeline as a callable function.
    """
    from analyze import analyze as _analyze
    return _analyze(model_path, out_dir, choice=choice, run_log=run_log)


def serve(open_browser: bool = False, port: int | None = None):
    """Start the JointLab local web UI/server (blocking).

    If port is provided, it overrides JOINTLAB_PORT for this process.
    """
    if port is not None:
        os.environ["JOINTLAB_PORT"] = str(port)
        # server.py reads PORT at import time; reload if already imported.
        import importlib
        import server as _server
        importlib.reload(_server)
        return _server.serve(open_browser=open_browser)
    from server import serve as _serve
    return _serve(open_browser=open_browser)


def create_server(port: int | None = None):
    """Create the ThreadingHTTPServer without entering serve_forever().

    Useful for embedding/tests. Returns (httpd, port).
    """
    if port is not None:
        os.environ["JOINTLAB_PORT"] = str(port)
    import importlib
    import server as _server
    importlib.reload(_server)
    os.makedirs(_server.DATA, exist_ok=True)
    _server.runlog.sweep()
    from http.server import ThreadingHTTPServer
    httpd = ThreadingHTTPServer(("127.0.0.1", _server.PORT), _server.H)
    return httpd, _server.PORT
