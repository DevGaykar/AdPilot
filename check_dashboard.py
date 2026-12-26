"""Exercise the dashboard on an isolated loopback server in headless Edge."""
import os
import socket
import threading
import time
import sys
import tempfile
from pathlib import Path

import uvicorn
from playwright.sync_api import expect, sync_playwright
from pypdf import PdfReader


def check_pdf(page, selector, name, expected):
    with page.expect_download() as download:
        page.click(selector)
    file = download.value
    reader = PdfReader(file.path())
    text = " ".join(p.extract_text() for p in reader.pages)
    assert expected in text, text[:120]
    if os.getenv("PDF_PREVIEWS"):
        file.save_as(Path(os.environ["PDF_PREVIEWS"]) / f"{name}.pdf")


def check_actions(page, live=False):
    page.click('nav a[href="#actions"]')
    page.click("#save-plan")
    expect(page.locator(".task")).to_have_count(4)
    expect(page.locator(".decision-next")).to_contain_text("approve, revise or reject")
    page.locator(".task").nth(1).click()
    expect(page.locator(".task").nth(1)).to_be_focused()
    page.locator(".task").first.click()
    expect(page.locator(".task").first).to_have_attribute("aria-pressed", "true")
    page.click("#snapshot summary")
    expect(page.locator("#snapshot-data tbody tr")).to_have_count(4)
    expect(page.locator("#snapshot-data tbody tr").first).to_contain_text("₹")
    page.click("#snapshot summary")
    page.click("#action-ai")
    if live:
        expect(page.locator("#task-details .agent-summary")).to_be_visible(timeout=50000)
        page.click("#draft-test")
        assert "Stop condition" in page.locator("#decision textarea").input_value()
        page.click("#decision .primary")
        expect(page.locator(".instructions")).to_contain_text("Stop condition")
        return
    expect(page.locator("#plan-error")).to_contain_text("not configured")
    page.click('[data-event="edit"]')
    page.fill("#decision textarea", "Inspect intent before testing bids.")
    page.locator(".task").first.click()
    expect(page.locator("#decision textarea")).to_have_value("Inspect intent before testing bids.")
    page.click("#decision .primary")
    expect(page.locator(".instructions")).to_contain_text("Inspect intent")
    page.click('[data-event="approve"]')
    page.click("#decision .primary")
    expect(page.locator("#export-plan")).to_be_visible()
    page.reload()
    expect(page.locator("#task-details .badge")).to_have_text("Approved")
    expect(page.locator(".decision-next")).to_contain_text("Make the change in your ad account")
    check_pdf(page, "#plan-pdf", "saved", "Inspect intent before testing bids")
    with page.expect_download() as download:
        page.click("#export-plan")
    assert "Inspect intent" in download.value.path().read_text(encoding="utf-8-sig")
    if os.getenv("ACTIONS_SCREENSHOT"):
        page.screenshot(path=os.environ["ACTIONS_SCREENSHOT"], full_page=True)
    page.click('[data-event="implement"]')
    page.click("#decision .primary")
    page.click('[data-event="measure"]')
    page.fill('[name="through"]', "2027-01-15")
    page.fill('[name="spend"]', "600")
    page.fill('[name="conversions"]', "4")
    page.click("#decision .primary")
    expect(page.locator("#task-details")).to_contain_text("CPA ₹150")
    page.select_option("#plan-source", "terms")
    page.click("#save-plan")
    expect(page.locator(".task")).to_have_count(2)
    expect(page.locator("#task-details")).to_contain_text("exact-match")
    check_pdf(page, "#plan-pdf", "terms-plan", "Review negative keyword")
    page.set_viewport_size({"width": 375, "height": 812})
    page.locator(".task").first.click()
    expect(page.locator("#task-details")).to_be_focused()
    page.click('[data-event="reject"]')
    page.click("#decision .primary")
    expect(page.locator("#task-details .badge")).to_have_text("Rejected")
    page.select_option("#task-filter", "pending")
    expect(page.locator(".task")).to_have_count(1)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.once("dialog", lambda dialog: dialog.accept())
    page.click("#delete-plan")
    expect(page.locator(".task")).to_have_count(4)
    page.set_viewport_size({"width": 1360, "height": 950})
    page.click('nav a[href="#overview"]')


def check_ads(page):
    page.click("#ads-open")
    expect(page.locator("#ads-info")).to_contain_text("GOOGLE_ADS_CUSTOMER_ID")
    page.click("#ads-sample")
    expect(page.get_by_role("dialog", name="Import from Google Ads")).to_be_visible()
    expect(page.locator("#ads-sample")).to_have_attribute("aria-pressed", "true")
    if os.getenv("ADS_DIALOG_SCREENSHOT"):
        page.screenshot(path=os.environ["ADS_DIALOG_SCREENSHOT"])
    page.select_option("#ads-period", "14")
    page.click("#ads-submit")
    expect(page.locator("#ads-source")).to_contain_text("42 campaign rows")
    expect(page.locator("#status")).to_contain_text("Sample campaign and search term reports imported")
    expect(page.locator(".table tbody tr")).to_have_count(3)
    expect(page.locator(".table tbody")).to_contain_text("Road running [101]")
    page.click("#ask")
    page.fill("#question", "What is the CPA for Road running?")
    page.click("#send")
    expect(page.locator("#messages article").last).to_contain_text("Road running [101]")
    page.click("#close-chat")
    if os.getenv("ADS_SCREENSHOT"):
        page.screenshot(path=os.environ["ADS_SCREENSHOT"])
    check_pdf(page, "#pdf-report", "google-ads", "Road running")
    page.click('nav a[href="#terms"]')
    expect(page.get_by_role("rowheader", name="free running guide", exact=True)).to_be_visible()
    page.click('nav a[href="#budget"]')
    expect(page.locator(".allocation")).to_have_count(3)
    page.click("#ads-open")
    page.fill("#ads-start", "2001-01-01")
    page.click("#ads-submit")
    expect(page.locator("#ads-error")).to_contain_text("90 days")
    page.select_option("#ads-period", "30")
    page.route("**/google-ads/import", lambda route: route.fulfill(
        status=429, json={"detail": "Quota reached"}))
    page.click("#ads-submit")
    expect(page.locator("#ads-error")).to_have_text("Quota reached")
    page.click("#ads-close")
    expect(page.locator("#ads-source")).to_contain_text("42 campaign rows")
    page.unroute("**/google-ads/import")
    page.route("**/google-ads/status", lambda route: route.fulfill(json={"missing": []}))
    page.route("**/google-ads/verify", lambda route: route.fulfill(json={
        "today": "2026-12-21", "last4": "1234", "name": "Example", "timezone": "Asia/Kolkata"}))
    page.click("#ads-open")
    page.click("#ads-live")
    page.click("#ads-verify")
    expect(page.locator("#ads-info")).to_contain_text("Example")
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.locator("#ads").evaluate("el => el.scrollWidth <= el.clientWidth")
    page.route("**/google-ads/import", lambda route: route.fulfill(json={
        "today": "2026-12-21", "last4": "1234", "name": "Example", "timezone": "Asia/Kolkata",
        "campaigns": {"csv": Path("campaign_demo.csv").read_text(), "count": 4},
        "terms": {"csv": "", "count": 0}}))
    page.click("#ads-submit")
    expect(page.locator("#ads-source")).to_contain_text("Example")
    expect(page.locator(".spend-review")).to_contain_text("Unavailable")
    page.click('nav a[href="#terms"]')
    expect(page.locator("#content")).to_contain_text("no visible search terms")
    expect(page.locator("#pdf-report")).to_be_hidden()
    page.set_viewport_size({"width": 1360, "height": 950})
    page.goto(page.url.split("#")[0]+"#overview")
    page.reload()
    expect(page.locator(".kpi")).to_have_count(4)


def check_overview(page):
    review = page.locator(".spend-review")
    expect(review).to_contain_text("₹1,300")
    expect(review).to_contain_text("Demo data")
    expect(review).to_contain_text("19/12/2026")
    review.get_by_role("link", name="Review search terms").click()
    expect(page.get_by_role("heading", name="Spend to review · ₹1,300")).to_be_visible()
    page.click('nav a[href="#overview"]')
    page.get_by_text("View daily values", exact=True).click()
    daily = page.get_by_role("table", name="Total spend by reported day")
    expect(daily.locator("tbody tr")).to_have_count(14)
    page.select_option("#metric", "3")
    expect(page.get_by_role("table", name="ROAS by reported day")).to_be_visible()
    page.select_option("#metric", "0")
    page.get_by_text("View daily values", exact=True).click()


def check_analytics(page):
    page.click('nav a[href="#campaigns"]')
    page.fill("#filter", "  BRAND ")
    expect(page.locator("#filter-count")).to_have_text("1 of 4 rows")
    expect(page.locator(".analytics-table tbody tr:visible")).to_contain_text("Brand Search")
    page.fill("#filter", "nothing matches this")
    expect(page.locator(".table-empty")).to_be_visible()
    page.click("#clear-filter")
    expect(page.locator("#filter")).to_be_focused()
    expect(page.locator("#filter-count")).to_have_text("4 of 4 rows")
    if os.getenv("CAMPAIGNS_SCREENSHOT"):
        page.mouse.move(0, 0)
        page.screenshot(path=os.environ["CAMPAIGNS_SCREENSHOT"])

    page.click('nav a[href="#terms"]')
    page.select_option("#action-filter", "Review intent")
    expect(page.locator(".analytics-table tbody tr:visible")).to_have_count(2)
    page.fill("#filter", "running")
    expect(page.locator(".analytics-table tbody tr:visible")).to_contain_text("running shoe repair")
    expect(page.locator("#filter-count")).to_contain_text("1 of")
    page.click("#clear-filter")
    expect(page.locator("#action-filter")).to_have_value("")
    expect(page.locator(".table-empty")).to_be_hidden()

    page.set_viewport_size({"width": 375, "height": 812})
    for route in ("campaigns", "terms"):
        page.click(f'nav a[href="#{route}"]')
        title = "Campaign performance" if route == "campaigns" else "Spend to review · ₹1,300"
        expect(page.get_by_role("table", name=title)).to_be_visible()
        scroll = page.get_by_role("region", name="Scrollable report table")
        scroll.focus()
        assert scroll.evaluate("""region => {
            region.scrollLeft = 0;
            const first = region.querySelector('tbody th');
            const before = first.getBoundingClientRect().left;
            region.scrollLeft = region.scrollWidth;
            const pinned = Math.abs(first.getBoundingClientRect().left - before) < 2;
            const scrolled = region.scrollLeft > 0;
            region.scrollLeft = 0;
            return pinned && scrolled && document.documentElement.scrollWidth <= innerWidth;
        }""")
    if os.getenv("TERMS_MOBILE_SCREENSHOT"):
        page.evaluate("document.activeElement.blur(); window.scrollTo(0, 0)")
        page.mouse.move(0, 0)
        page.screenshot(path=os.environ["TERMS_MOBILE_SCREENSHOT"], full_page=True)
    page.set_viewport_size({"width": 1360, "height": 950})
    page.click('nav a[href="#overview"]')


def check_enlarged_navigation(page):
    page.set_viewport_size({"width": 768, "height": 850})
    page.locator("html").evaluate("el => el.style.fontSize = '200%'")
    assert page.evaluate("""() => document.documentElement.scrollWidth <= innerWidth &&
        document.querySelector("nav").scrollWidth <= document.querySelector("nav").clientWidth
    """)
    expect(page.locator('nav a[href="#actions"]')).to_be_in_viewport()
    page.locator("html").evaluate("el => el.style.removeProperty('font-size')")
    page.set_viewport_size({"width": 1360, "height": 950})


def check_budget_experiment(page, public_demo=False):
    page.click('nav a[href="#budget"]')
    page.fill("#budget", "50000")
    page.select_option("#goal", "roas")
    slider = page.locator(".allocation input:enabled").first
    slider.press("End")
    pinned = int(slider.input_value())
    page.click("#save-experiment")
    expect(page.locator("#experiment-title")).to_be_visible()
    expect(page.locator(".experiment-card")).to_contain_text("Maximize ROAS")
    page.get_by_text("View campaign allocations", exact=True).click()
    expect(page.get_by_role("table", name="Saved campaign allocations")).to_contain_text(f"{pinned:,}")
    page.click('[data-event="approve"]')
    page.click("#decision .primary")
    expect(page.locator("#task-details .badge")).to_have_text("Approved")
    page.click('[data-event="implement"]')
    page.click("#decision .primary")
    expect(page.locator("#task-details .badge")).to_have_text("Implemented")
    form = page.locator("#experiment-followup")
    if public_demo:
        form.get_by_role("button", name="Load sample follow-up").click()
        expect(form.locator('[name="cutoff"]')).to_have_value("2027-01-11")
    else:
        form.locator('[name="file"]').set_input_files("demo_experiment_followup.csv")
        for field, value in [("start", "2026-12-22"), ("end", "2027-01-04"), ("cutoff", "2027-01-11")]:
            form.locator(f'[name="{field}"]').fill(value)
    form.get_by_role("button", name="Compare results").click()
    expect(page.locator("#task-details .badge")).to_have_text("Measured")
    comparison = page.get_by_role("table", name="Forecast and observed results")
    conversions = comparison.get_by_role("rowheader", name="Conversions").locator("..")
    expect(conversions.locator("td").last).to_have_text("189")
    decision = page.locator("#experiment-decision")
    decision.locator("select").select_option("adjust")
    decision.locator("textarea").fill("Review the CPA before scaling.")
    decision.get_by_role("button", name="Record decision").click()
    expect(page.locator(".experiment-observed")).to_contain_text("Review the CPA before scaling.")
    check_pdf(page, "#plan-pdf", "budget-experiment", "Budget experiment comparison")
    page.reload()
    expect(page.locator(".experiment-observed")).to_contain_text("Review the CPA before scaling.")
    page.set_viewport_size({"width": 375, "height": 812})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    if os.getenv("EXPERIMENT_SCREENSHOT"):
        page.screenshot(path=os.environ["EXPERIMENT_SCREENSHOT"], full_page=True)


def check_foundation(page):
    """Check the shared type, navigation and figures across layout breakpoints."""
    assert page.evaluate("""async () => {
        const fonts = await document.fonts.load('660 30px "Public Sans"');
        return fonts.length > 0 && fonts.every(font => font.status === 'loaded');
    }""")
    page.keyboard.press("Tab")
    expect(page.locator(".skip-link")).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator("main")).to_be_focused()
    page.evaluate("document.activeElement.blur(); window.scrollTo(0, 0)")
    expect(page.locator("nav [aria-current=page]")).to_have_attribute("href", "#overview")
    for width in (320, 375, 560, 561, 768, 851, 941, 1051, 1261, 1360):
        page.set_viewport_size({"width": width, "height": 950})
        assert page.evaluate("""() => {
            const nav = document.querySelector('nav');
            return document.documentElement.scrollWidth <= innerWidth &&
                nav.scrollWidth <= nav.clientWidth &&
                [...document.querySelectorAll('.kpi, .tools button, .bar, .spend-review, .spend-breakdown')].every(
                    el => el.scrollWidth <= el.clientWidth
                );
        }"""), f"Overflow at {width}px"
        if width == 375 and os.getenv("MOBILE_SCREENSHOT"):
            page.screenshot(path=os.environ["MOBILE_SCREENSHOT"])


def check(port, live=False):
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1360, "height": 950})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.set_default_timeout(60000 if live else 5000)
        page.goto(f"http://127.0.0.1:{port}/")
        expect(page.locator(".kpi")).to_have_count(4)
        if "--live-action" in sys.argv:
            check_actions(page, live=True)
            browser.close()
            return
        if not live:
            check_foundation(page)
            check_enlarged_navigation(page)
            check_overview(page)
            check_analytics(page)
            check_ads(page)
            check_actions(page)
            check_pdf(page, "#pdf-report", "overview", "47,727")
        page.click("#ask")
        expect(page.locator("#ai-label")).to_contain_text("Gemini")

        def ask(message, expected):
            page.fill("#question", message)
            page.click("#send")
            expect(page.locator("#send")).to_be_enabled(timeout=60000 if live else 5000)
            expect(page.locator("#messages article").last).to_contain_text(expected)

        if live:
            page.check("#ai-chat")
            page.on("response", lambda r: print(r.status, r.url.split("/")[-1])
                    if "/copilot/" in r.url else None)
            ask("Rank campaigns by ROAS and recommend which campaigns to improve.", "AI review")
            expect(page.locator(".tool")).to_have_count(2)
            expect(page.locator(".agent-summary")).to_be_visible()
            print("Live Gemini plan and review passed")
            browser.close()
            return

        ask("Which campaign has the highest ROAS?", "Brand Search")
        ask("What is its CPA?", "Brand Search")
        if os.getenv("COPILOT_SCREENSHOT"):
            page.screenshot(path=os.environ["COPILOT_SCREENSHOT"])
        ask("Where am I wasting search spend?", "1,300")
        page.check("#ai-chat")
        ask("Summarize performance", "No API key")
        page.route("**/api/v1/copilot/plan", lambda route: route.fulfill(json={
            "status": "completed", "tools": [{"topic": "rank", "metric": "cpa_inr",
                                              "ascending": True, "follow_up": False}]}))
        evidence = []
        def review(route):
            evidence.append(route.request.post_data_json)
            route.fulfill(json={"status": "completed", "insight": "Study #2.",
                                "next_step": "Check demand.", "caution": "Watch CPA."})

        page.route("**/api/v1/copilot/answer", review)
        ask("Who acquires customers most efficiently?", "AI review")
        expect(page.locator("#messages article").last).to_contain_text("134.79")
        expect(page.locator(".agent-summary")).to_contain_text("Study Brand Search")
        expect(page.get_by_role("heading", name="AI assessment")).to_be_visible()
        expect(page.locator(".agent-summary")).to_contain_text("Check demand.")
        expect(page.locator(".tool-source").last).to_contain_text("As of")
        if os.getenv("AI_COPILOT_SCREENSHOT"):
            page.screenshot(path=os.environ["AI_COPILOT_SCREENSHOT"])
        assert "Brand Search" not in str(evidence)
        page.select_option("#depth", "lite")
        ask("Best CPA?", "tool plan")
        assert len(evidence) == 1
        page.unroute("**/api/v1/copilot/plan")
        page.uncheck("#ai-chat")
        ask("Which campaign gives the best return on investment?", "Profit ROI")
        ask("Which campaigns should I improve?", "Retargeting")
        ask("How should I distribute ₹75,000 to maximize conversions?", "75,000")
        expect(page.locator(".agent-grid").last.locator("tbody tr")).to_have_count(4)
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
        check_pdf(page, "#pdf-report", "terms", "1,300")
        page.click("#upload")
        expect(page.get_by_role("dialog", name="Upload CSV")).to_be_visible()
        expect(page.locator("#submit")).to_have_text("Upload and analyze")
        if os.getenv("UPLOAD_SCREENSHOT"):
            page.set_viewport_size({"width": 375, "height": 812})
            assert page.locator("#report-dialog").evaluate("el => el.scrollWidth <= el.clientWidth")
            page.screenshot(path=os.environ["UPLOAD_SCREENSHOT"])
            page.set_viewport_size({"width": 1360, "height": 950})
        page.set_input_files("#file", "campaign_demo.csv")
        page.click("#submit")
        expect(page.locator("#error")).to_contain_text("Check CSV")
        expect(page.locator("#error")).to_be_focused()
        expect(page.locator("#submit")).to_be_enabled()
        page.set_input_files("#file", "demo.csv")
        page.fill("#cutoff", "2026-12-19")
        page.check("#auto-pdf")
        check_pdf(page, "#submit", "auto-terms", "running shoe repair")
        expect(page.locator("#source")).to_have_text("demo.csv")
        expect(page.locator("#status")).to_have_text("PDF download started.")
        page.click("#settings")
        expect(page.get_by_role("dialog", name="Report settings")).to_be_visible()
        expect(page.locator("#picker")).to_be_hidden()
        expect(page.locator("#submit")).to_have_text("Save settings")
        page.click("#submit")
        expect(page.locator("#status")).to_have_text("Search terms settings saved.")
        page.click("#ask")
        expect(page.locator("#messages article")).to_have_count(0)
        page.click("#close-chat")
        page.click('a[href="#insights"]')
        page.click("#generate")
        expect(page.locator("#review")).to_contain_text("key missing")
        first = page.locator(".insight-card").first
        expect(first).to_contain_text("CPA above target")
        expect(first).to_contain_text("What to do next")
        expect(first).to_contain_text("CPA / target")

        def complete_insights(route):
            response = route.fetch()
            result = response.json()
            result["ai_status"] = "completed"
            flagged = next(row for row in result["recommendations"]
                           if row["signal"] == "above_target")
            flagged["ai"] = {
                "hypothesis": "Check whether the landing page matches the query.",
                "experiment": "Test a more relevant landing page.",
                "success_check": "Compare CPA after the conversion lag.",
            }
            route.fulfill(response=response, json=result)

        page.route("**/campaigns/insights?*use_ai=true", complete_insights)
        page.click("#generate")
        expect(page.locator("#insight-status")).to_contain_text("AI review complete")
        expect(page.locator(".insight-ai")).to_contain_text("How to measure success")
        expect(page.locator(".insight-ai")).to_contain_text("Compare CPA")
        page.unroute("**/campaigns/insights?*use_ai=true")
        if os.getenv("INSIGHTS_SCREENSHOT"):
            page.screenshot(path=os.environ["INSIGHTS_SCREENSHOT"])

        page.click("#upload")
        page.set_input_files("#file", "campaign_demo.csv")
        page.fill("#cutoff", "2026-12-26")
        page.uncheck("#auto-pdf")
        page.click("#submit")
        expect(page.locator(".reviews section")).to_have_count(3)
        check_pdf(page, "#pdf-report", "upload", "Running Shoes")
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
        expect(page.locator("#scenario-context")).to_contain_text("Both plans use ₹50,000")
        expect(page.locator(".outcome-objective")).to_contain_text("ROAS")
        expect(page.locator(".outcome-objective")).to_contain_text("Historical split")
        slider = page.locator(".allocation input:enabled").first
        slider.press("End")
        pinned = slider.input_value()
        check_pdf(page, "#pdf-report", "budget", f"{int(pinned):,}")
        page.click("#ask")
        ask("Explain my current plan", "Your ₹50,000 plan shifts")
        page.locator("#messages article button").last.click()
        expect(slider).to_have_value(pinned)
        assert sum(map(int, page.locator(".allocation input").evaluate_all(
            "inputs => inputs.map(el => el.value)"))) == 50000
        page.click("#opt")
        page.click("#explain")
        expect(page.locator("#explanation")).to_contain_text("key missing")
        page.route("**/campaigns/budget-review", lambda route: route.fulfill(json={
            "status": "completed",
            "review": {"rationale": "Compare #1 with the baseline.", "risk": "Traffic may fall.",
                       "experiment": "Stop the test if mature ROAS falls."},
        }))
        page.click("#explain")
        expect(page.locator("#explanation")).to_contain_text("Compare Running Shoes")
        expect(page.locator("#explanation")).to_contain_text("Test and stop condition")
        page.unroute("**/campaigns/budget-review")
        with page.expect_download() as event:
            page.click("#download")
        assert "Brand Search" in event.value.path().read_text(encoding="utf-8")
        if os.getenv("BUDGET_SCREENSHOT"):
            page.screenshot(path=os.environ["BUDGET_SCREENSHOT"], full_page=True)
        page.set_viewport_size({"width": 375, "height": 812})
        for section in ["overview", "terms", "campaigns", "insights", "budget"]:
            page.click(f'nav a[href="#{section}"]')
            expect(page.locator("nav [aria-current=page]")).to_have_attribute("href", "#" + section)
            if section == "insights":
                expect(page.locator(".insight-card").first).to_be_visible()
                assert page.locator(".insight-card").first.evaluate(
                    "el => el.scrollWidth <= el.clientWidth")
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
            if provider == "openai":
                expect(page.locator("#generate")).to_be_visible()
            else:
                expect(page.locator("#generate")).to_be_hidden()
            page.click('nav a[href="#budget"]')
            expect(page.locator(".allocation")).to_have_count(4)
            assert page.locator("#explain").is_visible() == (provider == "openai")
        check_budget_experiment(page)
        assert not errors, errors
        page.context.close()
        print("Dashboard workflows and PDF downloads passed.", flush=True)
        browser.close()


def check_public_demo(url):
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": 1360, "height": 950})
        page.goto(url)
        expect(page.locator("#demo-note")).to_be_visible()
        expect(page.locator("#ads-open")).to_be_hidden()
        assert page.request.get(url + "/api/v1/provider").json()["provider"] == "local"
        check_budget_experiment(page, public_demo=True)
        plans = page.request.get(url + "/api/v1/actions").json()
        identifier = plans[0]["id"]
        stranger = browser.new_page()
        stranger.goto(url)
        expect(stranger.locator("#demo-note")).to_be_visible()
        assert stranger.request.get(url + "/api/v1/actions").json() == []
        assert stranger.request.get(url + f"/api/v1/actions/{identifier}").status == 404
        assert stranger.request.get(url + f"/api/v1/reports/plans/{identifier}").status == 404
        assert page.request.get(url + "/api/v1/google-ads/status").status == 404
        assert page.request.post(url + "/api/v1/campaigns?as_of=2026-12-26",
            multipart={"file": {"name": "private.csv", "mimeType": "text/csv", "buffer": b"private"}}).status == 422
        browser.close()
        print("Public demo experiment, PDF, and visitor isolation passed.", flush=True)


if __name__ == "__main__":
    if "--public-url" in sys.argv:
        check_public_demo(sys.argv[sys.argv.index("--public-url") + 1].rstrip("/"))
        sys.exit(0)
    public_demo = "--public-demo" in sys.argv
    if public_demo:
        os.environ["ADPILOT_PUBLIC_DEMO"] = "1"
    os.environ["GOOGLE_ADS_CUSTOMER_ID"] = ""
    live = "--live-gemini" in sys.argv or "--live-action" in sys.argv
    if live:
        os.environ.update(AI_PROVIDER="gemini", OPENAI_API_KEY="")
    else:
        os.environ.update(AI_PROVIDER="gemini", OPENAI_API_KEY="", GEMINI_API_KEY="")
    import actions
    with socket.socket() as sock, tempfile.TemporaryDirectory() as temp:
        actions.DB = Path(temp) / "test.sqlite3"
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
            if public_demo:
                check_public_demo(f"http://127.0.0.1:{sock.getsockname()[1]}")
            else:
                check(sock.getsockname()[1], live)
        finally:
            server.should_exit = True
            thread.join(timeout=5)
