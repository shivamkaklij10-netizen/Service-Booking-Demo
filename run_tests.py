"""QA runner for the service booking demo.
Serves the project folder locally, drives headless Chrome with Playwright,
and writes observed results to evidence/results.json plus screenshots.
Run from the project root:  python3 tests/run_tests.py
"""
import csv, json, os, sys, threading, functools, http.server, socketserver, datetime
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVID = os.path.join(ROOT, "evidence")
os.makedirs(EVID, exist_ok=True)

class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

handler = functools.partial(Quiet, directory=ROOT)
httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
PORT = httpd.server_address[1]
threading.Thread(target=httpd.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{PORT}/index.html"

with open(os.path.join(ROOT, "data", "practice-data.csv"), newline="") as f:
    SRC = list(csv.DictReader(f))
N = len(SRC)
N_0900 = sum(1 for r in SRC if r["available_slot"] == "09:00")
MIN_PRICE = min(int(r["price"]) for r in SRC)

results = []
def record(tid, case, expected, observed, ok, evidence):
    results.append(dict(test_id=tid, test_case=case, expected=expected, observed=observed,
                        pass_fail="PASS" if ok else "FAIL", evidence=evidence))
    print(f"{tid} {'PASS' if ok else 'FAIL'} | {case} | observed: {observed}")

def fulfill(body, status=200):
    return lambda route: route.fulfill(status=status, content_type="text/csv", body=body)

def open_page(browser, viewport=None, data_route=None):
    ctx = browser.new_context(viewport=viewport or {"width": 1280, "height": 800})
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    if data_route:
        page.route("**/data/practice-data.csv", data_route)
    page.goto(URL)
    # wait until loading finished: status text no longer says "Loading"
    page.wait_for_function(
        "() => document.getElementById('status') && !document.getElementById('status').textContent.includes('Loading')",
        timeout=5000)
    page.wait_for_timeout(300)
    return ctx, page, errors

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/google-chrome", headless=True,
                                args=["--no-sandbox"])

    # T01 normal
    ctx, page, errs = open_page(browser)
    cards = page.locator("li.card").count()
    err_visible = page.locator("#error:not(.hidden)").count()
    rej_visible = page.locator("#rejected:not(.hidden)").count()
    page.select_option("#slot", "09:00")
    c0900 = page.locator("li.card").count()
    page.select_option("#slot", "")
    page.select_option("#sort", "price")
    first_price = page.locator("li.card .meta").nth(1).inner_text()
    page.screenshot(path=os.path.join(EVID, "T01_desktop_normal.png"), full_page=True)
    ok = cards == N and err_visible == 0 and rej_visible == 0 and c0900 == N_0900 and f"price {MIN_PRICE} " in first_price and not errs
    record("T01", "Normal input (practice-data.csv)",
           f"{N} cards, no error/rejected banner, 09:00 filter shows {N_0900}, price sort starts at {MIN_PRICE}",
           f"{cards} cards, error banner={err_visible}, rejected banner={rej_visible}, 09:00 filter shows {c0900}, first after price sort: '{first_price}', JS errors={len(errs)}",
           ok, "evidence/T01_desktop_normal.png; tests/run_tests.py T01")
    ctx.close()

    # T02 empty input
    ctx, page, errs = open_page(browser, data_route=fulfill(""))
    cards = page.locator("li.card").count()
    empty = page.locator("#empty").count()
    txt = page.locator("#empty").inner_text() if empty else ""
    page.screenshot(path=os.path.join(EVID, "T02_empty_input.png"), full_page=True)
    ok = cards == 0 and empty == 1 and not errs
    record("T02", "Empty input (0-byte CSV)",
           "0 cards, friendly empty-state message, no crash",
           f"{cards} cards, empty-state present={bool(empty)} ('{txt}'), JS errors={len(errs)}",
           ok, "evidence/T02_empty_input.png; tests/run_tests.py T02")
    ctx.close()

    # T03 constraint violation
    bad = ("service_id,name,duration_min,price,available_slot\n"
           "SERVICE-0001,Sample A,84,306,11:00\n"
           "SERVICE-0002,Sample B,-5,374,11:00\n"      # negative duration
           "SERVICE-0003,Sample C,19,abc,09:00\n"      # non-numeric price
           "SERVICE-0004,Sample B,73,117,25:99\n")     # invalid time
    ctx, page, errs = open_page(browser, data_route=fulfill(bad))
    cards = page.locator("li.card").count()
    rej = page.locator("#rejected:not(.hidden)")
    rej_txt = rej.inner_text() if rej.count() else ""
    n_rej = rej.locator("li").count() if rej.count() else 0
    page.screenshot(path=os.path.join(EVID, "T03_constraint_violation.png"), full_page=True)
    ok = cards == 1 and n_rej == 3 and "duration_min" in rej_txt and "price" in rej_txt and "HH:MM" in rej_txt and not errs
    record("T03", "Constraint violation (negative duration, non-numeric price, invalid time)",
           "1 valid card shown; 3 bad rows rejected and listed with reasons; nothing silently fixed",
           f"{cards} card(s); rejected list items={n_rej}; reasons mention duration_min/price/HH:MM = {'duration_min' in rej_txt}/{'price' in rej_txt}/{'HH:MM' in rej_txt}; JS errors={len(errs)}",
           ok, "evidence/T03_constraint_violation.png; tests/run_tests.py T03")
    ctx.close()

    # T04 mobile
    ctx, page, errs = open_page(browser, viewport={"width": 375, "height": 667})
    sw = page.evaluate("document.documentElement.scrollWidth")
    iw = page.evaluate("window.innerWidth")
    heights = page.evaluate("""[...document.querySelectorAll('button, select')].map(e => Math.round(e.getBoundingClientRect().height))""")
    cards = page.locator("li.card").count()
    viewport_meta = page.locator("meta[name=viewport]").count()
    page.screenshot(path=os.path.join(EVID, "T04_mobile_375.png"), full_page=False)
    ok = sw <= iw and min(heights) >= 44 and cards == N and viewport_meta == 1
    record("T04", "Mobile viewport 375x667",
           "No horizontal scroll, all interactive controls >=44px tall, all cards render",
           f"scrollWidth={sw}, innerWidth={iw}, min control height={min(heights)}px over {len(heights)} controls, {cards} cards",
           ok, "evidence/T04_mobile_375.png; tests/run_tests.py T04")
    ctx.close()

    # T05 keyboard
    ctx, page, errs = open_page(browser)
    page.keyboard.press("Tab")
    f1 = page.evaluate("document.activeElement.id")
    page.keyboard.press("ArrowDown")  # change slot select by keyboard
    page.wait_for_timeout(150)
    slot_val = page.evaluate("document.getElementById('slot').value")
    filtered = page.locator("li.card").count()
    page.keyboard.press("Tab"); page.keyboard.press("Tab"); page.keyboard.press("Tab")  # sort, reload, first Book
    focused_tag = page.evaluate("document.activeElement.dataset.book || document.activeElement.id")
    outline = page.evaluate("getComputedStyle(document.activeElement).outlineStyle + ' ' + getComputedStyle(document.activeElement).outlineWidth")
    page.screenshot(path=os.path.join(EVID, "T05_keyboard_focus.png"))
    page.keyboard.press("Enter")
    page.wait_for_timeout(200)
    status = page.locator("#status").inner_text()
    disabled = page.evaluate(f"document.querySelector('button[data-book=\"{focused_tag}\"]').getAttribute('aria-disabled') === 'true'")
    refocused = page.evaluate("document.activeElement.dataset.book || ''")
    # pressing Enter again on the booked button must not double-book or crash
    page.keyboard.press("Enter"); page.wait_for_timeout(100)
    still_one = page.evaluate("document.querySelectorAll('button[aria-disabled=\"true\"]').length")
    ok = (f1 == "slot" and slot_val != "" and filtered < N and "Demo booking confirmed" in status
          and disabled and refocused == focused_tag and still_one == 1 and outline.startswith("solid") and not errs)
    record("T05", "Keyboard only (Tab, Arrow, Enter)",
           "Tab reaches slot select; arrow key filters; Book reachable by Tab; Enter books; focus stays on the booked button; second Enter does not double-book; visible focus ring; status announced",
           f"first Tab focus='{f1}', slot={slot_val} -> {filtered} cards, focused Book='{focused_tag}', outline='{outline}', status='{status}', booked button marked aria-disabled={disabled}, focus kept on='{refocused}', booked buttons after 2nd Enter={still_one}",
           ok, "evidence/T05_keyboard_focus.png; tests/run_tests.py T05")
    ctx.close()

    # T06 failed request: HTTP 500
    ctx, page, errs = open_page(browser, data_route=fulfill("boom", status=500))
    cards = page.locator("li.card").count()
    alert = page.locator("#error:not(.hidden)")
    alert_txt = alert.inner_text() if alert.count() else ""
    role = page.locator("#error").get_attribute("role")
    page.screenshot(path=os.path.join(EVID, "T06_failed_request_500.png"), full_page=True)
    ok = cards == 0 and "500" in alert_txt and "Reload data" in alert_txt and role == "alert" and not errs
    record("T06", "Failed request: server returns HTTP 500",
           "0 cards, visible role=alert message naming status and retry action, no uncaught exception",
           f"{cards} cards, alert='{alert_txt}', role={role}, JS errors={len(errs)}",
           ok, "evidence/T06_failed_request_500.png; tests/run_tests.py T06")
    ctx.close()

    # T07 network failure then keyboard retry
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    page = ctx.new_page(); errs = []
    page.on("pageerror", lambda e: errs.append(str(e)))
    state = {"fail": True}
    def flaky(route):
        route.abort("connectionfailed") if state["fail"] else route.continue_()
    page.route("**/data/practice-data.csv", flaky)
    page.goto(URL); page.wait_for_selector("#error:not(.hidden)", timeout=5000)
    first_err = page.locator("#error").inner_text()
    cards_failed = page.locator("li.card").count()
    focus_on = page.evaluate("document.activeElement.id")
    state["fail"] = False
    page.keyboard.press("Enter")  # focus was moved to Reload; activate by keyboard
    page.wait_for_selector("li.card", timeout=5000)
    cards_after = page.locator("li.card").count()
    err_hidden = page.locator("#error.hidden").count()
    page.screenshot(path=os.path.join(EVID, "T07_retry_recovered.png"), full_page=True)
    ok = cards_failed == 0 and focus_on == "reload" and cards_after == N and err_hidden == 1 and not errs
    record("T07", "Failed request: network error, then keyboard retry",
           "Error shown, focus moved to Reload button, Enter on Reload recovers to full list and hides error",
           f"error='{first_err}', cards while failed={cards_failed}, focus on='{focus_on}', cards after retry={cards_after}, error hidden={bool(err_hidden)}, JS errors={len(errs)}",
           ok, "evidence/T07_retry_recovered.png; tests/run_tests.py T07")
    ctx.close()

    # T08 missing column
    ctx, page, errs = open_page(browser, data_route=fulfill("service_id,name,price\nSERVICE-0001,Sample A,306\n"))
    alert = page.locator("#error:not(.hidden)")
    alert_txt = alert.inner_text() if alert.count() else ""
    cards = page.locator("li.card").count()
    ok = cards == 0 and "duration_min" in alert_txt and "available_slot" in alert_txt and not errs
    record("T08", "Missing required columns in data file",
           "0 cards; error names missing columns (duration_min, available_slot)",
           f"{cards} cards, alert='{alert_txt}', JS errors={len(errs)}",
           ok, "tests/run_tests.py T08")
    ctx.close()
    browser.close()

httpd.shutdown()
with open(os.path.join(EVID, "results.json"), "w") as f:
    json.dump(dict(run_at=datetime.datetime.now().isoformat(timespec="seconds"), results=results), f, indent=2)
failed = [r for r in results if r["pass_fail"] != "PASS"]
print(f"\n{len(results) - len(failed)}/{len(results)} passed")
sys.exit(1 if failed else 0)
