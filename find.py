"""The same without the window, for scripts and AI agents. Prints JSON.
find.py                          what fits this PC, for each task
find.py get speech               downloads the model for it and tests it
find.py use speech talk.mp4      uses it: speech and picture take a file, chat and voice take a text"""
import argparse, json, sys
from pathlib import Path
import app, pc, picks, work

def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('what', nargs='?', default='look', choices=['look', 'get', 'use']); a.add_argument('task', nargs='?', choices=list(picks.TASKS)); a.add_argument('given', nargs='?'); a.add_argument('--speaker', default='af_heart', choices=list(work.SPEAKERS)); a.add_argument('--lighter', type=int, default=0, metavar='N', help='take a smaller and quicker model, N steps down'); a.add_argument('--home', type=Path, default=app.HOME); o = a.parse_args()
    if o.what != 'look' and not o.task: a.error('Which task? ' + ', '.join(picks.TASKS))
    if o.what == 'use' and not o.given: a.error('Give a text or a file.')
    if o.what == 'use' and o.task in ('speech', 'picture') and not Path(o.given).is_file(): a.error(f'{o.given} was not found.')
    o.home.mkdir(parents=True, exist_ok=True); p = pc.look(o.home); have = work.ollama()
    def best(t): local = {m.name for m in picks.TASKS[t]['models'] if work.here(t, m.name, o.home, have)}; r = picks.pick(t, p, local, o.lighter); m = r['model']; return r, m, bool(m and m.name in local)
    if o.what == 'look':
        out = {}
        for t in picks.TASKS: r, m, ready = best(t); r.pop('short'); out[t] = {**r, 'model': m and m.name, 'gb': m and m.size, 'ready': ready, 'light': r['light'] and r['light'].name}
        return dict(pc=p, ollama=have is not None, tasks=out)
    r, m, ready = best(o.task); run = work.Run()
    if not m: raise ValueError(r['missing'])
    if picks.TASKS[o.task]['models'] is picks.OLLAMA and have is None: raise ValueError('Ollama is not running. Get it from https://ollama.com/download and start it.')
    if not ready:
        if o.what == 'use': raise ValueError(f'The model is not here yet. Run: find.py get {o.task}')
        work.fetch(run, o.task, m, o.home)
    d = work.use(run, o.task, m.name, o.home, o.given if o.what == 'use' else None, o.speaker)
    if d.pop('sound', None): d['file'] = str(o.home / 'voice' / 'last.wav')
    return dict(model=m.name, **d)

if __name__ == '__main__':
    try: print(json.dumps(main(), ensure_ascii=False, indent=1))
    except (ValueError, OSError) as e: print(json.dumps({'error': str(e)}, ensure_ascii=False)); sys.exit(1)
