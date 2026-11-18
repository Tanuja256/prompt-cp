"""
Smoke tests: every app page renders without errors, using the saved results
(no API calls are made). Skipped if there are no saved results yet.
"""
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import config  # noqa: E402

streamlit_testing = pytest.importorskip("streamlit.testing.v1")
AppTest = streamlit_testing.AppTest

pytestmark = pytest.mark.skipif(not os.path.exists(config.RESULTS_CSV), reason="no saved results")


def open_page(name, **state):
    """Start the real app (app.py with navigation) and open one page."""
    at = AppTest.from_file(os.path.join(ROOT, "app.py"), default_timeout=60)
    for k, v in state.items():
        at.session_state[k] = v
    at.run()
    at.switch_page(f"views/{name}.py").run()
    assert not at.exception, [e.value for e in at.exception]
    return at


@pytest.mark.parametrize("name", ["overview", "results", "questions", "errors"])
def test_page_renders(name):
    open_page(name)


def test_compare_saved_mode_shows_cards():
    at = open_page("compare")
    text = " ".join(m.value for m in at.markdown)
    assert "Zero-shot" in text and "Few-shot CoT" in text
    assert len(at.info) >= 1   # the takeaway box


def test_compare_known_bad_question_shows_dataset_note():
    at = open_page("compare", cmp_qid=1309)
    assert any("Dataset problem" in w.value for w in at.warning)


def test_compare_own_question_without_running():
    # (AppTest can't re-run a page with a single-select segmented control set,
    # so this only checks the first render of "own question" mode.)
    at = open_page("compare", cmp_source="Your own question", cmp_own_q="What is 2 + 2?")
    assert at.text_area(key="cmp_own_q").value == "What is 2 + 2?"
    run_buttons = [b for b in at.button if b.label.startswith("Run ")]
    assert run_buttons, "live Run button should be shown"


def test_questions_filter_wrong_everywhere():
    at = open_page("questions", q_filter="Wrong everywhere")
    assert any(c.value.startswith("2 of") for c in at.caption)
