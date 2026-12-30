"""Offline fixtures by default. Pass --site-dir=public for the deployment artifact."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from lxml import html

from sloppack.catalogue_api import generate_catalogue
from sloppack.metadata import enrich, LANGS
from static.check import parse_metadata, with_guidance


def pytest_addoption(parser):
    parser.addoption('--site-dir', type=Path, help='Existing Hugo output directory')


@pytest.fixture(scope='session')
def sample_apps():
    doc = parse_metadata(b"""<component type="desktop-application">
      <name>Brush &lt;strong&gt;Example&lt;/strong&gt;</name>
      <summary>Paint pictures</summary><summary xml:lang="de">Bilder malen</summary>
      <description><p>Paint offline.</p></description>
      <categories><category>Graphics</category><category>3DGraphics</category>
      <category>Engineering</category></categories>
      <releases><release version="1.2"/><release version="1.0"/></releases>
    </component>""")
    apps = []
    for kind in ('available','pending','demo','installable-demo'):
        status = 'available' if kind=='installable-demo' else kind
        app = enrich(dict(id='org.example.Brush', repository='artist/'+kind,
                          license='MIT', status=status, icon='', flatpakref=None), doc)
        app['links']['changelog']='#versions'
        app['license_url']='https://spdx.org/licenses/MIT.html'
        app["name"] = app["translations"]["en"]["name"]
        if kind=='installable-demo':
            app.update(flatpakref='https://example.org/demo/org.example.Brush.flatpakref', remote='https://example.org/demo/repo/',
                       demo='https://sloppack.github.io/sloppack-example-js/', categories=['sloppack-demo'])
        elif status=='available':
            app.update(flatpakref='https://example.org/org.example.Brush.flatpakref',
                       remote='https://example.org/repo/', remote_name='brush',
                       flatpakrepo='https://example.org/brush.flatpakrepo')
        elif status=='pending':
            app.update(reason='HTTPS certificate error')
            with_guidance(app,'tls')
        else:
            app.update(demo='https://sloppack.github.io/sloppack-example-js/',
                       categories=['sloppack-demo'])
        apps.append(app)
    return apps


@pytest.fixture(scope='session')
def site(pytestconfig, tmp_path_factory, worker_id, sample_apps):
    site_dir = pytestconfig.getoption('--site-dir')
    if site_dir:
        assert (site_dir/'index.html').is_file(), 'Run the Hugo build first'
        return site_dir
    # All workers share one immutable build. The lock is local to this test run.
    import fcntl
    base = tmp_path_factory.getbasetemp()
    if worker_id != 'master':
        base = base.parent
    root = base/'fixture-site'
    with (base/'build.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (root/'ready').exists():
            for directory in ['layouts','assets','data','static']:
                shutil.copytree(directory, root/directory, dirs_exist_ok=True,
                                ignore=shutil.ignore_patterns('apps','media','__pycache__','catalog.json','build.json'))
            shutil.copy('hugo.toml', root)
            generate_catalogue(sample_apps, {'artist/hidden':'test exclusion'},root,rejected=[
                with_guidance(dict(repository='artist/broken',status='excluded',reason='Invalid AppStream XML'),'metadata')])
            subprocess.run(['hugo','--minify','--quiet'],cwd=root,check=True)
            (root/'ready').touch()
    return root/'public'


@pytest.fixture(scope='session')
def validators(site):
    result={}
    for name in ('apps','app'):
        schema=json.loads((site/f'api/v1/{name}.schema.json').read_text())
        Draft202012Validator.check_schema(schema)
        result[name]=Draft202012Validator(schema)
    return result


@pytest.fixture(scope='session')
def index(site,validators):
    data=json.loads((site/'api/v1/apps.json').read_text())
    validators['apps'].validate(data)
    return data['apps']


@pytest.fixture(scope='module',params=[pytest.param(l,marks=pytest.mark.xdist_group(l)) for l in LANGS])
def language(request):
    return request.param


@pytest.fixture(scope='module')
def prefix(language):
    return '' if language=='en' else '/'+language


def read_page(file):
    return html.fromstring(file.read_text(encoding='utf-8'))


@pytest.fixture(scope='module')
def home(site,prefix):
    return read_page(site/prefix.lstrip('/')/'index.html')


@pytest.fixture(scope='module')
def records(site,index,prefix):
    result=[]
    for entry in index:
        path = prefix+'/apps/'+entry['repository']
        file = site/path.lstrip('/')
        record = json.loads(Path(str(file)+'.json').read_text())
        result.append((path,record,read_page(file/'index.html')))
    return result
