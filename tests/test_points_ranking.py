from odoo.tests.common import TransactionCase


class TestPointsAndRanking(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.centre = cls.env["joc.lector.centre"].create({
            "name": "Centre punts", "ranking_public": True,
        })
        cls.classe = cls.env["joc.lector.classe"].create({
            "name": "Classe punts", "centre_id": cls.centre.id,
        })
        cls.students = cls.env["joc.lector.alumne"]
        for alias in ("138-rabosa", "045-teuladi", "207-erico"):
            student = cls.env["joc.lector.alumne"].create({"name": alias})
            cls.env["joc.lector.matricula"].create({
                "alumne_id": student.id, "classe_id": cls.classe.id,
            })
            cls.students |= student
        cls.book = cls.env["joc.lector.llibre"].create({
            "name": "Lectura", "pagines": 120,
        })

    def _reading(self, student, validation="pendent"):
        return self.env["joc.lector.lectura"].create({
            "alumne_id": student.id,
            "llibre_id": self.book.id,
            "classe_id": self.classe.id,
            "state": "finished",
            "estat_validacio": validation,
        })

    def test_validation_is_ten_points_and_idempotent(self):
        reading = self._reading(self.students[0])
        self.assertEqual(reading.punts_generats, 0)
        reading.action_validar_per_professor(False, "acceptada")
        reading.action_validar_per_professor(False, "acceptada")
        movements = self.env["joc.lector.punts.moviment"].search([
            ("alumne_id", "=", self.students[0].id),
            ("tipus", "=", "lectura_validada"),
        ])
        self.assertEqual(sum(movements.mapped("punts")), 10)
        self.assertEqual(reading.punts_generats, 10)

    def test_cancellation_is_auditable_and_revalidation_restores_ten(self):
        reading = self._reading(self.students[0])
        reading.action_validar_per_professor(False, "acceptada")
        reading.action_validar_per_professor(False, "no_acceptada")
        summary = self.students[0].get_points_summary()
        self.assertEqual(summary["total_points"], 0)
        cancellation = self.env["joc.lector.punts.moviment"].search([
            ("alumne_id", "=", self.students[0].id), ("tipus", "=", "anullacio"),
        ])
        self.assertEqual(cancellation.punts, -10)
        reading.action_validar_per_professor(False, "acceptada")
        self.assertEqual(self.students[0].get_points_summary()["total_points"], 10)

    def test_dense_ranking_and_visibility(self):
        Mov = self.env["joc.lector.punts.moviment"]
        for index, (student, points) in enumerate(zip(self.students, (100, 90, 90))):
            Mov.create({
                "alumne_id": student.id,
                "classe_id": self.classe.id,
                "centre_id": self.centre.id,
                "origen": "ajust_manual",
                "tipus": "ajust_docent",
                "punts": points,
                "motiu": "Prova de classificació",
                "operation_uid": "ranking-test-%s" % index,
            })
        rows = self.students[1]._class_ranking_rows()
        self.assertEqual([row["position"] for row in rows], [1, 2, 2])
        self.assertTrue(self.students[1].get_points_summary()["ranking_visible"])
        self.centre.ranking_public = False
        self.assertFalse(self.students[1].get_points_summary()["ranking_visible"])
        self.assertEqual(self.students[1].get_points_summary()["total_points"], 90)
