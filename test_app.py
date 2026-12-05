"""Headless tests for app.py (run: pytest test_app.py). Uses a throwaway workspace."""
import tempfile
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parent / "app.py")
SUGGESTIONS = ["What did we spend on packaging last quarter?", "Who is our biggest supplier?",
               "What is our spend by plant?", "Are there any unusual invoices?",
               "Which supplier should I renegotiate with first?"]


@pytest.fixture
def at(monkeypatch):
    monkeypatch.setenv("AYS_WORKSPACE", tempfile.mkdtemp())
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    a = AppTest.from_file(APP, default_timeout=180)
    a.run()
    return a


def html(a):
    return " ".join(m.value for m in a.markdown if not m.value.startswith("<style>"))


def go(a, page):
    a.radio[0].set_value(page).run()
    assert not a.exception, (page, a.exception)


def history(a):
    return a.session_state["history"]


def badge(a):
    return [o for o in a.radio[0].options if o.startswith("Approval")][0]


def test_landing_is_a_clean_chat(at):
    assert not at.exception
    assert len(at.chat_input) == 1 and not history(at)
    assert [b.label for b in at.button if b.key and b.key.startswith("sugg-")] == SUGGESTIONS
    text = html(at) + " ".join(c.value for c in at.caption)
    assert "fuzzy" not in text and "API_KEY" not in text and "ays-big" not in text   # no answers pre-loaded
    labels = [w.label for w in list(at.button) + list(at.text_input) + list(at.toggle) + list(at.checkbox)
              + list(at.date_input) + list(at.expander)] + list(at.radio[0].options)
    assert not [l for l in labels if "(" in l or ")" in l], labels
    assert at.radio[0].options[0] == "Ask" and at.radio[0].value == "Ask"


def test_suggestion_chips_and_new_chat(at):
    at.button(key="sugg-2").click().run()
    assert [h["question"] for h in history(at)] == ["What is our spend by plant?"]
    pills = at.get("button_group")[0]
    assert "What is our spend by plant?" not in pills.options and len(pills.options) == 4
    pills.set_value("Who is our biggest supplier?").run()
    assert [h["question"] for h in history(at)][-1] == "Who is our biggest supplier?"
    at.chat_input[0].set_value("how much did we pay acme").run()
    assert len(history(at)) == 3
    [b for b in at.button if b.label == "New chat"][0].click().run()
    assert not history(at) and len([b for b in at.button if b.key and b.key.startswith("sugg-")]) == 5


def test_answer_layout(at):
    at.button(key="sugg-2").click().run()
    h = html(at)
    assert 'class="ays-raw"' in h and "₹1,850,000 counted as dollars" in h and "INV-1007 counted twice" in h
    assert "missed" not in h.split("ays-raw-why")[1].split("</p>")[0]       # name merge didn't change this one
    assert "✓ Verified" in h and "Cleaning applied" in h
    assert "Assum" not in h and "Period:" not in h                       # no assumptions in the app
    at.chat_input[0].set_value("What did we spend on packaging last quarter?").run()
    assert "$48,200" in html(at)


def test_amber_box_with_both_numbers(at):
    at.chat_input[0].set_value("OHIO vs Texas raw mat q3").run()
    amber = [m.value for m in at.markdown if "ays-amber" in m.value][-1]
    assert "$544,200" in amber and "$97,800" in amber and "INV-1009" in amber


def test_sources_sheet_formula_check_and_code(at):
    at.chat_input[0].set_value("What did we spend on packaging last quarter?").run()
    at.toggle(key="src-0").set_value(True).run()
    sheet = [m.value for m in at.markdown if 'class="xl"' in m.value][0]
    assert '<th>I</th>' in sheet and '<td class="rn">1</td>' in sheet and 'class="used"' in sheet
    assert "green" in sheet                                               # the approved name merge
    codes = [c.value for c in at.code]
    assert any(c.startswith("Spend on Packaging") and "=SUM(I2,I4,I10,I13)" in c for c in codes)
    assert any('df["include_in_spend"]' in c for c in codes)
    assert "Second check" in html(at)
    assert not at.get("download_button") or all("Sources" not in d.label for d in at.get("download_button"))


def test_approval_updates_answers_immediately(at):
    at.chat_input[0].set_value("OHIO vs Texas raw mat q3").run()
    assert badge(at) == "Approval queue  ·  1"
    go(at, "Approval queue")
    at.button(key="ap-OUT-01").click().run()
    go(at, "Ask")
    a = history(at)[0]["ans"]
    assert [n["value"] for n in a["numbers"] if n["key"] in a["primary"]] == [97800, 102300]
    assert "ays-amber" not in html(at) and badge(at) == "Approval queue"


def test_fx_change_updates_answers_and_audit(at):
    at.chat_input[0].set_value("pune castings spend").run()
    at.chat_input[0].set_value("total spend in rupees").run()
    go(at, "Approval queue")
    at.number_input(key="fxedit-FX-01").set_value(88.0).run()
    at.button(key="fxbtn-FX-01").click().run()
    go(at, "Ask")
    assert history(at)[0]["ans"]["numbers"][0]["value"] == round(1850000 / 88, 2)
    assert "$21,023" in html(at)
    assert any("88 INR/USD" in d for d in history(at)[1]["ans"]["details"])
    go(at, "Audit log")
    log = at.dataframe[0].value
    assert {"Approval", "Cleaning", "Re-run after approval"} <= set(log["Type"])


def test_this_looks_wrong_goes_to_queue(at):
    at.chat_input[0].set_value("pune castings spend").run()
    at.text_area(key="wrongnote-0-v001").input("rate looks off").run()
    at.button(key="wrongsend-0-v001").click().run()
    assert badge(at) == "Approval queue  ·  2"


TESTER = ["PACKAGING SPEND LAST QTR", "how much did we pay acme", "packaging spend in Q2", "total spend in rupees",
          "delta invoices above 100k", "spend on IT software", "which plant spends more on freight",
          "top 3 vendors by spend, excluding credit notes"]


def test_earlier_tester_questions(at):
    for q in TESTER:
        at.chat_input[0].set_value(q).run()
        assert not at.exception, q
    got = {h["question"]: h["ans"] for h in history(at)}
    assert got["PACKAGING SPEND LAST QTR"]["numbers"][0]["value"] == 48200
    assert got["how much did we pay acme"]["numbers"][0]["value"] == 48200
    q2 = got["packaging spend in Q2"]
    assert q2["status"] == "cannot_answer" and "Q2 2026" in q2["headline"] and not q2["numbers"]
    assert any(n["kind"] == "converted" for n in got["total spend in rupees"]["numbers"])
    assert got["delta invoices above 100k"]["cited_rows"] == [11]
    assert got["spend on IT software"]["status"] == "clarify"
    assert got["which plant spends more on freight"]["table"][0]["plant"] == "Ohio"
    assert got["top 3 vendors by spend, excluding credit notes"]["plan"]["exclude_credit"]
    for a in got.values():
        if a["status"] == "answered":
            assert a["verification"]["status"] == "verified", a["question"]


def test_every_tab_renders(at):
    at.chat_input[0].set_value("freight spend by site").run()
    for p in ["Data", "Calculations", "Findings", "Approval queue", "Audit log", "Report", "Evaluation", "Blueprint"]:
        go(at, p)
    go(at, "Evaluation")
    ev = at.dataframe[0].value
    assert (ev["Agent matches check"] == "✓").all() and (ev["Raw matches agent"] == "✗").any()
    go(at, "Blueprint")
    assert "Assumptions" not in " ".join(s.value for s in at.subheader)
