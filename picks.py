"""One model for one task. The best one that fits this PC, and the reason in plain words."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Model:
    name: str; title: str; by: str; licence: str
    size: float                      # GB to download
    need: float                      # GB of memory while it works
    card: int                        # it fits a graphics card with this many GB
    memory: int                      # it fits a PC with this many GB and no card; 999 = far too slow there

# Best first. Sizes from ollama.com, 24 December 2026. All of them read pictures as well.
OLLAMA = (
    Model('gemma4:31b', 'Gemma 4, 31B', 'Google', 'Apache 2.0', 19, 22, 24, 999),
    Model('gemma4:26b', 'Gemma 4, 26B', 'Google', 'Apache 2.0', 16, 19, 20, 32),
    Model('gemma4:12b', 'Gemma 4, 12B', 'Google', 'Apache 2.0', 7.7, 10, 12, 999),
    Model('gemma4:e4b', 'Gemma 4, E4B', 'Google', 'Apache 2.0', 6.6, 7.5, 8, 16),
    Model('gemma4:e2b', 'Gemma 4, E2B', 'Google', 'Apache 2.0', 4.6, 5.5, 6, 12),
    Model('qwen3.5:2b', 'Qwen 3.5, 2B', 'Alibaba', 'Apache 2.0', 2.7, 3.5, 4, 8),
    Model('qwen3.5:0.8b', 'Qwen 3.5, 0.8B', 'Alibaba', 'Apache 2.0', 1.2, 2, 2, 4))
SPEECH = (
    Model('large-v3', 'Whisper large-v3', 'OpenAI', 'MIT', 3.1, 4, 6, 999),
    Model('turbo', 'Whisper turbo', 'OpenAI', 'MIT', 1.6, 2.5, 999, 8),
    Model('small', 'Whisper small', 'OpenAI', 'MIT', .5, 1, 999, 3))
VOICE = (Model('kokoro', 'Kokoro', 'hexgrad', 'Apache 2.0', .4, 1, 999, 3),)
TASKS = {
    'speech': dict(title='Write down speech', models=SPEECH, cards=('nvidia',)),
    'chat': dict(title='Chat and write', models=OLLAMA, cards=('nvidia', 'amd', 'apple')),
    'voice': dict(title='Read text aloud', models=VOICE, cards=()),
    'picture': dict(title='Describe pictures', models=OLLAMA, cards=('nvidia', 'amd', 'apple'))}
SPARE = 3                            # GB that stay free on the disk

def needs(m):
    a = [f'a graphics card with {m.card} GB'] if m.card < 999 else []; b = [f'{m.memory} GB of memory'] if m.memory < 999 else []
    return ' or '.join(a + b)

def why(pc, m, on_card, best):
    if on_card: s = f'It fits on your {pc["card"]}, so it is quick.'
    elif m in OLLAMA: s = 'It fits into your memory and runs on the processor. That is slower than on a graphics card.'
    elif m in VOICE: s = 'It is so small that it runs on nearly every PC.'
    else: s = 'The best one for a PC without a strong NVIDIA card. On an older processor it takes its time.' if m.name == 'turbo' else 'Your PC has little memory, so the small one.'
    return s + (' There is no better one in our list.' if best and m not in VOICE else '')

def pick(task, pc, here=(), lighter=0):
    """{model, on_card, why, up, missing, light, short}; here = names that are on this PC already; lighter = so many steps down, because the best one was too slow"""
    t = TASKS[task]; card = pc['card_memory'] if pc['kind'] in t['cards'] else 0; L = t['models']
    fit = [m for m in L if card >= m.card or pc['memory'] >= m.memory]; room = [m for m in fit if m.name in here or m.size + SPARE <= pc['disk']]
    if not fit: return dict(model=None, on_card=False, why='', up='', light=None, short=dict(have=pc['memory'], want=L[-1].memory, of='of memory in your PC'), missing=f'Not enough memory. The smallest one needs {needs(L[-1])}, and your PC has {pc["memory"]} GB.')
    if not room: m = min(fit, key=lambda m: m.size); return dict(model=None, on_card=False, why='', up='', light=None, short=dict(have=pc['disk'], want=round(m.size + SPARE, 1), of='free on your disk'), missing=f'Not enough space on the disk. {m.title} needs {m.size + SPARE:g} GB free, and you have {pc["disk"]} GB.')
    n = min(lighter, len(room) - 1); m = room[n]; i = L.index(m); on = card >= m.card; up = ''
    if n: up = ''
    elif m is not fit[0]: up = f'{fit[0].title} would fit your PC too, but it needs {fit[0].size + SPARE:g} GB free on the disk. You have {pc["disk"]} GB.'
    elif i: up = f'The next better one is {L[i - 1].title}. It needs {needs(L[i - 1])}.'
    return dict(model=m, on_card=on, why='You asked for a lighter one. It is quicker, and it makes more mistakes.' if n else why(pc, m, on, not i), up=up, missing='', short=None, light=room[n + 1] if n + 1 < len(room) else None)
