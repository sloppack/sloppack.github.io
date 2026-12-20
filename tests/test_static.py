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
        assert path+'.json' in page.xpath('//footer//a/@href')  # the JSON record is for agents: footer only
        assert not page.xpath('//section[@class="info"]//a[contains(@href,".json")]')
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
        steps=page.xpath('//ol[@class="install-steps"]/li')
        copies=page.xpath('//ol[@class="install-steps"]//button/@data-copy')
        hrefs=page.xpath('//a/@href')
        if app['status']=='available':
            assert app['flatpakref'] in hrefs
            if app.get('demo'):
                assert page.xpath('//a[@class="browser-link"]/@href')==[app['demo']]
            # one small install button at the top, the terminal steps in its menu
            assert page.xpath('//section[@class="app-head"]//a[@class="install-btn"]/@href')==[app['flatpakref']]
            assert page.xpath('//details[@class="install-menu"]//ol[@class="install-steps"]')
            # repository, app and menu are one button group
            group=page.xpath('//section[@class="app-head"]//div[@class="btn-group"]')
            assert len(group)==1
            if app.get('flatpakrepo'):
                assert group[0].xpath('./a[@class="install-btn repo"]/@href')==[app['flatpakrepo']]
            assert group[0].xpath('./details[@class="install-menu"]/summary')
            assert page.xpath('//div[@class="run"]//button/@data-copy')==['flatpak run '+app['id']]
            if 'flatpakrepo' in app:
                # two steps: 1. add the publisher's repository, 2. install the app from it
                assert len(steps)==2
                assert steps[0].xpath('.//a/@href')==[app['flatpakrepo']]
                assert steps[1].xpath('.//a/@href')==[app['flatpakref']]
                assert copies==['flatpak remote-add --user --if-not-exists '+app['remote_name']+' '+app['flatpakrepo'],
                                'flatpak install --user '+app['remote_name']+' '+app['id']]
            else:
                assert len(steps)==1
                assert copies==['flatpak install --user '+app['flatpakref']]
        else:
            assert not steps and not copies
            if app['status']=='demo':
                assert app['demo'] in hrefs
                assert app['categories']==['sloppack-demo']
            else:
                assert app['guidance']['verify'] in page.xpath('//button/@data-copy')
                assert '/check.py' in hrefs
                if app.get('release_url'):
                    assert app['release_url'] in hrefs


def test_agent_links_in_footer(home,records):
    for page in [home]+[p for _,_,p in records]:
        assert not page.xpath('//img[contains(@src,"badge")]')  # badges are for publishers' pages, not ours
        nav=' '.join(page.xpath('//nav//a/@href'))
        footer=page.xpath('//footer//a/@href')
        assert '/AGENTS.md' not in nav and '.json' not in nav
        assert {'/AGENTS.md','/llms.txt','/check.py'}.issubset(footer)
        assert any(h.endswith('/index.md') for h in footer)
        assert any(h.endswith('.json') for h in footer)
        assert page.xpath('//link[@rel="alternate"][@type="text/markdown"]/@href')[0].endswith('/index.md')
        assert 'open software art project' not in page.text_content()


def test_markdown_pages(site,records,prefix,language):
    home=(site/prefix.lstrip('/')/'index.md').read_text(encoding='utf-8')
    assert home.startswith('# sloppack')
    for path,app,_ in records:
        md=(site/path.lstrip('/')/'index.md').read_text(encoding='utf-8')
        name=app['name'].replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')
        assert md.startswith('# '+name+'\n')
        assert path+'/index.md' in home
        assert '<' not in md and '<' not in home  # publisher text never becomes raw HTML
        if app['status']=='available':
            assert 'flatpak run '+app['id'] in md
            if 'flatpakrepo' in app:
                assert md.index('flatpak remote-add')<md.index('flatpak install --user '+app['remote_name'])
        elif app['status']=='demo':
            assert app['demo'] in md


def test_badges_and_seo(site,home,language):
    for name in ('badge.svg','badge-de.svg','badge-es.svg','badge-fr.svg'):
        svg=(site/name).read_text()
        assert svg.startswith('<svg') and 'script' not in svg and 'href=' not in svg
    assert (site/'robots.txt').read_text().strip().endswith('sitemap.xml')
    assert (site/'sitemap.xml').is_file()
    assert home.xpath('//link[@rel="canonical"]/@href')
    assert len(home.xpath('//meta[@name="description"]/@content')[0])>60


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
