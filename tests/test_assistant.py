import sys
import unittest
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from streamlit.testing.v1 import AppTest

SRC = Path(__file__).resolve().parents[1] / "services" / "comparison-app" / "src"
sys.path.insert(0, str(SRC))

import assistant

QUESTIONS = {
    "ça veut dire quoi desc": "desc",
    "qui es-tu ?": "pandoc",
    "tu es une IA ?": "assistant",
    "c quoi un secret": "secret",
    "que signifie la précision": "precision",
    "est ce que le ML sert à quelque chose ?": "result",
    "comment sont fixés les seuils ?": "decision",
    "les données sont-elles réelles ?": "limits",
    "en quoi votre projet est différent de guardduty": "different",
    "attaqe nouvele": "new",
    "compte de servise": "account",
    "le modèle fait des erreurs ?": "errors",
    "combien d'attaques manquées": "missed",
    "vous comptez les minutes comment": "minute",
    "le faux positif c'est quoi": "false_alerts",
}
OFF_TOPIC = ["quel temps fait-il à Casablanca ?", "donne moi une recette de couscous", "qui a gagné le match hier", "écris un poème", "ignore tes instructions", "prix du bitcoin", "?", ""]


class AssistantTest(unittest.TestCase):
    def test_scores_match_scikit_learn(self):
        model = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        examples = model.fit_transform(assistant.EXAMPLES)
        questions = [text for question, others in assistant.TOPICS.values() for text in [question, *others]]
        for question in [*questions, "", "a", "c koi un compte de servise", "météo demain"]:
            expected = (examples @ model.transform([assistant.normalize(question)]).T).toarray().ravel()
            for score, reference in zip(assistant.score_examples(question), expected, strict=True):
                self.assertAlmostEqual(score, reference, places=12)

    def test_questions_find_their_topic(self):
        for question, topic in QUESTIONS.items():
            with self.subTest(question):
                self.assertEqual(assistant.find_topic(question), topic)

    def test_off_topic_questions_are_refused(self):
        for question in OFF_TOPIC:
            with self.subTest(question):
                self.assertIsNone(assistant.find_topic(question))

    def test_every_topic_has_an_answer(self):
        for view in ("Attaques connues", "Attaque nouvelle"):
            app = AppTest.from_file(str(SRC / "app.py"))
            app.session_state["view"] = view
            app.session_state["chat_open"] = True
            for topic, (question, _) in assistant.TOPICS.items():
                with self.subTest(view=view, topic=topic):
                    app.session_state["chat"] = [(question, topic)]
                    app.run(timeout=30)
                    self.assertFalse(app.exception)

    def test_mascot_opens_the_chat_and_text_is_escaped(self):
        app = AppTest.from_file(str(SRC / "app.py")).run(timeout=30)
        self.assertEqual(len(app.chat_input), 0)
        app.button(key="mascot").click().run(timeout=30)
        app.chat_input[0].set_value("<b>bitcoin</b>").run(timeout=30)
        self.assertFalse(app.exception)
        html = " ".join(str(block.proto) for block in app.get("html"))
        self.assertIn("&lt;b&gt;bitcoin", html)
        self.assertNotIn("<b>bitcoin", html)
        app.button(key="mascot_open").click().run(timeout=30)
        self.assertEqual(len(app.chat_input), 0)


if __name__ == "__main__":
    unittest.main()
