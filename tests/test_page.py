"""every button, clicked in a real browser"""
import os, sys, wave
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parents[1]))
import pc, picks, work
from test_program import desk, done, machine, ollama  # noqa: F401
play = pytest.importorskip('playwright.sync_api'); SHOTS = os.environ.get('SHOTS')

@pytest.fixture
def page(desk):
    with play.sync_playwright() as p:
        b = p.chromium.launch(); g = b.new_page(viewport=dict(width=1240, height=900)); g.bad = []; g.on('pageerror', lambda e: g.bad.append(str(e))); g.goto(desk[1]); g.locator('#fits').wait_for(); yield g; assert g.bad == []; b.close()
def press(g, name): g.get_by_role('button', name=name, exact=True).click()
def shot(g, name):
    for w, h in ((1240, 900), (390, 844)):
        g.set_viewport_size(dict(width=w, height=h)); assert g.evaluate('document.documentElement.scrollWidth <= innerWidth'), (name, w)
        if SHOTS: g.wait_for_timeout(500); g.screenshot(path=f'{SHOTS}/{name}_{w}.png', full_page=True)
    g.set_viewport_size(dict(width=1240, height=900))

def test_speech(page, desk, tmp_path):
    page.get_by_text('Whisper turbo fits').wait_for(); shot(page, 'speech_new'); press(page, 'Download and test it'); page.get_by_text('1 minute of speech takes 30 seconds.').wait_for(); page.get_by_text('heard talk.').wait_for()
    press(page, 'Write it down'); page.locator('.error', has_text='Choose a file first.').wait_for(); f = tmp_path / 'a.wav'; f.write_bytes(b'RIFFxxxx'); page.get_by_label('A sound file or a video').set_input_files(f); press(page, 'Write it down'); page.get_by_text('heard given').wait_for(); shot(page, 'speech_own')
    press(page, 'Test again'); done(desk[0]); page.get_by_role('button', name='Too slow? Take Whisper small').click(); page.get_by_text('Whisper small fits').wait_for(); press(page, 'Back to the best one'); page.get_by_text('Whisper turbo fits').wait_for()
def test_chat_and_picture(page, ollama):
    page.locator('[data-task=chat]').click(); page.get_by_text('Qwen 3.5, 2B fits').wait_for(); ollama['slow'] = .15; press(page, 'Download and test it'); page.get_by_text('Downloading,').wait_for(); shot(page, 'chat_loading'); ollama['slow'] = 0; page.get_by_text('It writes 8 words a second').wait_for()
    page.get_by_label('Your question').fill('Half a question'); page.wait_for_timeout(3500); assert page.get_by_label('Your question').input_value() == 'Half a question'; press(page, 'Ask'); page.get_by_text('Hello from next door.').wait_for(); shot(page, 'chat_own')
    page.locator('[data-task=picture]').click(); press(page, 'Test it'); page.get_by_text('One picture takes').wait_for(); shot(page, 'picture')
def test_stop(page, desk, ollama): page.locator('[data-task=chat]').click(); ollama['slow'] = .2; press(page, 'Download and test it'); press(page, 'Stop'); page.get_by_role('button', name='Download and test it', exact=True).wait_for(); assert not page.locator('.error').count()
def test_voice(page, desk, monkeypatch):
    got = []; k = desk[0]; monkeypatch.setattr(work, 'spoken', lambda h: bool(got)); monkeypatch.setattr(work, 'fetch_voice', lambda run, h: got.append(1))
    def speak(run, home, text, who='af_heart'):
        got.append((text, who)); (home / 'voice').mkdir(exist_ok=True)
        with wave.open(str(home / 'voice' / 'last.wav'), 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(8000); w.writeframes(bytes(16000))
        return 10, 5
    monkeypatch.setattr(work, 'speak', speak); page.locator('[data-task=voice]').click(); press(page, 'Download and test it'); page.locator('audio').wait_for(); page.get_by_label('Your text, in English').fill('Dear all'); page.get_by_label('Voice').select_option('bm_george'); press(page, 'Read it aloud'); page.locator('blockquote', has_text='Dear all').wait_for(); assert got[-1] == ('Dear all', 'bm_george'); page.wait_for_function("document.querySelector('audio').readyState > 0"); shot(page, 'voice')
def test_no_ollama_and_weak_pc(page, desk, monkeypatch):
    monkeypatch.setattr(work, 'OLLAMA', 'http://127.0.0.1:9'); page.locator('[data-task=chat]').click(); page.get_by_role('link', name='Get Ollama').wait_for(); shot(page, 'no_ollama'); desk[0].pc.update(machine(2)); monkeypatch.setattr(pc, 'look', lambda f=None: machine(2)); page.get_by_text('Nothing fits for this task').wait_for(); shot(page, 'too_small'); page.locator('[data-task=speech]').click(); page.get_by_text('The smallest one needs').wait_for(); monkeypatch.setattr(pc, 'look', lambda f=None: machine(8, disk=3)); desk[0].pc.update(machine(8, disk=3)); page.get_by_text('Not enough space on the disk').wait_for(); shot(page, 'no_space')
def test_keyboard_and_card(page, desk, monkeypatch):
    big = machine(32, 24, 'nvidia'); monkeypatch.setattr(pc, 'look', lambda f=None: big); desk[0].pc.update(big); page.get_by_text('Whisper large-v3 fits').wait_for(); page.locator('[data-task=picture]').focus(); page.keyboard.press('Enter'); page.get_by_text('Gemma 4, 31B fits').wait_for(); assert page.evaluate('document.activeElement.dataset.task') == 'picture'; shot(page, 'big_pc')
