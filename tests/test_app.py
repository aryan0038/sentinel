from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app" / "app.py")
PAGES = ["Overview", "Live replay", "Upload your logs", "Evidence", "Limits"]


@pytest.mark.parametrize("page", PAGES)
def test_pages_render(page):
    at = AppTest.from_file(APP, default_timeout=120).run()
    at.sidebar.radio[0].set_value(page).run()
    assert not at.exception


def test_upload_sample_and_rejects_tiny_file():
    at = AppTest.from_file(APP, default_timeout=300).run()
    at.sidebar.radio[0].set_value("Upload your logs").run()
    at.button[0].click().run()
    assert not at.exception and any("674 events" in s.value for s in at.success)
    at.session_state["upload_text"] = '{"Records": []}'
    at.session_state["upload_name"] = "tiny.json"
    at.run()
    assert at.error
