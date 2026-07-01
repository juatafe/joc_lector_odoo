# -*- coding: utf-8 -*-

from odoo import http
from odoo.http import request


class JocLectorPublicController(http.Controller):
    def _get_public_reviews_domain(self):
        return [
            ("active", "=", True),
            ("publicable", "=", True),
            ("aprovada", "=", True),
        ]

    def _get_books_domain(self):
        return [
            ("active", "=", True),
        ]

    @http.route(
        ["/lectures", "/lectures/"],
        type="http",
        auth="public",
        website=True,
        sitemap=True,
    )
    def lectures_home(self, **kwargs):
        Llibre = request.env["joc.lector.llibre"].sudo()
        Ressenya = request.env["joc.lector.ressenya"].sudo()
        Lectura = request.env["joc.lector.lectura"].sudo()

        llibres_destacats = Llibre.search(
            self._get_books_domain(),
            order="valoracio_mitjana desc, lectura_count desc, name asc",
            limit=6,
        )

        ressenyes_recents = Ressenya.search(
            self._get_public_reviews_domain(),
            order="create_date desc, id desc",
            limit=6,
        )

        stats = {
            "llibres": Llibre.search_count(self._get_books_domain()),
            "lectures": Lectura.search_count([("state", "=", "finished")]),
            "ressenyes": Ressenya.search_count(self._get_public_reviews_domain()),
        }

        return request.render("joc_lector.public_home", {
            "llibres_destacats": llibres_destacats,
            "ressenyes_recents": ressenyes_recents,
            "stats": stats,
        })

    @http.route(
        ["/lectures/llibres"],
        type="http",
        auth="public",
        website=True,
        sitemap=True,
    )
    def lectures_llibres(self, q=None, **kwargs):
        Llibre = request.env["joc.lector.llibre"].sudo()

        domain = self._get_books_domain()

        if q:
            q = q.strip()
            domain += [
                "|", "|",
                ("name", "ilike", q),
                ("autor", "ilike", q),
                ("categoria", "ilike", q),
            ]

        llibres = Llibre.search(
            domain,
            order="name asc",
            limit=200,
        )

        return request.render("joc_lector.public_llibres", {
            "llibres": llibres,
            "q": q or "",
        })

    @http.route(
        ["/lectures/top"],
        type="http",
        auth="public",
        website=True,
        sitemap=True,
    )
    def lectures_top(self, **kwargs):
        Llibre = request.env["joc.lector.llibre"].sudo()

        llibres_mes_llegits = Llibre.search(
            self._get_books_domain(),
            order="lectura_count desc, valoracio_mitjana desc, name asc",
            limit=20,
        )

        llibres_mes_valorats = Llibre.search(
            self._get_books_domain() + [("ressenya_count", ">", 0)],
            order="valoracio_mitjana desc, ressenya_count desc, name asc",
            limit=20,
        )

        return request.render("joc_lector.public_top", {
            "llibres_mes_llegits": llibres_mes_llegits,
            "llibres_mes_valorats": llibres_mes_valorats,
        })

    @http.route(
        ["/lectures/llibre/<string:slug>"],
        type="http",
        auth="public",
        website=True,
        sitemap=True,
    )
    def lectures_llibre_detail(self, slug, **kwargs):
        Llibre = request.env["joc.lector.llibre"].sudo()
        Ressenya = request.env["joc.lector.ressenya"].sudo()

        llibre = Llibre.search([
            ("slug", "=", slug),
            ("active", "=", True),
        ], limit=1)

        if not llibre:
            return request.not_found()

        ressenyes = Ressenya.search(
            self._get_public_reviews_domain() + [
                ("llibre_id", "=", llibre.id),
            ],
            order="create_date desc, id desc",
            limit=50,
        )

        return request.render("joc_lector.public_llibre_detail", {
            "llibre": llibre,
            "ressenyes": ressenyes,
        })

    @http.route(
        ["/lectures/ressenya/<string:slug>"],
        type="http",
        auth="public",
        website=True,
        sitemap=True,
    )
    def lectures_ressenya_detail(self, slug, **kwargs):
        Ressenya = request.env["joc.lector.ressenya"].sudo()

        ressenya = Ressenya.search(
            self._get_public_reviews_domain() + [
                ("slug", "=", slug),
            ],
            limit=1,
        )

        if not ressenya:
            return request.not_found()

        return request.render("joc_lector.public_ressenya_detail", {
            "ressenya": ressenya,
            "llibre": ressenya.llibre_id,
        })
