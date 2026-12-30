import copy
from pathlib import Path
import subprocess

import pytest
import yaml

from sloppack import publisher_check, repository
from static import check


@pytest.fixture
def answers(monkeypatch,sample_apps):
    """Queue the results of inspecting the repository. The catalogue lists nothing."""
    queue=[]
    def inspect(*args):
        result=queue.pop(0) if len(queue)>1 else queue[0]
        if isinstance(result,Exception):
            raise result
        return copy.deepcopy(result)
    monkeypatch.setattr(check,'inspect',inspect)
    monkeypatch.setattr(publisher_check,'live',lambda path:{'apps':[]})
    return queue


def run(sleep=lambda seconds:None):
    return publisher_check.verdict('artist/available',{},None,sleep=sleep)


def test_waits_for_deployment(answers,sample_apps):
    answers+=[sample_apps[1],sample_apps[0]]
    waits=[]
    result,reason,_=run(waits.append)
    assert (result,waits)==('ok',[30]) and 'next refresh' in reason


def test_failures_are_explained(answers,sample_apps):
    for problem in (sample_apps[1],check.InvalidMetadata('Invalid AppStream XML'),
                    ValueError('HTTP 404 https://api.github.com/repos/artist/available'),
                    dict(sample_apps[0],license=['not text'])):
        answers[:]=[problem]
        result,reason,details=run()
        assert result=='failed'
        text=publisher_check.report(result,reason,details)
        assert reason in text and details['guidance']['agent_action'] in text


def test_outages_do_not_fail(answers,sample_apps,monkeypatch):
    answers[:]=[ValueError('HTTP 503 https://api.github.com/repos/artist/available')]
    assert run()[0]=='unknown'
    def down(path):
        raise OSError
    monkeypatch.setattr(publisher_check,'live',down)
    answers[:]=[sample_apps[0]]
    assert run()[0]=='ok'


def test_reused_id(answers,sample_apps,monkeypatch):
    answers[:]=[sample_apps[0]]
    listed=[{'repository':'artist/older'}]
    monkeypatch.setattr(publisher_check,'live',lambda path:{'apps':listed,'id':sample_apps[0]['id'].upper()})
    assert run()[:2]==('failed',repository.DUPLICATE)
    listed.append({'repository':'artist/available'})
    assert run()[0]=='ok'


def test_site_build_runs_the_same_check():
    assert 'check_repository(repo,blocks,validator)' in Path('sloppack/sync.py').read_text()


def test_action_script():
    step=yaml.safe_load(Path('check/action.yml').read_text())['runs']['steps'][0]
    assert '${{' not in step['run']
    subprocess.run(['bash','-n'],input=step['run'],text=True,check=True)
