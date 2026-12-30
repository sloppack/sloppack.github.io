"""Build the site in a scratch directory first, so one broken repository cannot stop the catalogue."""
import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from jsonschema import Draft202012Validator

from sloppack.catalogue_api import generate_catalogue, localized
from sloppack.metadata import LANGS


def builds(apps, blocks):
    """Whether these apps render with Hugo and pass the deployment tests."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for directory in ('layouts','assets','data','static'):
            shutil.copytree(directory, root/directory,
                            ignore=shutil.ignore_patterns('apps','__pycache__','catalog.json','build.json'))
        shutil.copy('hugo.toml', root)
        try:
            generate_catalogue(copy.deepcopy(apps), blocks, root)
        except Exception as error:
            print('Trial build:', type(error).__name__)
            return False
        for command, cwd in ((['hugo','--minify','--quiet'], root),
                             ([sys.executable,'-B','-m','pytest','--site-dir='+str(root/'public')], None)):
            result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, errors='replace', timeout=600)
            if result.returncode:
                # Indented, so that publisher text cannot form a GitHub workflow command.
                print('\n'.join('  | '+line for line in (result.stdout+result.stderr).splitlines()[-15:]))
                return False
    return True


def problem(app, schema):
    """Name the fields that break the published schema, without repeating publisher text."""
    found = {f'{error.json_path} ({error.validator})' for lang in LANGS
             for error in schema.iter_errors(localized(app, lang))}
    return 'Metadata does not fit the app schema: '+', '.join(sorted(found)[:5]) if found else ''


def unique_ids(apps):
    """Split off apps that reuse an ID. The first app in the list keeps it."""
    owners, kept, rivals = {}, [], []
    for app in apps:
        first = owners.setdefault(app['id'].lower(), app['repository'])
        (kept if first==app['repository'] else rivals).append(app)
    return kept, rivals


def split(apps, check):
    """Halve the list until the apps that break the build are isolated."""
    if check(apps):
        return apps
    if len(apps)==1:
        return []
    half = len(apps)//2
    return split(apps[:half], check) + split(apps[half:], check)


def buildable(apps, blocks, builds=builds):
    """Return the apps that build and a reason for each other one. Raise if the site itself is broken."""
    schema = Draft202012Validator(json.loads(Path('static/api/v1/app.schema.json').read_text()))
    reasons, good = {}, []
    # Search results can shift between pages and repeat a repository.
    for app in {app['repository']:app for app in apps}.values():
        try:
            reason = problem(app, schema)
        except Exception as error:
            reason = 'Metadata cannot be processed: '+type(error).__name__
        if reason:
            reasons[app['repository']] = reason
        else:
            good.append(app)
    check = lambda some: builds(some, blocks)
    if not check(good):
        if not check([]):
            raise RuntimeError('The site does not build even without apps')
        kept = split(good, check)
        if not check(kept):
            raise RuntimeError('Apps build separately but not together')
        for app in good:
            if app not in kept:
                reasons[app['repository']] = 'The catalogue page for this app does not build'
        good = kept
    return good, reasons
