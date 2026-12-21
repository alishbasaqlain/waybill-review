"""Optional end-to-end test. Uses a disposable ledger and the installed Chrome."""
import os
import shutil
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

from app import serve


def check():
    executable = os.environ.get("CHROME_BIN") or shutil.which("google-chrome")
    with tempfile.TemporaryDirectory() as folder, serve(Path(folder) / "test.sqlite", 0) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=executable)
                page = browser.new_page(viewport={"width": 1320, "height": 980})
                page.set_default_timeout(5000)
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{server.server_port}/")
                page.wait_for_selector("#resolve")
                assert "207.50" in page.inner_text("#stats")
                page.screenshot(path="desk.png")
                page.click("#resolve")
                assert "CAD 60.00" in page.inner_text("#draft")
                page.click("#cancel")
                assert page.locator("#resolve").is_visible()
                page.click("#resolve")
                page.click("#commit")
                page.wait_for_selector(".done")
                page.reload()
                assert "Correction requested" in page.inner_text(".done")
                assert "87.50" in page.inner_text("#stats")
                page.click("[data-filter=open]")
                assert page.locator(".row").count() == 3
                assert page.inner_text("#resolve") == "Hold for review"
                page.screenshot(path="hold.png")
                page.click("#escalate")
                page.click("#commit")
                page.wait_for_function("document.querySelectorAll('.row').length === 2")
                page.click("[data-filter=closed]")
                assert page.locator(".row").count() == 2
                page.set_viewport_size({"width":390, "height":900})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                page.screenshot(path="mobile.png", full_page=True)
                # The public page also works with no server or connectivity.
                page.context.set_offline(True)
                page.goto((Path(__file__).resolve().parent / "docs/index.html").as_uri())
                assert "207.50" in page.inner_text("#stats")
                page.click("#resolve")
                assert "Receipt 6152" in page.inner_text("#draft")
                page.click("#commit")
                assert "87.50" in page.inner_text("#stats")
                page.click("[data-filter=open]")
                page.click("#resolve")
                assert page.locator("#draft").count() == 0
                page.click("#reset")
                assert "207.50" in page.inner_text("#stats")
                assert page.locator(".row").count() == 8
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    check()
