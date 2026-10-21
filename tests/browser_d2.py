"""Optional real-browser integration checks: python tests/browser_d2.py.

Requires playwright and its Chromium browser. Starts an isolated local server;
screenshots are written to ignored tests/scratch/ for visual inspection.
"""
import asyncio
from datetime import datetime, timedelta, timezone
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


class BrowserD2(unittest.IsolatedAsyncioTestCase):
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
        self.page = await self.browser.new_page(viewport={"width":1440,"height":1100})
        self.errors = []
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        await self.page.goto(self.base + "/#d2")
        await self.page.wait_for_function("document.querySelector('#d2_locationSelect').options.length === 4")
        await self.page.locator("#d2_dateInput").fill("2026-10-21")
        await self.page.locator("#d2_fromTimeInput").fill("08:00")
        await self.page.locator("#d2_toTimeInput").fill("15:00")

    async def asyncTearDown(self):
        await self.browser.close()
        await self.playwright.stop()
        self.assertEqual(self.errors, [])

    async def generate(self):
        await self.page.locator("#d2_generateBtn").click()
        await self.page.locator("#d2Results").wait_for(state="visible")
        await self.page.wait_for_function("document.querySelector('#d2Status').textContent === 'Calculated'")

    async def simulation(self):
        await self.generate()
        await self.page.locator("#d2SimMode").click()

    async def test_batch_expansion_responsive_geometry_and_original_navigation(self):
        await self.generate()
        self.assertEqual(await self.page.locator(".d2-chart-card").count(), 9)
        self.assertIn("07:22:05", await self.page.locator(".d2-chart-card").first.inner_text())
        self.assertEqual(await self.page.locator(".d2-chart-card").first.locator("[data-house]").count(),12)
        # Every complete text bounding box must fit its actual SVG house polygon.
        overflow = await self.page.locator("#d2Grid").evaluate("""el => [...el.querySelectorAll('g[data-house]')].flatMap(group => {
            const polygon = group.querySelector('polygon');
            return [...group.querySelectorAll('text')].filter(text => {
                const box = text.getBBox();
                return [[box.x,box.y],[box.x+box.width,box.y],[box.x,box.y+box.height],[box.x+box.width,box.y+box.height]].some(([x,y]) => !polygon.isPointInFill(new DOMPoint(x,y)));
            }).map(text => text.textContent);
        })""")
        self.assertEqual(overflow, [])
        await self.page.locator("#d2Tab").screenshot(path=str(ROOT/"tests/scratch/d2-desktop.png"))
        await self.page.locator(".d2-chart-card").first.click()
        await self.page.locator("#d2Dialog").wait_for(state="visible")
        self.assertEqual(await self.page.locator("#d2DialogPositions tbody tr").count(),10)
        self.assertIn("2026-10-21T07:22:05.758584",await self.page.locator("#d2DialogTime").inner_text())
        await self.page.locator("#d2DialogClose").click()
        await self.page.set_viewport_size({"width":390,"height":844})
        await self.page.locator("#d2Tab").screenshot(path=str(ROOT/"tests/scratch/d2-mobile.png"))
        await self.page.locator(".d2-chart-card").first.screenshot(path=str(ROOT/"tests/scratch/d2-mobile-card.png"))
        self.assertLessEqual(await self.page.evaluate("document.documentElement.scrollWidth"),390)
        self.assertEqual(await self.page.locator("#d2Grid").evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length"),1)
        await self.page.locator("#tabBtnHora").click()
        await self.page.locator("#dateInput").fill("2026-10-21")
        await self.page.locator("#generateBtn").click()
        await self.page.locator("#tableSection").wait_for(state="visible")
        await self.page.locator("#tabBtnSubSub").click()
        await self.page.locator("#subSub_dateInput").fill("2026-10-21")
        await self.page.locator("#subSub_generateBtn").click()
        await self.page.locator("#subSubResults").wait_for(state="visible")
        await self.page.locator("#tabBtnNakshatra").click()
        self.assertTrue(await self.page.locator("#nakshatraTab").is_visible())
        await self.page.locator("#tabBtnD2").click()
        self.assertEqual(await self.page.locator(".d2-chart-card").count(),9)

    async def test_slider_precision_typed_time_hora_markers_and_reset(self):
        await self.simulation()
        original = await self.page.locator("#d2Instant").get_attribute("title")
        await self.page.locator("#d2Precision").select_option("1000")
        await self.page.locator("#d2Slider").evaluate("el => {el.value='1000';el.dispatchEvent(new Event('input'));el.dispatchEvent(new Event('change'));}")
        await self.page.wait_for_function("document.querySelector('#d2Instant').title.includes('08:00:01')")
        self.assertNotEqual(await self.page.locator("#d2Instant").get_attribute("title"),original)
        await self.page.locator("#d2TypedTime").fill("2026-10-21T10:42")
        await self.page.locator("#d2TypedTime").dispatch_event("change")
        await self.page.wait_for_function("document.querySelector('#d2Instant').title.includes('10:42:00')")
        await self.page.locator(".d2-positions summary").click()
        self.assertEqual(await self.page.locator("#d2Positions tbody tr").count(),10)
        await self.page.locator("#d2Reset").click()
        await self.page.wait_for_function("document.querySelector('#d2Instant').title.includes('08:00:00')")
        self.assertTrue(await self.page.locator("#d2PreviousHora").is_disabled())
        first_marker = await self.page.locator(".d2-marker").first.get_attribute("data-instant")
        await self.page.locator("#d2NextHora").click()
        await self.page.wait_for_function("iso => document.querySelector('#d2Instant').title === iso",arg=first_marker)
        await self.page.locator("#d2NextHora").click()
        await self.page.wait_for_function("iso => document.querySelector('#d2Instant').title !== iso",arg=first_marker)
        await self.page.locator("#d2PreviousHora").click()
        await self.page.wait_for_function("iso => document.querySelector('#d2Instant').title === iso",arg=first_marker)
        await self.page.locator("#d2Simulation").screenshot(path=str(ROOT/"tests/scratch/d2-simulation.png"))
        await self.page.locator("#d2LargeChart svg").screenshot(path=str(ROOT/"tests/scratch/d2-large-chart.png"))

    async def test_rapid_requests_play_pause_speed_end_and_dirty_inputs(self):
        await self.simulation()
        async def delayed(route):
            response = await route.fetch()
            await asyncio.sleep(.5 if "09:00:00" in route.request.post_data else .05)
            try: await route.fulfill(response=response)
            except Exception: pass # cancelled browser request
        await self.page.route("**/api/d2/chart-at-time",delayed)
        for value in (3600000,7200000):
            await self.page.locator("#d2Slider").evaluate("(el,value) => {el.value=String(value);el.dispatchEvent(new Event('input'));el.dispatchEvent(new Event('change'));}",value)
            await asyncio.sleep(.16)
        await self.page.wait_for_function("document.querySelector('#d2Instant').title.includes('10:00:00')")
        await asyncio.sleep(.6)
        self.assertIn("10:00:00",await self.page.locator("#d2Instant").get_attribute("title"))
        await self.page.unroute("**/api/d2/chart-at-time",delayed)
        await self.page.locator("#d2Speed").select_option("30")
        await self.page.locator("#d2Play").click()
        await self.page.wait_for_function("document.querySelector('#d2Instant').title.includes('10:30:00')")
        await self.page.locator("#d2Pause").click()
        paused = await self.page.locator("#d2Instant").get_attribute("title")
        await asyncio.sleep(1.2)
        self.assertEqual(await self.page.locator("#d2Instant").get_attribute("title"),paused)
        await self.page.locator("#d2TypedTime").fill("2026-10-21T14:59")
        await self.page.locator("#d2TypedTime").dispatch_event("change")
        await self.page.wait_for_function("document.querySelector('#d2Instant').title.includes('14:59:00')")
        await self.page.locator("#d2Play").click()
        await self.page.wait_for_function("document.querySelector('#d2Instant').title.includes('15:00:00')")
        self.assertTrue(await self.page.locator("#d2Pause").is_disabled())
        await self.page.locator("#d2_locationSelect").select_option("4")
        self.assertTrue(await self.page.locator("#d2Results").is_hidden())
        await self.generate()
        self.assertIn("Visakhapatnam",await self.page.locator("#d2SimMeta").inner_text())

    async def test_midnight_simulation(self):
        await self.page.locator("#d2_fromTimeInput").fill("23:00")
        await self.page.locator("#d2_toTimeInput").fill("02:00")
        await self.simulation()
        await self.page.locator("#d2TypedTime").fill("2026-10-22T00:30:01")
        await self.page.locator("#d2TypedTime").dispatch_event("change")
        await self.page.wait_for_function("document.querySelector('#d2Instant').title.includes('2026-10-22T00:30:01')")
        self.assertIn("22 Oct 2026",await self.page.locator("#d2Instant").inner_text())

    async def test_transition_timeline_filters_hora_cards_comparison_and_navigation(self):
        await self.page.locator("#d2_dateInput").fill("2026-10-22")
        async with self.page.expect_response("**/api/d2/transitions") as response_info:
            await self.page.locator("#d2FindChanges").click()
        events=(await (await response_info.value).json())["events"]
        await self.page.locator("#d2TransitionTimeline").wait_for(state="visible")
        self.assertEqual(len(events),4)
        self.assertEqual(await self.page.locator("#d2TransitionTable tbody tr").count(),len(events))
        self.assertIn("4 transitions",await self.page.locator("#d2TransitionSummary").inner_text())
        for event in events:
            self.assertEqual(await self.page.locator(f'[data-hora-changes="{event["card_hora_start"]}"] [data-d2-event="{event["id"]}"]').count(),1)
            marker=self.page.locator(f'[data-transition-marker="{event["id"]}"]')
            self.assertEqual(await marker.count(),1)
            expected=(datetime.fromisoformat(event["timestamp_ist"])-datetime(2026,10,22,8,tzinfo=timezone(timedelta(hours=5,minutes=30)))).total_seconds()/(7*3600)*100
            actual=float((await marker.evaluate("el=>el.style.left")).rstrip('%'))
            # CSSOM serializes percentage styles to limited decimal precision.
            self.assertLess(abs(actual-expected),.0001)
        await self.page.locator("#d2TransitionFilter").select_option("ascendant_change")
        self.assertEqual(await self.page.locator("#d2TransitionTable tbody tr").count(),3)
        await self.page.locator("#d2TransitionFilter").select_option("planet_sign_change")
        self.assertEqual(await self.page.locator("#d2TransitionTable tbody tr").count(),1)
        self.assertIn("Moon",await self.page.locator("#d2TransitionTable").inner_text())
        await self.page.locator("#d2TransitionTable tbody tr").first.click()
        await self.page.locator("#d2TransitionDialog").wait_for(state="visible")
        self.assertEqual(await self.page.locator("#d2BeforeChart [data-house]").count(),12)
        self.assertEqual(await self.page.locator("#d2AfterChart [data-house]").count(),12)
        before=datetime.fromisoformat(await self.page.locator("#d2BeforeTime").get_attribute("title"))
        after=datetime.fromisoformat(await self.page.locator("#d2AfterTime").get_attribute("title"))
        self.assertEqual((after-before).total_seconds(),2)
        self.assertGreater(await self.page.locator("#d2AfterChart .d2-changed").count(),0)
        self.assertGreater(await self.page.locator("#d2AfterChart .d2-house-changed").count(),0)
        await self.page.locator("#d2TransitionDialog").screenshot(path=str(ROOT/"tests/scratch/d2-transition-desktop.png"))
        await self.page.set_viewport_size({"width":390,"height":844})
        self.assertEqual(await self.page.locator(".d2-comparison").evaluate("el=>getComputedStyle(el).gridTemplateColumns.split(' ').length"),1)
        await self.page.locator("#d2TransitionDialog").screenshot(path=str(ROOT/"tests/scratch/d2-transition-mobile.png"))
        await self.page.locator("#d2TransitionSimulate").click()
        moon=next(e for e in events if e["object"]=="Moon")
        await self.page.wait_for_function("iso=>document.querySelector('#d2Instant').title===iso",arg=moon["timestamp_ist"])
        self.assertIn("Moon D2",await self.page.locator("#d2SelectedTransition").inner_text())
        await self.page.locator("#d2PreviousChange").click()
        await self.page.wait_for_function("iso=>document.querySelector('#d2Instant').title===iso",arg=events[0]["timestamp_ist"])
        self.assertTrue(await self.page.locator("#d2PreviousChange").is_disabled())
        await self.page.locator("#d2NextChange").click()
        await self.page.wait_for_function("iso=>document.querySelector('#d2Instant').title===iso",arg=moon["timestamp_ist"])
        marker=self.page.locator(f'[data-transition-marker="{events[-1]["id"]}"]')
        await marker.click()
        await self.page.wait_for_function("iso=>document.querySelector('#d2Instant').title===iso",arg=events[-1]["timestamp_ist"])
        self.assertTrue(await self.page.locator("#d2NextChange").is_disabled())
        self.assertIn("D2 Ascendant",await self.page.locator("#d2SelectedTransition").inner_text())

    async def test_transition_empty_result_and_stale_query_cancellation(self):
        await self.page.locator("#d2_toTimeInput").fill("08:01")
        await self.page.locator("#d2FindChanges").click()
        await self.page.locator("#d2TransitionTimeline").wait_for(state="visible")
        self.assertIn("No D2 placement changes detected during this interval.",await self.page.locator("#d2TransitionTable").inner_text())
        self.assertEqual(await self.page.locator("[data-transition-marker]").count(),0)
        await self.page.locator("#d2SimMode").click()
        self.assertTrue(await self.page.locator("#d2NextChange").is_disabled())
        await self.page.locator("#d2BatchMode").click()
        await self.page.locator("#d2_toTimeInput").fill("15:00")
        await self.generate()
        started=asyncio.Event()
        async def slow_response(route):
            response=await route.fetch()
            started.set()
            await asyncio.sleep(.7)
            try:await route.fulfill(response=response)
            except Exception:pass
        await self.page.route("**/api/d2/transitions",slow_response)
        await self.page.locator("#d2FindChanges").click()
        await started.wait()
        await self.page.locator("#d2_dateInput").fill("2026-10-22")
        await asyncio.sleep(.9)
        self.assertTrue(await self.page.locator("#d2TransitionTimeline").is_hidden())
        self.assertEqual(await self.page.locator("[data-transition-marker]").count(),0)
        await self.page.unroute("**/api/d2/transitions",slow_response)
        await self.page.locator("#d2FindChanges").click()
        await self.page.locator("#d2TransitionTimeline").wait_for(state="visible")
        self.assertIn("22 Oct 2026",await self.page.locator("#d2TransitionSummary").inner_text())
        self.assertIn("4 transitions",await self.page.locator("#d2TransitionSummary").inner_text())


if __name__ == "__main__":
    unittest.main(verbosity=2)
