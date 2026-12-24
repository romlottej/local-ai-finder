"""The page talks to this. It listens on this PC only, and every request needs the key made at program start."""
import json, queue, secrets, threading, traceback
from pathlib import Path
from fastapi import Body, Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import pc, picks, work
PAGES = Path(__file__).parent / 'pages'; BIGGEST = 500 << 20

class Desk:
    """does one thing at a time"""
    def __init__(self, home):
        self.home = Path(home); self.home.mkdir(parents=True, exist_ok=True); self.pc = pc.look(self.home); self.job, self.errors, self.own, self.lock, self.todo = None, {}, {}, threading.Lock(), queue.Queue()
        try: self.results = json.loads((self.home / 'results.json').read_text(encoding='utf-8'))
        except (OSError, ValueError): self.results = {}
        if not isinstance(self.results, dict): self.results = {}
        self.lighter = {t: n for t, n in (self.results.pop('lighter', None) or {}).items() if t in picks.TASKS and isinstance(n, int) and n >= 0}
        threading.Thread(target=self.go, daemon=True).start()
    def keep(self): (self.home / 'results.json').write_text(json.dumps({**self.results, 'lighter': self.lighter}, ensure_ascii=False, indent=1), encoding='utf-8')
    def pick(self, t, have):
        local = {m.name for m in picks.TASKS[t]['models'] if work.here(t, m.name, self.home, have)}; return picks.pick(t, self.pc, local, self.lighter.get(t, 0)), local
    def every(self):
        have = work.ollama(); self.pc['disk'] = pc.look(self.home)['disk']; out = []
        for t, d in picks.TASKS.items():
            p, local = self.pick(t, have); m = p['model']
            engine = have is not None if d['models'] is picks.OLLAMA else work.installed('faster_whisper' if t == 'speech' else 'kokoro_onnx')
            out.append(dict(id=t, title=d['title'], engine=engine, needs_ollama=d['models'] is picks.OLLAMA, ready=bool(m and m.name in local), **{**p, 'light': p['light'] and dict(title=p['light'].title, size=p['light'].size, ready=p['light'].name in local), 'lighter': self.lighter.get(t, 0), 'model': m and {k: getattr(m, k) for k in ('name', 'title', 'by', 'licence', 'size', 'need')}}, result=m and self.results.get(f'{t} {m.name}'), own=self.own.get(t), error=self.errors.get(t, '')))
        return out
    def state(self): j = self.job; return dict(pc=self.pc, tasks=self.every(), job=j and {k: j[k] for k in ('task', 'what', 'text', 'part')})
    def ask(self, task, what, given=None, speaker='af_heart'):
        with self.lock:
            if self.job: raise HTTPException(409, 'Something else is still running. Wait for it, or stop it.')
            m = self.pick(task, work.ollama())[0]['model']
            if not m: raise ValueError('There is no model for this on your PC.')
            j = dict(task=task, what=what, text='Starting', part=0, model=m, given=given, speaker=speaker); j['run'] = work.Run(lambda text, part=0: j.update(text=text, part=part)); self.job = j; self.errors.pop(task, None)
        self.todo.put(j)
    def go(self):
        while True:
            j = self.todo.get(); t, m = j['task'], j['model']
            try:
                if j['what'] == 'get': work.fetch(j['run'], t, m, self.home)
                r = work.use(j['run'], t, m.name, self.home, j['given'], j['speaker'])
                if j['what'] == 'own': self.own[t] = r
                else: self.results[f'{t} {m.name}'] = r; self.keep()
            except work.Stopped: pass
            except (ValueError, OSError) as e: self.errors[t] = '' if j['run'].off else str(e) or type(e).__name__
            except Exception as e: traceback.print_exc(); self.errors[t] = f'That did not work: {e}'
            finally:
                if isinstance(j['given'], Path): j['given'].unlink(missing_ok=True)
                self.job = None

def make_app(home, token):
    k = Desk(home); app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None); app.state.desk = k
    def allowed(q: Request):
        if (q.headers.get('host') or '').rsplit(':', 1)[0] not in ('127.0.0.1', 'localhost') or not secrets.compare_digest((q.headers.get('x-token') or q.query_params.get('t') or '').encode(), token.encode()): raise HTTPException(403, 'This page is only for the program itself.')
    api = dict(dependencies=[Depends(allowed)])
    @app.middleware('http')
    async def not_kept(q, go): r = await go(q); r.headers['Cache-Control'] = 'no-cache'; return r
    @app.exception_handler(ValueError)
    async def said(q, e): return JSONResponse({'detail': str(e)}, 400)
    def known(task):
        if task not in picks.TASKS: raise HTTPException(404, 'There is no such task.')
    @app.get('/', response_class=HTMLResponse, **api)
    def page(): return (PAGES / 'index.html').read_text(encoding='utf-8')
    @app.get('/api/state', **api)
    def state(): return k.state()
    @app.post('/api/{task}/get', **api)
    def get(task: str): known(task); k.ask(task, 'get'); return {}
    @app.post('/api/{task}/test', **api)
    def test(task: str): known(task); k.ask(task, 'test'); return {}
    @app.post('/api/{task}/lighter', **api)
    def lighter(task: str, on: bool = Body(embed=True)):
        known(task)
        if k.job: raise HTTPException(409, 'Something else is still running. Wait for it, or stop it.')
        k.lighter[task] = k.lighter.get(task, 0) + 1 if on and k.pick(task, work.ollama())[0]['light'] else k.lighter.get(task, 0) if on else 0; k.own.pop(task, None); k.errors.pop(task, None); k.keep(); return {}
    @app.post('/api/{task}/text', **api)
    def text(task: str, text: str = Body(), speaker: str = Body('af_heart')):
        known(task)
        if task not in ('chat', 'voice') or not text.strip(): raise ValueError('Write something first.')
        k.ask(task, 'own', text.strip()[:5000], speaker); return {}
    @app.post('/api/{task}/file', **api)
    async def file(task: str, q: Request):
        known(task)
        if task not in ('speech', 'picture'): raise ValueError('This one works with a text.')
        p = k.home / f'given-{secrets.token_hex(4)}'; n = 0
        try:
            with p.open('wb') as f:
                async for b in q.stream():
                    n += len(b); f.write(b)
                    if n > BIGGEST: raise ValueError('This file is too big for a try. Take one under 500 MB.')
            if not n: raise ValueError('The file is empty.')
            k.ask(task, 'own', p)
        except BaseException: p.unlink(missing_ok=True); raise
        return {}
    @app.post('/api/stop', **api)
    def stop():
        if k.job: k.job['run'].stop()
        return {}
    @app.get('/api/sound', **api)
    def sound():
        p = k.home / 'voice' / 'last.wav'
        if not p.is_file(): raise HTTPException(404, 'There is no sound yet.')
        return FileResponse(p, media_type='audio/wav')
    app.mount('/', StaticFiles(directory=PAGES)); return app
