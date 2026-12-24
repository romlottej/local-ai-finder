"""What fits which PC, how a PC is read, and the whole way with stand-ins for the big models."""
import json, subprocess, sys, threading, time, urllib.error, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parents[1]))
import app, pc, picks, work

def machine(memory=8, card=0, kind='', disk=500): return dict(memory=memory, cores=8, card='RTX' if card else '', card_memory=card, kind=kind, disk=disk)
@pytest.mark.parametrize('m, speech, chat', [
    (machine(2), None, None), (machine(4), 'small', 'qwen3.5:0.8b'), (machine(8), 'turbo', 'qwen3.5:2b'), (machine(12), 'turbo', 'gemma4:e2b'), (machine(16), 'turbo', 'gemma4:e4b'), (machine(32), 'turbo', 'gemma4:26b'),
    (machine(16, 8, 'nvidia'), 'large-v3', 'gemma4:e4b'), (machine(16, 12, 'nvidia'), 'large-v3', 'gemma4:12b'), (machine(32, 24, 'nvidia'), 'large-v3', 'gemma4:31b'), (machine(16, 12, 'amd'), 'turbo', 'gemma4:12b'), (machine(16, 11, 'apple'), 'turbo', 'gemma4:e4b'),
    (machine(32, 24, 'nvidia', 12), 'large-v3', 'gemma4:12b'), (machine(32, 24, 'nvidia', 4), 'small', None if 4 < 1.2 + picks.SPARE else 'qwen3.5:0.8b')])
def test_what_fits(m, speech, chat):
    a, b = picks.pick('speech', m), picks.pick('chat', m); assert (a['model'] and a['model'].name, b['model'] and b['model'].name) == (speech, chat)
    for r in (a, b): assert bool(r['model']) != bool(r['missing'])
def test_the_reason_names_what_is_missing():
    assert '4 GB of memory, and your PC has 2 GB' in picks.pick('chat', machine(2))['missing']; assert 'needs 4.2 GB free, and you have 3 GB' in picks.pick('chat', machine(8, disk=3))['missing']
    r = picks.pick('chat', machine(32, 24, 'nvidia', 12)); assert 'Gemma 4, 31B would fit your PC too, but it needs 22 GB free' in r['up'] and r['on_card']; assert '12 GB of memory' in picks.pick('chat', machine(8))['up']
def test_a_model_that_is_here_needs_no_space(): assert picks.pick('chat', machine(8, disk=1), {'qwen3.5:2b'})['model'].name == 'qwen3.5:2b'
def test_lighter(): a = picks.pick('speech', machine(8)); b = picks.pick('speech', machine(8), (), 1); assert a['light'].name == b['model'].name == 'small' and b['light'] is None and picks.pick('speech', machine(8), (), 9)['model'].name == 'small'
def test_a_better_pc_never_gets_a_smaller_model():
    for t, d in picks.TASKS.items():
        last = 99
        for m in (2, 4, 6, 8, 12, 16, 24, 32, 64): x = picks.pick(t, machine(m))['model']; at = d['models'].index(x) if x else 98; assert at <= last; last = at

def test_this_pc_is_read(tmp_path): p = pc.look(tmp_path); assert p['memory'] >= 2 and p['memory'] % 2 == 0 and p['cores'] > 0 and p['disk'] >= 0
def test_cards(monkeypatch, tmp_path):
    monkeypatch.setattr(pc.subprocess, 'run', lambda *a, **k: type('R', (), {'stdout': b'NVIDIA GeForce RTX 4070, 12282\nbroken line\n'})()); assert pc.nvidia() == [(12, 'NVIDIA GeForce RTX 4070', 'nvidia')]
    d = tmp_path / 'card0' / 'device'; d.mkdir(parents=True); (d / 'mem_info_vram_total').write_text(str(16 * 2**30)); assert pc.amd_linux(tmp_path) == [(16, 'AMD graphics card', 'amd')]
    monkeypatch.setattr(pc.sys, 'platform', 'darwin'); monkeypatch.setattr(pc.platform, 'machine', lambda: 'arm64'); assert pc.cards(16) == [(11, 'Apple chip', 'apple')]
@pytest.mark.skipif(sys.platform != 'win32', reason='reads the Windows registry')
def test_windows_registry(): assert isinstance(pc.amd_windows(), list)

@pytest.fixture
def ollama(monkeypatch):
    """a stand-in that speaks like Ollama"""
    box = dict(have=[], asked=[], error='', slow=0)
    class H(BaseHTTPRequestHandler):
        def out(self, L, code=200):
            self.send_response(code); self.end_headers()
            for d in L: self.wfile.write(json.dumps(d).encode() + b'\n'); self.wfile.flush(); time.sleep(box['slow'])
        def do_GET(self): self.out([{'models': [{'name': n} for n in box['have']]}])
        def do_POST(self):
            d = json.loads(self.rfile.read(int(self.headers['Content-Length']))); box['asked'].append(d)
            if box['error']: return self.out([{'error': box['error']}], 500)
            if 'pull' in self.path:
                try: self.out([{'status': 'pulling', 'digest': 'a', 'total': 100, 'completed': i} for i in range(0, 101, 10)])
                except OSError: return
                box['have'].append(d['model'])
            else: self.out([{'response': 'Hello from '}, {'response': 'next door.'}, {'done': True, 'eval_duration': 5e8}])
        def log_message(self, *a): pass
    s = ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=s.serve_forever, daemon=True).start(); monkeypatch.setattr(work, 'OLLAMA', f'http://127.0.0.1:{s.server_port}'); yield box; s.shutdown()
@pytest.fixture
def desk(tmp_path, monkeypatch, ollama):
    real = pc.look; monkeypatch.setattr(pc, 'look', lambda f=None: {**machine(8), 'disk': 500}); monkeypatch.setattr(work, 'heard', lambda n: n in ollama['have']); monkeypatch.setattr(work, 'spoken', lambda h: False); monkeypatch.setattr(work, 'installed', lambda p: True)
    monkeypatch.setattr(work, 'fetch_speech', lambda run, n, s: ollama['have'].append(n)); monkeypatch.setattr(work, 'listen', lambda run, n, p: (f'heard {Path(p).name[:5]}', 60, 30, '')); return app.serve(tmp_path / 'home')
def call(url, path, body=None, token=True):
    base, t = url.split('/?t='); r = urllib.request.Request(base + path, body if isinstance(body, bytes) else None if body is None else json.dumps(body).encode(), {'x-token': t if token else 'no', 'Content-Type': 'application/json'})
    with urllib.request.urlopen(r) as x: return json.loads(x.read())
def done(k):
    for _ in range(400):
        if not k.job: return
        time.sleep(.02)
    raise AssertionError('still running')
def one(url, t): return next(x for x in call(url, '/api/state')['tasks'] if x['id'] == t)

def test_get_and_use_chat(desk, ollama):
    k, url = desk; t = one(url, 'chat'); assert t['engine'] and not t['ready']; call(url, '/api/chat/get', {}); done(k); t = one(url, 'chat'); assert t['ready'] and t['result']['text'] == 'Hello from next door.' and 'writes 8 words a second' in t['result']['speed'] and ollama['asked'][0]['model'] == 'qwen3.5:2b' and ollama['asked'][1]['think'] is False
    assert one(url, 'picture')['ready'] and not one(url, 'picture')['result']; call(url, '/api/picture/test', {}); done(k); assert ollama['asked'][-1]['images'] and one(url, 'picture')['result']
    call(url, '/api/chat/text', {'text': 'And now?'}); done(k); assert one(url, 'chat')['own'] and ollama['asked'][-1]['prompt'] == 'And now?'; assert app.serve(k.home)[0].results == k.results
def test_files_are_not_kept(desk):
    k, url = desk; call(url, '/api/speech/get', {}); done(k); assert one(url, 'speech')['result']['speed'] == '1 minute of speech takes 30 seconds.'; call(url, '/api/speech/file', b'x' * 1000); done(k); assert one(url, 'speech')['own']['text'] == 'heard given' and not list(k.home.glob('given*'))
def test_lighter_is_remembered(desk):
    k, url = desk; call(url, '/api/speech/lighter', {'on': True}); assert one(url, 'speech')['model']['name'] == 'small'; call(url, '/api/speech/lighter', {'on': True}); assert k.lighter['speech'] == 1; assert app.serve(k.home)[0].lighter == {'speech': 1}; call(url, '/api/speech/lighter', {'on': False}); assert one(url, 'speech')['model']['name'] == 'turbo'
def test_stop_and_one_at_a_time(desk, ollama):
    k, url = desk; ollama['slow'] = .1; call(url, '/api/chat/get', {})
    with pytest.raises(urllib.error.HTTPError) as e: call(url, '/api/speech/get', {})
    assert e.value.code == 409; call(url, '/api/stop', {}); done(k); t = one(url, 'chat'); assert not t['ready'] and not t['error']
def test_errors_reach_the_page(desk, ollama, monkeypatch):
    k, url = desk; ollama['error'] = 'no space left'; call(url, '/api/chat/get', {}); done(k); assert 'no space left' in one(url, 'chat')['error']; monkeypatch.setattr(work, 'OLLAMA', 'http://127.0.0.1:9'); assert not one(url, 'chat')['engine']
def test_strangers_are_kept_out(desk):
    for path in ('/', '/api/state', '/api/sound'):
        with pytest.raises(urllib.error.HTTPError) as e: call(desk[1], path, token=False)
        assert e.value.code == 403
@pytest.mark.parametrize('path, body', [('/api/chat/text', {'text': '  '}), ('/api/speech/text', {'text': 'x'}), ('/api/chat/file', b'x'), ('/api/speech/file', b'')])
def test_nonsense_is_refused(desk, path, body):
    with pytest.raises(urllib.error.HTTPError) as e: call(desk[1], path, body)
    assert e.value.code == 400 and not list(desk[0].home.glob('given*'))
def test_a_damaged_download_is_thrown_away(tmp_path, monkeypatch):
    f = tmp_path / 'x'; f.write_bytes(b'abc'); monkeypatch.setattr(work, 'VOICE', {'x': (3, 'wrong')}); monkeypatch.setattr(work, 'VOICE_URL', tmp_path.as_uri() + '/')
    with pytest.raises(ValueError, match='damaged'): work.fetch_voice(work.Run(), tmp_path / 'h')
    assert not list((tmp_path / 'h' / 'voice').iterdir())
def test_the_speech_part_opens_a_real_file():
    """faster-whisper and PyAV have to fit together"""
    a = pytest.importorskip('faster_whisper.audio'); x = a.decode_audio(str(work.DATA / 'talk.wav')); assert 20 < len(x) / 16000 < 30
def test_command_line(tmp_path):
    r = subprocess.run([sys.executable, str(Path(app.__file__).with_name('find.py')), '--home', str(tmp_path)], capture_output=True, text=True, encoding='utf-8'); d = json.loads(r.stdout); assert set(d['tasks']) == set(picks.TASKS) and r.returncode == 0
    r = subprocess.run([sys.executable, str(Path(app.__file__).with_name('find.py')), 'use', 'speech', 'nowhere.wav', '--home', str(tmp_path)], capture_output=True, text=True); assert r.returncode == 2 and 'was not found' in r.stderr
