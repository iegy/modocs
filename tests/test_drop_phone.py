"""Uses Mo Drop's page the way a phone does: a mobile-sized touch browser, both languages, and a broken connection."""
import hashlib
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "tools"))
try:
    from playwright.sync_api import sync_playwright
    import tool_drop
    import tool_service
    import toolkit
    READY = True
except ImportError:
    READY = False


def digest(data):
    return hashlib.sha256(data).hexdigest()


@unittest.skipUnless(READY, "needs Playwright and the tool packages")
class PhonePage(unittest.TestCase):
    def setUp(self):
        tool_service.load()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        self.inbox = self.dir / "in"
        self.inbox.mkdir()
        self.offer = self.dir / "عقد من الكمبيوتر.bin"
        self.offer.write_bytes(os.urandom(9_000_000))
        old = tool_drop.addresses
        tool_drop.addresses = lambda: ["127.0.0.1"]
        self.addCleanup(lambda: setattr(tool_drop, "addresses", old))
        self.room = self.api("drop.start", folder=str(self.inbox), files=[str(self.offer)])
        self.addCleanup(lambda: self.api("drop.stop"))
        self.play = sync_playwright().start()
        self.addCleanup(self.play.stop)
        path = os.environ.get("MODOCS_BROWSER")
        self.browser = self.play.chromium.launch(**(dict(executable_path=path) if path else dict(channel="chrome")), args=["--no-proxy-server"])
        self.addCleanup(self.browser.close)
        self.shots = Path(os.environ["MODOCS_PHONE_SHOTS"]) if "MODOCS_PHONE_SHOTS" in os.environ else None

    def api(self, name, **values):
        return toolkit.APIS[name](toolkit.Job(), **values)

    def phone(self, device, locale):
        context = self.browser.new_context(**self.play.devices[device], locale=locale, ignore_https_errors=True, accept_downloads=True)
        self.addCleanup(context.close)
        page = context.new_page()
        self.errors = []
        page.on("pageerror", lambda error: self.errors.append(str(error)))
        return context, page

    def shot(self, page, name):
        if self.shots:
            self.shots.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=self.shots / f"{name}.png")

    def allow(self):
        for _ in range(100):
            waiting = [g for g in self.api("drop.status")["guests"] if g["state"] != "allowed"]
            if waiting:
                return self.api("drop.allow", id=waiting[0]["id"], yes=True)
            time.sleep(0.1)
        self.fail("the PC was never asked")

    def says(self, page, selector, text="", seconds=60):
        """The page forbids eval, so wait from here instead of inside it."""
        for _ in range(seconds * 10):
            shown = page.locator(selector).first
            if shown.count() and len(shown.text_content()) > 5 and text in shown.text_content():
                return
            time.sleep(0.1)
        self.fail(f"{selector} never said {text!r}")

    def fits(self, page):
        self.assertLessEqual(page.evaluate("document.documentElement.scrollWidth - innerWidth"), 0, "the page is wider than the phone")
        small = page.evaluate("""[...document.querySelectorAll('button,.pick')].filter(e=>e.offsetParent).map(e=>[e.textContent.trim(),e.getBoundingClientRect().height]).filter(x=>x[1]<40)""")
        self.assertEqual(small, [], "buttons too small for a finger")

    def test_pin_send_and_receive_in_arabic(self):
        _, page = self.phone("Pixel 7", "ar-EG")
        page.goto(self.room["url"])
        self.assertEqual(page.evaluate("document.documentElement.dir"), "rtl")
        self.fits(page)
        page.fill("#pin", self.room["pin"].translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")))
        self.shot(page, "phone-ar-pin")
        page.tap("#go")
        page.wait_for_selector("#wait:not([hidden])")
        self.shot(page, "phone-ar-wait")
        self.allow()
        page.wait_for_selector("#list .item")
        self.fits(page)
        with page.expect_download(timeout=30000) as info:
            page.tap("#list button")
        self.assertEqual(digest(Path(info.value.path()).read_bytes()), digest(self.offer.read_bytes()))
        self.says(page, "#list small", "SHA-256")
        photo = self.dir / "صورة العائلة.jpg"
        photo.write_bytes(os.urandom(2_500_000))
        page.set_input_files("#files", str(photo))
        self.says(page, "#sending small", "SHA-256")
        self.assertEqual([(p.name, digest(p.read_bytes())) for p in self.inbox.iterdir()], [(photo.name, digest(photo.read_bytes()))])
        self.shot(page, "phone-ar-room")
        self.assertEqual(self.errors, [])

    def test_link_and_a_broken_connection_in_english(self):
        context, page = self.phone("iPhone 14", "en-GB")
        page.goto(self.room["link"])
        page.wait_for_selector("#wait:not([hidden])")
        self.assertNotIn("#", page.url, "the one-time code must not stay in the address")
        self.allow()
        page.wait_for_selector("#room:not([hidden])")
        clip = self.dir / "clip.mp4"
        clip.write_bytes(os.urandom(40_000_000))
        page.set_input_files("#files", str(clip))
        page.wait_for_selector("#sending progress")
        context.set_offline(True)
        time.sleep(4)
        self.shot(page, "phone-en-offline")
        self.assertNotIn("ended", page.text_content("#note"), "a short outage is not the end of the room")
        self.assertFalse((self.inbox / clip.name).exists(), "a partial file must not look finished")
        context.set_offline(False)
        self.says(page, "#sending small", "SHA-256")
        self.assertEqual(digest((self.inbox / clip.name).read_bytes()), digest(clip.read_bytes()))
        self.fits(page)
        self.shot(page, "phone-en-room")
        self.assertEqual(page.evaluate("getComputedStyle(document.querySelector('#list strong')).direction"), "ltr")
        self.assertEqual(self.errors, [])

    def test_a_wrong_pin_says_so(self):
        _, page = self.phone("Pixel 7", "en-GB")
        page.goto(self.room["url"])
        page.fill("#pin", "000000" if self.room["pin"] != "000000" else "111111")
        page.tap("#go")
        self.says(page, "#note")
        self.assertTrue(page.is_visible("#pin"))


if __name__ == "__main__":
    unittest.main()
