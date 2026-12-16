from streamlit.testing.v1 import AppTest


def test_offline(monkeypatch):
    monkeypatch.setenv("FOOTBALL_DATA_TOKEN", "")
    monkeypatch.setenv("FIQ_USE_S3", "0")
    app = AppTest.from_file("../app.py", default_timeout=60).run()
    assert not app.exception and not app.error
    assert app.sidebar.selectbox[1].value == 2025
    for page in app.radio[0].options:
        app.radio[0].set_value(page).run()
        assert not app.exception and not app.error and not app.warning, page
    app.radio[0].set_value("Overview").run()
    app.sidebar.selectbox[2].set_value(app.sidebar.selectbox[2].options[1]).run()
    assert not app.exception and len(app.dataframe) >= 1 and len(app.button) >= 6
    app.sidebar.selectbox[0].set_value("Ligue 1").run()
    assert not app.exception and "Incomplete archive" in app.warning[0].value
