"""Which addresses can Safari open under WebDriver?"""
import functools, http.server, os, shutil, tempfile, threading, time
from pathlib import Path
from selenium import webdriver
here = Path(__file__).parent
b = webdriver.Safari()
print(b.capabilities.get("browserVersion"), b.capabilities.get("platformName"))
places = [Path(tempfile.mkdtemp()), Path.home() / "Downloads", Path.home(), here.resolve()]
for p in places:
    f = p / "store.html"
    if not f.exists():
        shutil.copy(here / "store.html", f)
    for path in (f, f.resolve()):
        try:
            b.get(path.as_uri())
        except Exception as e:
            print("ERROR", type(e).__name__, str(e)[:200])
        time.sleep(1)
        print(path.as_uri(), "->", b.current_url, "|", b.title, "|", b.execute_script("return document.body ? document.body.innerText : 'no body'")[:300].replace("\n", " "))
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(here))
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
for _ in range(2):
    b.get("http://127.0.0.1:%d/store.html" % server.server_port)
    time.sleep(1)
    print(b.current_url, "|", b.execute_script("return document.body.innerText")[:300])
b.quit()
