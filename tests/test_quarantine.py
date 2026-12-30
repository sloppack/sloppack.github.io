import copy
import json

import pytest

from sloppack.quarantine import buildable, unique_ids
from sloppack.verify_site import Audit


def variants(sample_apps, count):
    return [dict(copy.deepcopy(sample_apps[0]), repository=f'owner/a{n}', path=f'/apps/owner/a{n}/') for n in range(count)]


def test_only_broken_apps_are_dropped(sample_apps):
    apps=variants(sample_apps,9)
    apps[5]['license']=['not text']
    bad={'owner/a3','owner/a8'}
    kept,reasons=buildable(apps+apps[:1],{},lambda some,blocks: not any(a['repository'] in bad for a in some))
    assert [a['repository'] for a in kept]==[f'owner/a{n}' for n in (0,1,2,4,6,7)]
    assert set(reasons)==bad|{'owner/a5'}
    assert 'license' in reasons['owner/a5'] and 'not text' not in reasons['owner/a5']


def test_own_bugs_still_fail(sample_apps):
    with pytest.raises(RuntimeError):
        buildable(variants(sample_apps,1),{},lambda some,blocks:False)


def test_real_trial_build(pytestconfig,sample_apps):
    if pytestconfig.getoption('--site-dir'):
        pytest.skip('Runs inside the trial build')
    broken=variants(sample_apps,1)
    broken[0]['translations']={}
    kept,reasons=buildable(copy.deepcopy(sample_apps)+broken,{})
    assert len(kept)==len(sample_apps)
    assert list(reasons)==['owner/a0']


def test_build_log(site,index):
    log=json.loads((site/'build.json').read_text())
    page=(site/'build/index.html').read_text()
    listed={item['repository'] for item in index}
    assert {r['repository'] for r in log['repositories'] if r['result'] in ('listed','pending')}==listed
    assert log['checked'] in page
    files=[site/'build/index.html']
    for entry in log['repositories']:
        repo=entry['repository']
        assert f'/apps/{repo}/' in page
        assert entry['reason'] or entry['result']=='listed'
        if repo not in listed:
            record=json.loads((site/f'apps/{repo}.json').read_text())
            assert record['reason']==entry['reason'] and record['guidance']['agent_action']
            files.append(site/f'apps/{repo}/index.html')
            assert (site/f'apps/{repo}/index.md').is_file()
    for file in files:
        audit=Audit(site)
        audit.feed(file.read_text())
        audit.close()
        audit.verify()


def test_reused_id_is_rejected():
    apps=[dict(repository=f'owner/{n}',id=i) for n,i in enumerate(('io.github.owner.A','io.github.owner.a','io.github.owner.B'))]
    kept,rivals=unique_ids(apps)
    assert [a['repository'] for a in rivals]==['owner/1'] and len(kept)==2
