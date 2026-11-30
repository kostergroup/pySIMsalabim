"""pytest hooks for the pySIMsalabim tests.

Before the session, the test input files (sim_inputs/default) are brought to the SIMsalabim
version and copied into SIMsalabim/SimSS and SIMsalabim/ZimT; after the session they are removed.
See sim_inputs_setup.py for details.

Parallel runs (needs pytest-xdist)::

    pytest pySIMsalabim --parallel             # one worker per CPU, at most DEFAULT_MAX_JOBS
    pytest pySIMsalabim --parallel --njobs 10  # 10 workers

The tests write their inputs and outputs into SIMsalabim/SimSS and SIMsalabim/ZimT under fixed
names (tj.dat, tVG.txt, ...) and clean these folders afterwards, so tests running at the same time
in the same folder would overwrite or delete each other's files. Each worker therefore runs its
tests in its own temporary copy of SIMsalabim (SimSS, ZimT and Data), made after the test inputs
have been prepared and removed when the worker finishes. The tests find SIMsalabim from the
current directory, so each worker changes into the folder that holds its copy.
"""

import contextlib
import os
import shutil
import tempfile

import pytest

from .sim_inputs_setup import SIMSALABIM_DIR, TestInputsError, cleanup_test_inputs, prepare_test_inputs

# Default number of workers for --parallel without --njobs (one per CPU, but not more than this)
DEFAULT_MAX_JOBS = 8

# Folders of SIMsalabim copied for each parallel worker: the programs with their inputs, and the nk/spectrum data
WORKER_COPY_DIRS = ['SimSS', 'ZimT', 'Data']


def pytest_addoption(parser):
    """Add the --parallel and --njobs options to pytest.

    Parameters
    ----------
    parser : pytest.Parser
        Parser of the pytest command line options
    """
    group = parser.getgroup('pySIMsalabim')
    group.addoption('--parallel', action='store_true', default=False,
                    help='Run the tests in parallel with pytest-xdist. Each worker runs in its own copy of the SIMsalabim folder.')
    group.addoption('--njobs', type=int, default=None,
                    help=f'Number of parallel workers for --parallel, by default the number of CPUs (at most {DEFAULT_MAX_JOBS}).')


def _is_worker(config):
    """Check whether this is a pytest-xdist worker process.

    Parameters
    ----------
    config : pytest.Config
        The pytest configuration

    Returns
    -------
    bool
        True in a pytest-xdist worker process
    """
    return hasattr(config, 'workerinput')


def _is_distributed(config):
    """Check whether this is the pytest-xdist controller, i.e. whether the tests are run by workers (--parallel or -n).

    Parameters
    ----------
    config : pytest.Config
        The pytest configuration

    Returns
    -------
    bool
        True in the pytest-xdist controller process
    """
    return not _is_worker(config) and (config.getoption('dist', default='no') or 'no') != 'no'


@pytest.hookimpl(tryfirst=True)
def pytest_cmdline_main(config):
    """Translate --parallel and --njobs into the pytest-xdist options, before pytest-xdist reads them.

    Parameters
    ----------
    config : pytest.Config
        The pytest configuration

    Returns
    -------
    None
        None, so that pytest continues with the next pytest_cmdline_main implementation

    Raises
    ------
    pytest.UsageError
        If --njobs is used without --parallel or is smaller than 1, or if pytest-xdist is not installed
    """
    if _is_worker(config):
        return None
    njobs = config.getoption('njobs')
    if njobs is not None and not config.getoption('parallel'):
        raise pytest.UsageError('--njobs only works together with --parallel')
    if njobs is not None and njobs < 1:
        raise pytest.UsageError('--njobs must be at least 1')
    if config.getoption('parallel'):
        if not config.pluginmanager.hasplugin('xdist'):
            raise pytest.UsageError('--parallel needs pytest-xdist: pip install pytest-xdist (or pip install -e .[dev])')
        config.option.numprocesses = njobs if njobs is not None else min(os.cpu_count() or 1, DEFAULT_MAX_JOBS)
        config.option.dist = 'load'
    return None


def _terminal_access_factory(config):
    """Return a context manager that suspends pytest's capturing (stdin included), so the
    interactive Updater can show its output and read the user's answers.

    Parameters
    ----------
    config : pytest.Config
        The pytest configuration

    Returns
    -------
    callable
        Function that returns the context manager
    """
    capman = config.pluginmanager.get_plugin('capturemanager')

    @contextlib.contextmanager
    def terminal_access():
        if capman is None:
            yield
            return
        capman.suspend_global_capture(in_=True)
        try:
            yield
        finally:
            capman.resume_global_capture()

    return terminal_access


def _prepare_inputs(session):
    """Prepare the test inputs (see prepare_test_inputs), and stop pytest if they cannot be prepared.

    Parameters
    ----------
    session : pytest.Session
        The pytest session
    """
    # Write through the terminal reporter: plain prints are captured by pytest at this stage
    reporter = session.config.pluginmanager.get_plugin('terminalreporter')
    log = reporter.write_line if reporter is not None else print
    try:
        prepare_test_inputs(log=log, terminal_access=_terminal_access_factory(session.config))
    except TestInputsError as e:
        cleanup_test_inputs()
        pytest.exit(str(e), returncode=1)


@pytest.hookimpl(wrapper=True)
def pytest_sessionstart(session):
    """Prepare the test inputs at the start of the session, except in pytest-xdist workers.

    Parameters
    ----------
    session : pytest.Session
        The pytest session

    Returns
    -------
    object
        The result of the other pytest_sessionstart implementations
    """
    if _is_worker(session.config):
        # A worker uses its own copy of SIMsalabim, made by the _worker_simsalabim_copy fixture
        return (yield)
    if _is_distributed(session.config):
        # Prepare the inputs before pytest-xdist starts the workers (in its own sessionstart hook), as they copy them
        _prepare_inputs(session)
        return (yield)
    # Wrapper: the code after `yield` runs once every other sessionstart hook is done, i.e. after
    # the terminal reporter has printed the session header and before collection / the first test.
    result = yield
    _prepare_inputs(session)
    return result


def pytest_sessionfinish(session, exitstatus):
    """Remove the test inputs at the end of the session, except in pytest-xdist workers.

    Parameters
    ----------
    session : pytest.Session
        The pytest session
    exitstatus : int
        The exit status of pytest
    """
    if not _is_worker(session.config):
        cleanup_test_inputs()


@pytest.fixture(scope='session', autouse=True)
def _worker_simsalabim_copy(request):
    """In a pytest-xdist worker, run the tests in a private copy of SIMsalabim (see the module docstring).

    Parameters
    ----------
    request : pytest.FixtureRequest
        The fixture request

    Yields
    ------
    None
        Control returns to pytest while the tests of the worker run in the copy
    """
    if not _is_worker(request.config):
        yield
        return

    worker_id = request.config.workerinput.get('workerid', 'gw')
    worker_root = tempfile.mkdtemp(prefix=f'pySIMsalabim_tests_{worker_id}_')
    for name in WORKER_COPY_DIRS:
        src = os.path.join(SIMSALABIM_DIR, name)
        if os.path.isdir(src):
            # Skip the sandboxes of filesafe runs that may have been left in the shared folders
            shutil.copytree(src, os.path.join(worker_root, 'SIMsalabim', name), symlinks=True,
                            ignore=shutil.ignore_patterns('tmp_*'))

    old_cwd = os.getcwd()
    os.chdir(worker_root)
    try:
        yield
    finally:
        os.chdir(old_cwd)
        # joblib's default backend (loky) keeps its worker processes alive after Parallel returns. They were started
        # in the worker copy, and Windows cannot delete a folder that is the current directory of a running process.
        try:
            from joblib.externals.loky import get_reusable_executor
            get_reusable_executor().shutdown(wait=True)
        except Exception:
            pass
        shutil.rmtree(worker_root, ignore_errors=True)
