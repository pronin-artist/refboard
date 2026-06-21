"""Скриншот заполненной доски для визуальной проверки."""
import os, threading, http.server, functools, time
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(ROOT, "test_images")
PORT = 8745

def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), h).serve_forever()

threading.Thread(target=serve, daemon=True).start()
time.sleep(0.6)

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_context(viewport={"width": 1280, "height": 900}).new_page()
    page.goto(f"http://127.0.0.1:{PORT}/index.html")
    page.wait_for_function("window.__refboardReady === true")
    page.evaluate("""() => new Promise((res) => {
        const req = indexedDB.open('refboard', 1);
        req.onsuccess = () => { const d=req.result; if(!d.objectStoreNames.contains('items')){d.close();return res();}
            const tx=d.transaction('items','readwrite'); tx.objectStore('items').clear();
            tx.oncomplete=()=>{d.close();res();}; tx.onerror=()=>{d.close();res();}; };
        req.onerror = () => res();
    })""")
    page.reload(); page.wait_for_function("window.__refboardReady === true")
    files = [os.path.join(IMG, n) for n in os.listdir(IMG)]
    page.set_input_files("#fileInput", files)
    page.wait_for_function(f"document.querySelectorAll('#grid .card').length === {len(files)}")
    # добавим пару тегов чтобы показать фильтры
    page.locator("#grid .card").first.click(); page.wait_for_selector("#lb.open")
    page.fill("#lbTagInput", "пейзаж, закат"); page.press("#lbTagInput", "Enter")
    page.keyboard.press("Escape"); page.wait_for_selector("#lb.open", state="hidden")
    page.locator("#grid .card").nth(2).click(); page.wait_for_selector("#lb.open")
    page.fill("#lbTagInput", "портрет"); page.press("#lbTagInput", "Enter")
    page.keyboard.press("Escape"); page.wait_for_selector("#lb.open", state="hidden")
    time.sleep(0.4)
    page.screenshot(path=os.path.join(ROOT, "shot_board.png"), full_page=True)
    print("saved shot_board.png")
    b.close()
