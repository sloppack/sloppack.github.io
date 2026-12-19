import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sloppack.catalogue_api import publish_api
from sloppack.metadata import enrich
from static.check import catalogue_files, parse_metadata, repository_file


class CatalogueTests(unittest.TestCase):
    def test_categories_and_records(self):
        app = dict(id='org.example.App',repository='owner/repo',license='MIT')
        doc = parse_metadata(b"""<component><name>Brush</name>
            <summary>Paint</summary><summary xml:lang="de">Malen</summary>
            <categories><category>Graphics</category><category>3DGraphics</category>
            <category>Engineering</category></categories></component>""")
        enrich(app, doc)
        tree = [dict(type='blob',path=p) for p in ('LICENSE','CHANGELOG.md')]
        catalogue_files(app,doc,tree,'','main')
        self.assertEqual(app['categories'],['Graphics','3DGraphics'])
        self.assertIn('Engineering',app['category_warning'])
        self.assertTrue(app['links']['changelog'].endswith('/CHANGELOG.md'))
        self.assertTrue(app['license_url'].endswith('/LICENSE'))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            publish_api([app],{},root)
            index=json.loads((root/'api/v1/apps.json').read_text())
            self.assertEqual(index['apps'],[{'repository':'owner/repo',
                'url':'https://sloppack.github.io/apps/owner/repo.json'}])
            path=root/'de/apps/owner/repo.json'
            self.assertEqual(json.loads(path.read_text())['summary'],'Malen')
            publish_api([],{'owner/repo':'removed'},root)
            self.assertFalse(path.exists())

    @patch('static.check.fetch')
    def test_repo_key_must_match(self,fetch):
        ref='https://example.org/org.example.App.flatpakref'
        fields={'SuggestRemoteName':'demo','Url':'https://example.org/repo/','GPGKey':'AA=='}
        url='https://example.org/demo.flatpakrepo'
        fetch.return_value=(b'[Flatpak Repo]\nUrl=https://example.org/repo/\nGPGKey=AQ==',url)
        self.assertEqual(repository_file(ref,fields),{})
        fields['GPGKey']='AQ=='
        self.assertEqual(repository_file(ref,fields)['flatpakrepo'],url)
