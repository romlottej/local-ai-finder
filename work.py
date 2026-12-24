"""Downloads the models, tries them out and uses them. Everything runs on this PC; only the downloads use the internet."""
import base64, gc, hashlib, importlib.util, json, os, subprocess, sys, time, urllib.error, urllib.request, wave
from pathlib import Path
import psutil
from pc import HIDDEN
PICTURE = Path(__file__).parent / 'pages' / 'test.jpg'; OLLAMA = 'http://127.0.0.1:11434'; DATA = Path(__file__).parent / 'data'; DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}))
VOICE = {'kokoro-v1.0.onnx': (325532387, '7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5'), 'voices-v1.0.bin': (28214398, 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d')}
VOICE_URL = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'; SPEAKERS = {'af_heart': 'Heart, American', 'am_michael': 'Michael, American', 'bf_emma': 'Emma, British', 'bm_george': 'George, British'}
TEXT = 'The train to the coast leaves at nine. If you miss it, there is another one at noon, but it stops at every village on the way.'; QUESTION = 'Write a short and friendly note to a neighbour whose parcel I have taken in.'; LOOK = 'What is in this picture? Answer in two sentences.'

class Stopped(Exception): pass
class Run:
    """one job; the page can stop it"""
    def __init__(self, tell=lambda text, part=0: None): self.off, self.child, self.tell = False, None, tell
    def check(self):
        if self.off: raise Stopped
    def stop(self):
        self.off = True
        if self.child: self.child.kill()

# --- Ollama: chat and pictures
def ask(path, data=None, timeout=5):
    try: return DIRECT.open(urllib.request.Request(OLLAMA + path, json.dumps(data).encode() if data is not None else None, {'Content-Type': 'application/json'}), timeout=timeout)
    except urllib.error.HTTPError as e:
        try: t = json.loads(e.read())['error']
        except (ValueError, KeyError): t = str(e)
        raise ValueError(f'Ollama says: {t}')
def ollama():
    """the models Ollama has here, or None when it is not running"""
    try:
        with ask('/api/tags') as r: return [m['name'] for m in json.loads(r.read()).get('models') or []]
    except (OSError, ValueError, KeyError): return None
def pull(run, name):
    done = {}
    with ask('/api/pull', {'model': name}, 600) as r:
        for l in r:
            run.check(); d = json.loads(l)
            if d.get('error'): raise ValueError(f'Ollama says: {d["error"]}')
            if d.get('total'): done[d['digest']] = d.get('completed', 0), d['total']; a, b = map(sum, zip(*done.values())); run.tell('Downloading', a / b)
def answer(run, name, text, picture=None):
    """(answer, words a second, seconds)"""
    run.tell('Loading the model'); d = dict(model=name, prompt=text, think=False, stream=True, options={'num_ctx': 4096, 'num_predict': 400}); t = time.time(); out = ''
    if picture: d['images'] = [base64.b64encode(picture).decode()]
    with ask('/api/generate', d, 900) as r:
        for l in r:
            run.check(); x = json.loads(l)
            if x.get('error'): raise ValueError(f'Ollama says: {x["error"]}')
            out += x.get('response', ''); run.tell('Writing: ' + out[-60:].replace('\n', ' '))
    if not out.strip(): raise ValueError('The model gave no answer.')
    s = x.get('eval_duration', 0) / 1e9; return out.strip(), len(out.split()) / s if s else 0, time.time() - t

# --- Whisper: speech
def installed(part): return importlib.util.find_spec(part) is not None
def nvidia():
    try: import ctranslate2; return ctranslate2.get_cuda_device_count() > 0
    except Exception: return False
def heard(name):
    if not installed('faster_whisper'): return False
    from faster_whisper import download_model
    try: download_model(name, local_files_only=True); return True
    except Exception: return False
def fetch_speech(run, name, size):
    """in a program of its own, so that it can be stopped"""
    from faster_whisper.utils import _MODELS
    from huggingface_hub.constants import HF_HUB_CACHE
    d = Path(HF_HUB_CACHE) / ('models--' + _MODELS[name].replace('/', '--')) / 'blobs'
    run.child = subprocess.Popen([sys.executable, '-c', 'import sys; from faster_whisper import download_model; download_model(sys.argv[1])', name], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **HIDDEN)
    try:
        while run.child.poll() is None:
            run.check(); run.tell('Downloading', min(.99, sum(f.stat().st_size for f in d.glob('*')) / size / 1e9) if d.is_dir() else 0); time.sleep(.5)
    except OSError: run.child.wait()                                               # a part was just renamed
    run.check()
    if not heard(name): raise ValueError('The model could not be downloaded. Check the internet connection and try again. It goes on where it stopped.')
def listen(run, name, path):
    """(text, seconds of sound, seconds of work, note)"""
    from faster_whisper import WhisperModel
    gpu = nvidia(); note = ''; run.tell('Loading the model')
    def go(gpu):
        m = WhisperModel(name, device='cuda' if gpu else 'cpu', compute_type='int8_float16' if gpu else 'int8', cpu_threads=0 if gpu else max(2, (os.cpu_count() or 4) // 2)); t = time.time(); out = []
        seg, info = m.transcribe(str(path), vad_filter=True, beam_size=5 if gpu or name == 'small' else 2, condition_on_previous_text=False)
        for s in seg: run.check(); out.append(s.text.strip()); run.tell('Listening', s.end / max(info.duration, .1))
        return ' '.join(out), info.duration, time.time() - t
    try:
        try: r = go(gpu)
        except RuntimeError:
            if not gpu: raise
            gc.collect(); r = go(False); note = 'Your graphics card could not be used, because its CUDA libraries are missing. This ran on the processor.'
    except (OSError, IndexError, StopIteration) as e: raise ValueError('There is no sound in this file that can be read.') from e
    except Exception as e:
        if type(e).__module__.startswith('av'): raise ValueError('There is no sound in this file that can be read.') from e
        raise
    finally: gc.collect()
    if not r[0]: raise ValueError('No speech was found in this file.')
    return *r, note

# --- Kokoro: voice
def spoken(home): return installed('kokoro_onnx') and all((home / 'voice' / n).is_file() and (home / 'voice' / n).stat().st_size == s for n, (s, _) in VOICE.items())
def fetch_voice(run, home):
    d = home / 'voice'; d.mkdir(parents=True, exist_ok=True); total = sum(s for s, _ in VOICE.values()); have = 0
    for n, (size, sha) in VOICE.items():
        if not ((d / n).is_file() and (d / n).stat().st_size == size):
            h = hashlib.sha256(); part = d / (n + '.part')
            try:
                with urllib.request.urlopen(VOICE_URL + n, timeout=60) as r, part.open('wb') as f:
                    while b := r.read(1 << 18): run.check(); f.write(b); h.update(b); run.tell('Downloading', (have + f.tell()) / total)
                if h.hexdigest() != sha: raise ValueError('The download is damaged. Try again.')
                part.replace(d / n)
            except OSError as e: raise ValueError(f'The model could not be downloaded ({type(e).__name__}). Check the internet connection and try again.') from e
            finally: part.unlink(missing_ok=True)
        have += size
def speak(run, home, text, speaker='af_heart'):
    """(seconds of sound, seconds of work); the sound is home/voice/last.wav"""
    import numpy as np
    from kokoro_onnx import Kokoro
    if speaker not in SPEAKERS: raise ValueError('There is no such voice.')
    run.tell('Loading the model'); d = home / 'voice'; k = Kokoro(str(d / 'kokoro-v1.0.onnx'), str(d / 'voices-v1.0.bin')); run.check(); run.tell('Speaking'); t = time.time()
    x, rate = k.create(text, voice=speaker, speed=1.0, lang='en-gb' if speaker[0] == 'b' else 'en-us'); s = time.time() - t; run.check()
    with wave.open(str(d / 'last.wav'), 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
    return len(x) / rate, s

# --- the four tasks
def here(task, name, home, have):
    return heard(name) if task == 'speech' else spoken(home) if task == 'voice' else name in (have or ())
def fetch(run, task, m, home):
    if task == 'speech': fetch_speech(run, m.name, m.size)
    elif task == 'voice': fetch_voice(run, home)
    else: pull(run, m.name)
def use(run, task, name, home, given=None, speaker='af_heart'):
    """{text, speed, note}; given = a text, or the path of a file; nothing = our own test"""
    if task == 'speech':
        text, long, s, note = listen(run, name, given or DATA / 'talk.wav'); return dict(text=text, note=note, speed=f'1 minute of speech takes {length(s / long * 60)}.')
    if task == 'voice':
        long, s = speak(run, home, given or TEXT, speaker); return dict(text=given or TEXT, note='', sound=True, speed=f'1 minute of speech takes {length(s / long * 60)}.')
    if task == 'chat':
        text, rate, s = answer(run, name, given or QUESTION); return dict(text=text, note='', speed=f'It writes {rate:.0f} words a second. ' + ('That is faster than you read.' if rate >= 5.5 else 'That is about as fast as you read.' if rate >= 3.5 else 'That is slower than you read.') if rate >= 1 else 'It writes less than a word a second.')
    text, _, s = answer(run, name, LOOK, Path(given or PICTURE).read_bytes()); return dict(text=text, note='', speed=f'One picture takes {length(s)}.')
def length(s): return f'{s:.1f} seconds' if s < 10 else f'{s:.0f} seconds' if s < 100 else f'{s / 60:.0f} minutes'
