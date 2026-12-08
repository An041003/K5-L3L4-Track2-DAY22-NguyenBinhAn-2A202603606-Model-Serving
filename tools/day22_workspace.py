"""Prepare a fresh source workspace for replay without copying/changing measured evidence."""
import argparse
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
DIRECTORIES = ('servekit', 'steps', 'tools', 'data', 'tests', 'reference', 'assets', 'guide')
FILES = ('README.md', 'RUBRIC.md', 'HUONG_DAN.md', 'requirements.txt', 'verify.py', '.gitignore')


def prepare(destination):
    destination = destination.resolve()
    if destination.exists():
        raise ValueError('Workspace already exists. Choose a NEW directory; no files were overwritten.')
    if destination == ROOT or destination in ROOT.parents:
        raise ValueError('Workspace must not contain the source checkout.')
    if any(destination.is_relative_to(ROOT / name) for name in DIRECTORIES):
        raise ValueError('Workspace must not be nested inside a source directory. Use runs/<new-name>.')
    destination.mkdir(parents=True, exist_ok=False)
    for name in DIRECTORIES:
        shutil.copytree(ROOT / name, destination / name,
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.day22-backup'))
    for name in FILES:
        shutil.copy2(ROOT / name, destination / name)
    (destination / 'submission').mkdir()
    # Copy the chosen thresholds only. New plan/snapshot/report are written before new measurements.
    shutil.copy2(ROOT / 'submission/gate.json', destination / 'submission/gate.json')
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    try:
        destination = prepare(args.destination)
    except ValueError as error:
        parser.error(str(error))
    print(f'Prepared {destination}. No benchmark was started. Run commands from that directory.')


if __name__ == '__main__':
    main()
