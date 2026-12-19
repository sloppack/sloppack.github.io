import json

import pytest
from jsonschema import ValidationError

from sloppack.metadata import LANGS
from static.check import PRIMARY, ROOT
from sloppack.verify_site import Audit


def test_discovery(site,index):
    blocked=json.loads((site/'api/v1/blocked.json').read_text())['blocked-repositories']
    repos={item['repository'] for item in index}
    assert len(repos)==len(index)
    assert repos.isdisjoint(blocked)
    for item in index:
        assert item['url']==ROOT+'/apps/'+item['repository']+'.json'
    for path in ('llm.txt','llms.txt','check.py','AGENTS.md'):
        assert (site/path).stat().st_size
    assert 'AGENTS.md' in (site/'llms.txt').read_text()


def test_category_picker(home,records,language):
    assert home.get('lang')==language
    assert home.xpath('//input[@type="search"]')
    options=home.xpath('//select[@id="category"]/option/@value')
    assert set(PRIMARY).issubset(options)
    assert len(options)==len(set(options))
    cards=home.xpath('//article')
    assert len(cards)==len(records)
    for card,(path,app,_) in zip(cards,records):
        assert card.xpath('.//a/@href')==[path+'/']
        assert card.get('data-categories').split()==app['categories']
        assert set(app['categories']).issubset(options)
        assert app['name'] in card.text_content()


def test_records(records,language,validators,site,prefix):
    for path,app,page in records:
        validators['app'].validate(app)
        assert app['language']==language==page.get('lang')
        assert app['path']==path+'/'
        assert path==prefix+'/apps/'+app['repository']
        assert page.xpath('//h1')[0].text_content()==app['name']
        assert page.xpath('//a[@class="record"]/@href')==[path+'.json']
        assert {t.get('lang') for t in page.xpath('//select[@id="language"]/option')}==set(LANGS)
        assert set(page.xpath('//select[@id="language"]/option/@value'))=={
            ('' if l=='en' else '/'+l)+'/apps/'+app['repository']+'/' for l in LANGS}
        assert page.xpath('//a[@class="tag"]/@href')==[prefix+'/#'+c for c in app['categories']]
        hrefs=page.xpath('//a/@href')
        assert all(url in hrefs for url in app['links'].values())
        if app.get('license_url'):
            assert app['license_url'] in hrefs
        if app['releases']:
            assert page.xpath('//*[@id="versions"]//h3/bdi/text()')==[v['version'] for v in app['releases']]
        assert page.xpath('//button[@class="frame"]/img/@src')==[s['thumbnail'] for s in app['screenshots']]
        for src in page.xpath('//img/@src'):
            assert (site/src.lstrip('/')).is_file()


def test_installation(records):
    for _,app,page in records:
        commands=page.xpath('//details[@class="commands"]//button/@data-copy')
        hrefs=page.xpath('//a/@href')
        if app['status']=='available':
            assert app['flatpakref'] in hrefs
            assert 'flatpak install --user '+app['flatpakref'] in page.xpath('//button/@data-copy')
            assert commands[-1]=='flatpak run '+app['id']
            if 'flatpakrepo' in app:
                assert app['flatpakrepo'] in hrefs
                assert commands[0]==('flatpak remote-add --user --if-not-exists '
                                     +app['remote_name']+' '+app['flatpakrepo'])
                assert commands[1]=='flatpak install --user '+app['remote_name']+' '+app['id']
            else:
                assert commands[0]=='flatpak install --user '+app['flatpakref']
        else:
            assert not commands
            if app['status']=='demo':
                assert app['demo'] in hrefs
                assert app['categories']==['sloppack-demo']
            else:
                assert app['guidance']['verify'] in page.xpath('//button/@data-copy')
                assert '/check.py' in hrefs
                if app.get('release_url'):
                    assert app['release_url'] in hrefs


def test_html_policy(site,language,prefix,records):
    files=[site/prefix.lstrip('/')/'index.html']
    files.extend(site/path.lstrip('/')/'index.html' for path,_,_ in records)
    for file in files:
        audit=Audit(site)
        audit.feed(file.read_text())
        audit.close()
        audit.verify()


def test_invalid_records_are_rejected(validators,sample_apps):
    valid=sample_apps[0]
    record=dict(valid, language='en', name='Brush',summary='Paint',description=[])
    schema=validators['app']
    schema.validate(record)
    for wrong in [dict(categories=['Graphics','Utility','Education']),
                  dict(name='x'*73), dict(flatpakref=None), dict(remote_name='name;extra'),
                  dict(status='pending'),dict(language='unknown'),dict(unexpected=True)]:
        with pytest.raises(ValidationError):
            schema.validate(dict(record,**wrong))
