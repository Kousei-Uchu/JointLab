"""JointLab: 3MF joint analysis and the standalone viewer server.

    from jointlab import analyze, serve, AnalysisError, __version__

    result = analyze("model.3mf", "out_dir", choice="all")

Where the viewer server keeps data, logs and saves is set by `home=` or JOINTLAB_HOME.
"""
from __future__ import annotations

import os

from .errors import AnalysisError
from .runlog import VERSION as __version__

__all__ = ["analyze", "serve", "create_server", "AnalysisError", "__version__"]


def analyze(model_path: str, out_dir: str, choice: str = "", run_log: str | None = None,
            keep_copies: bool = False) -> dict:
    """Analyze a 3MF model and write rig.json/model.glb/joints.json to out_dir.

    Writes only to out_dir (and run_log, if given). Returns the rig dict.
    Identical copies are solved once unless keep_copies is set.
    When the print needs bought parts, the dict has "slots" (and "magnets").
    """
    from .pipeline import analyze as _analyze
    return _analyze(model_path, out_dir, choice=choice, run_log=run_log, keep_copies=keep_copies)


def _server(port, home):
    if home is not None:
        os.environ["JOINTLAB_HOME"] = os.fspath(home)   # inherited by the solver subprocesses
    from . import server
    server.configure(port)
    return server


def serve(open_browser: bool = False, port: int | None = None, home: str | None = None):
    """Start the local web UI/server (blocking)."""
    return _server(port, home).serve(open_browser=open_browser)


def create_server(port: int | None = None, home: str | None = None):
    """Create the ThreadingHTTPServer without entering serve_forever(). Returns (httpd, port).

    For tests and embedding. The caller runs serve_forever() and shuts it down.
    """
    server = _server(port, home)
    os.makedirs(server.DATA, exist_ok=True)
    server.runlog.sweep()
    httpd = server.ThreadingHTTPServer(("127.0.0.1", server.PORT), server.H)
    return httpd, server.PORT
