from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")

def test_streamlit_app_loads_successfully():
    at = AppTest.from_file(APP_PATH, default_timeout=10)
    at.run()
    assert not at.exception
    # Check title
    assert len(at.title) >= 1
    assert "Multicom" in at.title[0].value

def test_streamlit_app_displays_initial_greeting():
    at = AppTest.from_file(APP_PATH, default_timeout=10)
    at.run()
    # Check chat message is displayed
    assert len(at.chat_message) >= 1
    assert "Multicom" in at.chat_message[0].markdown[0].value

def test_streamlit_app_reset_button():
    at = AppTest.from_file(APP_PATH, default_timeout=10)
    at.run()
    # Find reset button and click
    reset_btn = next((b for b in at.button if "Nullstill" in b.label), None)
    assert reset_btn is not None
    reset_btn.click().run()
    assert not at.exception

def test_streamlit_app_quick_test_button_populates_prompt():
    at = AppTest.from_file(APP_PATH, default_timeout=60)  # first Streamlit start can take >30 s
    at.run()
    # Click Test A button
    test_a_btn = next((b for b in at.button if "Test A" in b.label), None)
    assert test_a_btn is not None
    test_a_btn.click().run(timeout=60)
    assert not at.exception
    # Should have processed and added message
    assert len(at.chat_message) >= 2

def test_escalation_is_honest_about_being_a_demo():
    at = AppTest.from_file(APP_PATH, default_timeout=10)
    at.session_state["escalated"] = True
    at.run()
    btn = next((b for b in at.button if "Overfør til kundeservice" in b.label), None)
    assert btn is not None
    btn.click().run()
    assert not at.exception
    shown = " ".join(e.value for e in [*at.info, *at.success, *at.warning])
    assert "ikke koblet til Multicoms kundeservice" in shown
    assert "MC-88291" not in shown and "Sak #" not in shown
