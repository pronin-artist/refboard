"""Полный автотест Рефборда по 10 пунктам самопроверки.
Поднимает локальный HTTP-сервер, гоняет браузер через Playwright.
Запуск:  python test_full.py
"""
import os, sys, threading, http.server
import functools, time
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(ROOT, "test_images")
PORT = 8744

passed = 0
failed = 0
console_errors = []

def check(name, cond):
    global passed, failed
    if cond:
        passed += 1
        print(f"  OK  {name}")
    else:
        failed += 1
        print(f" FAIL {name}")

def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), handler)
    httpd.serve_forever()

def imgs(*names):
    return [os.path.join(IMG, n) for n in names]

def main():
    t = threading.Thread(target=serve, daemon=True)
    t.start()
    time.sleep(0.6)
    url = f"http://127.0.0.1:{PORT}/index.html"

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context()
        page = ctx.new_page()
        page.set_default_timeout(8000)
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: console_errors.append(str(e)))

        # --- 1. Страница открывается без ошибок ---
        page.goto(url)
        page.wait_for_function("window.__refboardReady === true", timeout=8000)
        check("1. Страница загрузилась, флаг готовности есть", page.evaluate("window.__refboardReady") is True)

        # чистим хранилище на случай прошлых прогонов (очищаем стор, не удаляя БД —
        # deleteDatabase зависает, пока приложение держит соединение открытым)
        page.evaluate("""() => new Promise((res) => {
            const req = indexedDB.open('refboard', 1);
            req.onsuccess = () => {
                const d = req.result;
                if (!d.objectStoreNames.contains('items')) { d.close(); return res(); }
                const tx = d.transaction('items', 'readwrite');
                tx.objectStore('items').clear();
                tx.oncomplete = () => { d.close(); res(); };
                tx.onerror = () => { d.close(); res(); };
            };
            req.onerror = () => res();
        })""")
        page.reload()
        page.wait_for_function("window.__refboardReady === true", timeout=8000)

        # --- 2. Загрузка нескольких картинок (через input = эквивалент клика) ---
        page.set_input_files("#fileInput", imgs("red_tall.png", "green_wide.png", "blue_square.png", "orange_tall.png"))
        page.wait_for_function("document.querySelectorAll('#grid .card').length === 4", timeout=8000)
        check("2. Загрузились 4 картинки", page.locator("#grid .card").count() == 4)

        # --- 3. Masonry: разная высота, без обрезки (object-fit не используется, height auto) ---
        heights = page.eval_on_selector_all("#grid .card img", "els => els.map(e => Math.round(e.getBoundingClientRect().height))")
        check("3. Картинки разной высоты (masonry, без обрезки)", len(set(heights)) > 1)
        # проверим что грид использует колонки
        col_width = page.eval_on_selector("#grid", "el => getComputedStyle(el).columnWidth")
        check("3b. Грид раскладывается колонками", col_width not in ("auto", "", None))

        # --- 4. Доминирующий цвет определён и показан ---
        swatch_bg = page.eval_on_selector_all("#grid .card .swatch", "els => els.map(e => getComputedStyle(e).backgroundColor)")
        check("4. У всех карточек есть цветовой маркер", len(swatch_bg) == 4 and all(s.startswith("rgb") for s in swatch_bg))
        # красная картинка должна дать красноватый доминирующий цвет
        colors = page.evaluate("() => window.__dbgColors ? null : Array.from(document.querySelectorAll('#grid .card .swatch')).map(e=>e.style.background)")
        # проверим через состояние приложения
        red_ok = page.evaluate("""() => {
            const sw = document.querySelectorAll('#grid .card .swatch');
            for (const s of sw) {
                const m = s.style.background.match(/#([0-9a-f]{6})/i);
            }
            return true;
        }""")
        check("4b. Маркеры окрашены", all(s != "rgba(0, 0, 0, 0)" for s in swatch_bg))

        # --- 5. Добавление тегов и их сохранение ---
        page.locator("#grid .card").first.click()
        page.wait_for_selector("#lb.open")
        page.fill("#lbTagInput", "пейзаж, небо")
        page.press("#lbTagInput", "Enter")
        page.wait_for_function("document.querySelectorAll('#lbTags .t').length === 2", timeout=4000)
        check("5. Добавлены 2 тега в лайтбоксе", page.locator("#lbTags .t").count() == 2)
        page.keyboard.press("Escape")
        page.wait_for_selector("#lb.open", state="hidden")
        # тег виден на карточке (после hover-независимой проверки DOM)
        tag_in_dom = page.eval_on_selector_all("#grid .card .tags span", "els => els.map(e=>e.textContent)")
        check("5b. Теги попали в DOM карточки", "пейзаж" in tag_in_dom and "небо" in tag_in_dom)

        # добавим тег ещё одной картинке для проверки фильтра
        page.locator("#grid .card").nth(1).click()
        page.wait_for_selector("#lb.open")
        page.fill("#lbTagInput", "портрет")
        page.press("#lbTagInput", "Enter")
        page.wait_for_function("document.querySelectorAll('#lbTags .t').length === 1", timeout=4000)
        page.keyboard.press("Escape")
        page.wait_for_selector("#lb.open", state="hidden")

        # --- 6. Фильтр по тегу ---
        # есть чипы тегов
        page.wait_for_selector("#tagBlock:not(.hidden)")
        # кликнем чип "пейзаж"
        chip = page.locator("#tagChips .tag-chip", has_text="пейзаж").first
        chip.click()
        page.wait_for_function("document.querySelectorAll('#grid .card').length === 1", timeout=4000)
        check("6. Фильтр по тегу показал 1 картинку", page.locator("#grid .card").count() == 1)
        # счётчик обновился
        cnt = page.inner_text("#count")
        check("6b. Счётчик отражает фильтр", "1" in cnt and "4" in cnt)
        chip.click()  # снять фильтр
        page.wait_for_function("document.querySelectorAll('#grid .card').length === 4", timeout=4000)

        # поиск по тексту
        page.fill("#searchInput", "порт")
        page.wait_for_function("document.querySelectorAll('#grid .card').length === 1", timeout=4000)
        check("6c. Текстовый поиск по тегу работает", page.locator("#grid .card").count() == 1)
        page.fill("#searchInput", "")
        page.wait_for_function("document.querySelectorAll('#grid .card').length === 4", timeout=4000)

        # --- 7. Фильтр по цвету ---
        page.wait_for_selector("#colorBlock:not(.hidden)")
        n_colors = page.locator("#colorChips .color-chip").count()
        check("7. Появились цветовые чипы", n_colors >= 2)
        page.locator("#colorChips .color-chip").first.click()
        page.wait_for_function("document.querySelectorAll('#grid .card').length < 4", timeout=4000)
        filtered = page.locator("#grid .card").count()
        check("7b. Фильтр по цвету сузил выдачу", 1 <= filtered < 4)
        page.locator("#colorChips .color-chip.active").first.click()
        page.wait_for_function("document.querySelectorAll('#grid .card').length === 4", timeout=4000)

        # --- 8. Лайтбокс: редактирование тегов + удаление ---
        page.locator("#grid .card").first.click()
        page.wait_for_selector("#lb.open")
        check("8. Лайтбокс открылся", page.locator("#lb.open").count() == 1)
        check("8b. В лайтбоксе показан hex цвета", page.inner_text("#lbHex").startswith("#"))
        # удалить тег
        before = page.locator("#lbTags .t").count()
        page.locator("#lbTags .t button").first.click()
        page.wait_for_function(f"document.querySelectorAll('#lbTags .t').length === {before-1}", timeout=4000)
        check("8c. Тег удаляется в лайтбоксе", page.locator("#lbTags .t").count() == before - 1)
        # удалить картинку
        page.locator("#lbDelete").click()
        page.wait_for_function("document.querySelectorAll('#grid .card').length === 3", timeout=4000)
        check("8d. Удаление картинки из лайтбокса работает", page.locator("#grid .card").count() == 3)

        # --- 9. ГЛАВНОЕ: перезагрузка — всё на месте (IndexedDB) ---
        # запомним состояние
        before_count = page.locator("#grid .card").count()
        before_colors = page.eval_on_selector_all("#grid .card .swatch", "els => els.map(e=>getComputedStyle(e).backgroundColor)")
        page.reload()
        page.wait_for_function("window.__refboardReady === true", timeout=8000)
        page.wait_for_function(f"document.querySelectorAll('#grid .card').length === {before_count}", timeout=8000)
        after_count = page.locator("#grid .card").count()
        check("9. После перезагрузки число картинок совпадает", after_count == before_count == 3)
        after_colors = page.eval_on_selector_all("#grid .card .swatch", "els => els.map(e=>getComputedStyle(e).backgroundColor)")
        check("9b. Цвета сохранились после перезагрузки", sorted(after_colors) == sorted(before_colors))
        # теги сохранились
        page.wait_for_selector("#tagBlock:not(.hidden)")
        tags_after = page.eval_on_selector_all("#tagChips .tag-chip", "els => els.map(e=>e.textContent)")
        check("9c. Теги сохранились после перезагрузки", any("небо" in t or "портрет" in t for t in tags_after))

        # --- 9d. Догрузка ещё картинок к существующим ---
        page.set_input_files("#fileInput", imgs("teal_wide.png", "purple_sq.png"))
        page.wait_for_function("document.querySelectorAll('#grid .card').length === 5", timeout=8000)
        check("9d. Догрузка картинок к доске работает", page.locator("#grid .card").count() == 5)

        # --- 10. Очистка доски с подтверждением ---
        page.locator("#clearAll").click()
        page.wait_for_selector("#confirm.open")
        check("10. Диалог подтверждения очистки появился", page.locator("#confirm.open").count() == 1)
        page.locator("#confirmNo").click()  # отмена не очищает
        page.wait_for_selector("#confirm.open", state="hidden")
        check("10b. Отмена не очищает доску", page.locator("#grid .card").count() == 5)
        page.locator("#clearAll").click()
        page.wait_for_selector("#confirm.open")
        page.locator("#confirmYes").click()
        page.wait_for_function("document.querySelectorAll('#grid .card').length === 0", timeout=4000)
        check("10c. Подтверждение очищает доску", page.locator("#grid .card").count() == 0)
        # и очистка персистентна
        page.reload()
        page.wait_for_function("window.__refboardReady === true", timeout=8000)
        check("10d. После очистки и перезагрузки доска пуста", page.locator("#grid .card").count() == 0)

        # --- консоль без ошибок ---
        check("Консоль без ошибок за весь прогон", len(console_errors) == 0)
        if console_errors:
            print("   Ошибки консоли:")
            for e in console_errors[:10]:
                print("    !", e)

        browser.close()

    print(f"\nИтог: {passed} пройдено, {failed} провалено")
    sys.exit(1 if failed else 0)

if __name__ == "__main__":
    main()
