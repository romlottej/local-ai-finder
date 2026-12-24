"""Starts the program: the local server and its window. --browser shows the page in a normal browser instead."""
import argparse, re, secrets, socket, threading, time, webbrowser
from pathlib import Path
import platformdirs, uvicorn
import server
NAME = 'Local AI Finder'; HOME = Path(platformdirs.user_data_dir('local-ai-finder', False))

def serve(root, port=0):
    token = secrets.token_urlsafe(24); s = socket.socket(); s.bind(('127.0.0.1', port)); app = server.make_app(root, token)
    srv = uvicorn.Server(uvicorn.Config(app, log_level='warning')); threading.Thread(target=srv.run, kwargs={'sockets': [s]}, daemon=True).start()
    while not srv.started: time.sleep(.02)
    return app.state.desk, f'http://127.0.0.1:{s.getsockname()[1]}/?t={token}'

def main():
    a = argparse.ArgumentParser(description=NAME); a.add_argument('--browser', action='store_true'); a.add_argument('--home', type=Path, default=HOME, help='where the program keeps the voice model and the test results'); a.add_argument('--port', type=int, default=0); o = a.parse_args(); k, url = serve(o.home, o.port)
    def browser():
        print(url, flush=True); webbrowser.open(url)
        try:
            while True: time.sleep(3600)
        except KeyboardInterrupt: end()
    def end():
        if k.job: k.job['run'].stop()
    if o.browser: return browser()
    try: import webview
    except ImportError: return browser()
    ground = re.search(r'--ground: (#[0-9a-f]{6})', (server.PAGES / 'look.css').read_text(encoding='utf-8'))[1]
    w = webview.create_window(NAME, url, width=1240, height=900, min_size=(420, 600), background_color=ground)
    w.events.closing += lambda: not k.job or w.create_confirmation_dialog(NAME, 'A model is still being downloaded or tested. Close anyway?')
    try: webview.start()
    except webview.errors.WebViewException as e: print(f'No program window on this system ({e}). It opens in the browser.', flush=True); return browser()
    end()

if __name__ == '__main__': main()
