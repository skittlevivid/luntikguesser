import json, re, os

IMG_DIR = r'C:\Users\hornfisla\Documents\Default Project\luntikguesser\static\images'
JSON_PATH = r'C:\Users\hornfisla\Documents\Default Project\luntikguesser\episodes.json'

with open(JSON_PATH, 'r', encoding='utf-8-sig') as f:
    episodes = json.load(f)
episodes = [e for e in episodes if e['id'] <= 295]
print(f'Trimmed to {len(episodes)} episodes')

img_map = {}

# 1. "N серия.png" -> episode N
for fname in os.listdir(IMG_DIR):
    m = re.match(r'^(\d+)\s+', fname)
    if m:
        ep = int(m.group(1))
        img_map[ep] = fname
        print(f'  {fname} -> episode {ep}')

# 2. "Снимок экрана (N).png" -> episode N-1 (offset +1), skip N=1 (pre-existing)
for fname in os.listdir(IMG_DIR):
    m = re.match(r'^Снимок экрана \((\d+)\)', fname)
    if m:
        n = int(m.group(1))
        if n == 1:
            continue  # pre-existing, not from script
        ep = n - 1
        if 1 <= ep <= 295 and ep not in img_map:
            img_map[ep] = fname

for e in episodes:
    e['image'] = f'/static/images/{img_map[e["id"]]}' if e['id'] in img_map else ''

missing = [str(e['id']) for e in episodes if not e['image']]
if missing:
    print(f'\nБез картинок: {", ".join(missing)}')

with open(JSON_PATH, 'w', encoding='utf-8') as f:
    json.dump(episodes, f, ensure_ascii=False, indent=2)

print(f'\nСохранено {len(episodes)} серий в {JSON_PATH}')

