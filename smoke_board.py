"""Смоук-тест доски-холста: загрузка, теги, блок, блок-из-тега, скриншот."""
import os, threading, http.server, functools, time, sys
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(ROOT, "test_images")
PORT = 8746

def serve():
    h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    http.server.ThreadingHTTPServer(("127.0.0.1", PORT), h).serve_forever()

threading.Thread(target=serve, daemon=True).start()
time.sleep(0.6)

def check(cond, msg):
    print(("  OK  " if cond else " FAIL ") + msg)
    if not cond:
        raise SystemExit("FAILED: " + msg)

with sync_playwright() as p:
    b = p.chromium.launch()
    page = b.new_context(viewport={"width": 1280, "height": 900}).new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(f"http://127.0.0.1:{PORT}/index.html")
    page.wait_for_function("window.__refboardReady === true")

    # чистый старт: удаляем БД и перезагружаемся
    page.evaluate("""() => new Promise(r => { const q = indexedDB.deleteDatabase('refboard'); q.onsuccess=r; q.onerror=r; q.onblocked=r; })""")
    page.evaluate("localStorage.removeItem('refboard.view')")
    page.reload(); page.wait_for_function("window.__refboardReady === true")

    files = sorted(os.path.join(IMG, n) for n in os.listdir(IMG))
    page.set_input_files("#fileInput", files)
    page.wait_for_function(f"document.querySelectorAll('#nodesLayer .node').length === {len(files)}")
    check(True, f"загружено {len(files)} картинок как .node")

    # теги через лайтбокс (двойной клик по узлу)
    page.locator("#nodesLayer .node").first.dblclick()
    page.wait_for_selector("#lb.open")
    page.fill("#lbTagInput", "пейзаж, закат"); page.press("#lbTagInput", "Enter")
    page.wait_for_function("document.querySelectorAll('#tagChips .tag-chip').length >= 2")
    page.keyboard.press("Escape"); page.wait_for_selector("#lb.open", state="hidden")
    n_tags = page.evaluate("document.querySelectorAll('#tagChips .tag-chip').length")
    check(n_tags >= 2, f"теги создались, чипов: {n_tags}")

    # блок из тега «пейзаж»
    page.click("#blockFromTag"); page.wait_for_selector("#pickModal.open")
    page.locator("#pickTags .tag-chip", has_text="пейзаж").click()
    page.wait_for_selector(".block")
    n_blocks = page.evaluate("document.querySelectorAll('.block').length")
    check(n_blocks == 1, f"блок из тега создан, блоков: {n_blocks}")

    # новый пустой блок через prompt
    page.click("#newBlock"); page.wait_for_selector("#promptModal.open")
    page.fill("#promptInput", "идеи"); page.click("#promptOk")
    page.wait_for_function("document.querySelectorAll('.block').length === 2")
    check(True, "новый именованный блок создан")

    # зум через колесо и кнопки не падает
    page.click("#zoomIn"); page.click("#fitAll")
    zoom = page.evaluate("document.getElementById('zoomLevel').textContent")
    check("%" in zoom, f"зум-индикатор работает: {zoom}")

    # перезагрузка — данные на месте (IndexedDB)
    page.reload(); page.wait_for_function("window.__refboardReady === true")
    n_nodes2 = page.evaluate("document.querySelectorAll('#nodesLayer .node').length")
    n_blocks2 = page.evaluate("document.querySelectorAll('.block').length")
    check(n_nodes2 == len(files), f"после перезагрузки картинки на месте: {n_nodes2}")
    check(n_blocks2 == 2, f"после перезагрузки блоки на месте: {n_blocks2}")

    page.click("#fitAll"); time.sleep(0.4)
    page.screenshot(path=os.path.join(ROOT, "shot_board.png"))
    check(not errors, f"нет JS-ошибок (поймано: {len(errors)}) {errors[:2]}")

    b.close()

print("\nВСЕ ПРОВЕРКИ ПРОЙДЕНЫ ✅")
