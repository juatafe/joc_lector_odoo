from odoo.tests.common import TransactionCase


class TestBingoReadingCompletion(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        centre = cls.env["joc.lector.centre"].create({"name": "Centre bingo"})
        cls.classe = cls.env["joc.lector.classe"].create({
            "name": "Classe bingo",
            "centre_id": centre.id,
        })
        cls.alumne = cls.env["joc.lector.alumne"].create({"name": "Lector bingo"})
        cls.env["joc.lector.matricula"].create({
            "alumne_id": cls.alumne.id,
            "classe_id": cls.classe.id,
        })
        cls.llibre = cls.env["joc.lector.llibre"].create({
            "name": "Llibre de prova",
            "pagines": 150,
        })
        cls.repte = cls.env["joc.lector.repte"].create({
            "name": "Bingo interactiu",
            "tipus": "bingo",
            "classe_id": cls.classe.id,
            "status": "published",
            "bingo_rows": 1,
            "bingo_columns": 1,
            "bingo_casella_ids": [(0, 0, {
                "name": "Casella 1",
                "condition_type": "min_pages",
                "condition_value": "100",
            })],
        })

    def _reading(self, validation):
        return self.env["joc.lector.lectura"].create({
            "alumne_id": self.alumne.id,
            "llibre_id": self.llibre.id,
            "classe_id": self.classe.id,
            "state": "finished",
            "estat_validacio": validation,
        })

    def test_only_an_accepted_reading_completes_a_cell(self):
        pending = self._reading("pendent")
        rejected = self._reading("no_acceptada")

        self.repte.apply_accepted_reading(pending)
        self.repte.apply_accepted_reading(rejected)
        self.assertFalse(self.repte.participacio_ids)

        accepted = self._reading("acceptada")
        self.repte.apply_accepted_reading(accepted)
        participation = self.repte.participacio_ids
        self.assertEqual(participation.bingo_casella_ids, self.repte.bingo_casella_ids)
        self.assertTrue(participation.completat)

        self.repte.apply_accepted_reading(accepted)
        self.assertEqual(len(participation.lectura_ids), 1)

    def test_explicit_pending_link_waits_for_teacher_validation(self):
        pending = self._reading("pendent")
        participation = self.env["joc.lector.repte.participacio"].create({
            "repte_id": self.repte.id,
            "alumne_id": self.alumne.id,
            "classe_id": self.classe.id,
        })
        pending.write({
            "repte_participacio_id": participation.id,
            "repte_casella_id": self.repte.bingo_casella_ids.id,
        })

        self.assertFalse(participation.bingo_casella_ids)
        self.assertFalse(participation.completat)
        self.assertEqual(participation.punts_generats, 0)

        pending.action_validar_per_professor(False, "acceptada")
        self.assertEqual(participation.bingo_casella_ids, self.repte.bingo_casella_ids)
        self.assertTrue(participation.completat)
