import json, os

here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, 'data', 'prompts.json')
tpl_path = os.path.join(here, 'template.html')
out_path = os.path.join(os.path.dirname(here), 'Muse提示词装配台.html')

with open(src, encoding='utf-8') as f:
    data = json.load(f)

topics_raw = data['topics']
prompts = data['prompts']

EN_CAP = 12000
lib = []
trunc_en = 0
for x in prompts:
    t = x.get('topicSlug') or 'other'
    pe = x['promptEn'] or ''
    if len(pe) > EN_CAP:
        pe = pe[:EN_CAP].rstrip() + '\n… [excerpt: this prompt is very long, open the official link for the full text]'
        trunc_en += 1
    lib.append({
        's': x['slug'],
        't': t,
        'k': x['kind'],
        'r': x['ratio'],
        'tz': x['titleZh'],
        'te': x['titleEn'],
        'gz': x.get('tagsZh') or [],
        'ge': x.get('tagsEn') or [],
        'pz': x['promptZh'],
        'pe': pe,
        'u': x['urlZh'],
        'src': x.get('sourceUrl') or '',
    })

topics = [{'slug': t['slug'], 'zh': t['titleZh'], 'en': t['titleEn'], 'count': t['count']} for t in topics_raw]
other_n = sum(1 for x in prompts if not x.get('topicSlug'))
if other_n:
    topics.append({'slug': 'other', 'zh': '其他新收录', 'en': 'Other', 'count': other_n})

def js_dump(obj):
    s = json.dumps(obj, ensure_ascii=False, separators=(',', ':'))
    return s.replace('</', '<\\/')

lib_js = js_dump(lib)
topics_js = js_dump(topics)

with open(tpl_path, encoding='utf-8') as f:
    tpl = f.read()

assert '__LIB__' in tpl and '__TOPICS__' in tpl
html = tpl.replace('__LIB__', lib_js).replace('__TOPICS__', topics_js)

with open(out_path, 'w', encoding='utf-8', newline='\n') as f:
    f.write(html)

print('items', len(lib), 'trunc_en', trunc_en)
print('topics', len(topics), [t['slug'] + ':' + str(t['count']) for t in topics])
print('out bytes', os.path.getsize(out_path))
print('other samples:', [x['titleZh'] for x in prompts if not x.get('topicSlug')][:8])
