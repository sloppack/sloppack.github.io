from unittest.mock import patch

import pytest

from static import check


@pytest.fixture
def publisher(monkeypatch):
    result={'repository':'owner/repo','status':'available','categories':['Game'],
            'id':'org.example.Game','flatpakref':'https://example.org/app.flatpakref'}
    def fetch(url):
        responses={'apps.json':b'{"apps":[]}', 'blocked.json':b'{"blocked-repositories":{}}'}
        return responses[url.split('/')[-1]],url
    monkeypatch.setattr(check,'fetch',fetch)
    monkeypatch.setattr(check,'inspect',lambda *args,**kw:result.copy())
    return result


def test_refresh_guidance(publisher):
    result=check.diagnose(publisher['repository'])
    assert result['guidance']['code']=='refresh'
    assert result['listed'] is False


def test_invalid_appstream(publisher):
    with patch.object(check,'inspect',side_effect=check.InvalidMetadata('invalid XML')):
        result=check.diagnose(publisher['repository'])
    assert result['status']=='excluded'
    assert 'appstreamcli' in result['guidance']['agent_action']


@pytest.mark.parametrize('code',['tls','reference','repository','topic','metadata','blocked','refresh','diagnostic'])
def test_remediation(code):
    fix=check.guidance(code,'owner/app')
    assert fix['instructions']==check.ROOT+'/AGENTS.md'
    assert fix['agent_action']
    assert fix['verify']=='python3 check.py owner/app'


@pytest.mark.parametrize('key,sig', [('', b'signature'), ('not-base64!', b'sig'), ('AA==', b'')])
def test_incomplete_signing_suppresses_install(monkeypatch,key,sig):
    tree={'sha':'abc','tree':[{'path':'org.example.App.metainfo.xml','type':'blob'}]}
    meta={'topics':['sloppack'],'private':False,'archived':False,'default_branch':'main'}
    monkeypatch.setattr(check,'api',lambda path: tree if '/git/trees/' in path else meta)
    def fetch(url,**kwargs):
        if url.endswith('.xml'):
            return b'<component><id>org.example.App</id><name>App</name><summary>Draw</summary></component>',url
        if url.endswith('.flatpakref'):
            return ('[Flatpak Ref]\nName=org.example.App\nBranch=stable\n'
                    'Url=https://owner.github.io/repo/\nGPGKey='+key).encode(),url
        return (sig if url.endswith('summary.sig') else b'summary'),url
    monkeypatch.setattr(check,'fetch',fetch)
    result=check.inspect('owner/app',{})
    assert result['flatpakref'] is None
    assert result['guidance']['code']=='signing'
