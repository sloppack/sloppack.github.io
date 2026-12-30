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
    tree={'sha':'abc','tree':[{'path':'io.github.owner.App.metainfo.xml','type':'blob'}]}
    meta={'topics':['sloppack'],'private':False,'archived':False,'default_branch':'main'}
    monkeypatch.setattr(check,'api',lambda path: tree if '/git/trees/' in path else meta)
    def fetch(url,**kwargs):
        if url.endswith('.xml'):
            return b'<component><id>io.github.owner.App</id><name>App</name><summary>Draw</summary></component>',url
        if url.endswith('.flatpakref'):
            return ('[Flatpak Ref]\nName=io.github.owner.App\nBranch=stable\n'
                    'Url=https://owner.github.io/repo/\nGPGKey='+key).encode(),url
        return (sig if url.endswith('summary.sig') else b'summary'),url
    monkeypatch.setattr(check,'fetch',fetch)
    result=check.inspect('owner/app',{})
    assert result['flatpakref'] is None
    assert result['guidance']['code']=='signing'


@pytest.mark.parametrize('repo,app,valid',[
    ('Owner/app','io.github.owner.Anything',True), ('owner/app','io.github.Owner.app.More',True),
    ('my-org/app','io.github.my_org.App',True), ('1up/app','io.github._1up.App',True),
    ('owner/app','io.github.other.App',False), ('owner/app','io.github.owner2.App',False),
    ('owner/app','org.example.App',False), ('my-org/app','io.github.my.org.App',False)])
def test_app_id_belongs_to_owner(monkeypatch,repo,app,valid):
    tree={'sha':'abc','tree':[{'path':'a.metainfo.xml','type':'blob'}]}
    meta={'topics':['sloppack'],'private':False,'archived':False,'default_branch':'main'}
    monkeypatch.setattr(check,'api',lambda path: tree if '/git/trees/' in path else meta)
    def fetch(url,**kwargs):
        if url.endswith('.xml'):
            return f'<component><id>{app}</id><name>App</name><summary>Draw</summary></component>'.encode(),url
        raise ValueError('HTTP 404 '+url)
    monkeypatch.setattr(check,'fetch',fetch)
    if valid:
        assert check.inspect(repo,{})['id']==app
    else:
        with pytest.raises(check.InvalidMetadata,match='must start with io.github'):
            check.inspect(repo,{})


@pytest.mark.parametrize('homepage,base',[
    ('','https://owner.github.io/MyApp/'), (None,'https://owner.github.io/MyApp/'),
    ('https://example.org/Site','https://example.org/Site/')])
def test_default_pages_address_keeps_capitals(monkeypatch,homepage,base):
    tree={'sha':'abc','tree':[{'path':'a.metainfo.xml','type':'blob'}]}
    meta={'name':'MyApp','homepage':homepage,'topics':['sloppack'],'private':False,'archived':False,'default_branch':'main'}
    monkeypatch.setattr(check,'api',lambda path: tree if '/git/trees/' in path else meta)
    def fetch(url,**kwargs):
        if url.endswith('.xml'):
            return b'<component><id>io.github.owner.App</id><name>App</name><summary>Draw</summary></component>',url
        if url==base+'io.github.owner.App.flatpakref':
            return f'[Flatpak Ref]\nName=io.github.owner.App\nBranch=stable\nUrl={base}repo/\nGPGKey=AAAA'.encode(),url
        if url in (base+'repo/summary',base+'repo/summary.sig'):
            return b'data',url
        raise ValueError('HTTP 404 '+url)
    monkeypatch.setattr(check,'fetch',fetch)
    result=check.inspect('Owner/MyApp',{})
    assert (result['status'],result['repository'])==('available','owner/myapp')
