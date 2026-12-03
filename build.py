from pathlib import Path
import json, re
from bs4 import BeautifulSoup, NavigableString

root = Path(__file__).parent
src = next((root/'src').iterdir())
out = root/'templates'
out.mkdir(exist_ok=True)
schema = {}
for path in sorted(src.glob('*/code.html')):
    m = re.match(r'(animation|page)_(\d+)_', path.parent.name)
    if not m: continue
    key = ('a' if m[1] == 'animation' else 'p') + m[2]
    raw = re.sub(r'\.\./(anim|page)-(\d+)-[^/]+/\w+\.html', lambda x: '/{{share}}/'+(('a' if x[1]=='anim' else 'p')+x[2] if x[2]!='0' else 'a1'), path.read_text())
    soup = BeautifulSoup(raw, 'html.parser')
    toggle = soup.select_one('#edit-mode-toggle')
    if toggle: toggle.parent['style'] = 'display:none'
    fields = []
    def add(kind, value, label):
        fid = key+'_'+str(len(fields))
        fields.append(dict(id=fid, kind=kind, value=value, label=label))
        return '{{'+fid+'}}'
    for node in list(soup.find_all(string=True)):
        if not isinstance(node, NavigableString) or type(node) is not NavigableString or not node.strip(): continue
        if any(t.name in ('script','style','svg') or 'material-symbols' in ' '.join(t.get('class',[])) or t.get('id') in ('q-text','q-step','q-score','sum-date','sum-time','sum-location','sum-dress','edit-mode-toggle') or 'quiz-opt' in t.get('class',[]) or t.get('style')=='display:none' for t in node.parents): continue
        text = str(node)
        node.replace_with(text[:len(text)-len(text.lstrip())]+add('text', text.strip(), 'Text')+text[len(text.rstrip()):])
    for tag in soup.select('textarea[placeholder],input[placeholder]'):
        tag['placeholder'] = add('text',tag['placeholder'],'Input hint')
    for img in soup.find_all('img'):
        img['src'] = add('image', img.get('src',''), img.get('alt') or img.get('id') or 'Photo')
    if key.startswith('p') and not soup.img:
        photo = soup.new_tag('img', src=add('image','','Optional page photo'), alt='A photo from the sender', style='display:block;max-width:90%;max-height:320px;object-fit:contain;margin:1rem auto;border-radius:12px')
        (soup.main or soup.body).append(photo)
    if key == 'p2':
        for name in ('date','time','location','dress'):
            schema['sum-'+name] = soup.select_one(f'[data-editable="date-{name}"]').get_text(strip=True)
    if key == 'p9':
        for name in ('date','time','location','dress'):
            soup.select_one('#sum-'+name).string = schema.pop('sum-'+name)
    if key == 'p6':
        script = next(s for s in soup.find_all('script') if 'const questions =' in s.get_text())
        code = script.string
        def quiz(m):
            return m[1]+add('js',json.loads(m[2]),'Quiz question' if m[1].strip().startswith('q:') else 'Quiz answer')
        code = re.sub(r'(q:\s*|(?<=\[)|(?<=, )|(?<=,")\s*)("[^"\n]*")', quiz, str(code).split('let current')[0]) + 'let current'+str(code).split('let current',1)[1]
        code = re.sub(r'correct: ([012])',lambda m:'correct: '+add('choice',str(int(m[1])+1),'Correct answer (1–3)'),code)
        script.string = code
    schema[key] = dict(title=path.parent.name.replace('_',' ').title(), fields=fields)
    (out/(key+'.html')).write_text(str(soup))
(root/'schema.json').write_text(json.dumps(schema,ensure_ascii=False,indent=2))
