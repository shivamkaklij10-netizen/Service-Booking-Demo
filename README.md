# Test and Deploy: Service Booking Demo and QA

Swynex Web Development Internship, Curriculum V2 / Task 04.
All data is **synthetic** practice data (fictional services "Sample A/B/C"). No credentials, no real customer records, no production systems.

## What is in this folder

| Path | Role |
|---|---|
| `data/practice-data.csv` | **Original input** (24 records, 5 fields), unchanged copy |
| `data/data-dictionary.csv`, `data/mock-input.json` | Supplied reference files (unchanged) |
| `index.html` | **Working output**: the demo booking page (single file, no build step) |
| `tests/run_tests.py` | Automated QA script (mobile, keyboard, failed requests, data cases) |
| `tests/validation-template.original.csv` | Blank template as supplied |
| `validation-template.csv` | **Filled validation record** (8 cases: expected, observed, PASS/FAIL, evidence) |
| `evidence/` | `test-log.txt`, `results.json`, and screenshots T01 to T07 |

## Original-to-output workflow

1. `data/practice-data.csv` is fetched by `index.html` in the browser.
2. Each row is parsed and validated against the documented constraints below.
3. Valid rows become service cards (filter by slot, sort by ID/price/duration, simulated Book button).
4. Invalid rows are **not shown and not fixed**; they are listed in a visible "rejected" banner with the reason (no silent replacement of values).
5. `tests/run_tests.py` drives the page in headless Chrome, records observed results to `evidence/results.json`, and `validation-template.csv` was filled from that file.

## Documented fields, units and constraints

| Field | Constraint used by the demo |
|---|---|
| `service_id` | Text, must match `SERVICE-####` (kept as text) |
| `name` | Non-empty text |
| `duration_min` | Integer 1 to 480, minutes |
| `price` | Integer >= 0, practice currency units (no symbol in the data) |
| `available_slot` | `HH:MM`, 24-hour |

The 1 to 480 minute range is my own assumption; the data dictionary gives no limit.

## Setup and how to reproduce

Requirements: Python 3, `playwright` (Python package), Google Chrome at `/usr/bin/google-chrome` (edit the path in `tests/run_tests.py` if yours differs).

```
# demo
python3 -m http.server 8000      # then open http://localhost:8000/index.html
# QA
python3 tests/run_tests.py       # prints PASS/FAIL per case, rewrites evidence/results.json
```

Open the page through a local server, not by double-clicking, because it loads the CSV with `fetch`.

## QA coverage

| ID | Area | Result |
|---|---|---|
| T01 | Normal input, slot filter, price sort | PASS |
| T02 | Empty input | PASS |
| T03 | Constraint violation (3 bad rows) | PASS |
| T04 | Mobile 375x667 (no horizontal scroll, controls >= 44px) | PASS |
| T05 | Keyboard only (Tab, Arrow, Enter, focus ring, focus retained) | PASS |
| T06 | Failed request, HTTP 500 | PASS |
| T07 | Failed request, network error, then keyboard retry | PASS |
| T08 | Missing required columns | PASS |

Full expected vs observed text is in `validation-template.csv`; the raw run output is `evidence/test-log.txt`.

### A defect found and fixed during QA
The first T05 run showed focus was lost after pressing Book, because the booked button used the `disabled` attribute and disabled buttons cannot hold focus. It now uses `aria-disabled="true"`, and T05 checks that focus stays on the button and a second Enter does not double-book.

## Assumptions and limitations

- **Deploy step:** "deploy" here means a local preview served by `python3 -m http.server`. Nothing was published to a public host or production system.
- **Booking is simulated:** no backend, no persistence; booked state is lost on reload.
- **CSV parsing is simple:** it splits on commas and does not support quoted fields containing commas. The practice file has none.
- **Browser coverage:** automated tests ran in desktop Chrome only (with a 375px viewport emulating mobile). Not tested on a real phone, Safari, Firefox, or with a screen reader. Mobile and keyboard checks are therefore emulated/scripted, not full manual QA.
- **Failed requests are simulated** by intercepting the data request (HTTP 500 and connection failure); no real outage was tested.
- **Not checked:** colour-contrast audit tooling and performance.
