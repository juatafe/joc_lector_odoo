# -*- coding: utf-8 -*-

import json

from odoo import http
from odoo.http import request, Response


class JocLectorApiController(http.Controller):
    """API pública provisional per a l'app del Joc Lector.

    Nota:
    - En esta primera fase usem app_uid com a identificador provisional.
    - En una fase posterior afegirem tokens d'autenticació.
    """

    def _json_response(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False, default=str)
        return Response(
            body,
            status=status,
            content_type="application/json; charset=utf-8",
        )

    def _error(self, message, status=400, code="error"):
        return self._json_response(
            {
                "ok": False,
                "error": {
                    "code": code,
                    "message": message,
                },
            },
            status=status,
        )

    def _payload(self):
        if request.httprequest.method != "POST":
            return {}

        raw = request.httprequest.data or b""
        if not raw:
            return {}

        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def _param(self, name, default=None):
        payload = self._payload()
        return request.params.get(name) or payload.get(name) or default

    def _find_alumne_by_app_uid(self):
        app_uid = self._param("app_uid")
        if not app_uid:
            return None, self._error("Falta el paràmetre app_uid.", status=400, code="missing_app_uid")

        alumne = request.env["joc.lector.alumne"].sudo().search([
            ("app_uid", "=", app_uid),
            ("active", "=", True),
        ], limit=1)

        if not alumne:
            return None, self._error("No s'ha trobat cap alumne amb eixe app_uid.", status=404, code="student_not_found")

        return alumne, None

    def _serialize_classe(self, classe):
        if not classe:
            return None

        return {
            "id": classe.id,
            "name": classe.name,
            "curs_academic": classe.curs_academic,
            "access_code": classe.access_code,
            "centre": {
                "id": classe.centre_id.id,
                "name": classe.centre_id.name,
                "code": classe.centre_id.code,
            } if classe.centre_id else None,
        }

    def _serialize_alumne(self, alumne):
        return {
            "id": alumne.id,
            "name": alumne.name,
            "app_uid": alumne.app_uid,
            "current_classe": self._serialize_classe(alumne.current_classe_id),
        }

    def _serialize_passaport(self, passaport):
        if not passaport:
            return None

        return {
            "id": passaport.id,
            "punts": passaport.punts,
            "nivell": passaport.nivell,
            "llibres_llegits": passaport.llibres_llegits,
        }

    def _serialize_llibre(self, llibre):
        return {
            "id": llibre.id,
            "name": llibre.name,
            "autor": llibre.autor,
            "isbn": llibre.isbn,
            "editorial": llibre.editorial,
            "any_publicacio": llibre.any_publicacio,
            "categoria": llibre.categoria,
            "edat_recomanada": llibre.edat_recomanada,
            "resum": llibre.resum,
            "slug": llibre.slug,
            "lectura_count": llibre.lectura_count,
            "ressenya_count": llibre.ressenya_count,
            "valoracio_mitjana": llibre.valoracio_mitjana,
        }

    def _serialize_lectura(self, lectura):
        return {
            "id": lectura.id,
            "alumne_id": lectura.alumne_id.id,
            "llibre": self._serialize_llibre(lectura.llibre_id),
            "classe": self._serialize_classe(lectura.classe_id),
            "curs_academic": lectura.curs_academic,
            "date_start": lectura.date_start,
            "date_end": lectura.date_end,
            "state": lectura.state,
            "punts_obtinguts": lectura.punts_obtinguts,
            "points_applied": lectura.points_applied,
        }

    def _serialize_ressenya(self, ressenya):
        return {
            "id": ressenya.id,
            "alumne_id": ressenya.alumne_id.id,
            "llibre": self._serialize_llibre(ressenya.llibre_id),
            "lectura_id": ressenya.lectura_id.id if ressenya.lectura_id else None,
            "classe": self._serialize_classe(ressenya.classe_id),
            "curs_academic": ressenya.curs_academic,
            "text": ressenya.text,
            "valoracio": ressenya.valoracio,
            "publicable": ressenya.publicable,
            "aprovada": ressenya.aprovada,
            "slug": ressenya.slug,
        }

    @http.route(
        "/api/joc/ping",
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
        cors="*",
    )
    def ping(self, **kwargs):
        module = request.env["ir.module.module"].sudo().search([
            ("name", "=", "joc_lector")
        ], limit=1)

        return self._json_response({
            "ok": True,
            "module": "joc_lector",
            "version": module.latest_version if module else None,
            "message": "Joc Lector API activa",
        })

    @http.route(
        "/api/joc/alumne",
        type="http",
        auth="public",
        methods=["GET", "POST"],
        csrf=False,
        cors="*",
    )
    def alumne(self, **kwargs):
        alumne, error = self._find_alumne_by_app_uid()
        if error:
            return error

        return self._json_response({
            "ok": True,
            "alumne": self._serialize_alumne(alumne),
        })

    @http.route(
        "/api/joc/passaport",
        type="http",
        auth="public",
        methods=["GET", "POST"],
        csrf=False,
        cors="*",
    )
    def passaport(self, **kwargs):
        alumne, error = self._find_alumne_by_app_uid()
        if error:
            return error

        passaport = request.env["joc.lector.passaport"].sudo().search([
            ("alumne_id", "=", alumne.id)
        ], limit=1)

        return self._json_response({
            "ok": True,
            "alumne": self._serialize_alumne(alumne),
            "passaport": self._serialize_passaport(passaport),
        })

    @http.route(
        "/api/joc/llibres",
        type="http",
        auth="public",
        methods=["GET"],
        csrf=False,
        cors="*",
    )
    def llibres(self, **kwargs):
        limit = int(request.params.get("limit", 100))
        limit = max(1, min(limit, 200))

        llibres = request.env["joc.lector.llibre"].sudo().search([
            ("active", "=", True),
        ], order="name", limit=limit)

        return self._json_response({
            "ok": True,
            "count": len(llibres),
            "llibres": [self._serialize_llibre(llibre) for llibre in llibres],
        })

    @http.route(
        "/api/joc/lectures",
        type="http",
        auth="public",
        methods=["GET", "POST"],
        csrf=False,
        cors="*",
    )
    def lectures(self, **kwargs):
        alumne, error = self._find_alumne_by_app_uid()
        if error:
            return error

        lectures = request.env["joc.lector.lectura"].sudo().search([
            ("alumne_id", "=", alumne.id),
        ], order="date_start desc, id desc")

        return self._json_response({
            "ok": True,
            "alumne": self._serialize_alumne(alumne),
            "count": len(lectures),
            "lectures": [self._serialize_lectura(lectura) for lectura in lectures],
        })

    @http.route(
        "/api/joc/ressenyes",
        type="http",
        auth="public",
        methods=["GET", "POST"],
        csrf=False,
        cors="*",
    )
    def ressenyes(self, **kwargs):
        alumne, error = self._find_alumne_by_app_uid()
        if error:
            return error

        ressenyes = request.env["joc.lector.ressenya"].sudo().search([
            ("alumne_id", "=", alumne.id),
            ("active", "=", True),
        ], order="create_date desc, id desc")

        return self._json_response({
            "ok": True,
            "alumne": self._serialize_alumne(alumne),
            "count": len(ressenyes),
            "ressenyes": [self._serialize_ressenya(ressenya) for ressenya in ressenyes],
        })
