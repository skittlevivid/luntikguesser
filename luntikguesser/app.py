from flask import Flask, jsonify, request, send_from_directory
import json, random, os, sqlite3, re, hashlib
from datetime import datetime

app = Flask(__name__, static_folder='static')
EPISODES_FILE = 'episodes.json'
DB_FILE = 'leaderboard.db'

BANWORDS = [r'n[i1]g{1,2}[e3][rр]', r'n[i1]g{1,2}[a4]', r'н[ие]гр']

def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute('''CREATE TABLE IF NOT EXISTS leaderboard (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL,
        score INTEGER NOT NULL,
        created_at TEXT DEFAULT (datetime('now'))
    )''')
    conn.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        created_at TEXT DEFAULT (datetime('now'))
    )''')
    conn.commit()
    return conn

def is_clean(username):
    name = username.lower().replace(' ', '').replace('_', '').replace('-', '')
    for pattern in BANWORDS:
        if re.search(pattern, name):
            return False
    return True

def load_episodes():
    if not os.path.exists(EPISODES_FILE):
        return []
    with open(EPISODES_FILE, 'r', encoding='utf-8-sig') as f:
        return json.load(f)

@app.route('/')
def index():
    return send_from_directory(app.static_folder, 'menu.html')

@app.route('/game')
def game():
    return send_from_directory(app.static_folder, 'index.html')

@app.route('/menu')
def menu():
    return send_from_directory(app.static_folder, 'menu.html')

@app.route('/api/random')
def random_episode():
    episodes = load_episodes()
    if not episodes:
        return jsonify({'error': 'no episodes'}), 404
    ep = random.choice(episodes)
    return jsonify({
        'id': ep['id'],
        'title': ep.get('title', ''),
        'image': ep.get('image', ''),
        'video': ep.get('video', ''),
        'season': ep.get('season', ''),
        'episode_number': ep.get('episode_number', '')
    })

@app.route('/api/check', methods=['POST'])
def check_answer():
    data = request.json
    episode_id = data.get('id')
    answer_type = data.get('type')
    user_answer = data.get('answer', '').strip()
    api_key = data.get('api_key', os.environ.get('sk-4212d9848e624f3f9fb0407206899399', ''))

    if not user_answer:
        return jsonify({'error': 'empty answer'}), 400

    episodes = load_episodes()
    episode = next((e for e in episodes if e['id'] == episode_id), None)
    if not episode:
        return jsonify({'error': 'episode not found'}), 404

    expected_text = ''
    if answer_type == 'title':
        expected_text = episode.get('title', '')
    elif answer_type in ('summary', 'script'):
        expected_text = episode.get('summary', '') or episode.get('script', '')
    else:
        return jsonify({'error': 'invalid type'}), 400

    if not expected_text:
        return jsonify({'error': 'no reference text'}), 400

    if api_key:
        result = check_with_ai(user_answer, expected_text, answer_type, api_key)
    else:
        from difflib import SequenceMatcher
        sim = SequenceMatcher(None, user_answer.lower(), expected_text.lower()).ratio() * 100
        result = {'passed': sim >= 50, 'similarity': round(sim, 1), 'ai': False}

    result['correct'] = expected_text
    result['user_answer'] = user_answer
    return jsonify(result)

def check_with_ai(user_answer, expected, answer_type, api_key):
    import requests, re, sys

    if answer_type == 'title':
        prompt = (
            f"Серия мультсериала 'Лунтик'. Правильное название: '{expected}'.\n"
            f"Пользователь написал: '{user_answer}'.\nОцени, совпадает ли ответ. "
            f"Допускаются опечатки, синонимы. "
            f"Ответь ТОЛЬКО JSON: {{\"passed\": true/false, \"similarity\": число_от_0_до_100}}"
        )
    else:
        prompt = (
            f"Эпизод 'Лунтик'. Содержание:\n'{expected}'\n\n"
            f"Пользователь написал:\n'{user_answer}'\n\n"
            f"Оцени соответствие. Учитывай синонимы и перефразирование. "
            f"Ответь ТОЛЬКО JSON: {{\"passed\": true/false, \"similarity\": число_от_0_до_100}}"
        )

    try:
        resp = requests.post(
            'https://api.deepseek.com/chat/completions',
            headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'},
            json={
                'model': 'deepseek-chat',
                'messages': [
                    {'role': 'system', 'content': 'Ты строгий судья. Отвечай ТОЛЬКО JSON.'},
                    {'role': 'user', 'content': prompt}
                ],
                'temperature': 0.3,
                'max_tokens': 200
            },
            timeout=15
        )
        data = resp.json()
        if 'error' in data:
            print(f"[AI ERROR] {data['error']}", file=sys.stderr)
            raise Exception(data['error']['message'])
        content = data['choices'][0]['message']['content'].strip()
        json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', content, re.DOTALL) or re.search(r'\{[^{}]*\}', content)
        if json_match:
            json_str = json_match.group(1) if '```' in content[:10] else json_match.group()
            result = json.loads(json_str)
            passed = bool(result.get('passed', False))
            similarity = float(result.get('similarity', 0))
            print(f"[AI] passed={passed} similarity={similarity}", file=sys.stderr)
            return {'passed': passed, 'similarity': similarity, 'ai': 'DeepSeek'}
    except Exception as e:
        print(f"[AI FALLBACK] {e}", file=sys.stderr)

    from difflib import SequenceMatcher
    sim = SequenceMatcher(None, user_answer.lower(), expected.lower()).ratio() * 100
    return {'passed': sim >= 50, 'similarity': round(sim, 1), 'ai': False}

@app.route('/api/episode/<int:episode_id>')
def get_episode(episode_id):
    episodes = load_episodes()
    episode = next((e for e in episodes if e['id'] == episode_id), None)
    if not episode:
        return jsonify({'error': 'not found'}), 404
    return jsonify(episode)

# === AUTH ===

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def make_token(username):
    return username + ':' + hash_password(username + '__luntik_salt__')

def verify_token(token):
    parts = token.split(':', 1)
    if len(parts) != 2:
        return None
    username, token_hash = parts
    if make_token(username) == token:
        return username
    return None

@app.route('/api/signup', methods=['POST'])
def signup():
    data = request.json
    username = (data.get('username', '') or '').strip().lower()
    password = data.get('password', '')

    if not username or len(username) < 2 or len(username) > 20:
        return jsonify({'error': 'invalid username'}), 400
    if not password or len(password) < 3:
        return jsonify({'error': 'password too short (min 3)'}), 400
    if not is_clean(username):
        return jsonify({'error': 'username contains banned words'}), 400
    if not re.match(r'^[a-zA-Z0-9_]+$', username):
        return jsonify({'error': 'username: only letters, numbers, underscore'}), 400

    conn = get_db()
    existing = conn.execute('SELECT id FROM users WHERE username = ?', (username,)).fetchone()
    if existing:
        conn.close()
        return jsonify({'error': 'username already exists'}), 409

    pwd_hash = hash_password(password)
    conn.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)', (username, pwd_hash))
    conn.commit()
    row = conn.execute('SELECT MAX(score) FROM leaderboard WHERE username = ?', (username,)).fetchone()
    conn.close()
    top_score = row[0] if row and row[0] else 0
    token = make_token(username)
    return jsonify({'success': True, 'token': token, 'username': username, 'score': top_score})

@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    username = (data.get('username', '') or '').strip().lower()
    password = data.get('password', '')

    if not username or not password:
        return jsonify({'error': 'missing credentials'}), 400

    conn = get_db()
    user = conn.execute('SELECT password_hash FROM users WHERE username = ?', (username,)).fetchone()

    if not user:
        conn.close()
        return jsonify({'error': 'user not found'}), 404

    if user['password_hash'] != hash_password(password):
        conn.close()
        return jsonify({'error': 'wrong password'}), 401

    row = conn.execute('SELECT MAX(score) FROM leaderboard WHERE username = ?', (username,)).fetchone()
    conn.close()
    top_score = row[0] if row and row[0] else 0
    token = make_token(username)
    return jsonify({'success': True, 'token': token, 'username': username, 'score': top_score})

@app.route('/api/verify', methods=['POST'])
def verify():
    data = request.json
    token = data.get('token', '')
    username = verify_token(token)
    if username:
        conn = get_db()
        row = conn.execute('SELECT MAX(score) FROM leaderboard WHERE username = ?', (username,)).fetchone()
        conn.close()
        top_score = row[0] if row and row[0] else 0
        return jsonify({'valid': True, 'username': username, 'score': top_score})
    return jsonify({'valid': False}), 401

# === LEADERBOARD ===

@app.route('/api/score', methods=['POST'])
def submit_score():
    data = request.json
    username = (data.get('username', '') or '').strip()
    score = data.get('score', 0)

    if not username or len(username) > 20:
        return jsonify({'error': 'invalid username'}), 400
    if not is_clean(username):
        return jsonify({'error': 'username contains banned words'}), 400
    if not isinstance(score, int) or score < 0:
        return jsonify({'error': 'invalid score'}), 400

    conn = get_db()
    conn.execute('INSERT INTO leaderboard (username, score) VALUES (?, ?)', (username, score))
    conn.commit()

    rank = conn.execute(
        'SELECT COUNT(*) FROM leaderboard WHERE score > ?', (score,)
    ).fetchone()[0] + 1

    top = conn.execute(
        'SELECT username, score, created_at FROM leaderboard ORDER BY score DESC LIMIT 50'
    ).fetchall()
    conn.close()

    return jsonify({
        'success': True,
        'rank': rank,
        'leaderboard': [{'username': r['username'], 'score': r['score']} for r in top]
    })

@app.route('/api/leaderboard/rank', methods=['GET'])
def get_rank():
    score = request.args.get('score', 0, type=int)
    conn = get_db()
    rank = conn.execute(
        'SELECT COUNT(*) FROM leaderboard WHERE score > ?', (score,)
    ).fetchone()[0] + 1
    total = conn.execute('SELECT COUNT(*) FROM leaderboard').fetchone()[0]
    conn.close()
    return jsonify({'rank': rank, 'total': total})

@app.route('/api/leaderboard')
def get_leaderboard():
    conn = get_db()
    rows = conn.execute(
        'SELECT username, score, created_at FROM leaderboard ORDER BY score DESC LIMIT 50'
    ).fetchall()
    conn.close()
    return jsonify([{'username': r['username'], 'score': r['score']} for r in rows])

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=True, host='0.0.0.0', port=port)
