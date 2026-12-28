import hashlib,json,subprocess,sys,types,unittest
from shutil import which
import build_site as site
from pathlib import Path
from unittest.mock import patch
from html.parser import HTMLParser

HEADER='| 项目或资源 | 说明 | 链接 |\n| --- | --- | --- |\n'
PREFIX='<a id="official"></a>\n## Public directory\n'
def row(name):
    return f'| {name} | Invented description. | [Docs](https://unit.invalid/{name}) |\n'
def gitsha(s):
    b=s.encode()
    return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=[]
    def handle_starttag(self,tag,attrs):
        url=dict(attrs).get('href','')
        if tag=='a' and url.startswith('https://unit.invalid/'): self.links.append(url.rsplit('/',1)[1])
def visible(md):
    if which("pandoc") is None: raise unittest.SkipTest("optional independent GFM comparison")
    html=subprocess.run(['pandoc','--from=gfm','--to=html5'],input=md,text=True,capture_output=True,check=True).stdout
    p=Links();p.feed(html);return list(dict.fromkeys(p.links))
def rendered(site,md,readme=''):
    inputs={'FULL.md':md,'README_zh.md':readme,'llms.txt':''}
    with patch.object(Path,'read_text',lambda p,*a,**k:inputs[p.name]):
        return site.build()
def data(outputs):return [r['name'] for r in json.loads(outputs['data/catalog.json'])['resources']]
def pages(outputs):
    for filename in ['index.html','categories/official.html']:
        p=Links();p.feed(outputs[filename]);yield list(dict.fromkeys(p.links))
def case(body):
    return PREFIX+HEADER+row('Aster')+'\n'+body+'\n'+HEADER+row('Cadence')
OPEN=case('Editor note. <!-- pending review\n'+row('Brindle')+'-->\n')
class Regression(unittest.TestCase):
    def test_gfm_oracle(self):self.assertEqual(visible(OPEN),['Aster','Cadence'])
    def test_omits_held_in_export(self):self.assertEqual(data(rendered(site,OPEN)),['Aster','Cadence'])
    def test_omits_held_in_both_pages(self):
        self.assertEqual(list(pages(rendered(site,OPEN))),[['Aster','Cadence']]*2)
    def test_controls(self):
        for body in ['Editor literal: \x60<!--\x60\n'+row('Brindle')+'-->\n',
                     'Editor literal: \\<!--\n'+row('Brindle')+'-->\n',
                     'Editor closed. <!-- note -->\n'+row('Brindle'),
                     '~~~\n<!-- draft\n~~~\n'+row('Brindle'),
                     '<!-- hidden\n'+row('Held')+'-->\n'+row('Brindle')]:
            with self.subTest(body=body):self.assertEqual(data(rendered(site,case(body))),['Aster','Brindle','Cadence'])
    def test_real_table_interrupts(self):
        md=case('Editor note. <!-- pending\n'+HEADER+row('Brindle')+'\n-->\n')
        self.assertEqual(data(rendered(site,md)),visible(md))
    def test_table_cells_are_separate(self):
        md=(PREFIX+HEADER+'| Aster | Literal marker <!-- | [Docs](https://unit.invalid/Aster) |\n'+
            row('Brindle')+'| Cadence | End marker --> | [Docs](https://unit.invalid/Cadence) |\n')
        self.assertEqual(data(rendered(site,md)),['Aster','Brindle','Cadence'])
        self.assertEqual(data(rendered(site,md)),visible(md))
    def test_multiline_code_containing_marker_cannot_hide_later_row(self):
        md=case('Editor code: \x60\x60opening\nstill code <!--\x60\x60\n'+row('Brindle')+'-->\n')
        self.assertEqual(data(rendered(site,md)),['Aster','Brindle','Cadence'])
        self.assertEqual(data(rendered(site,md)),visible(md))
    def test_translation_unchanged(self):
        note='- [Aster](https://unit.invalid/Aster) - First\n\nEditor note. <!-- pending\n- [Aster](https://unit.invalid/Aster) - Second\n-->\n'
        self.assertEqual(json.loads(rendered(site,OPEN,note)['data/catalog.json'])['resources'][0]['description_zh'],'Second')


if __name__ == "__main__": unittest.main()
