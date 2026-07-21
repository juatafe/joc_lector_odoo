from odoo.tests.common import TransactionCase
from psycopg2 import IntegrityError


class TestOfficialRewardTariff(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Repte = cls.env["joc.lector.repte"]

    def _bingo(self, name):
        return self.Repte.create({
            "name": name,
            "tipus": "bingo",
            "status": "draft",
            "bingo_rows": 3,
            "bingo_columns": 3,
            "bingo_line_enabled": True,
            "bingo_full_enabled": True,
            "bingo_line_award_mode": "all",
            "bingo_full_award_mode": "all",
        })

    def test_same_configuration_has_same_points(self):
        first = self._bingo("Centre A")
        second = self._bingo("Centre B")
        first._calculate_official_bingo_rewards()
        second._calculate_official_bingo_rewards()
        self.assertEqual(first.bingo_line_points, second.bingo_line_points)
        self.assertEqual(first.bingo_full_points, second.bingo_full_points)
        self.assertEqual(first.reward_tariff_version, second.reward_tariff_version)
        self.assertGreater(first.bingo_line_points, 0)
        self.assertGreater(first.bingo_full_points, 0)
        self.assertEqual(first.bingo_line_points, 18)
        self.assertEqual(first.bingo_full_points, 108)
        self.assertEqual(first.scoring_rule_version, "2026.1")

    def test_central_rules_cover_every_challenge_type(self):
        service = self.env["joc.lector.scoring.service"]
        expected = {
            "llibres": 20,
            "pagines": 20,
            "ressenyes": 20,
            "periode": 20,
            "colleccio": 30,
            "lectures_concretes": 30,
            "atrapa_bandera": 35,
            "enigma": 15,
            "bingo": 126,
        }
        for challenge_type, maximum in expected.items():
            rule = service.challenge_rule(challenge_type, 3)
            self.assertEqual(rule["maximum_points"], maximum)
            self.assertEqual(rule["version"], "2026.1")

    def test_legacy_points_are_not_recalculated_automatically(self):
        legacy = self.Repte.create({
            "name": "Històric",
            "tipus": "bingo",
            "punts": 77,
            "reward_policy": "legacy_manual",
        })
        self.assertEqual(legacy.punts, 77)
        self.assertEqual(legacy.reward_policy, "legacy_manual")

    def test_unique_scope_prevents_two_winners(self):
        centre = self.env["joc.lector.centre"].create({"name": "Centre"})
        classe = self.env["joc.lector.classe"].create({
            "name": "Classe", "centre_id": centre.id,
        })
        repte = self._bingo("Concurrència")
        alumne = self.env["joc.lector.alumne"].create({"name": "Lector A"})
        participacio = self.env["joc.lector.repte.participacio"].create({
            "repte_id": repte.id,
            "alumne_id": alumne.id,
            "classe_id": classe.id,
            "centre_id": centre.id,
        })
        vals = {
            "repte_id": repte.id,
            "participacio_id": participacio.id,
            "alumne_id": alumne.id,
            "classe_id": classe.id,
            "centre_id": centre.id,
            "milestone": "line",
            "award_mode": "first",
            "scope": "class",
            "award_key": "class:%s" % classe.id,
            "points": 20,
        }
        self.env["joc.lector.repte.premi"].create(vals)
        with self.assertRaises(IntegrityError), self.env.cr.savepoint():
            self.env["joc.lector.repte.premi"].create(vals)
