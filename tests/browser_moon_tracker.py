"""Real Chromium integration: python tests/browser_moon_tracker.py."""
import asyncio
from pathlib import Path
import socket
import sys
import threading
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from playwright.async_api import async_playwright
import uvicorn
from web_app import app


class BrowserMoonTracker(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.socket = socket.socket()
        cls.socket.bind(("127.0.0.1", 0))
        cls.base = f"http://127.0.0.1:{cls.socket.getsockname()[1]}"
        cls.server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        cls.thread = threading.Thread(target=lambda: cls.server.run(sockets=[cls.socket]), daemon=True)
        cls.thread.start()
        for _ in range(100):
            if cls.server.started: break
            time.sleep(.1)
        if not cls.server.started: raise RuntimeError("Test server did not start")
        (ROOT / "tests/scratch").mkdir(exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True
        cls.thread.join(timeout=5)
        cls.socket.close()

    async def asyncSetUp(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=True)
        self.page = await self.browser.new_page(viewport={"width":1440,"height":1100}, timezone_id="America/New_York")
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        await self.page.goto(self.base + "/#moon")
        await self.page.wait_for_function("document.querySelector('#moonLiveTimestamp').dataset.utc")

    async def asyncTearDown(self):
        await self.browser.close()
        await self.playwright.stop()
        self.assertEqual(self.errors, [])

    async def lookup(self, date, time):
        await self.page.locator("#moonDate").fill(date)
        await self.page.locator("#moonTime").fill(time)
        await self.page.locator("#moonFind").click()
        await self.page.locator("#moonResult").wait_for(state="visible")

    async def test_live_independent_during_slow_lookup_and_clear(self):
        clock = await self.page.locator("#moonClock").inner_text()
        stamp = await self.page.locator("#moonLiveTimestamp").get_attribute("data-utc")
        async def delay_selected(route):
            if route.request.method == "POST": await asyncio.sleep(3)
            await route.continue_()
        await self.page.route("**/api/moon/position", delay_selected)
        await self.page.locator("#moonDate").fill("2000-01-01")
        await self.page.locator("#moonTime").fill("00:00:17")
        await self.page.locator("#moonFind").click()
        self.assertTrue(await self.page.locator("#moonFind").is_disabled())
        await self.page.wait_for_function("old => document.querySelector('#moonClock').textContent !== old", arg=clock)
        await self.page.wait_for_function("old => document.querySelector('#moonLiveTimestamp').dataset.utc !== old", arg=stamp)
        self.assertTrue(await self.page.locator("#moonFind").is_disabled())
        await self.page.locator("#moonResult").wait_for(state="visible")
        self.assertIn("1999-12-31T18:30:17+00:00", await self.page.locator("#moonResultUTC").inner_text())
        self.assertIn("NOT LIVE", (await self.page.locator("#moonResult").inner_text()).upper())
        result = await self.page.locator("#moonResult").inner_text()
        stamp = await self.page.locator("#moonLiveTimestamp").get_attribute("data-utc")
        await self.page.wait_for_function("old => document.querySelector('#moonLiveTimestamp').dataset.utc !== old", arg=stamp)
        self.assertEqual(await self.page.locator("#moonResult").inner_text(), result)
        await self.page.locator("#moonClear").click()
        self.assertTrue(await self.page.locator("#moonResult").is_hidden())
        self.assertTrue(await self.page.locator("#moonLiveLongitude").is_visible())

    async def test_seconds_future_current_shortcut_and_engine_match(self):
        self.assertEqual(await self.page.locator("#moonTime").get_attribute("step"), "1")
        await self.lookup("2100-12-31", "23:59:59")
        self.assertIn("11:59:59 PM IST", await self.page.locator("#moonResultTime").inner_text())
        async with self.page.expect_response(lambda r: r.request.method == "POST" and "/moon/position" in r.url) as response:
            await self.page.locator("#moonFind").click()
        expected = await (await response.value).json()
        await self.page.locator("#moonResult").wait_for(state="visible")
        self.assertEqual(await self.page.locator("#moonResultLongitude").inner_text(), expected["longitude_dms"])
        await self.page.locator("#moonUseNow").click()
        current = await self.page.locator("#moonDate").input_value()
        self.assertEqual(len(await self.page.locator("#moonTime").input_value()), 8)
        self.assertNotEqual(current, "2100-12-31")

    async def test_errors_reconnect_and_tab_switching(self):
        await self.page.locator("#moonDate").fill("9999-12-31")
        await self.page.locator("#moonTime").fill("12:00:00")
        await self.page.locator("#moonFind").click()
        await self.page.locator("#moonLookupError").wait_for(state="visible")
        self.assertIn("unavailable", await self.page.locator("#moonLookupError").inner_text())
        async def unavailable(route):
            if route.request.method == "GET": await route.abort()
            else: await route.continue_()
        await self.page.route("**/api/moon/position", unavailable)
        await self.page.wait_for_function("document.querySelector('#moonLiveStatus').textContent.includes('Retrying')")
        old_clock = await self.page.locator("#moonClock").inner_text()
        await self.page.wait_for_function("old => document.querySelector('#moonClock').textContent !== old", arg=old_clock)
        await self.page.unroute("**/api/moon/position", unavailable)
        await self.page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        await self.page.wait_for_function("document.querySelector('#moonLiveStatus').textContent.startsWith('Live ·')")
        for button, pane in (("tabBtnD2", "d2Tab"), ("tabBtnSubSub", "subSubHoraTab"),
                             ("tabBtnNakshatra", "nakshatraTab"), ("tabBtnHora", "horaTab")):
            await self.page.locator("#"+button).click()
            self.assertTrue(await self.page.locator("#"+pane).is_visible())
            self.assertTrue(await self.page.locator("#moonTab").is_hidden())
        await self.page.locator("#tabBtnMoon").click()
        self.assertTrue(await self.page.locator("#moonClock").is_visible())

    async def test_desktop_mobile_light_dark_layout(self):
        await self.lookup("2026-10-21", "09:30:00")
        await self.page.screenshot(path=str(ROOT / "tests/scratch/moon-desktop.png"), full_page=True)
        await self.page.locator("#themeToggleBtn").click()
        await self.page.screenshot(path=str(ROOT / "tests/scratch/moon-dark.png"), full_page=True)
        await self.page.set_viewport_size({"width":390, "height":844})
        await self.page.screenshot(path=str(ROOT / "tests/scratch/moon-mobile.png"), full_page=True)
        self.assertTrue(await self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        self.assertTrue(await self.page.locator("#moonLiveLongitude").is_visible())


if __name__ == "__main__":
    unittest.main(verbosity=2)
