import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]
class Terminal(unittest.TestCase):
    def test_navigation_and_market_state(self):
        app=AppTest.from_file(str(ROOT/"dashboard/app.py"),default_timeout=45).run()
        self.assertFalse(app.exception)
        self.assertIn("Abundance",[m.value for m in app.metric])
        app.selectbox[0].select("Semiconductor export restrictions").run()
        self.assertIn("Scarcity",[m.value for m in app.metric])
        nav=app.radio(key="navigation")
        for page in nav.options[1:]:
            app.radio(key="navigation").set_value(page).run()
            self.assertFalse(app.exception,page)
        app.radio(key="navigation").set_value("Inference cost laboratory").run()
        self.assertTrue(any(m.value=="$5.40" for m in app.metric))
        app.number_input(key="setting_planned_load").set_value(.5).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state["cfg"]["planned_load"],.5)
