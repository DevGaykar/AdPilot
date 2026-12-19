"""Exercise the dashboard on an isolated loopback server in headless Edge."""
import os
import socket
import threading
import time

import uvicorn
from playwright.sync_api import expect, sync_playwright


def check(port):
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1360, "height": 950})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.set_default_timeout(4000)
        page.goto(f"http://127.0.0.1:{port}/")
        expect(page.locator(".kpi")).to_have_count(4)
        if os.getenv("DASHBOARD_SCREENSHOT"):
            page.screenshot(path=os.environ["DASHBOARD_SCREENSHOT"])
        page.select_option("#metric", "3")
        page.hover("#graph")
        expect(page.locator("#tip")).to_be_visible()
        page.click('a[href="#campaigns"]')
        page.fill("#filter", "brand")
        expect(page.locator("tbody tr:visible")).to_have_count(1)
        page.click('a[href="#terms"]')
        expect(page.locator(".table h2")).to_contain_text("1,300")
        page.click("#upload")
        page.set_input_files("#file", "campaign_demo.csv")
        page.click("#submit")
        expect(page.locator("#error")).to_contain_text("Check CSV")
        page.set_input_files("#file", "demo.csv")
        page.fill("#cutoff", "2026-12-19")
        page.click("#submit")
        expect(page.locator("#source")).to_have_text("demo.csv")
        page.click('a[href="#insights"]')
        page.click("#generate")
        expect(page.locator("#review")).to_contain_text("key missing")
        page.click("#upload")
        page.set_input_files("#file", "campaign_demo.csv")
        page.fill("#cutoff", "2026-12-26")
        page.click("#submit")
        expect(page.locator(".reviews section")).to_have_count(3)
        page.click("#settings")
        page.click("#reset")
        expect(page.locator(".reviews section")).to_have_count(4)
        page.set_viewport_size({"width": 375, "height": 812})
        for section in ["overview", "terms", "campaigns", "insights"]:
            page.click(f'nav a[href="#{section}"]')
            expect(page.locator("nav .active")).to_have_attribute("href", "#" + section)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    os.environ.pop("OPENAI_API_KEY", None)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config("main:app", log_level="warning"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        for _ in range(400):
            if server.started:
                break
            time.sleep(.05)
        try:
            assert server.started, "Test server failed to start"
            check(sock.getsockname()[1])
        finally:
            server.should_exit = True
            thread.join(timeout=5)
