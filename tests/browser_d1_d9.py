"""Chromium checks locally or against CHART_TEST_BASE_URL (preview/production)."""
import os
import http.cookiejar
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


class BrowserD1D9(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = os.environ.get("CHART_TEST_BASE_URL", "").rstrip("/")
        cls.server = None
        if not cls.base:
            cls.socket = socket.socket()
            cls.socket.bind(("127.0.0.1",0))
            cls.base = f"http://127.0.0.1:{cls.socket.getsockname()[1]}"
            cls.server = uvicorn.Server(uvicorn.Config(app,log_level="error"))
            cls.thread = threading.Thread(target=lambda:cls.server.run(sockets=[cls.socket]),daemon=True)
            cls.thread.start()
            for _ in range(100):
                if cls.server.started: break
                time.sleep(.1)
            if not cls.server.started: raise RuntimeError("Test server did not start")
        (ROOT/"tests/scratch").mkdir(exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        if cls.server:
            cls.server.should_exit = True
            cls.thread.join(timeout=5)
            cls.socket.close()

    async def asyncSetUp(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=True)
        self.page = await self.browser.new_page(viewport={"width":1440,"height":1100})
        cookie_file = os.environ.get("CHART_TEST_COOKIE_FILE")
        if cookie_file:
            jar = http.cookiejar.MozillaCookieJar(cookie_file)
            jar.load(ignore_discard=True,ignore_expires=True)
            await self.page.context.add_cookies([{"name":c.name,"value":c.value,
                "domain":c.domain,"path":c.path,"secure":c.secure} for c in jar])
        self.errors = []
        self.page.on("pageerror",lambda error:self.errors.append(str(error)))
        await self.page.goto(self.base+"/#d1-d9")
        await self.page.wait_for_function("document.querySelector('#d1d9Location').options.length === 4")
        await self.page.locator("#d1d9Date").fill("2026-10-27")
        await self.page.locator("#d1d9Time").fill("08:15:17")

    async def asyncTearDown(self):
        await self.browser.close()
        await self.playwright.stop()
        self.assertEqual(self.errors,[])

    async def generate(self):
        async with self.page.expect_response("**/api/charts/d1-d9") as response:
            await self.page.locator("#d1d9Generate").click()
        result = await response.value
        self.assertEqual(result.status,200,await result.text())
        await self.page.locator("#d1d9Results").wait_for(state="visible")
        return await result.json()

    async def test_actual_charts_details_expansion_and_mobile(self):
        data = await self.generate()
        for division in ("d1","d9"):
            svg = self.page.locator(f"#{division}Chart svg")
            self.assertEqual(await svg.locator("[data-house]").count(),12)
            self.assertEqual(await svg.locator(".d2-planet").count(),10)
            for house in data[division]["houses"]:
                self.assertEqual(await svg.locator(f"[data-house='{house['house']}']").get_attribute("data-sign"),str(house["sign"]))
            original = await svg.inner_html()
            await self.page.locator(f"#{division}Expand").click()
            self.assertEqual(await self.page.locator("#d1d9Dialog svg").inner_html(),original)
            self.assertIn("08:15:17 IST",await self.page.locator("#d1d9DialogSummary").inner_text())
            await self.page.keyboard.press("Escape")
        await self.page.locator(".d1d9-positions summary").click()
        self.assertEqual(await self.page.locator("#d1d9Positions tbody tr").count(),10)
        self.assertIn("08:15:17 IST",await self.page.locator("#d1d9Summary").inner_text())
        cards = await self.page.locator(".d1d9-card").evaluate_all("els => els.map(e => e.getBoundingClientRect().toJSON())")
        self.assertEqual(cards[0]["y"],cards[1]["y"])
        self.assertAlmostEqual(cards[0]["width"],cards[1]["width"],delta=1)
        await self.page.evaluate("scrollTo({top:0,behavior:'instant'})")
        await self.page.screenshot(path=str(ROOT/"tests/scratch/d1-d9-desktop.png"),full_page=True)
        await self.page.set_viewport_size({"width":390,"height":844})
        cards = await self.page.locator(".d1d9-card").evaluate_all("els => els.map(e => e.getBoundingClientRect().toJSON())")
        self.assertGreater(cards[1]["y"],cards[0]["y"])
        self.assertTrue(await self.page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        await self.page.evaluate("scrollTo({top:0,behavior:'instant'})")
        await self.page.screenshot(path=str(ROOT/"tests/scratch/d1-d9-mobile.png"),full_page=True)
        await self.page.locator("#themeToggleBtn").click()
        await self.page.screenshot(path=str(ROOT/"tests/scratch/d1-d9-dark.png"),full_page=True)
        await self.page.locator("#d1d9Time").fill("08:15:18")
        self.assertTrue(await self.page.locator("#d1d9Results").is_hidden())

    async def test_every_house_crowding_fits_inside_polygon_without_text_overlap(self):
        await self.generate()
        overflow = await self.page.evaluate("""() => {
            const positions = ['Asc','Su','Mo','Ma','Me','Ju','Ve','Sa','Ra','Ke'].map(abbreviation=>({abbreviation,name:abbreviation,retrograde:abbreviation==='Asc'?null:true}));
            const errors=[];
            for(let crowded=1;crowded<=12;crowded++) {
                document.querySelector('#d1Chart').innerHTML = D2.renderSVG({division:'D1',positions,timestamp:'test',ascendant_sign_name:'Sagittarius',houses:Array.from({length:12},(_,i)=>({house:i+1,sign:(i+8)%12+1,occupants:i+1===crowded?positions.map(p=>p.abbreviation):[]}))});
                for(const group of document.querySelectorAll('#d1Chart g[data-house]')) {
                    const polygon=group.querySelector('polygon'), boxes=[];
                    for(const text of group.querySelectorAll('text')) {
                        const b=text.getBBox();
                        if([[b.x,b.y],[b.x+b.width,b.y],[b.x,b.y+b.height],[b.x+b.width,b.y+b.height]].some(([x,y])=>!polygon.isPointInFill(new DOMPoint(x,y)))) errors.push([crowded,text.textContent,'outside']);
                        if(boxes.some(a=>a.x<b.x+b.width&&a.x+a.width>b.x&&a.y<b.y+b.height&&a.y+a.height>b.y)) errors.push([crowded,text.textContent,'overlap']);
                        boxes.push(b);
                    }
                }
            }
            return errors;
        }""")
        self.assertEqual(overflow,[])

    async def test_loading_duplicate_submit_error_recovery_and_locations(self):
        calls = []
        async def unavailable(route):
            calls.append(route.request.post_data_json)
            await route.fulfill(status=422,content_type="application/json",body='{"detail":"Outside available ephemeris range"}')
        await self.page.route("**/api/charts/d1-d9",unavailable)
        await self.page.locator("#d1d9Generate").click()
        await self.page.locator("#d1d9Error").wait_for(state="visible")
        self.assertIn("Outside available",await self.page.locator("#d1d9Error").inner_text())
        self.assertTrue(await self.page.locator("#d1d9Generate").is_enabled())
        await self.page.unroute("**/api/charts/d1-d9",unavailable)
        ascendants=[]
        for location in ("1","2","3","4"):
            await self.page.locator("#d1d9Location").select_option(location)
            data=await self.generate()
            ascendants.append(data["sidereal_ascendant"])
        self.assertEqual(len(set(ascendants)),4)
        self.assertIn("Visakhapatnam",await self.page.locator("#d1d9Summary").inner_text())
        self.assertEqual(calls[0]["timestamp"],"2026-10-27T08:15:17+05:30")
        # A deliberately slow response proves duplicate submit protection.
        import asyncio
        async def delayed(route):
            calls.append(route.request.post_data_json)
            await asyncio.sleep(.3)
            await route.continue_()
        await self.page.route("**/api/charts/d1-d9",delayed)
        await self.page.locator("#d1d9Form").evaluate("form => {form.requestSubmit(); form.requestSubmit();}")
        self.assertTrue(await self.page.locator("#d1d9Generate").is_disabled())
        await self.page.wait_for_function("document.querySelector('#d1d9Form').getAttribute('aria-busy') === 'false'")
        self.assertEqual(len(calls),2)

    async def test_navigation_refresh_all_tabs_and_live_tracker(self):
        for button,pane in (("tabBtnHora","horaTab"),("tabBtnSubSub","subSubHoraTab"),
                            ("tabBtnNakshatra","nakshatraTab"),("tabBtnD2","d2Tab"),
                            ("tabBtnMoon","moonTab"),("tabBtnD1D9","d1d9Tab")):
            await self.page.locator("#"+button).click()
            self.assertTrue(await self.page.locator("#"+pane).is_visible())
            self.assertEqual(await self.page.locator(".tab-pane:visible").count(),1)
        await self.page.reload()
        self.assertTrue(await self.page.locator("#d1d9Tab").is_visible())
        await self.page.locator("#tabBtnMoon").click()
        await self.page.wait_for_function("document.querySelector('#moonLiveStatus').textContent.startsWith('Live ·')")

    async def test_existing_hora_subdivisions_calendar_and_download_buttons(self):
        await self.page.locator("#tabBtnHora").click()
        for field,value in (("dateInput","2026-10-27"),("fromTimeInput","08:00"),("toTimeInput","08:10")):
            await self.page.locator("#"+field).fill(value)
        await self.page.locator("#generateBtn").click()
        await self.page.locator("#tableSection").wait_for(state="visible")
        self.assertGreater(await self.page.locator("#tableWrapper tbody tr").count(),0)
        for button,extension in (("downloadExcelBtn",".xlsx"),("downloadPdfBtn",".pdf")):
            async with self.page.expect_download() as download:
                await self.page.locator("#"+button).click()
            self.assertTrue((await download.value).suggested_filename.endswith(extension))

        await self.page.locator("#tabBtnSubSub").click()
        for field,value in (("dateInput","2026-10-27"),("fromTimeInput","08:00"),("toTimeInput","08:10")):
            await self.page.locator("#subSub_"+field).fill(value)
        await self.page.locator("#subSub_generateBtn").click()
        await self.page.locator("#subSubResults").wait_for(state="visible")
        self.assertGreater(await self.page.locator("#subSubTableWrapper tbody tr").count(),0)
        for button,extension in (("subSubExcel",".xlsx"),("subSubPdf",".pdf")):
            async with self.page.expect_download() as download:
                await self.page.locator("#"+button).click()
            self.assertTrue((await download.value).suggested_filename.endswith(extension))
        await self.page.locator("#tabBtnNakshatra").click()
        await self.page.locator("#nakshatraSelect").select_option("1")
        await self.page.locator("#nakshatraFromDate").fill("2026-10-01")
        await self.page.locator("#nakshatraToDate").fill("2026-10-31")
        await self.page.locator("#findNakshatraBtn").click()
        await self.page.locator("#nakshatraResultsSection").wait_for(state="visible")
        self.assertGreater(await self.page.locator("#nakshatraTableWrapper tbody tr").count(),0)
        for button,extension in (("downloadNakshatraExcelBtn",".xlsx"),("downloadNakshatraCsvBtn",".csv")):
            async with self.page.expect_download() as download:
                await self.page.locator("#"+button).click()
            self.assertTrue((await download.value).suggested_filename.endswith(extension))
    async def test_existing_d2_simulation_transitions_and_moon_lookup(self):
        await self.page.locator("#tabBtnD2").click()
        for field,value in (("dateInput","2026-10-27"),("fromTimeInput","08:00"),("toTimeInput","10:00")):
            await self.page.locator("#d2_"+field).fill(value)
        await self.page.locator("#d2_generateBtn").click()
        await self.page.locator("#d2Results").wait_for(state="visible")
        self.assertGreater(await self.page.locator(".d2-chart-card").count(),0)
        await self.page.locator("#d2SimMode").click()
        await self.page.wait_for_function("document.querySelector('#d2Status').textContent === 'Calculated'")
        before=await self.page.locator("#d2Instant").get_attribute("title")
        await self.page.locator("#d2NextMinute").click()
        await self.page.wait_for_function("old=>document.querySelector('#d2Instant').title !== old",arg=before)
        self.assertEqual(await self.page.locator("#d2LargeChart .d2-planet").count(),10)
        await self.page.locator("#d2BatchMode").click()
        await self.page.locator("#d2FindChanges").click()
        await self.page.locator("#d2TransitionTimeline").wait_for(state="visible")
        self.assertIn("transitions found",await self.page.locator("#d2TransitionStatus").inner_text())
        await self.page.locator("#tabBtnMoon").click()
        await self.page.locator("#moonDate").fill("2000-01-01")
        await self.page.locator("#moonTime").fill("17:30:17")
        await self.page.locator("#moonFind").click()
        await self.page.locator("#moonResult").wait_for(state="visible")
        self.assertTrue(await self.page.locator("#moonResultLongitude").inner_text())
        await self.page.wait_for_function("document.querySelector('#moonLiveStatus').textContent.startsWith('Live ·')")



if __name__ == "__main__": unittest.main(verbosity=2)
