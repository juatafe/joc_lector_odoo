from odoo.tests.common import TransactionCase

from ..controllers.api_v2 import JocLectorApiV2Controller


class TestBingoPdfPresentation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.controller = JocLectorApiV2Controller()

    def _cell(self, condition_type, value):
        repte = self.env["joc.lector.repte"].create({
            "name": "Cartó de prova",
            "tipus": "bingo",
            "bingo_rows": 3,
            "bingo_columns": 3,
            "bingo_casella_ids": [(0, 0, {
                "name": "Casella",
                "condition_type": condition_type,
                "condition_value": value,
            })],
        })
        return repte.bingo_casella_ids

    def test_internal_recommendation_values_are_translated(self):
        expected = {
            "teacher": "recomanat per un professor o professora",
            "classmate": "recomanat per un company o companya",
            "centre": "recomanat pel centre o la biblioteca",
            "any": "que t’hagen recomanat",
        }
        for value, visible_text in expected.items():
            text, detail = self.controller._repte_cell_text(
                self._cell("recommendation", value)
            )
            self.assertIn(visible_text, text)
            self.assertNotEqual(text, "Llig un llibre recomanat: %s" % value)
            self.assertFalse(detail)

    def test_language_genre_and_author_are_human_readable(self):
        valencia, _detail = self.controller._repte_cell_text(
            self._cell("language", "val")
        )
        historic, _detail = self.controller._repte_cell_text(
            self._cell("genre", "Històric")
        )
        author, _detail = self.controller._repte_cell_text(
            self._cell("author", "Irene Cuevas")
        )
        self.assertEqual(valencia, "Llig un llibre en valencià.")
        self.assertEqual(historic, "Llig un llibre de gènere històric.")
        self.assertEqual(author, "Llig un llibre d’Irene Cuevas.")

    def test_name_field_only_appears_on_individual_card(self):
        repte = self.env["joc.lector.repte"].create({
            "name": "Cartó 3 × 3",
            "tipus": "bingo",
            "bingo_rows": 3,
            "bingo_columns": 3,
        })
        general = self.controller._repte_print_html(repte, individual=False)
        individual = self.controller._repte_print_html(repte, individual=True)
        self.assertNotIn("Nom o codi lector", general)
        self.assertIn("Nom o codi lector", individual)
        self.assertNotIn("&nbsp;&nbsp; Classe:", individual)
        self.assertNotIn("&nbsp;&nbsp; Data:", individual)
        self.assertIn("A4 landscape", individual)
