"""Where JointLab's code lives, and where it writes."""
import os

PKG = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.dirname(PKG)


def home():
    """Folder holding data/, logs/, saves/ and demo_3mfs/.

    JOINTLAB_HOME if set. Otherwise the repo folder when run from a source checkout,
    and ~/.jointlab when installed.
    """
    chosen = os.environ.get('JOINTLAB_HOME')
    if chosen:
        return os.path.abspath(os.path.expanduser(chosen))
    if os.path.exists(os.path.join(_PARENT, 'pyproject.toml')) and os.path.exists(os.path.join(_PARENT, 'standalone.py')):
        return _PARENT
    return os.path.join(os.path.expanduser('~'), '.jointlab')


def child_env():
    """Environment for a Python subprocess that must import this same copy of jointlab."""
    old = os.environ.get('PYTHONPATH')
    return {**os.environ, 'PYTHONPATH': _PARENT + (os.pathsep + old if old else '')}
