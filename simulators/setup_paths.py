"""Where the simulators find things. By default they test a throwaway copy of this folder, because some
write presets files into it. Set SIM_REPO to test another copy as it is."""
import atexit, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, 'assets') + os.sep
ITEMS = os.path.join(ASSETS, 'items') + os.sep
TEMP = os.path.join(tempfile.gettempdir(), 'osrs_sim')
sys.dont_write_bytecode = True
os.environ.setdefault('OSRS_IGNORE_BLACKOUT', '1')      # their clock may run through the night


def _copy():
    os.makedirs(TEMP, exist_ok=True)
    where = tempfile.mkdtemp(prefix='repo_', dir=TEMP)
    atexit.register(shutil.rmtree, where, True)
    shutil.copytree(os.path.dirname(HERE), where, dirs_exist_ok=True, ignore=shutil.ignore_patterns(
        '.*', 'venv', '__pycache__', 'logs', 'simulators', 'accounts', 'archive', '*presets.json*',
        'rotation*.json', 'run_report.json', 'run_reports_unsent', 'dashboard.json', 'dashboard.db*'))
    return where


REPO = os.environ.get('SIM_REPO') or _copy()


def work_folder(name):
    """An empty folder for one run, with the repo's images in it. Linux cares about upper and lower
    case in file names and Windows doesn't, so the images are there under both spellings."""
    where = os.path.join(TEMP, 'runs', name)
    shutil.rmtree(where, ignore_errors=True)
    os.makedirs(where + '/logs')
    os.makedirs(where + '/images')
    for f in os.listdir(REPO + '/images'):
        stem, ext = os.path.splitext(f)
        for n in {f, stem + ext.lower()}:
            if not os.path.exists(f'{where}/images/{n}'):
                os.symlink(f'{REPO}/images/{f}', f'{where}/images/{n}')
    os.symlink(REPO + '/pybot-config.yaml', where + '/pybot-config.yaml')
    return where
