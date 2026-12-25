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
        page.click("#ask")
        expect(page.locator("#ai-label")).to_contain_text("Gemini")

        def ask(message, expected):
            page.fill("#question", message)
            page.click("#send")
            expect(page.locator("#messages article").last).to_contain_text(expected)

        ask("Which campaign has the highest ROAS?", "Brand Search")
        ask("What is its CPA?", "Brand Search")
        if os.getenv("COPILOT_SCREENSHOT"):
            page.screenshot(path=os.environ["COPILOT_SCREENSHOT"])
        ask("Where am I wasting search spend?", "1,300")
        page.check("#ai-chat")
        ask("Summarize performance", "No API key")
        page.route("**/api/v1/copilot", lambda route: route.fulfill(json={
            "status": "completed", "intent": {"topic": "rank", "metric": "cpa_inr",
                                              "ascending": True, "follow_up": False}}))
        ask("Who acquires customers most efficiently?", "AI interpreted")
        expect(page.locator("#messages article").last).to_contain_text("134.79")
        page.unroute("**/api/v1/copilot")
        page.uncheck("#ai-chat")
        ask("Simulate ₹50,000 for conversions", "50,000")
        ask("What about aggressive?", "±40%")
        ask("And for ROAS?", "for ROAS")
        page.locator("#messages article button").last.click()
        expect(page.locator("#budget")).to_have_value("50000")
        expect(page.locator("#risk")).to_have_value("40")
        expect(page.locator("#goal")).to_have_value("roas")
        page.click('nav a[href="#overview"]')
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
        page.click("#ask")
        expect(page.locator("#messages article")).to_have_count(0)
        page.click("#close-chat")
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
        page.click('a[href="#budget"]')
        expect(page.locator(".allocation")).to_have_count(4)
        page.fill("#budget", "0")
        expect(page.locator("#scenario")).to_be_hidden()
        page.fill("#budget", "50000")
        page.select_option("#goal", "roas")
        page.select_option("#risk", "40")
        expect(page.locator("#allocated")).to_contain_text("50,000")
        slider = page.locator(".allocation input:enabled").first
        slider.press("End")
        pinned = slider.input_value()
        page.click("#ask")
        ask("Explain my current plan", "Your ₹50,000 plan shifts")
        page.locator("#messages article button").last.click()
        expect(slider).to_have_value(pinned)
        assert sum(map(int, page.locator(".allocation input").evaluate_all(
            "inputs => inputs.map(el => el.value)"))) == 50000
        page.click("#opt")
        page.click("#explain")
        expect(page.locator("#explanation")).to_contain_text("key missing")
        with page.expect_download() as event:
            page.click("#download")
        assert "Brand Search" in event.value.path().read_text(encoding="utf-8")
        if os.getenv("BUDGET_SCREENSHOT"):
            page.screenshot(path=os.environ["BUDGET_SCREENSHOT"], full_page=True)
        page.set_viewport_size({"width": 375, "height": 812})
        for section in ["overview", "terms", "campaigns", "insights", "budget"]:
            page.click(f'nav a[href="#{section}"]')
            expect(page.locator("nav .active")).to_have_attribute("href", "#" + section)
            if section == "budget":
                expect(page.locator(".allocation")).to_have_count(4)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.click("#ask")
        ask("Compare Running Shoes and Brand Search", "Brand Search")
        assert page.locator("#chat").evaluate("el => el.scrollWidth <= el.clientWidth")
        page.click("#clear-chat")
        expect(page.locator("#messages article")).to_have_count(0)
        for provider in ("openai", "local"):
            os.environ["AI_PROVIDER"] = provider
            page.reload()
            page.click("#ask")
            expect(page.locator("#ai-label")).to_contain_text(
                "OpenAI" if provider == "openai" else "Local mode")
            if provider == "local":
                expect(page.locator("#ai-chat")).to_be_disabled()
            page.click("#close-chat")
            page.click('nav a[href="#insights"]')
            expect(page.locator("#review h3").first).to_be_visible()
            assert page.locator("#generate").is_visible() == (provider == "openai")
            page.click('nav a[href="#budget"]')
            expect(page.locator(".allocation")).to_have_count(4)
            assert page.locator("#explain").is_visible() == (provider == "openai")
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    os.environ.update(AI_PROVIDER="gemini", OPENAI_API_KEY="", GEMINI_API_KEY="")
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
