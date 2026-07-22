import json

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.tests.common import HttpCase


class TestBookStatisticsHttp(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        reader_group = cls.env.ref(
            "joc_lector.group_joc_lector_global_statistics_reader"
        )
        teacher_group = cls.env.ref("joc_lector.group_joc_lector_professor")
        cls.statistics_user = cls.env["res.users"].create({
            "name": "Consulta estadística",
            "login": "statistics-reader@example.invalid",
            "password": "statistics-test-password",
            "groups_id": [(6, 0, reader_group.ids)],
        })
        cls.teacher_user = cls.env["res.users"].create({
            "name": "Docent ordinari",
            "login": "ordinary-teacher@example.invalid",
            "password": "teacher-test-password",
            "groups_id": [(6, 0, teacher_group.ids)],
        })
        if reader_group.implied_ids:
            raise AssertionError("El rol estadístic no ha d’heretar permisos educatius.")

        book = cls.env["joc.lector.llibre"].create({
            "name": "Llibre agregat",
            "autor": "Autoria bibliogràfica",
            "isbn": "9780000000099",
        })
        today = fields.Date.context_today(cls.env.user)
        closed_period = (today - relativedelta(months=1)).strftime("%Y-%m")
        current_period = today.strftime("%Y-%m")
        Statistic = cls.env["joc.lector.anonymous.book.statistic"]
        for _index in range(10):
            Statistic.increment_for_book(book, closed_period)
            Statistic.increment_for_book(book, current_period)
        cls.closed_period = closed_period

    def test_statistics_endpoint_requires_dedicated_role_and_fixed_snapshot(self):
        path = "/joc_lector/api/public/anonymous-book-statistics"

        anonymous = self.url_open(path, allow_redirects=False)
        self.assertNotEqual(anonymous.status_code, 200)

        student_token = self.url_open(
            path,
            headers={"Authorization": "Bearer not-an-odoo-user-session"},
            allow_redirects=False,
        )
        self.assertNotEqual(student_token.status_code, 200)

        self.authenticate("ordinary-teacher@example.invalid", "teacher-test-password")
        teacher = self.url_open(path, allow_redirects=False)
        self.assertEqual(teacher.status_code, 403)

        self.authenticate("statistics-reader@example.invalid", "statistics-test-password")
        for query in ("centre_id=1", "classe_id=1", "granularity=day"):
            filtered = self.url_open(path + "?" + query, allow_redirects=False)
            self.assertEqual(filtered.status_code, 400)

        response = self.url_open(path, allow_redirects=False)
        self.assertEqual(response.status_code, 200)
        body = json.loads(response.text)
        self.assertEqual(len(body["statistics"]), 1)
        row = body["statistics"][0]
        self.assertEqual(row["period"], self.closed_period)
        self.assertNotIn("bibliographic_key", row)
        self.assertFalse(any(key == "id" or key.endswith("_id") for key in row))
        self.assertFalse(
            {"create_date", "write_date", "updated_at", "last_updated"}.intersection(row)
        )
