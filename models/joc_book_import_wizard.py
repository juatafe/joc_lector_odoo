# -*- coding: utf-8 -*-

import json

from odoo import fields, models


class JocLectorBookImportWizard(models.TransientModel):
    _name = "joc.lector.book.import.wizard"
    _description = "Importació assistida de llibres"

    isbn = fields.Char(string="ISBN")
    title = fields.Char(string="Títol")
    author = fields.Char(string="Autor/a")
    q = fields.Char(string="Cerca lliure")
    max_results = fields.Integer(string="Màxim de resultats", default=10)

    result_json = fields.Text(string="Resultats (JSON)")
    result_count = fields.Integer(string="Resultats")
    state = fields.Selection([
        ("form", "Formulari de cerca"),
        ("results", "Resultats"),
    ], default="form")

    selected_book_isbn = fields.Char(string="ISBN seleccionat")
    selected_book_title = fields.Char(string="Títol seleccionat")
    selected_book_author = fields.Char(string="Autor seleccionat")
    selected_book_publisher = fields.Char(string="Editorial seleccionada")
    selected_book_year = fields.Char(string="Any")
    selected_book_pages = fields.Char(string="Pàgines")
    selected_book_subjects = fields.Char(string="Matèries")
    selected_book_cover_url = fields.Char(string="URL portada")
    selected_book_source = fields.Char(string="Font")

    def action_search(self):
        self.ensure_one()
        from ..services.book_lookup_service import lookup_books

        result = lookup_books(
            isbn=self.isbn or None,
            title=self.title or None,
            author=self.author or None,
            q=self.q or None,
            max_results=max(1, self.max_results or 10),
        )
        self.result_json = json.dumps(result, ensure_ascii=False, default=str)
        self.result_count = result.get("count", 0)
        self.state = "results"
        return {
            "type": "ir.actions.act_window",
            "res_model": "joc.lector.book.import.wizard",
            "view_mode": "form",
            "res_id": self.id,
            "target": "new",
            "context": self.env.context,
        }

    def action_import_book(self):
        self.ensure_one()
        Llibre = self.env["joc.lector.llibre"].sudo()
        vals = {}
        if self.selected_book_title:
            vals["name"] = self.selected_book_title
        if self.selected_book_author:
            vals["autor"] = self.selected_book_author
        if self.selected_book_isbn:
            vals["isbn"] = self.selected_book_isbn
        if self.selected_book_publisher:
            vals["editorial"] = self.selected_book_publisher
        if self.selected_book_pages:
            try:
                vals["pagines"] = int(self.selected_book_pages)
            except Exception:
                pass
        if self.selected_book_year:
            try:
                vals["any_publicacio"] = int(self.selected_book_year)
            except Exception:
                pass
        if self.selected_book_cover_url:
            vals["portada_url"] = self.selected_book_cover_url
        if self.selected_book_subjects:
            vals["categoria"] = self.selected_book_subjects
        if not vals.get("name"):
            vals["name"] = "Llibre sense títol"
        vals.setdefault("active", True)
        llibre = Llibre.create(vals)
        return {
            "type": "ir.actions.act_window",
            "res_model": "joc.lector.llibre",
            "view_mode": "form",
            "res_id": llibre.id,
            "target": "current",
        }

    def action_search_again(self):
        self.ensure_one()
        self.state = "form"
        return {
            "type": "ir.actions.act_window",
            "res_model": "joc.lector.book.import.wizard",
            "view_mode": "form",
            "res_id": self.id,
            "target": "new",
            "context": self.env.context,
        }
