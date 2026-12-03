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

    def test_consumer_pages(self):
        app=AppTest.from_file(str(ROOT/"dashboard/app.py"),default_timeout=45).run()
        self.assertIn("TOKEN-FLOOR — What will intelligence cost in 2036?",[t.value for t in app.title])
        app.radio(key="navigation").set_value("Consumer subscription history").run()
        self.assertFalse(app.exception)
        self.assertIn("Prior-only targets",[m.label for m in app.metric])
        next(b for b in app.selectbox if b.label=="Evidence market").select("ES").run()
        self.assertFalse(app.exception)
        app.radio(key="navigation").set_value("Subscription feasibility laboratory").run()
        self.assertFalse(app.exception)
        for regime in ("Competitive pass-through","Scarcity and rationing","Premium differentiation"):
            next(b for b in app.selectbox if b.label=="Commercial response").select(regime).run()
            self.assertFalse(app.exception,regime)
