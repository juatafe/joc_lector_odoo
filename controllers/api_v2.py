# -*- coding: utf-8 -*-

import base64
import html
import json
import logging
import re

from odoo import fields, http
from odoo.exceptions import ValidationError
from odoo.http import Response, request

from ..services.book_lookup_service import lookup_books
from ..services.privacy import get_privacy_config


JOC_LECTOR_EMAIL_FROM = "Joc Lector <joc-lector@provestalens.es>"
MAX_ALUMNES_PER_CLASSE = 40
MAX_CLASSES_PER_PROFESSOR = 10
_logger = logging.getLogger(__name__)


class JocLectorApiV2Controller(http.Controller):
    def _json(self, payload, status=200):
        response = Response(
            json.dumps(payload, ensure_ascii=False, default=str),
            status=status,
            content_type="application/json; charset=utf-8",
        )
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
        return response

    def _payload(self):
        raw = request.httprequest.data or b""
        if not raw:
            return {}
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def _param(self, name, default=None):
        body = self._payload()
        return request.params.get(name) or body.get(name) or default

    def _param_raw(self, name, default=None):
        body = self._payload()
        if name in request.params:
            return request.params.get(name)
        if name in body:
            return body.get(name)
        return default

    def _has_param(self, name):
        body = self._payload()
        return name in request.params or name in body

    def _error(self, code, message, status=400):
        return self._json({"ok": False, "error": {"code": code, "message": message}}, status=status)

    def _item_get(self, item, aliases, default=None):
        for key in aliases:
            if key in item and item.get(key) not in (None, ""):
                return item.get(key)
        return default

    def _student_list_aliases(self):
        return (
            "alumnes",
            "alumnat",
            "students",
            "student_names",
            "studentNames",
            "noms",
            "alumnos",
            "estudiants",
            "lectors",
            "lectores",
            "readers",
            "pupils",
            "participants",
            "codis",
            "codis_lectura",
            "codisLectura",
            "reading_codes",
            "readingCodes",
            "student_codes",
            "studentCodes",
            "local_students",
            "localStudents",
        )

    def _student_list_param(self, default=None):
        aliases = self._student_list_aliases()
        for alias in aliases:
            value = self._param_raw(alias)
            if value not in (None, ""):
                return value

        body = self._payload()
        containers = ("classe", "class", "group", "grup", "data", "payload", "body", "request")
        for container in containers:
            nested = body.get(container) if isinstance(body, dict) else None
            if not isinstance(nested, dict):
                continue
            for alias in aliases:
                value = nested.get(alias)
                if value not in (None, ""):
                    return value
        return [] if default is None else default

    def _coerce_student_list(self, raw_alumnes):
        if isinstance(raw_alumnes, dict):
            for alias in self._student_list_aliases() + ("items", "values", "records", "rows", "list"):
                value = raw_alumnes.get(alias)
                if value not in (None, ""):
                    return self._coerce_student_list(value)
            return list(raw_alumnes.values())
        return raw_alumnes

    def _student_name_from_item(self, item):
        if isinstance(item, dict):
            explicit_name = (
                self._item_get(
                    item,
                    [
                        "name",
                        "nom",
                        "nom_visible",
                        "nomVisible",
                        "display_name",
                        "displayName",
                        "full_name",
                        "fullName",
                        "nom_complet",
                        "nomComplet",
                        "student_name",
                        "studentName",
                        "lector",
                        "alias",
                        "label",
                        "title",
                        "usuari",
                        "user",
                        "username",
                    ],
                )
                or ""
            ).strip()
            if explicit_name:
                return explicit_name

            id_llista = (self._item_get(item, ["idLlista", "studentLocalId", "localListId"]) or "").strip()
            animal = (self._item_get(item, ["animal", "alias"]) or "").strip()
            if id_llista and animal:
                return "%s · %s" % (id_llista, animal)
            return id_llista or animal or self._student_code_from_item(item)
        return str(item or "").strip()

    def _student_code_from_item(self, item):
        if not isinstance(item, dict):
            return ""
        return (
            self._item_get(
                item,
                [
                    "codi_alumne",
                    "codiAlumne",
                    "student_code",
                    "studentCode",
                    "codiAcces",
                    "accessCode",
                    "code",
                    "codi",
                    "codigo",
                    "credential",
                    "credencial",
                    "reading_code",
                    "readingCode",
                    "codi_lectura",
                    "codiLectura",
                ],
            )
            or ""
        ).strip().upper()

    def _student_app_uid_from_item(self, item):
        if not isinstance(item, dict):
            return ""
        return (
            self._item_get(
                item,
                [
                    "app_uid",
                    "appUid",
                    "uid",
                    "uuid",
                    "local_id",
                    "localId",
                    "client_uid",
                    "clientUid",
                    "id_local",
                    "idLocal",
                ],
            )
            or ""
        ).strip()

    def _student_create_vals_from_item(self, item):
        vals = {"name": self._student_name_from_item(item)}
        code = self._student_code_from_item(item)
        app_uid = self._student_app_uid_from_item(item)
        if code:
            vals["codi_alumne"] = code
        if app_uid:
            vals["app_uid"] = app_uid
        return vals

    def _student_count_param(self):
        value = (
            self._param("nombre_alumnes")
            or self._param("num_alumnes")
            or self._param("alumne_count")
            or self._param("students_count")
            or self._param("studentCount")
            or 0
        )
        try:
            return max(0, int(value))
        except Exception:
            return 0

    def _generated_student_items(self, count):
        return [
            {
                "name": "id%s" % str(index).zfill(2),
            }
            for index in range(1, count + 1)
        ]

    def _payload_keys_summary(self):
        body = self._payload()
        if not isinstance(body, dict):
            return []
        keys = sorted(body.keys())
        nested = []
        for key, value in body.items():
            if isinstance(value, dict):
                nested.append("%s.%s" % (key, ",".join(sorted(value.keys()))))
        return keys + nested


    def _text_or_none(self, value):
        if value is None or value is False:
            return None
        if isinstance(value, bool):
            return None
        text = str(value).strip()
        return text if text else None

    def _as_bool(self, value, default=False):
        if value is None:
            return default
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        if isinstance(value, str):
            return value.strip().lower() in ("1", "true", "yes", "si", "sí", "on")
        return bool(value)

    def _state_to_app(self, internal_state):
        mapping = {
            "pending": "pendent",
            "reading": "llegint",
            "finished": "acabat",
            "abandoned": "abandonat",
        }
        return mapping.get(internal_state, "pendent")

    def _state_from_client(self, value):
        mapping = {
            "pending": "pending",
            "pendent": "pending",
            "reading": "reading",
            "llegint": "reading",
            "finished": "finished",
            "acabat": "finished",
            "acabada": "finished",
            "abandoned": "abandoned",
            "abandonat": "abandoned",
        }
        return mapping.get(str(value or "").strip().lower(), "pending")

    def _validation_from_client(self, value, default="pendent"):
        mapping = {
            "pendent": "pendent",
            "pending": "pendent",
            "cal_completar": "cal_completar",
            "acceptada": "acceptada",
            "accepted": "acceptada",
            "no_acceptada": "no_acceptada",
            "rejected": "no_acceptada",
        }
        return mapping.get(str(value or "").strip().lower(), default)

    def _student_from_auth(self):
        self._active_delegated_session = False
        self._active_student_token = False
        auth = (request.httprequest.headers.get("Authorization") or "").strip()
        if auth.lower().startswith("bearer "):
            raw_token = auth.split(" ", 1)[1].strip()
            alumne, token = request.env["joc.lector.auth.token"].sudo().authenticate_raw_token(raw_token)
            if alumne:
                self._active_student_token = token
                return alumne
            delegated = request.env[
                "joc.lector.delegated.student.session"
            ].sudo().authenticate_raw_token(raw_token)
            if delegated:
                self._active_delegated_session = delegated
                return delegated.alumne_id

        return False

    @http.route("/joc_lector/api/alumne/logout", type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def alumne_logout(self, **kwargs):
        _alumne, error = self._student_or_401()
        if error:
            return error
        token = getattr(self, "_active_student_token", False)
        if not token:
            return self._error("student_token_required", "Cal una sessió d'alumnat activa.", status=401)
        token.sudo().write({"active": False})
        return self._json({"ok": True})

    def _student_or_401(self):
        alumne = self._student_from_auth()
        if not alumne:
            return None, self._error("unauthorized", "Token invàlid o caducat.", status=401)
        return alumne, None

    def _serialize_centre(self, centre):
        if not centre:
            return None
        return {
            "id": centre.id,
            "name": centre.name,
            "codi_centre": centre.codi_centre,
            "municipi": self._text_or_none(centre.municipi),
            "ranking_public": centre.ranking_public,
            "web_publica_activa": centre.web_publica_activa,
        }

    def _serialize_classe(self, classe):
        if not classe:
            return None
        return {
            "id": classe.id,
            "server_id": classe.id,
            "serverId": classe.id,
            "name": classe.name,
            "curs_academic": classe.curs_academic,
            "curs_grup": self._text_or_none(classe.curs_grup),
            "nivell": self._text_or_none(classe.nivell),
            "access_code": classe.access_code,
            "codi_acces": classe.codi_acces,
            "ranking_classe_actiu": classe.ranking_classe_actiu,
            "alumne_count": request.env["joc.lector.matricula"].sudo().search_count([
                ("classe_id", "=", classe.id),
                ("state", "=", "active"),
            ]),
            "limits": {
                "max_alumnes": MAX_ALUMNES_PER_CLASSE,
            },
            "actions": {
                "reenviar_credencials_url": "/joc_lector/api/professor/classe/credencials/reenviar",
            },
            "centre": self._serialize_centre(classe.centre_id),
        }

    def _serialize_professor(self, professor):
        email = self._text_or_none(professor.user_id.email or professor.user_id.login)
        return {
            "id": professor.id,
            "name": professor.name,
            "email": email,
            "user_id": professor.user_id.id,
            "centre_id": professor.centre_id.id,
            "rol": professor.rol,
            "active": professor.active,
        }

    def _serialize_alumne_label(self, alumne, classe):
        return {
            "id": alumne.id,
            "name": alumne.name,
            "usuari": alumne.name,
            "codi_alumne": alumne.codi_alumne,
            "app_uid": alumne.app_uid,
            "classe_id": classe.id,
            "classe": classe.name,
            "codi_classe": classe.access_code,
        }

    def _format_datetime_local(self, value):
        if not value:
            return ""
        local_dt = fields.Datetime.context_timestamp(
            request.env["res.users"].sudo().with_context(tz="Europe/Madrid").browse(request.env.uid),
            value,
        )
        return local_dt.strftime("%d/%m/%Y %H:%M")

    def _normalize_email(self, value):
        if not value:
            return False
        return str(value).strip().lower()

    def _send_template(self, xmlid, record, ctx=None, email_to=None):
        template = request.env.ref(xmlid, raise_if_not_found=False)
        if not template:
            _logger.error("Mail template not found: %s", xmlid)
            return False

        email_values = {"email_from": JOC_LECTOR_EMAIL_FROM}
        if email_to:
            email_values["email_to"] = email_to

        return template.sudo().with_context(**(ctx or {})).send_mail(
            record.id,
            force_send=True,
            email_values=email_values,
        )

    def _student_labels_html(self, professor, classe, alumnes):
        from urllib.parse import urlencode

        app_url = "https://provestalens.es/lectures/app/"

        def esc(value):
            return html.escape(str(value or ""))

        def split_student_name(value):
            text = str(value or "").strip()
            if " · " in text:
                parts = text.split(" · ", 1)
                return parts[0].strip(), parts[1].strip()
            return "", text

        def username_part(value):
            import re
            import unicodedata

            text = str(value or "").strip().lower()
            normalized = unicodedata.normalize("NFKD", text)
            ascii_text = "".join(ch for ch in normalized if not unicodedata.combining(ch))
            ascii_text = re.sub(r"[^a-z0-9]+", "-", ascii_text)
            return ascii_text.strip("-")

        def student_username(student_id, alias, fallback):
            parts = [username_part(part) for part in (student_id, alias)]
            username = "-".join(part for part in parts if part)
            return username or username_part(fallback) or "lector"

        def qr_data_uri_for(target_url):
            try:
                import io
                import qrcode

                image = qrcode.make(target_url)
                buffer = io.BytesIO()
                image.save(buffer, format="PNG")
                return "data:image/png;base64,%s" % base64.b64encode(buffer.getvalue()).decode("ascii")
            except Exception:
                _logger.exception("Could not render Joc Lector app QR")
                return ""

        cards = []
        for alumne in alumnes:
            student_id, alias = split_student_name(alumne.name)
            username = student_username(student_id, alias, alumne.name)
            subtitle = "Escriu exactament este nom"
            target_url = "%s?%s" % (
                app_url,
                urlencode({
                    "view": "passaport",
                    "nom_visible": username,
                    "codi_classe": classe.access_code,
                    "codi_alumne": alumne.codi_alumne,
                }),
            )
            qr_src = qr_data_uri_for(target_url)
            qr_html = '<img class="qr-img" src="%s" alt="QR app"/>' % esc(qr_src) if qr_src else '<div class="qr-fallback">App</div>'
            cards.append("""
                <td class="card-cell">
                    <div class="card">
                        <table class="card-top" cellspacing="0" cellpadding="0">
                            <tr>
                                <td class="title-box">
                                    <div class="field-label">1. El teu nom en l'app</div>
                                    <div class="alias">%s</div>
                                    <div class="student-id">%s</div>
                                </td>
                                <td class="qr-box">
                                    %s
                                    <div class="qr-label">Obri passaport</div>
                                    <div class="app-link">https://provestalens.es/lectures/app/</div>
                                </td>
                            </tr>
                        </table>
                        <div class="code-label">2. Codi per entrar</div>
                        <div class="student-code">%s</div>
                        <table class="class-line" cellspacing="0" cellpadding="0">
                            <tr>
                                <td>Classe: <strong>%s</strong></td>
                                <td class="class-code">Codi classe: %s</td>
                            </tr>
                        </table>
                    </div>
                </td>
            """ % (
                esc(username),
                esc(subtitle),
                qr_html,
                esc(alumne.codi_alumne),
                esc(classe.name),
                esc(classe.access_code),
            ))

        rows = []
        for index in range(0, len(cards), 2):
            right = cards[index + 1] if index + 1 < len(cards) else '<td class="card-cell empty"></td>'
            rows.append("<tr>%s%s</tr>" % (cards[index], right))

        return """<!doctype html>
<html>
<head>
    <meta charset="utf-8"/>
    <style>
        @page { size: A4; margin: 8mm 7mm; }
        * { box-sizing: border-box; }
        body {
            margin: 0;
            font-family: Arial, Helvetica, sans-serif;
            color: #123F2D;
            background: #F6F0E8;
        }
        .page {
            width: 196mm;
            margin: 0 auto;
        }
        .header-table {
            width: 100%%;
            border-collapse: collapse;
            margin: 0 0 4mm 0;
            color: #123F2D;
        }
        .brand {
            font-size: 15px;
            font-weight: bold;
            letter-spacing: 0;
        }
        .header-meta {
            font-size: 9px;
            color: #6F6F64;
            text-align: right;
            line-height: 1.35;
        }
        .sheet {
            width: 100%%;
            border-collapse: separate;
            border-spacing: 3mm 3mm;
            table-layout: fixed;
        }
        .card-cell {
            width: 50%%;
            height: 50mm;
            padding: 0;
            vertical-align: top;
            page-break-inside: avoid;
        }
        .card-cell.empty {
            border: 0;
        }
        .card {
            height: 50mm;
            border: 0.35mm solid #C8DCC0;
            background: #FFFDF7;
            border-radius: 5mm;
            padding: 3.5mm 4mm 3mm 4mm;
            overflow: hidden;
            page-break-inside: avoid;
        }
        .card-top {
            width: 100%%;
            border-collapse: collapse;
        }
        .title-box {
            padding-left: 0;
            vertical-align: middle;
        }
        .qr-box {
            width: 24mm;
            text-align: right;
            vertical-align: top;
        }
        .qr-img {
            width: 20mm;
            height: 20mm;
            display: inline-block;
            border: 0.25mm solid #DDEAD3;
            background: #FFFFFF;
            padding: 0.8mm;
        }
        .qr-fallback {
            width: 20mm;
            height: 20mm;
            display: inline-block;
            border: 0.25mm solid #DDEAD3;
            color: #174C38;
            font-size: 8px;
            line-height: 20mm;
            text-align: center;
        }
        .qr-label {
            margin-top: 0.4mm;
            font-size: 6.5px;
            color: #6F6F64;
            text-align: center;
        }
        .app-link {
            width: 24mm;
            margin-top: 0.5mm;
            font-size: 5.2px;
            line-height: 1.12;
            color: #174C38;
            text-align: center;
            word-break: break-all;
        }
        .field-label {
            font-size: 7.5px;
            text-transform: uppercase;
            color: #6F6F64;
            letter-spacing: 0.45px;
            margin-bottom: 0.7mm;
        }
        .alias {
            font-size: 14.5px;
            line-height: 1.12;
            font-weight: bold;
            color: #123F2D;
            white-space: nowrap;
            overflow: hidden;
        }
        .student-id {
            margin-top: 1mm;
            font-size: 9px;
            color: #6F6F64;
            white-space: nowrap;
            overflow: hidden;
        }
        .code-label {
            margin-top: 2.5mm;
            font-size: 9px;
            text-transform: uppercase;
            color: #6F6F64;
            letter-spacing: 0.6px;
        }
        .student-code {
            margin-top: 1mm;
            padding: 2mm 2.2mm;
            border-radius: 2.5mm;
            background: #EAF3E4;
            border: 0.25mm solid #BBD6B0;
            font-size: 17px;
            line-height: 1;
            font-weight: bold;
            color: #174C38;
            white-space: nowrap;
            overflow: hidden;
        }
        .class-line {
            width: 100%%;
            margin-top: 2.4mm;
            border-top: 0.25mm solid #DDEAD3;
            padding-top: 1.5mm;
            font-size: 8px;
            color: #6F6F64;
            border-collapse: collapse;
        }
        .class-line td {
            padding-top: 1.5mm;
            white-space: nowrap;
            overflow: hidden;
        }
        .class-code {
            text-align: right;
            color: #174C38;
            font-weight: bold;
        }
        .footer {
            margin-top: 2mm;
            font-size: 8px;
            color: #6F6F64;
            text-align: center;
        }
    </style>
</head>
<body>
    <div class="page">
        <table class="header-table" cellspacing="0" cellpadding="0">
            <tr>
                <td class="brand">Joc Lector</td>
                <td class="header-meta">
                    %s · %s<br/>
                    Professor/a: %s
                </td>
            </tr>
        </table>
        <table class="sheet" cellspacing="0" cellpadding="0">%s</table>
        <div class="footer">Privacitat i ús educatiu · Reparteix cada targeta només a l'alumne corresponent.</div>
    </div>
</body>
</html>""" % (
            esc(classe.name),
            esc(classe.curs_academic),
            esc(professor.name),
            "".join(rows),
        )

    def _render_labels_pdf(self, html_content, landscape=False):
        report = request.env["ir.actions.report"].sudo()
        runner = getattr(report, "_run_wkhtmltopdf", None)
        if not runner:
            return None
        try:
            return runner(
                [html_content],
                landscape=landscape,
                specific_paperformat_args={
                    "data-report-margin-top": 9,
                    "data-report-margin-right": 11,
                    "data-report-margin-bottom": 9,
                    "data-report-margin-left": 11,
                } if landscape else None,
            )
        except Exception:
            _logger.exception("Could not render Joc Lector PDF")
            return None

    def _repte_cell_display(self, cell):
        book = cell.llibre_ids[:1]
        if cell.condition_type == "book" and book:
            return book.name or "", getattr(book, "autor", False) or ""

        raw_value = (cell.condition_value or cell.descripcio or cell.name or "").strip()
        value = raw_value
        languages = {
            "val": "valencià",
            "ca": "català",
            "es": "castellà",
            "en": "anglés",
            "fr": "francés",
            "other": "un altre idioma",
        }
        recommendations = {
            "teacher": "Llig un llibre recomanat per un professor o professora.",
            "classmate": "Llig un llibre recomanat per un company o companya.",
            "centre": "Llig un llibre recomanat pel centre o la biblioteca.",
            "any": "Llig un llibre que t’hagen recomanat.",
        }
        if cell.condition_type == "recommendation":
            return recommendations.get(raw_value, recommendations["any"]), ""
        if cell.condition_type == "language":
            return "Llig un llibre en %s." % languages.get(raw_value, value.lower()), ""
        if cell.condition_type == "genre":
            return "Llig un llibre de gènere %s." % value.lower(), ""
        if cell.condition_type == "author":
            article = "d’" if raw_value[:1].lower() in "aeiouàèéíïòóúü" else "de "
            return "Llig un llibre %s%s." % (article, value), ""
        if cell.condition_type == "min_pages":
            return "Llig un llibre de %s pàgines o més." % value, ""
        if cell.condition_type == "comic":
            return "Llig un còmic.", ""
        if cell.condition_type == "poetry":
            return "Llig un llibre de poesia.", ""
        return value, ""

    def _repte_cell_text(self, cell):
        """Escaped variant used only by the printable HTML renderer."""
        title, detail = self._repte_cell_display(cell)
        return html.escape(title), html.escape(detail)

    def _repte_print_html(self, repte, individual=False):
        esc = lambda value: html.escape(str(value or ""))
        cells = []
        for index, cell in enumerate(repte.bingo_casella_ids, start=1):
            main_text, detail_text = self._repte_cell_text(cell)
            if detail_text:
                text = '<div class="cell-main book-title">%s</div><div class="cell-detail">%s</div>' % (
                    main_text,
                    detail_text,
                )
            else:
                text = '<div class="cell-main">%s</div>' % main_text
            cells.append(
                '<td><span class="cell-number">%s</span><span class="check-box"></span>'
                '<div class="cell-content">%s</div></td>'
                % (index, text)
            )
        columns = max(1, repte.bingo_columns)
        rows = [
            "<tr>%s</tr>" % "".join(cells[offset:offset + columns])
            for offset in range(0, len(cells), columns)
        ]
        size_class = "size-%s" % min(max(columns, 3), 5)
        rewards = []
        if repte.bingo_line_enabled:
            rewards.append(
                '<td><span class="reward-label">Línia</span>'
                '<strong>%s punts lectors</strong></td>' % repte.bingo_line_points
            )
        if repte.bingo_full_enabled:
            rewards.append(
                '<td><span class="reward-label">Cartó complet</span>'
                '<strong>%s punts lectors</strong></td>' % repte.bingo_full_points
            )
        if not rewards:
            rewards.append(
                '<td><span class="reward-label">Repte</span>'
                '<strong>Completa el cartó lector</strong></td>'
            )
        return """<!doctype html><html><head><meta charset="utf-8"/>
<style>
@page { size: A4 landscape; margin: 9mm 11mm; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
    color: #123d2a;
    font-family: Arial, Helvetica, sans-serif;
    font-size: 10pt;
}
.card { width: 100%%; page-break-inside: avoid; }
.header {
    border-top: 6px solid #2f7d4f;
    border-bottom: 2px solid #8bbf9e;
    padding: 5mm 4mm 4mm;
    background: #f1f8f3;
}
.brand {
    color: #2f7d4f;
    font-size: 12pt;
    font-weight: bold;
    letter-spacing: 1.2pt;
    text-transform: uppercase;
}
h1 { margin: 1.5mm 0 1mm; font-size: 22pt; line-height: 1.05; color: #123d2a; }
.description { margin: 0 0 2mm; color: #344b3e; font-size: 9.5pt; }
.meta { color: #294f3b; font-size: 9pt; font-weight: bold; }
.board-wrap {
    margin: 5mm auto 4mm;
    border: 3px solid #123d2a;
    background: #123d2a;
    page-break-inside: avoid;
}
.board { width: 100%%; border-collapse: collapse; table-layout: fixed; }
.board td {
    position: relative;
    border: 1.4px solid #2f5b43;
    padding: 5mm 4mm 3mm;
    text-align: center;
    vertical-align: middle;
    background: #f7fbf8;
    page-break-inside: avoid;
    overflow-wrap: break-word;
}
.board tr:nth-child(even) td:nth-child(odd),
.board tr:nth-child(odd) td:nth-child(even) { background: #edf6f0; }
.cell-number {
    position: absolute;
    top: 2mm;
    left: 2.5mm;
    color: #2f7d4f;
    font-size: 8pt;
    font-weight: bold;
}
.check-box {
    position: absolute;
    top: 2mm;
    right: 2.5mm;
    width: 5mm;
    height: 5mm;
    border: 1.4px solid #2f7d4f;
    background: #fff;
}
.cell-content { width: 100%%; }
.cell-main { font-size: 12pt; line-height: 1.22; font-weight: bold; }
.book-title { font-size: 13pt; }
.cell-detail { margin-top: 2mm; color: #42584b; font-size: 9pt; font-style: italic; }
.size-3 .board td { height: 31mm; }
.size-4 .board td { height: 24mm; padding: 4mm 3mm 2mm; }
.size-4 .cell-main { font-size: 10.5pt; }
.size-4 .book-title { font-size: 11.5pt; }
.size-5 .board td { height: 18.5mm; padding: 3.5mm 2.5mm 2mm; }
.size-5 .cell-main { font-size: 8.7pt; line-height: 1.12; }
.size-5 .book-title { font-size: 9.5pt; }
.size-5 .cell-detail { margin-top: 1mm; font-size: 7.5pt; }
.footer-table { width: 100%%; border-collapse: separate; border-spacing: 2mm 0; table-layout: fixed; }
.footer-table td {
    border-left: 4px solid #2f7d4f;
    padding: 2.5mm 3mm;
    background: #edf6f0;
    vertical-align: middle;
}
.reward-label {
    display: block;
    color: #456552;
    font-size: 8pt;
    font-weight: bold;
    text-transform: uppercase;
}
.footer-table strong { display: block; margin-top: 0.5mm; font-size: 12pt; color: #123d2a; }
.identity { margin-top: 3mm; border-top: 1px solid #8bbf9e; padding-top: 2.5mm; color: #294f3b; }
.line { display: inline-block; min-width: 67mm; border-bottom: 1px solid #294f3b; }
</style></head><body>
<div class="card %s">
  <div class="header">
    <div class="brand">Joc Lector · Bingo lector</div>
    <h1>%s</h1>
    <p class="description">%s</p>
    <div class="meta">%s &nbsp;·&nbsp; Graella %s × %s &nbsp;·&nbsp; %s</div>
  </div>
  <div class="board-wrap"><table class="board">%s</table></div>
  <table class="footer-table"><tr>%s</tr></table>
  %s
</div>
</body></html>""" % (
            size_class,
            esc(repte.name),
            esc(repte.descripcio),
            esc(repte.classe_id.name or repte.centre_id.name or "Repte lector"),
            repte.bingo_rows,
            repte.bingo_columns,
            "Data límit: %s" % esc(repte.data_fi) if repte.data_fi else "Sense data límit",
            "".join(rows),
            "".join(rewards),
            (
                '<div class="identity">Nom o codi lector: '
                '<span class="line">&nbsp;</span></div>'
            ) if individual else "",
        )

    def _send_student_labels_email(self, professor, classe, alumnes):
        email_to = self._text_or_none(professor.user_id.email or professor.user_id.login)
        if not email_to:
            return False

        labels_html = self._student_labels_html(professor, classe, alumnes)
        attachments = []
        Attachment = request.env["ir.attachment"].sudo()

        pdf_content = self._render_labels_pdf(labels_html)
        if pdf_content:
            pdf_attachment = Attachment.create({
                "name": "etiquetes_joc_lector_%s.pdf" % classe.access_code,
                "type": "binary",
                "datas": base64.b64encode(pdf_content),
                "mimetype": "application/pdf",
            })
            attachments.append(pdf_attachment.id)
        else:
            html_attachment = Attachment.create({
                "name": "etiquetes_joc_lector_%s.html" % classe.access_code,
                "type": "binary",
                "datas": base64.b64encode(labels_html.encode("utf-8")),
                "mimetype": "text/html",
            })
            attachments.append(html_attachment.id)

        body_html = """
            <p>Hola %s,</p>
            <p>S'han creat %s alumnes per a la classe <strong>%s</strong>.</p>
            <p>Adjunt tens les etiquetes de 60x20 mm amb usuari i codi d'alumne.</p>
        """ % (
            html.escape(professor.name or ""),
            len(alumnes),
            html.escape(classe.name or ""),
        )
        mail = request.env["mail.mail"].sudo().create({
            "subject": "Joc Lector: etiquetes d'alumnat - %s" % classe.name,
            "email_from": JOC_LECTOR_EMAIL_FROM,
            "email_to": email_to,
            "body_html": body_html,
            "attachment_ids": [(6, 0, attachments)],
            "auto_delete": True,
        })
        mail.sudo().send()
        return True

    def _active_alumnes_for_class(self, classe):
        matricules = request.env["joc.lector.matricula"].sudo().search([
            ("classe_id", "=", classe.id),
            ("state", "=", "active"),
            ("alumne_id.active", "=", True),
        ], order="date_start asc, id asc")
        return matricules.mapped("alumne_id").sorted(key=lambda alumne: (alumne.name or "").lower())

    def _find_active_professor_by_email(self, email):
        email = self._normalize_email(email)
        if not email:
            return False
        return request.env["joc.lector.professor"].sudo().search([
            ("active", "=", True),
            ("centre_id.active", "=", True),
            "|",
            ("user_id.login", "=", email),
            ("user_id.email", "=", email),
        ], order="id desc", limit=1)

    def _serialize_lectura(self, lectura):
        llibre = lectura.llibre_id
        return {
            "id": lectura.id,
            "server_id": lectura.id,
            "serverId": lectura.id,
            "client_uid": self._text_or_none(lectura.client_uid),
            "clientUid": self._text_or_none(lectura.client_uid),
            "llibre_id": llibre.id or None,
            "llibreId": llibre.id or None,
            "titol": self._text_or_none(llibre.name),
            "autor": self._text_or_none(llibre.autor),
            "isbn": self._text_or_none(llibre.isbn),
            "editorial": self._text_or_none(llibre.editorial),
            "pagines": llibre.pagines or 0,
            "portadaUrl": self._text_or_none(llibre.portada_url),
            "portada_url": self._text_or_none(llibre.portada_url),
            "categoria": self._text_or_none(llibre.categoria),
            "edat_recomanada": self._text_or_none(llibre.edat_recomanada),
            "nivell_recomanat": self._text_or_none(llibre.nivell_recomanat),
            "estat": lectura.state,
            "estat_app": self._state_to_app(lectura.state),
            "data_inici": lectura.date_start,
            "dataInici": lectura.date_start,
            "data_fi": lectura.date_end,
            "dataFi": lectura.date_end,
            "valoracio": lectura.valoracio,
            "ressenya": self._text_or_none(lectura.ressenya),
            "evidencia_url": self._text_or_none(lectura.evidencia_url),
            "evidencia_text": self._text_or_none(lectura.evidencia_text),
            "visible_publicament": lectura.visible_publicament,
            "estat_validacio": lectura.estat_validacio,
            "estatValidacio": lectura.estat_validacio,
            "punts_generats": lectura.punts_generats,
        }

    def _serialize_sync_lectura(self, lectura, warning=None):
        data = {
            "server_id": lectura.id,
            "serverId": lectura.id,
            "client_uid": self._text_or_none(lectura.client_uid),
            "clientUid": self._text_or_none(lectura.client_uid),
            "estat": lectura.state,
            "estat_app": self._state_to_app(lectura.state),
            "estat_validacio": lectura.estat_validacio,
            "estatValidacio": lectura.estat_validacio,
        }
        if warning:
            data["warning"] = warning
        return data

    def _int_from_item(self, item, aliases, default=0):
        value = self._item_get(item, aliases)
        try:
            return int(value or 0)
        except Exception:
            return default

    def _book_vals_from_item(self, item):
        vals = {}
        simple_fields = {
            "autor": ["autor", "author"],
            "editorial": ["editorial", "publisher"],
            "idioma": ["idioma", "language"],
            "nivell_recomanat": ["nivell_recomanat", "nivellRecomanat", "nivell", "level"],
            "portada_url": ["portada_url", "portadaUrl", "cover_url", "coverUrl"],
            "categoria": ["categoria", "category"],
            "edat_recomanada": ["edat_recomanada", "edatRecomanada", "edat", "age"],
            "resum": ["resum", "sinopsi", "summary", "description"],
        }
        for field, aliases in simple_fields.items():
            value = self._text_or_none(self._item_get(item, aliases))
            if value:
                vals[field] = value

        if not vals.get("categoria"):
            tags = self._item_get(item, ["etiquetes", "tags"])
            if isinstance(tags, list):
                vals["categoria"] = ", ".join(str(tag).strip() for tag in tags if str(tag).strip()) or False
            elif tags:
                vals["categoria"] = self._text_or_none(tags)

        isbn = self._text_or_none(self._item_get(item, ["isbn"]))
        if isbn:
            vals["isbn"] = isbn

        pages = self._int_from_item(item, ["pagines", "pages", "num_pagines", "pageCount"])
        if pages > 0:
            vals["pagines"] = pages

        year = self._int_from_item(item, ["any", "any_publicacio", "anyPublicacio", "year"])
        if year > 0:
            vals["any_publicacio"] = year

        return vals

    def _resolve_or_create_book(self, item, alumne=None):
        Llibre = request.env["joc.lector.llibre"].sudo()
        isbn = (self._item_get(item, ["isbn"]) or "").strip()
        titol = (self._item_get(item, ["titol", "name"]) or "").strip() or "Llibre sense títol"
        book_vals = self._book_vals_from_item(item)

        llibre_id = self._item_get(item, ["llibreId", "llibre_id", "bookId", "book_id"])
        if llibre_id:
            try:
                llibre_by_id = Llibre.search([("id", "=", int(llibre_id))], limit=1)
                if llibre_by_id:
                    vals = {
                        field: value
                        for field, value in book_vals.items()
                        if value and not llibre_by_id[field]
                    }
                    if vals:
                        llibre_by_id.write(vals)
                    return llibre_by_id
            except Exception:
                pass

        llibre = False
        if isbn:
            llibre = Llibre.search([("isbn", "=", isbn)], limit=1)

        if not llibre and titol:
            llibre = Llibre.search([("name", "=", titol)], limit=1)

        if llibre:
            vals = {}
            for field, value in book_vals.items():
                if value and not llibre[field]:
                    vals[field] = value
            if vals:
                llibre.write(vals)
            return llibre

        vals = {
            "name": titol,
            "active": True,
        }
        if alumne:
            current_class = alumne.current_classe_id
            vals.update({
                "origin_alumne_id": alumne.id,
                "origin_classe_id": current_class.id if current_class else False,
            })
        vals.update(book_vals)
        return Llibre.create(vals)

    @http.route("/joc_lector/api/health", type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def health(self, **kwargs):
        return self._json({"ok": True, "service": "joc_lector", "status": "up"})

    @http.route("/joc_lector/api/alumne/entrar_classe", type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def alumne_entrar_classe(self, **kwargs):
        codi_classe = (self._param("codi_classe") or "").strip().upper()
        app_uid = (self._param("app_uid") or "").strip()
        codi_alumne = (
            self._param("codi_alumne")
            or self._param("student_code")
            or self._param("codi")
            or ""
        ).strip().upper()
        nom_visible = (self._param("nom_visible") or "").strip()

        if not (codi_classe or codi_alumne) or not (app_uid or codi_alumne):
            return self._error("missing_params", "Cal indicar codi_classe o codi_alumne, i app_uid o codi_alumne.")

        Classe = request.env["joc.lector.classe"].sudo()
        Alumne = request.env["joc.lector.alumne"].sudo()
        Matricula = request.env["joc.lector.matricula"].sudo()
        alumne = False

        classe = False
        if codi_classe:
            classe = Classe.search([
                ("access_code", "=", codi_classe),
                ("active", "=", True),
            ], limit=1)

            # Entrada manual antiga: l'app posava el codi d'alumne en codi_classe.
            if not classe and not codi_alumne:
                codi_alumne = codi_classe
                codi_classe = ""

        if codi_alumne:
            alumne_any = Alumne.with_context(active_test=False).search([("codi_alumne", "=", codi_alumne)], limit=1)
            if alumne_any and not alumne_any.active and alumne_any.passaport_exported_to_id:
                return self._error(
                    "passport_exported",
                    "Este passaport ja no està actiu. Demana al centre les credencials vigents.",
                    status=410,
                )
            alumne = alumne_any if alumne_any and alumne_any.active else False
            if not alumne:
                return self._error("invalid_credentials", "Les credencials no són vàlides.", status=401)

            if classe:
                matricula = Matricula.search([
                    ("alumne_id", "=", alumne.id),
                    ("classe_id", "=", classe.id),
                    ("state", "=", "active"),
                ], limit=1)
                if not matricula:
                    return self._error("invalid_credentials", "Les credencials no són vàlides.", status=401)
            else:
                matricula = Matricula.search([
                    ("alumne_id", "=", alumne.id),
                    ("state", "=", "active"),
                ], order="date_start desc, id desc", limit=1)
                if not matricula or not matricula.classe_id.active:
                    return self._error("invalid_credentials", "Les credencials no són vàlides.", status=401)
                classe = matricula.classe_id

        if not alumne and app_uid:
            alumne_any = Alumne.with_context(active_test=False).search([("app_uid", "=", app_uid)], limit=1)
            if alumne_any and not alumne_any.active and alumne_any.passaport_exported_to_id:
                return self._error(
                    "passport_exported",
                    "Este passaport ja no està actiu. Demana al centre les credencials vigents.",
                    status=410,
                )
            alumne = alumne_any if alumne_any and alumne_any.active else False

        if not classe:
            return self._error("invalid_credentials", "Les credencials no són vàlides.", status=401)

        if not alumne:
            alumne = Alumne.create({
                "name": nom_visible or "Lector/a",
                "app_uid": app_uid,
            })
        else:
            vals = {}
            if nom_visible and alumne.name != nom_visible:
                vals["name"] = nom_visible
            if app_uid and not codi_alumne and alumne.app_uid != app_uid:
                vals["app_uid"] = app_uid
            if vals:
                alumne.write(vals)

        if not alumne.current_classe_id or alumne.current_classe_id.id != classe.id:
            try:
                request.env["joc.lector.matricula"].sudo().create({
                    "alumne_id": alumne.id,
                    "classe_id": classe.id,
                })
            except ValidationError as exc:
                return self._error("class_ratio_too_large", str(exc), status=409)

        raw_token, token = request.env["joc.lector.auth.token"].sudo().create_for_alumne(
            alumne,
            device_name=self._param("device_name") or "Flutter",
        )

        return self._json({
            "ok": True,
            "alumne": {
                "id": alumne.id,
                "app_uid": alumne.app_uid,
                "codi_alumne": alumne.codi_alumne,
                "nom_visible": alumne.name,
            },
            "token": {
                "access_token": raw_token,
                "token_type": "Bearer",
                "expires_at": token.date_expires,
            },
            "centre": self._serialize_centre(classe.centre_id),
            "classe": self._serialize_classe(classe),
            "config": {
                "ranking_public": classe.centre_id.ranking_public,
                "ranking_classe_actiu": classe.ranking_classe_actiu,
            },
        })

    @http.route("/joc_lector/api/sync/lectures", type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def sync_lectures(self, **kwargs):
        alumne, error = self._student_or_401()
        if error:
            return error

        lectures = self._param("lectures", [])
        if not isinstance(lectures, list):
            return self._error("invalid_payload", "El camp lectures ha de ser una llista.")

        Lectura = request.env["joc.lector.lectura"].sudo()
        delegated = getattr(self, "_active_delegated_session", False)
        if delegated and delegated.mode != "student_assistance":
            return self._error(
                "assistance_required",
                "La sessió no permet fer canvis.",
                status=403,
            )
        results = []
        delegated_seen_ids = set()
        evidence_upload_enabled = get_privacy_config(request.env)[
            "evidence_upload_enabled"
        ]

        for item in lectures:
            if not isinstance(item, dict):
                continue

            class_id = alumne.current_classe_id.id if alumne.current_classe_id else False
            server_id = self._item_get(item, ["serverId", "server_id"])
            client_uid = self._text_or_none(self._item_get(item, ["clientUid", "client_uid"])) or False
            llibre = self._resolve_or_create_book(item, alumne=alumne)
            state = self._state_from_client(self._item_get(item, ["estat", "state"]))

            lectura = False
            if server_id:
                try:
                    lectura = Lectura.search([
                        ("id", "=", int(server_id)),
                        ("alumne_id", "=", alumne.id),
                    ], limit=1)
                except Exception:
                    lectura = False

            if not lectura and client_uid:
                lectura = Lectura.search([
                    ("alumne_id", "=", alumne.id),
                    ("client_uid", "=", client_uid),
                ], limit=1)

                # Evita col·lisions globals de client_uid d'altres alumnes.
                if not lectura:
                    lectura_other = Lectura.search([("client_uid", "=", client_uid)], limit=1)
                    if lectura_other and lectura_other.alumne_id.id != alumne.id:
                        results.append(self._serialize_sync_lectura(
                            lectura_other,
                            warning="client_uid_already_used_by_other_student",
                        ))
                        continue

            if not lectura and not client_uid:
                isbn = (self._item_get(item, ["isbn"]) or "").strip()
                domain = [
                    ("alumne_id", "=", alumne.id),
                    ("classe_id", "=", class_id),
                ]
                if isbn:
                    domain.append(("llibre_id.isbn", "=", isbn))
                else:
                    domain.append(("llibre_id", "=", llibre.id))
                lectura = Lectura.search(domain, limit=1)

            evidencia_text = self._item_get(item, ["evidencia", "evidenciaText", "evidencia_text"])
            evidence_url = self._item_get(item, ["evidencia_url"])
            if evidence_url and not evidence_upload_enabled:
                return self._error(
                    "evidence_upload_disabled",
                    "La càrrega d'evidències està desactivada fins que hi haja un magatzem privat segur.",
                    status=409,
                )

            vals = {
                "alumne_id": alumne.id,
                "classe_id": class_id,
                "llibre_id": llibre.id,
                "state": state,
                "date_start": self._item_get(item, ["dataInici", "data_inici", "date_start"]) or fields.Date.context_today(request.env.user),
                "date_end": self._item_get(item, ["dataFi", "data_fi", "date_end"]) or False,
                "valoracio": int(self._item_get(item, ["valoracio"], 0) or 0) or False,
                "ressenya": self._item_get(item, ["ressenya"]) or False,
                # Les càrregues/URL d'evidència queden desactivades fins que hi
                # haja un magatzem privat amb autorització per descàrrega.
                "evidencia_url": False,
                "evidencia_text": evidencia_text or False,
                # L'alumnat pot proposar una ressenya, però mai publicar-la ni
                # aprovar la seua pròpia lectura des d'este endpoint.
                "visible_publicament": False,
                "client_uid": client_uid or (lectura.client_uid if lectura else False),
            }

            if lectura:
                # Manté acceptacions ja validades per professorat.
                if lectura and lectura.alumne_id.id != alumne.id:
                    results.append(self._serialize_sync_lectura(
                        lectura,
                        warning="client_uid_already_used_by_other_student",
                    ))
                    continue

                if lectura.estat_validacio == "acceptada":
                    results.append(self._serialize_sync_lectura(
                        lectura,
                        warning="accepted_reading_locked",
                    ))
                    if delegated:
                        self._assistance_audit(
                            delegated, "reading_change_denied", result="denied",
                            target_model="joc.lector.lectura",
                            target_record_id=lectura.id,
                            summary_before="lectura acceptada",
                        )
                    continue
                if lectura.estat_validacio != "acceptada":
                    vals["estat_validacio"] = "pendent"
                before = "%s/%s" % (lectura.state, lectura.estat_validacio)
                lectura.write(vals)
                if delegated:
                    self._assistance_audit(
                        delegated, "reading_updated",
                        target_model="joc.lector.lectura",
                        target_record_id=lectura.id,
                        summary_before=before,
                        summary_after="%s/%s" % (lectura.state, lectura.estat_validacio),
                    )
            else:
                vals["estat_validacio"] = "pendent"
                lectura = Lectura.create(vals)
                if delegated:
                    self._assistance_audit(
                        delegated, "reading_created",
                        target_model="joc.lector.lectura",
                        target_record_id=lectura.id,
                        summary_after="%s/%s" % (lectura.state, lectura.estat_validacio),
                    )

            results.append(self._serialize_sync_lectura(lectura))
            if delegated and lectura:
                delegated_seen_ids.add(lectura.id)

        if delegated:
            removed = Lectura.search([
                ("alumne_id", "=", alumne.id),
                ("id", "not in", list(delegated_seen_ids)),
                ("estat_validacio", "!=", "acceptada"),
                ("state", "in", ["pending", "reading"]),
            ])
            for lectura in removed:
                self._assistance_audit(
                    delegated, "reading_draft_deleted",
                    target_model="joc.lector.lectura",
                    target_record_id=lectura.id,
                    summary_before="%s/%s" % (lectura.state, lectura.estat_validacio),
                )
            removed.with_context(skip_lectura_rewards=True).unlink()

        return self._json({"ok": True, "count": len(results), "lectures": results})

    @http.route("/joc_lector/api/alumne/passaport", type="http", auth="public", methods=["GET", "POST"], csrf=False, cors="*")
    def alumne_passaport(self, **kwargs):
        alumne, error = self._student_or_401()
        if error:
            return error

        lectures = request.env["joc.lector.lectura"].sudo().search([
            ("alumne_id", "=", alumne.id),
        ], order="date_start desc, id desc")

        passaport = request.env["joc.lector.passaport"].sudo().search([
            ("alumne_id", "=", alumne.id),
        ], limit=1)

        return self._json({
            "ok": True,
            "alumne_id": alumne.id,
            "passaport": {
                "punts": passaport.punts if passaport else 0,
                "nivell": passaport.nivell if passaport else 1,
                "llibres_llegits": passaport.llibres_llegits if passaport else 0,
            },
            "lectures": [self._serialize_lectura(lectura) for lectura in lectures],
        })

    @http.route("/joc_lector/api/alumne/importar_passaport", type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def alumne_importar_passaport(self, **kwargs):
        alumne, error = self._student_or_401()
        if error:
            return error

        codi_importacio = (
            self._param("codi_importacio")
            or self._param("import_code")
            or self._param("codi")
            or self._param("codi_alumne")
            or ""
        ).strip().upper()
        if not codi_importacio:
            return self._error("missing_import_code", "Cal indicar el codi d'importació.", status=400)

        Alumne = request.env["joc.lector.alumne"].sudo().with_context(active_test=False)
        origen = Alumne.search([("codi_alumne", "=", codi_importacio)], limit=1)
        if not origen:
            return self._error("import_code_not_found", "No s'ha trobat cap passaport amb este codi.", status=404)
        if origen.id == alumne.id:
            return self._error("same_student", "Este codi ja correspon al passaport actual.", status=409)
        if origen.passaport_exported_to_id and not origen.active:
            return self._error(
                "passport_already_exported",
                "Este passaport ja s'ha exportat a l'usuari %s."
                % origen.passaport_exported_to_id.codi_alumne,
                status=410,
            )

        Lectura = request.env["joc.lector.lectura"].sudo()
        lectures_origen = Lectura.search([("alumne_id", "=", origen.id)], order="date_start asc, id asc")
        current_class = alumne.current_classe_id
        preview = self._as_bool(
            self._param_raw("preview", self._param_raw("dry_run", self._param_raw("dryRun", False))),
            False,
        )
        source_matricula_count = request.env["joc.lector.matricula"].sudo().search_count([
            ("alumne_id", "=", origen.id),
            ("state", "=", "active"),
        ])

        if preview:
            return self._json({
                "ok": True,
                "preview": True,
                "source_student_id": origen.id,
                "source_code": origen.codi_alumne,
                "target_student_id": alumne.id,
                "target_code": alumne.codi_alumne,
                "lectures_to_transfer": len(lectures_origen),
                "active_enrolments_to_close": source_matricula_count,
                "will_deactivate_source": True,
                "message": "En confirmar, les lectures passaran a este passaport i el codi anterior quedarà exportat i sense accés.",
            })

        note = "Passaport exportat a %s el %s." % (alumne.codi_alumne, fields.Datetime.now())
        if lectures_origen:
            for lectura in lectures_origen:
                notes = (lectura.notes or "").strip()
                vals = {
                    "alumne_id": alumne.id,
                    "classe_id": current_class.id if current_class else lectura.classe_id.id,
                }
                vals["notes"] = "%s\n\n%s" % (notes, note) if notes else note
                lectura.with_context(skip_lectura_rewards=True).write(vals)

        request.env["joc.lector.ressenya"].sudo().search([
            ("alumne_id", "=", origen.id),
        ]).write({
            "alumne_id": alumne.id,
            "classe_id": current_class.id if current_class else False,
        })

        Moviment = request.env["joc.lector.punts.moviment"].sudo()
        Moviment.search([
            ("alumne_id", "=", origen.id),
        ]).write({
            "alumne_id": alumne.id,
            "classe_id": current_class.id if current_class else False,
            "centre_id": current_class.centre_id.id if current_class and current_class.centre_id else False,
        })

        for lectura in lectures_origen.filtered(lambda item: item.estat_validacio == "acceptada"):
            if not lectura.punts_generats and lectura.punts_obtinguts:
                lectura.with_context(skip_lectura_rewards=True).write({
                    "punts_generats": lectura.punts_obtinguts,
                })
            Moviment.create_from_lectura(lectura)

        request.env["joc.lector.matricula"].sudo().search([
            ("alumne_id", "=", origen.id),
            ("state", "=", "active"),
        ]).write({
            "state": "closed",
            "date_end": fields.Date.context_today(request.env.user),
        })

        request.env["joc.lector.auth.token"].sudo().search([
            ("alumne_id", "=", origen.id),
            ("active", "=", True),
        ]).write({"active": False})

        request.env["joc.lector.recovery.code"].sudo().search([
            ("alumne_id", "=", origen.id),
            ("active", "=", True),
        ]).write({"active": False})

        request.env["joc.lector.passaport"].sudo().search([
            ("alumne_id", "=", origen.id),
        ]).write({
            "notes": note,
        })

        origen.write({
            "active": False,
            "passaport_exported_to_id": alumne.id,
            "passaport_exported_at": fields.Datetime.now(),
            "passaport_export_reason": note,
        })

        Moviment._refresh_passaport(alumne)

        passaport = request.env["joc.lector.passaport"].sudo().search([
            ("alumne_id", "=", alumne.id),
        ], limit=1)

        return self._json({
            "ok": True,
            "preview": False,
            "imported_count": len(lectures_origen),
            "transferred_count": len(lectures_origen),
            "source_student_id": origen.id,
            "source_code": origen.codi_alumne,
            "source_deactivated": True,
            "source_active_enrolments_closed": source_matricula_count,
            "passaport": {
                "punts": passaport.punts if passaport else 0,
                "nivell": passaport.nivell if passaport else 1,
                "llibres_llegits": passaport.llibres_llegits if passaport else 0,
            },
            "lectures": [self._serialize_lectura(lectura) for lectura in lectures_origen],
            "message": "Passaport importat. El codi anterior queda exportat i ja no dona accés.",
        })

    def _serialize_book_catalog(self, llibre):
        tags = [value for value in [self._text_or_none(llibre.categoria)] if value]
        total_ressenyes = llibre.ressenya_count or 0
        suma_valoracions = int(round((llibre.valoracio_mitjana or 0.0) * total_ressenyes))
        owner = llibre.owner_professor_id
        owner_email = self._text_or_none(owner.user_id.email or owner.user_id.login) if owner else None
        return {
            "id": llibre.id,
            "titol": llibre.name,
            "name": llibre.name,
            "llibreId": llibre.id,
            "llibre_id": llibre.id,
            "cataleg_id": llibre.id,
            "autor": self._text_or_none(llibre.autor),
            "isbn": self._text_or_none(llibre.isbn),
            "editorial": self._text_or_none(llibre.editorial),
            "pagines": llibre.pagines or 0,
            "pages": llibre.pagines or 0,
            "any": llibre.any_publicacio,
            "any_publicacio": llibre.any_publicacio,
            "anyPublicacio": llibre.any_publicacio,
            "idioma": self._text_or_none(llibre.idioma),
            "nivell_recomanat": self._text_or_none(llibre.nivell_recomanat),
            "categoria": self._text_or_none(llibre.categoria),
            "etiquetes": tags,
            "tags": tags,
            "edat_recomanada": self._text_or_none(llibre.edat_recomanada),
            "resum": self._text_or_none(llibre.resum),
            "sinopsi": self._text_or_none(llibre.resum),
            "portada_url": self._text_or_none(llibre.portada_url),
            "portadaUrl": self._text_or_none(llibre.portada_url),
            "lectura_count": llibre.lectura_count,
            "totalLecturesAcceptades": llibre.lectura_count,
            "ressenya_count": llibre.ressenya_count,
            "totalRessenyes": total_ressenyes,
            "sumaValoracions": suma_valoracions,
            "valoracio_mitjana": llibre.valoracio_mitjana,
            "actiu": llibre.active,
            "active": llibre.active,
            "seguimentActiu": False,
            "pendentRevisio": False,
            "creatPer": owner_email,
            "owner_professor_id": owner.id or None,
            "ownerProfessorId": owner.id or None,
            "ownerProfessorName": self._text_or_none(owner.name) if owner else None,
            "origin_classe_id": llibre.origin_classe_id.id or None,
            "originClasseId": llibre.origin_classe_id.id or None,
            "dataCreacio": llibre.create_date,
            "created_at": llibre.create_date,
            "dataActualitzacio": llibre.write_date or llibre.create_date,
            "updated_at": llibre.write_date or llibre.create_date,
        }

    def _ids_from_value(self, value):
        if value in (None, False, ""):
            return []
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except Exception:
                value = [part.strip() for part in value.split(",") if part.strip()]
        if not isinstance(value, list):
            value = [value]

        ids = []
        for item in value:
            if isinstance(item, dict):
                item = item.get("id") or item.get("llibre_id") or item.get("llibreId")
            try:
                item_id = int(item)
            except Exception:
                continue
            if item_id > 0 and item_id not in ids:
                ids.append(item_id)
        return ids

    def _serialize_repte_lectura_summary(self, lectura, compatible=True):
        return {
            "id": lectura.id,
            "title": lectura.llibre_id.name,
            "author": self._text_or_none(lectura.llibre_id.autor),
            "book_id": lectura.llibre_id.id,
            "validation_status": lectura.estat_validacio,
            "reading_status": lectura.state,
            "language": self._text_or_none(lectura.llibre_id.idioma),
            "compatible": compatible,
            "linked_cell_id": lectura.repte_casella_id.id or None,
            "linked_elsewhere": bool(lectura.repte_casella_id),
            "validation_date": lectura.data_validacio,
        }

    def _serialize_repte_casella(self, casella, participacio=None, index=0, columns=1):
        completed = bool(participacio and casella in participacio.bingo_casella_ids)
        title, author = self._repte_cell_display(casella)
        alumne = participacio.alumne_id if participacio else False
        readings = request.env["joc.lector.lectura"].sudo().browse()
        if alumne:
            readings = request.env["joc.lector.lectura"].sudo().search([
                ("alumne_id", "=", alumne.id),
                ("active", "=", True),
                ("estat_validacio", "!=", "no_acceptada"),
            ], order="id desc")
        available = readings.filtered(
            lambda lectura: not lectura.repte_casella_id or lectura.repte_casella_id == casella
        )
        compatible = available.filtered(lambda lectura: casella.matches_lectura(lectura))
        linked = readings.filtered(
            lambda lectura: lectura.repte_casella_id == casella
        )[:1]
        candidate = linked or compatible[:1]
        validation = candidate.estat_validacio if candidate else False
        if completed:
            status = "completed"
            reason = "Lectura compatible revisada i acceptada."
        elif validation == "pendent":
            status = "in_review"
            reason = "Hi ha una lectura compatible pendent de revisió."
        elif validation == "cal_completar":
            status = "needs_changes"
            reason = "Cal ampliar o corregir la lectura compatible."
        elif validation == "no_acceptada":
            status = "rejected"
            reason = "La lectura compatible no ha sigut acceptada."
        else:
            status = "pending"
            reason = "Encara no hi ha cap lectura compatible vinculada."
        book = casella.llibre_ids[:1]
        return {
            "id": casella.id,
            "name": casella.name,
            "nom": casella.name,
            "sequence": casella.sequence,
            "order": index + 1,
            "row": (index // max(columns, 1)) + 1,
            "column": (index % max(columns, 1)) + 1,
            "title": title,
            "instruction": title,
            "descripcio": self._text_or_none(casella.descripcio),
            "condition_type": casella.condition_type,
            "condition_value": self._text_or_none(casella.condition_value),
            "book_id": book.id or None,
            "book": self._serialize_book_catalog(book) if book else None,
            "author": author or (self._text_or_none(casella.condition_value) if casella.condition_type == "author" else None),
            "genre": self._text_or_none(casella.condition_value) if casella.condition_type == "genre" else None,
            "language": self._text_or_none(casella.condition_value) if casella.condition_type == "language" else None,
            "min_pages": int(casella.condition_value) if casella.condition_type == "min_pages" and str(casella.condition_value or "").isdigit() else None,
            "recommendation_type": self._text_or_none(casella.condition_value) if casella.condition_type == "recommendation" else None,
            "custom_condition": self._text_or_none(casella.condition_value) if casella.condition_type == "free" else None,
            "required": casella.required,
            "status": status,
            "status_reason": reason,
            "completed": completed,
            "completada": completed,
            "linked_reading": self._serialize_repte_lectura_summary(linked) if linked else None,
            "completion_date": linked.data_validacio if completed and linked else None,
            "compatible_readings": [
                self._serialize_repte_lectura_summary(lectura)
                for lectura in compatible
            ],
            "reading_candidates": [
                self._serialize_repte_lectura_summary(
                    lectura, compatible=lectura in compatible
                )
                for lectura in readings
            ],
            "llibre_ids": casella.llibre_ids.ids,
            "llibres": [self._serialize_book_catalog(llibre) for llibre in casella.llibre_ids],
        }

    def _serialize_repte(self, repte, alumne=None):
        participacio = False
        if alumne:
            participacio = request.env["joc.lector.repte.participacio"].sudo().search([
                ("repte_id", "=", repte.id),
                ("alumne_id", "=", alumne.id),
            ], limit=1)

        data = {
            "id": repte.id,
            "name": repte.name,
            "nom": repte.name,
            "descripcio": self._text_or_none(repte.descripcio),
            "tipus": repte.scoring_type,
            "centre_id": repte.centre_id.id or None,
            "classe_id": repte.classe_id.id or None,
            "curs_academic": self._text_or_none(repte.curs_academic),
            "data_inici": repte.data_inici,
            "data_fi": repte.data_fi,
            "punts": repte.punts,
            "points_per_item": repte.points_per_item,
            "completion_bonus": repte.completion_bonus,
            "calculated_max_points": repte.calculated_max_points,
            "scoring_rule_version": self._text_or_none(repte.scoring_rule_version),
            "required_readings": repte.scoring_objective,
            "reading_points_per_item": 2,
            "challenge_points_per_item": repte.points_per_item,
            "maximum_challenge_bonus": repte.calculated_max_points,
            "maximum_base_reading_points": repte.scoring_objective * 2,
            "maximum_total_points": (
                repte.calculated_max_points + repte.scoring_objective * 2
            ),
            "readings_per_category": repte.readings_per_category,
            "etiquetes": json.loads(repte.collection_categories_json or "[]"),
            "public": repte.public,
            "active": repte.active,
            "status": repte.status,
            "published_at": repte.published_at,
            "finished_at": repte.finished_at,
            "participation_count": len(repte.participacio_ids),
            "objectiu": repte.scoring_objective,
            "bingo_rows": repte.bingo_rows,
            "bingo_columns": repte.bingo_columns,
            "bingo_cell_count": len(repte.bingo_casella_ids),
            "bingo_line_enabled": repte.bingo_line_enabled,
            "bingo_line_points": repte.bingo_line_points,
            "bingo_line_award_mode": repte.bingo_line_award_mode,
            "bingo_line_scope": repte.bingo_line_scope,
            "bingo_full_enabled": repte.bingo_full_enabled,
            "bingo_full_points": repte.bingo_full_points,
            "bingo_full_award_mode": repte.bingo_full_award_mode,
            "bingo_full_scope": repte.bingo_full_scope,
            "bingo_line_rows": repte.bingo_line_rows,
            "bingo_line_columns": repte.bingo_line_columns,
            "bingo_line_diagonals": repte.bingo_line_diagonals,
            "reward_policy": repte.reward_policy,
            "reward_tariff_id": repte.reward_tariff_id.id or None,
            "reward_tariff_version": self._text_or_none(repte.reward_tariff_version),
            "reward_calculated_at": repte.reward_calculated_at,
            "llibre_ids": repte.llibre_ids.ids,
            "llibres": [self._serialize_book_catalog(llibre) for llibre in repte.llibre_ids],
            "bingo_caselles": [
                self._serialize_repte_casella(
                    casella,
                    participacio=participacio,
                    index=index,
                    columns=repte.bingo_columns,
                )
                for index, casella in enumerate(repte.bingo_casella_ids)
            ],
        }
        if repte.scoring_type != "colleccio":
            data.pop("readings_per_category", None)
            data.pop("etiquetes", None)
        if repte.scoring_type != "bingo":
            for field_name in (
                "bingo_rows", "bingo_columns", "bingo_cell_count",
                "bingo_line_enabled", "bingo_line_points",
                "bingo_line_award_mode", "bingo_line_scope",
                "bingo_full_enabled", "bingo_full_points",
                "bingo_full_award_mode", "bingo_full_scope",
                "bingo_line_rows", "bingo_line_columns",
                "bingo_line_diagonals", "bingo_caselles",
            ):
                data.pop(field_name, None)
        if participacio:
            data.update({
                "participacio_id": participacio.id,
                "progres": participacio.progres,
                "completat": participacio.completat,
                "validat": participacio.validat,
                "punts_generats": participacio.punts_generats,
                "lectura_ids": participacio.lectura_ids.ids,
            })
        else:
            data.update({
                "participacio_id": None,
                "progres": 0.0,
                "completat": False,
                "validat": False,
                "punts_generats": 0,
                "lectura_ids": [],
            })
        return data

    def _repte_scope_for_professor(self, profile):
        classes = self._professor_classes(profile)
        return [
            ("active", "in", [True, False]),
            "|",
            ("classe_id", "in", classes.ids or [0]),
            ("centre_id", "=", profile.centre_id.id),
        ]

    def _book_delete_allowed_for_professor(self, llibre, profile):
        if not llibre or not profile:
            return False

        if profile.rol in ("admin_sistema", "admin_centre"):
            return True

        if llibre.owner_professor_id and llibre.owner_professor_id == profile:
            return True

        classes = self._professor_classes(profile)
        if llibre.origin_classe_id and llibre.origin_classe_id in classes:
            return True

        return bool(request.env["joc.lector.lectura"].sudo().search_count([
            ("llibre_id", "=", llibre.id),
            ("classe_id", "in", classes.ids or [0]),
        ]))

    def _book_proposal_recipient(self, llibre, profile):
        owner = llibre.owner_professor_id
        if owner:
            email = self._text_or_none(owner.user_id.email or owner.user_id.login)
            if email:
                return email

        centre = llibre.origin_classe_id.centre_id or profile.centre_id
        return self._text_or_none(centre.tic_email or centre.email_oficial)

    def _send_book_delete_proposal_email(self, llibre, profile, reason):
        email_to = self._book_proposal_recipient(llibre, profile)
        if not email_to:
            return False

        professor_email = self._text_or_none(profile.user_id.email or profile.user_id.login) or ""
        owner = llibre.owner_professor_id
        owner_name = self._text_or_none(owner.name) if owner else "responsable del catàleg"
        reason_html = html.escape(reason or "Sense motiu indicat.")
        body = """
            <p>Hola,</p>
            <p><strong>%s</strong> proposa retirar del catàleg el llibre <strong>%s</strong>.</p>
            <p><strong>Motiu:</strong><br/>%s</p>
            <p>Professor/a sol·licitant: %s (%s)</p>
            <p>Destinatari/ària responsable: %s</p>
            <p>Entra al panell de Joc Lector per revisar la fitxa abans d'arxivar-la o mantindre-la activa.</p>
        """ % (
            html.escape(profile.name or ""),
            html.escape(llibre.name or ""),
            reason_html,
            html.escape(profile.name or ""),
            html.escape(professor_email),
            html.escape(owner_name),
        )

        mail = request.env["mail.mail"].sudo().create({
            "subject": "Proposta d'eliminació de llibre: %s" % (llibre.name or ""),
            "body_html": body,
            "email_from": JOC_LECTOR_EMAIL_FROM,
            "email_to": email_to,
            "auto_delete": True,
        })
        mail.sudo().send()
        return True

    @http.route([
        "/joc_lector/api/professor/llibre/guardar",
        "/joc_lector/api/professor/cataleg/guardar",
    ], type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def professor_llibre_guardar(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error

        Llibre = request.env["joc.lector.llibre"].sudo()
        llibre_id = self._param("id") or self._param("llibre_id") or self._param("llibreId")
        title = self._text_or_none(self._param("titol") or self._param("name") or self._param("title"))
        item = dict(self._payload() or {})
        vals = self._book_vals_from_item(item)
        active_raw = self._param_raw("active", self._param_raw("actiu", None))
        if active_raw is not None:
            vals["active"] = self._as_bool(active_raw, True)

        if title:
            vals["name"] = title

        if not vals.get("name") and not llibre_id:
            return self._error("missing_book_title", "Cal indicar el títol del llibre.")

        llibre = False
        if llibre_id:
            try:
                llibre = Llibre.search([("id", "=", int(llibre_id))], limit=1)
            except Exception:
                llibre = False
            if not llibre:
                return self._error("book_not_found", "No s'ha trobat el llibre.", status=404)
            llibre.write(vals)
        else:
            isbn = vals.get("isbn")
            if isbn:
                llibre = Llibre.search([("isbn", "=", isbn)], limit=1)
            if not llibre and vals.get("name"):
                llibre = Llibre.search([("name", "=", vals["name"])], limit=1)
            if llibre:
                llibre.write(vals)
            else:
                vals.setdefault("active", True)
                vals.setdefault("owner_professor_id", profile.id)
                llibre = Llibre.create(vals)

        return self._json({
            "ok": True,
            "llibre": self._serialize_book_catalog(llibre),
        })

    @http.route([
        "/joc_lector/api/professor/llibre/eliminar",
        "/joc_lector/api/professor/cataleg/eliminar",
    ], type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def professor_llibre_eliminar(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error

        llibre_id = self._param("id") or self._param("llibre_id") or self._param("llibreId")
        try:
            llibre_id = int(llibre_id)
        except Exception:
            return self._error("missing_book_id", "Cal indicar el llibre a eliminar.", status=400)

        llibre = request.env["joc.lector.llibre"].sudo().search([("id", "=", llibre_id)], limit=1)
        if not llibre:
            return self._error("book_not_found", "No s'ha trobat el llibre.", status=404)

        if not self._book_delete_allowed_for_professor(llibre, profile):
            return self._error(
                "book_delete_forbidden",
                "No pots eliminar este llibre perquè pertany a un altre professor. Pots enviar-li una proposta d'eliminació.",
                status=403,
            )

        llibre.write({"active": False})
        return self._json({
            "ok": True,
            "deleted": True,
            "archived": True,
            "message": "Llibre retirat del catàleg.",
        })

    @http.route([
        "/joc_lector/api/professor/llibre/proposar_eliminar",
        "/joc_lector/api/professor/cataleg/proposar_eliminar",
    ], type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def professor_llibre_proposar_eliminar(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error

        llibre_id = self._param("id") or self._param("llibre_id") or self._param("llibreId")
        try:
            llibre_id = int(llibre_id)
        except Exception:
            return self._error("missing_book_id", "Cal indicar el llibre.", status=400)

        llibre = request.env["joc.lector.llibre"].sudo().search([("id", "=", llibre_id)], limit=1)
        if not llibre:
            return self._error("book_not_found", "No s'ha trobat el llibre.", status=404)

        reason = self._text_or_none(self._param("motiu") or self._param("reason") or self._param("message")) or ""
        sent = self._send_book_delete_proposal_email(llibre, profile, reason)
        if not sent:
            return self._error(
                "missing_recipient",
                "No s'ha trobat cap email responsable per enviar la proposta.",
                status=400,
            )

        return self._json({
            "ok": True,
            "sent": True,
            "message": "S'ha enviat la proposta d'eliminació al responsable del llibre.",
        })

    @http.route("/joc_lector/api/cataleg", type="http", auth="public", methods=["GET", "POST"], csrf=False, cors="*")
    def cataleg(self, **kwargs):
        llibres = request.env["joc.lector.llibre"].sudo().search([
            ("active", "=", True),
        ], order="name asc", limit=500)

        data = [self._serialize_book_catalog(llibre) for llibre in llibres]

        return self._json({
            "ok": True,
            "count": len(data),
            "total": len(data),
            "cataleg": data,
            "llibres": data,
            "books": data,
        })

    @http.route([
        "/lectures/api/books/lookup",
        "/joc_lector/api/professor/llibres/lookup",
        "/joc_lector/api/professor/books/lookup",
    ], type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def professor_books_lookup(self, **kwargs):
        _profile, error = self._professor_profile_or_403()
        if error:
            return error

        result = lookup_books(
            isbn=self._text_or_none(self._param("isbn")),
            title=self._text_or_none(self._param("title") or self._param("titol")),
            author=self._text_or_none(self._param("author") or self._param("autor")),
            q=self._text_or_none(self._param("q") or self._param("query")),
            max_results=int(self._param("max") or self._param("limit") or 5),
        )
        return self._json(result)

    @http.route([
        "/joc_lector/api/books/lookup",
        "/joc_lector/api/llibres/lookup",
    ], type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def public_books_lookup(self, **kwargs):
        result = lookup_books(
            isbn=self._text_or_none(self._param("isbn")),
            title=self._text_or_none(self._param("title") or self._param("titol")),
            author=self._text_or_none(self._param("author") or self._param("autor")),
            q=self._text_or_none(self._param("q") or self._param("query")),
            max_results=int(self._param("max") or self._param("limit") or 5),
        )
        return self._json(result)

    @http.route("/joc_lector/api/professor/reptes", type="http", auth="public", methods=["GET", "POST"], csrf=False, cors="*")
    def professor_reptes(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error

        Reptes = request.env["joc.lector.repte"].sudo()
        reptes = Reptes.search(self._repte_scope_for_professor(profile), order="data_inici desc, id desc", limit=500)
        return self._json({
            "ok": True,
            "count": len(reptes),
            "reptes": [self._serialize_repte(repte) for repte in reptes],
        })

    @http.route("/joc_lector/api/professor/repte/guardar", type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def professor_repte_guardar(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error

        body = self._payload()
        Reptes = request.env["joc.lector.repte"].sudo()
        Llibre = request.env["joc.lector.llibre"].sudo()

        repte_id = self._param("id") or self._param("repte_id") or self._param("repteId")
        name = self._text_or_none(self._param("name") or self._param("nom") or self._param("title") or self._param("titol"))
        scoring_type = (self._param("tipus") or self._param("type") or "llibres").strip()
        if scoring_type in ("individual", "classe", "centre", "global"):
            scoring_type = "llibres"
        classe_id = self._param("classe_id") or self._param("classeId")
        class_code = self._param("codi_classe") or self._param("class_code")
        llibre_ids = self._ids_from_value(
            self._param_raw("llibre_ids")
            or self._param_raw("llibreIds")
            or self._param_raw("llibres")
        )
        caselles_raw = (
            self._param_raw("bingo_caselles")
            or self._param_raw("bingoCaselles")
            or self._param_raw("caselles")
            or []
        )
        if isinstance(caselles_raw, str):
            try:
                caselles_raw = json.loads(caselles_raw)
            except Exception:
                caselles_raw = []
        if not isinstance(caselles_raw, list):
            caselles_raw = []

        if caselles_raw:
            scoring_type = "bingo"
        allowed_scoring_types = (
            "llibres", "pagines", "ressenyes", "periode", "colleccio",
            "lectures_concretes", "atrapa_bandera", "enigma", "bingo",
            "personalitzat",
        )
        if scoring_type not in allowed_scoring_types:
            return self._error("invalid_challenge_type", "El tipus de repte no és vàlid.")
        if not name and not repte_id:
            return self._error("missing_challenge_name", "Cal indicar el nom del repte.")

        classe = False
        if classe_id:
            try:
                classe = request.env["joc.lector.classe"].sudo().browse(int(classe_id)).exists()
            except Exception:
                classe = False
            if not classe:
                return self._error("class_not_found", "La classe no existeix.", status=404)
            if not self._professor_can_access_class(profile, classe):
                return self._error("forbidden", "La classe no pertany al professorat.", status=403)
        elif class_code:
            classe = request.env["joc.lector.classe"].sudo().search([
                ("access_code", "=", class_code),
            ], limit=1)
            if not classe:
                return self._error("class_not_found", "La classe no existeix.", status=404)
            if not self._professor_can_access_class(profile, classe):
                return self._error("forbidden", "La classe no pertany al professorat.", status=403)

        valid_books = Llibre.search([("id", "in", llibre_ids), ("active", "=", True)])
        if len(valid_books) != len(llibre_ids):
            return self._error("book_not_found", "Algun llibre del repte no existeix o no està actiu.", status=404)

        categories_raw = self._param_raw("etiquetes") or self._param_raw("categories") or []
        if isinstance(categories_raw, str):
            categories_raw = categories_raw.split(",")
        categories = []
        category_keys = set()
        for value in categories_raw if isinstance(categories_raw, list) else []:
            category = " ".join(str(value).strip().split())
            key = category.casefold()
            if category and key not in category_keys:
                category_keys.add(key)
                categories.append(category)
        readings_per_category = self._int_from_item(
            body, ["readings_per_category", "lectures_per_categoria"], default=1
        )
        if scoring_type == "colleccio":
            if not categories:
                return self._error("collection_categories_required", "Cal indicar almenys una categoria vàlida.")
            if readings_per_category not in (1, 2, 3):
                return self._error(
                    "invalid_readings_per_category",
                    "Les lectures necessàries per categoria han d'estar entre 1 i 3.",
                )

        scoring_objective = (
            len(categories) * readings_per_category
            if scoring_type == "colleccio"
            else max(1, self._int_from_item(body, ["objectiu", "target"], default=1))
        )
        vals = {
            "tipus": "bingo" if scoring_type == "bingo" else "individual",
            "scoring_type": scoring_type,
            "scoring_objective": scoring_objective,
            "collection_categories_json": json.dumps(categories, ensure_ascii=False),
            "readings_per_category": readings_per_category,
            "centre_id": (classe.centre_id.id if classe else profile.centre_id.id) or False,
            "classe_id": classe.id if classe else False,
            "llibre_ids": [(6, 0, valid_books.ids)],
        }
        bingo_fields = {
            "bingo_rows": ("bingo_rows", 1),
            "bingo_columns": ("bingo_columns", 1),
        }
        for field_name, (param, default) in bingo_fields.items():
            if self._has_param(param):
                vals[field_name] = self._int_from_item(body, [param], default=default)
        for field_name in (
            "bingo_line_enabled", "bingo_full_enabled", "bingo_line_rows",
            "bingo_line_columns", "bingo_line_diagonals",
        ):
            if self._has_param(field_name):
                vals[field_name] = self._as_bool(self._param_raw(field_name), False)
        for field_name in (
            "bingo_line_award_mode", "bingo_full_award_mode",
            "bingo_line_scope", "bingo_full_scope",
        ):
            if self._has_param(field_name):
                vals[field_name] = self._param(field_name)
        if name:
            vals["name"] = name
        if self._has_param("descripcio") or self._has_param("description"):
            vals["descripcio"] = self._param("descripcio") or self._param("description") or False
        if self._has_param("data_inici") or self._has_param("dataInici"):
            vals["data_inici"] = self._param("data_inici") or self._param("dataInici") or fields.Date.context_today(request.env.user)
        if self._has_param("data_fi") or self._has_param("dataFi"):
            vals["data_fi"] = self._param("data_fi") or self._param("dataFi") or False
        if self._has_param("public"):
            vals["public"] = self._as_bool(self._param_raw("public"), False)
        if self._has_param("active") or self._has_param("actiu"):
            vals["active"] = self._as_bool(self._param_raw("active", self._param_raw("actiu")), True)
        requested_status = self._param("status") or self._param("estat")
        if requested_status:
            if requested_status not in ("draft", "published", "hidden", "finished"):
                return self._error("invalid_challenge_status", "L'estat del repte no és vàlid.")
            vals["status"] = requested_status

        if scoring_type == "bingo" and (
            caselles_raw
            or self._has_param("bingo_caselles")
            or self._has_param("bingoCaselles")
            or self._has_param("caselles")
        ):
            rows = vals.get("bingo_rows", 1)
            columns = vals.get("bingo_columns", 1)
            if len(caselles_raw) != rows * columns:
                return self._error(
                    "invalid_bingo_cell_count",
                    "El nombre de caselles no coincidix amb les files i columnes.",
                    status=409,
                )

        repte = False
        if repte_id:
            try:
                repte = Reptes.search([("id", "=", int(repte_id))], limit=1)
            except Exception:
                repte = False
            if not repte:
                return self._error("challenge_not_found", "No s'ha trobat el repte.", status=404)
            if repte not in Reptes.search(self._repte_scope_for_professor(profile)):
                return self._error("forbidden", "El repte no pertany al professorat.", status=403)
            protected_bingo_fields = (
                "bingo_rows", "bingo_columns", "bingo_line_enabled",
                "bingo_full_enabled", "bingo_line_award_mode",
                "bingo_full_award_mode", "bingo_line_scope", "bingo_full_scope",
                "bingo_caselles", "bingoCaselles", "caselles",
            )
            if (
                repte.tipus == "bingo"
                and repte.status == "published"
                and repte.reward_policy == "official"
                and requested_status not in ("hidden", "finished")
                and any(self._has_param(field) for field in protected_bingo_fields)
            ):
                return self._error(
                    "published_bingo_rules_locked",
                    "Les regles i la tarifa d'un bingo publicat estan bloquejades. Oculta'l sense participació o crea una còpia.",
                    status=409,
                )
            repte.write(vals)
        else:
            vals.setdefault("name", name)
            vals.setdefault("data_inici", fields.Date.context_today(request.env.user))
            vals.setdefault("status", "draft")
            repte = Reptes.create(vals)

        if caselles_raw or self._has_param("bingo_caselles") or self._has_param("bingoCaselles") or self._has_param("caselles"):
            if repte.participacio_ids:
                return self._error(
                    "challenge_cells_have_progress",
                    "Este repte ja té progrés de l'alumnat. Les caselles no es poden substituir ni eliminar sense una política explícita de conservació.",
                    status=409,
                )
            commands = [(5, 0, 0)]
            for index, item in enumerate(caselles_raw, start=1):
                if not isinstance(item, dict):
                    continue
                cell_name = self._text_or_none(item.get("name") or item.get("nom") or item.get("title")) or "Casella %s" % index
                condition_type = item.get("condition_type") or "free"
                condition_value = self._text_or_none(item.get("condition_value"))
                allowed_types = {
                    "book", "genre", "author", "language", "min_pages",
                    "comic", "poetry", "recommendation", "free",
                }
                if condition_type not in allowed_types:
                    return self._error("invalid_bingo_condition", "El tipus de condició de la casella %s no és vàlid." % index)
                raw_book_ids = item.get("llibre_ids") or item.get("llibreIds") or item.get("llibres")
                # Un llibre seleccionat temporalment no pot quedar ocult en una
                # condició que ja no siga de llibre concret.
                cell_book_ids = self._ids_from_value(raw_book_ids) if condition_type == "book" else []
                cell_books = Llibre.search([("id", "in", cell_book_ids), ("active", "=", True)])
                if len(cell_books) != len(cell_book_ids):
                    return self._error("book_not_found", "Alguna casella del bingo referencia un llibre inexistent.", status=404)
                if condition_type == "book" and len(cell_books) != 1:
                    return self._error(
                        "bingo_book_required",
                        "La casella %s necessita exactament un llibre concret." % index,
                    )
                if condition_type in ("genre", "author", "language", "recommendation", "free") and not condition_value:
                    return self._error(
                        "bingo_condition_value_required",
                        "Falta configurar la condició de la casella %s." % index,
                    )
                if condition_type == "min_pages":
                    try:
                        valid_min_pages = int(condition_value or 0) > 0
                    except (TypeError, ValueError):
                        valid_min_pages = False
                    if not valid_min_pages:
                        return self._error(
                            "invalid_bingo_min_pages",
                            "El mínim de pàgines de la casella %s ha de ser un enter positiu." % index,
                        )
                commands.append((0, 0, {
                    "name": cell_name,
                    "sequence": int(item.get("sequence") or item.get("ordre") or index * 10),
                    "descripcio": item.get("descripcio") or item.get("description") or False,
                    "condition_type": condition_type,
                    "condition_value": condition_value or False,
                    "required": self._as_bool(item.get("required"), True),
                    "llibre_ids": [(6, 0, cell_books.ids)],
                }))
            repte.write({"bingo_casella_ids": commands})

        if not repte.participacio_ids or not repte.scoring_rule_version:
            repte._apply_central_scoring()

        if requested_status == "published":
            if not repte.llibre_ids and not repte.bingo_casella_ids:
                repte.write({"status": "draft"})
                return self._error(
                    "challenge_has_no_content",
                    "Cal afegir almenys un llibre o una casella abans de publicar.",
                    status=409,
                )
            if repte.tipus == "bingo":
                if not 2 <= repte.bingo_rows <= 6 or not 2 <= repte.bingo_columns <= 6:
                    repte.write({"status": "draft"})
                    return self._error("invalid_bingo_size", "La mida del bingo ha d'estar entre 2 × 2 i 6 × 6.", status=409)
                if len(repte.bingo_casella_ids) != repte.bingo_rows * repte.bingo_columns:
                    repte.write({"status": "draft"})
                    return self._error("invalid_bingo_cell_count", "El nombre de caselles no coincidix amb les files i columnes.", status=409)
                def _cell_configured(cell):
                    if not cell.required:
                        return True
                    if cell.condition_type == "book":
                        return len(cell.llibre_ids) == 1
                    if cell.condition_type in ("comic", "poetry"):
                        return True
                    if cell.condition_type == "min_pages":
                        try:
                            return int(cell.condition_value or 0) > 0
                        except (TypeError, ValueError):
                            return False
                    return bool((cell.condition_value or "").strip())

                unconfigured = repte.bingo_casella_ids.filtered(lambda c: not _cell_configured(c))
                if unconfigured:
                    repte.write({"status": "draft"})
                    return self._error("unconfigured_bingo_cells", "Hi ha caselles obligatòries sense configurar.", status=409)
                if repte.bingo_line_enabled and repte.bingo_line_points <= 0:
                    repte.write({"status": "draft"})
                    return self._error("invalid_line_prize", "El premi de línia ha de tindre més de zero punts.", status=409)
                if repte.bingo_full_enabled and repte.bingo_full_points <= 0:
                    repte.write({"status": "draft"})
                    return self._error("invalid_full_prize", "El premi de cartó complet ha de tindre més de zero punts.", status=409)
                for prefix in ("bingo_line", "bingo_full"):
                    if not repte[prefix + "_enabled"]:
                        continue
                    mode = repte[prefix + "_award_mode"]
                    scope = repte[prefix + "_scope"]
                    if mode not in ("all", "first"):
                        return self._error("invalid_prize_mode", "La modalitat del premi no és vàlida.", status=409)
                    if mode == "first" and scope not in ("class", "centre", "challenge"):
                        return self._error("invalid_prize_scope", "Cal seleccionar un àmbit vàlid.", status=409)
                    if mode == "first" and repte.classe_id and scope != "class":
                        return self._error(
                            "incompatible_prize_scope",
                            "Un repte publicat per a una classe només pot competir dins de cada classe.",
                            status=409,
                        )
            repte.write({
                "published_at": repte.published_at or fields.Datetime.now(),
                "finished_at": False,
            })
        elif requested_status == "finished":
            repte.write({"finished_at": fields.Datetime.now()})

        return self._json({
            "ok": True,
            "repte": self._serialize_repte(repte),
        })

    @http.route("/joc_lector/api/alumne/reptes", type="http", auth="public", methods=["GET", "POST"], csrf=False, cors="*")
    def alumne_reptes(self, **kwargs):
        alumne, error = self._student_or_401()
        if error:
            return error

        today = fields.Date.context_today(request.env.user)
        Repte = request.env["joc.lector.repte"].sudo()
        reptes = Repte.search([
            ("active", "=", True),
            ("status", "in", ["published", "finished"]),
            ("data_inici", "<=", today),
            "|",
            ("data_fi", "=", False),
            ("data_fi", ">=", today),
            "|",
            ("classe_id", "=", alumne.current_classe_id.id if alumne.current_classe_id else False),
            "|",
            ("classe_id", "=", False),
            ("centre_id", "=", alumne.current_classe_id.centre_id.id if alumne.current_classe_id else False),
        ], order="data_inici desc, id desc", limit=500)
        classe = alumne.current_classe_id
        centre = classe.centre_id if classe else False
        reptes = reptes.filtered(lambda repte: (
            (repte.classe_id and classe and repte.classe_id.id == classe.id)
            or (not repte.classe_id and (not repte.centre_id or (centre and repte.centre_id.id == centre.id)))
        ))

        return self._json({
            "ok": True,
            "count": len(reptes),
            "reptes": [self._serialize_repte(repte, alumne=alumne) for repte in reptes],
        })

    @http.route(
        "/joc_lector/api/alumne/repte/casella/vincular",
        type="http", auth="public", methods=["POST"], csrf=False, cors="*",
    )
    def alumne_repte_casella_vincular(self, **kwargs):
        alumne, error = self._student_or_401()
        if error:
            return error
        delegated = getattr(self, "_active_delegated_session", False)
        if delegated and delegated.mode != "student_assistance":
            return self._error("assistance_required", "La sessió no permet fer canvis.", status=403)
        try:
            repte_id = int(self._param("repte_id") or 0)
            casella_id = int(self._param("casella_id") or 0)
            lectura_id = int(self._param("lectura_id") or 0)
        except (TypeError, ValueError):
            return self._error("invalid_params", "Els identificadors no són vàlids.")

        repte = request.env["joc.lector.repte"].sudo().search([
            ("id", "=", repte_id), ("active", "=", True), ("status", "=", "published"),
        ], limit=1)
        casella = request.env["joc.lector.repte.casella"].sudo().search([
            ("id", "=", casella_id), ("repte_id", "=", repte.id),
        ], limit=1) if repte else False
        lectura = request.env["joc.lector.lectura"].sudo().search([
            ("id", "=", lectura_id), ("alumne_id", "=", alumne.id),
            ("active", "=", True), ("estat_validacio", "!=", "no_acceptada"),
        ], limit=1)
        if not repte or not casella or not lectura:
            return self._error("link_target_not_found", "No s'ha trobat la lectura o la casella.", status=404)
        if not casella.matches_lectura(lectura):
            return self._error("incompatible_reading", "La lectura no complix els criteris de la casella.", status=409)
        if lectura.repte_casella_id and lectura.repte_casella_id != casella:
            return self._error("reading_already_linked", "La lectura ja està vinculada a una altra casella.", status=409)

        Participacio = request.env["joc.lector.repte.participacio"].sudo()
        participacio = Participacio.search([
            ("repte_id", "=", repte.id), ("alumne_id", "=", alumne.id),
        ], limit=1)
        if not participacio:
            participacio = Participacio.create({
                "repte_id": repte.id,
                "alumne_id": alumne.id,
                "classe_id": lectura.classe_id.id or False,
                "centre_id": lectura.centre_id.id or False,
            })
        vals = {
            "repte_participacio_id": participacio.id,
            "repte_casella_id": casella.id,
        }
        if delegated:
            vals.update({
                "created_by_teacher": lectura.create_date == lectura.write_date,
                "assisted_by_teacher_id": delegated.professor_id.id,
            })
        lectura.with_context(skip_lectura_rewards=True).write(vals)
        if lectura.estat_validacio == "acceptada":
            participacio._apply_bingo_lectura(lectura)
        if delegated:
            self._assistance_audit(
                delegated, "reading_linked_to_challenge_cell",
                target_model="joc.lector.lectura", target_record_id=lectura.id,
                summary_after="repte:%s/casella:%s" % (repte.id, casella.id),
            )
        return self._json({
            "ok": True,
            "pending_validation": lectura.estat_validacio != "acceptada",
            "repte": self._serialize_repte(repte, alumne=alumne),
        })

    def _professor_repte_or_error(self, profile, repte_id):
        repte = request.env["joc.lector.repte"].sudo().browse(repte_id).exists()
        allowed = request.env["joc.lector.repte"].sudo().search(
            self._repte_scope_for_professor(profile)
        )
        if not repte:
            return None, self._error("challenge_not_found", "No s'ha trobat el repte.", status=404)
        if repte not in allowed:
            return None, self._error("forbidden", "El repte no pertany al professorat.", status=403)
        return repte, None

    @http.route(
        "/joc_lector/api/professor/repte/<int:repte_id>/pdf",
        type="http", auth="public", methods=["GET"], csrf=False,
    )
    def professor_repte_pdf(self, repte_id, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error
        repte, error = self._professor_repte_or_error(profile, repte_id)
        if error:
            return error
        individual = self._as_bool(self._param_raw("individual"), False)
        pdf = self._render_labels_pdf(
            self._repte_print_html(repte, individual=individual),
            landscape=True,
        )
        if not pdf:
            return self._error("pdf_generation_failed", "No s'ha pogut generar el PDF.", status=500)
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", repte.name or "").strip("_").lower()
        response = Response(pdf, status=200, content_type="application/pdf")
        response.headers["Content-Disposition"] = (
            'attachment; filename="repte_lector_%s.pdf"' % (slug or repte.id)
        )
        response.headers["Cache-Control"] = "private, no-store"
        return response

    @http.route(
        "/joc_lector/api/professor/repte/<int:repte_id>/email",
        type="http", auth="public", methods=["POST"], csrf=False, cors="*",
    )
    def professor_repte_email(self, repte_id, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error
        repte, error = self._professor_repte_or_error(profile, repte_id)
        if error:
            return error
        email_to = (self._param("email") or "").strip()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email_to):
            return self._error("invalid_email", "L'adreça de correu no és vàlida.")
        pdf = self._render_labels_pdf(
            self._repte_print_html(repte, individual=True),
            landscape=True,
        )
        if not pdf:
            return self._error("pdf_generation_failed", "No s'ha pogut generar el PDF.", status=500)
        attachment = request.env["ir.attachment"].sudo().create({
            "name": "repte_lector_%s.pdf" % repte.id,
            "type": "binary",
            "datas": base64.b64encode(pdf),
            "mimetype": "application/pdf",
            "res_model": repte._name,
            "res_id": repte.id,
        })
        mail = request.env["mail.mail"].sudo().create({
            "subject": "Cartó lector: %s" % repte.name,
            "email_from": JOC_LECTOR_EMAIL_FROM,
            "email_to": email_to,
            "body_html": "<p>Adjunt tens el cartó del repte <b>%s</b>.</p>" % html.escape(repte.name),
            "attachment_ids": [(6, 0, [attachment.id])],
        })
        mail.send()
        return self._json({"ok": True, "message": "Cartó enviat correctament."})

    @http.route("/joc_lector/api/professor/repte/eliminar", type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def professor_repte_eliminar(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error
        repte_id = self._param("id") or self._param("repte_id")
        try:
            repte = request.env["joc.lector.repte"].sudo().browse(int(repte_id)).exists()
        except Exception:
            repte = False
        if not repte:
            return self._error("challenge_not_found", "No s'ha trobat el repte.", status=404)
        allowed = request.env["joc.lector.repte"].sudo().search(self._repte_scope_for_professor(profile))
        if repte not in allowed:
            return self._error("forbidden", "El repte no pertany al professorat.", status=403)
        if repte.participacio_ids:
            return self._error(
                "challenge_has_progress",
                "El repte té participacions. Oculta'l o finalitza'l per conservar el progrés.",
                status=409,
            )
        repte.unlink()
        return self._json({"ok": True, "deleted": True})

    @http.route("/joc_lector/api/alumne/ranking/meu", type="http", auth="public", methods=["GET", "POST"], csrf=False, cors="*")
    def ranking_meu(self, **kwargs):
        alumne, error = self._student_or_401()
        if error:
            return error

        ranking = alumne.get_ranking_snapshot()
        return self._json({"ok": True, **ranking})

    @http.route(
        "/joc_lector/api/alumne/punts/resum",
        type="http", auth="public", methods=["GET", "POST"], csrf=False, cors="*",
    )
    def alumne_punts_resum(self, **kwargs):
        alumne, error = self._student_or_401()
        if error:
            return error
        return self._json({"ok": True, **alumne.get_points_summary()})

    @http.route(
        "/joc_lector/api/alumne/classificacio",
        type="http", auth="public", methods=["GET", "POST"], csrf=False, cors="*",
    )
    def alumne_classificacio(self, **kwargs):
        alumne, error = self._student_or_401()
        if error:
            return error
        summary = alumne.get_points_summary()
        if not summary["ranking_visible"]:
            return self._json({
                "ok": True,
                "ranking_visible": False,
                "message": "La classificació no està visible en esta classe.",
                "summary": summary,
                "ranking": [],
            })
        ranking = alumne._class_ranking_rows()
        current_index = next(
            (index for index, row in enumerate(ranking) if row["is_current"]), 0
        )
        visible_indexes = set(range(min(10, len(ranking))))
        visible_indexes.update(range(max(0, current_index - 2), min(len(ranking), current_index + 3)))
        visible = []
        previous_index = None
        for index in sorted(visible_indexes):
            if previous_index is not None and index > previous_index + 1:
                visible.append({"separator": True})
            visible.append(ranking[index])
            previous_index = index
        return self._json({
            "ok": True,
            "ranking_visible": True,
            "summary": summary,
            "ranking": visible,
        })

    @http.route(
        "/joc_lector/api/alumne/punts/historial",
        type="http", auth="public", methods=["GET", "POST"], csrf=False, cors="*",
    )
    def alumne_punts_historial(self, **kwargs):
        alumne, error = self._student_or_401()
        if error:
            return error
        movements = request.env["joc.lector.punts.moviment"].sudo().search([
            ("alumne_id", "=", alumne.id),
        ], order="data desc, id desc", limit=500)
        return self._json({
            "ok": True,
            "movements": [{
                "id": item.id,
                "type": item.tipus,
                "points": item.punts,
                "reason": self._text_or_none(item.motiu),
                "date": item.data,
                "reading_id": item.lectura_id.id or None,
                "challenge_id": item.repte_id.id or None,
                "active": item.active,
            } for item in movements],
        })

    @http.route(
        "/joc_lector/api/professor/classe/classificacio",
        type="http", auth="public", methods=["GET", "POST"], csrf=False, cors="*",
    )
    def professor_classe_classificacio(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error
        classe, error = self._professor_class_or_error(profile)
        if error:
            return error
        students = classe.matricula_ids.filtered(
            lambda enrollment: enrollment.state == "active" and enrollment.alumne_id.active
        ).mapped("alumne_id")
        ranking = students[:1]._class_ranking_rows() if students else []
        movements = request.env["joc.lector.punts.moviment"].sudo()
        for row in ranking:
            student = students.filtered(lambda item: item.app_uid == row["student_id"])
            summary = student.get_points_summary() if student else {}
            last = movements.search([
                ("alumne_id", "=", student.id), ("classe_id", "=", classe.id),
            ], order="data desc, id desc", limit=1) if student else movements.browse([])
            row.update({
                "validated_pages": summary.get("validated_pages", 0),
                "reading_points": summary.get("reading_points", 0),
                "challenge_points": summary.get("challenge_points", 0),
                "adjustment_points": summary.get("adjustment_points", 0),
                "last_updated": last.data if last else None,
            })
        requested_student = (self._param("student_id") or "").strip()
        history = []
        if requested_student:
            student = students.filtered(lambda item: item.app_uid == requested_student)[:1]
            if not student:
                return self._error("student_not_found", "L'alumne no pertany a la classe.", status=404)
            student_movements = movements.search([
                ("alumne_id", "=", student.id), ("classe_id", "=", classe.id),
            ], order="data desc, id desc", limit=500)
            history = [{
                "id": item.id,
                "type": item.tipus,
                "points": item.punts,
                "reason": self._text_or_none(item.motiu),
                "date": item.data,
                "reading_id": item.lectura_id.id or None,
                "challenge_id": item.repte_id.id or None,
                "active": item.active,
            } for item in student_movements]
        return self._json({
            "ok": True,
            "class_id": classe.id,
            "class_name": classe.name,
            "ranking_visible": bool(classe.ranking_classe_actiu or classe.centre_id.ranking_public),
            "ranking": ranking,
            "points_history": history,
        })

    @http.route([
        "/joc_lector/api/professor/demanar_codi",
        "/joc_lector/api/professor/enviar_codi",
        "/joc_lector/api/professor/reenviar_codi",
    ], type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def professor_demanar_codi(self, **kwargs):
        email = self._normalize_email(
            self._param("email")
            or self._param("professor_email")
            or self._param("correu")
        )
        if not email:
            return self._error("missing_email", "Cal indicar email.", status=400)

        professor = self._find_active_professor_by_email(email)
        if professor:
            raw_code, code = request.env["joc.lector.professor.auth.code"].sudo().create_for_professor(
                professor,
                email=email,
            )
            try:
                self._send_template(
                    "joc_lector.mail_template_joc_lector_professor_auth_code",
                    code,
                    ctx={
                        "professor_code": raw_code,
                        "code_expires_display": self._format_datetime_local(code.date_expires),
                    },
                    email_to=email,
                )
            except Exception:
                _logger.exception("Could not send professor auth code to %s", email)
                return self._error(
                    "mail_send_failed",
                    "No s'ha pogut enviar el codi docent. Torna-ho a provar més tard.",
                    status=500,
                )

        return self._json({
            "ok": True,
            "message": "Si el correu correspon a professorat actiu, s'ha enviat un codi temporal.",
        })

    @http.route("/joc_lector/api/professor/verificar_codi", type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def professor_verificar_codi(self, **kwargs):
        email = self._normalize_email(
            self._param("email")
            or self._param("professor_email")
            or self._param("correu")
        )
        raw_code = (
            self._param("codi")
            or self._param("code")
            or self._param("verification_code")
            or ""
        )
        raw_code = str(raw_code).strip()

        if not email or not raw_code:
            return self._error("missing_params", "Cal indicar email i codi.", status=400)

        professor = self._find_active_professor_by_email(email)
        if not professor:
            return self._error("invalid_code", "Codi docent invalid o caducat.", status=401)

        code = request.env["joc.lector.professor.auth.code"].sudo().search([
            ("professor_id", "=", professor.id),
            ("email", "=", email),
            ("active", "=", True),
            ("used", "=", False),
        ], order="date_created desc, id desc", limit=1)
        if not code:
            return self._error("invalid_code", "Codi docent invalid o caducat.", status=401)

        valid, reason = code.validate_code(raw_code)
        if not valid:
            status = 429 if reason == "too_many_attempts" else 401
            return self._error("invalid_code", "Codi docent invalid o caducat.", status=status)

        raw_token, token = request.env["joc.lector.professor.auth.token"].sudo().create_for_professor(professor)
        professor_data = self._serialize_professor(professor)
        centre_data = self._serialize_centre(professor.centre_id)

        return self._json({
            "ok": True,
            "access_token": raw_token,
            "token_type": "Bearer",
            "expires_at": token.date_expires,
            "token": {
                "access_token": raw_token,
                "token_type": "Bearer",
                "expires_at": token.date_expires,
            },
            "professor": professor_data,
            "centre": centre_data,
        })

    def _professor_profile_or_403(self):
        profile, _token, error = self._professor_profile_token_or_403()
        return profile, error

    def _professor_profile_token_or_403(self):
        auth = (request.httprequest.headers.get("Authorization") or "").strip()
        if not auth:
            query_token = (request.httprequest.args.get("token_docent") or "").strip()
            if query_token:
                auth = "Bearer %s" % query_token
        if auth.lower().startswith("bearer "):
            raw_token = auth.split(" ", 1)[1].strip()
            profile, _token = request.env["joc.lector.professor.auth.token"].sudo().authenticate_raw_token(raw_token)
            if profile:
                return profile, _token, None
            return None, None, self._error("unauthorized", "Token docent invalid o caducat.", status=401)

        user = request.env.user
        is_public = bool(user and hasattr(user, "_is_public") and user._is_public())
        if not user or not user.id or is_public:
            return None, None, self._error("unauthorized", "Cal sessió d'usuari docent.", status=401)

        profile = request.env["joc.lector.professor"].sudo().search([
            ("user_id", "=", user.id),
            ("active", "=", True),
        ], limit=1)
        if not profile:
            return None, None, self._error("forbidden", "Usuari sense perfil docent de Joc Lector.", status=403)

        return profile, None, None

    def _assistance_audit(self, session, action, result="success", reason=None, **values):
        return request.env["joc.lector.student.assistance.audit"].sudo().create({
            "professor_id": session.professor_id.id,
            "alumne_id": session.alumne_id.id,
            "matricula_id": session.matricula_id.id,
            "classe_id": session.classe_id.id,
            "centre_id": session.centre_id.id,
            "delegated_session_id": session.id,
            "mode": session.mode,
            "action": action,
            "result": result,
            "reason": self._text_or_none(reason),
            **values,
        })

    def _delegated_session_or_401(self, profile):
        raw_token = (
            request.httprequest.headers.get("X-Delegated-Student-Token")
            or self._param("delegated_token")
            or ""
        ).strip()
        session = request.env[
            "joc.lector.delegated.student.session"
        ].sudo().authenticate_raw_token(raw_token, profile)
        if not session:
            return None, self._error(
                "delegated_session_expired",
                "La sessió d’assistència ha caducat.",
                status=401,
            )
        if not self._professor_can_access_class(profile, session.classe_id):
            self._assistance_audit(session, "access_denied", result="denied")
            session.close_session()
            return None, self._error(
                "forbidden",
                "No tens permís per accedir a este alumne o alumna.",
                status=403,
            )
        return session, None

    def _professor_classes(self, profile):
        """Return the authoritative active class snapshot for one teacher profile.

        Do not build this recordset from cached/prefetched relational values.  A
        single database search makes every request an independent snapshot and
        the centre constraint prevents a legacy res.users relation from leaking
        classes belonging to another profile/centre of the same Odoo user.
        """
        return request.env["joc.lector.classe"].sudo().with_context(active_test=True).search([
            ("active", "=", True),
            ("centre_id", "=", profile.centre_id.id),
            "|",
            ("professor_joc_ids", "in", profile.id),
            ("professor_ids", "in", profile.user_id.id),
        ], order="curs_academic desc, name, id")

    def _professor_can_access_class(self, profile, classe):
        return bool(
            classe
            and classe.active
            and classe.centre_id == profile.centre_id
            and (
                profile in classe.professor_joc_ids
                or profile.user_id in classe.professor_ids
            )
        )

    def _professor_class_or_error(self, profile):
        classe_id = (
            self._param("classe_id")
            or self._param("classeId")
            or self._param("server_id")
            or self._param("serverId")
        )
        codi_classe = (
            self._param("codi_classe")
            or self._param("codiClasse")
            or self._param("codi_acces")
            or self._param("access_code")
            or self._param("accessCode")
            or ""
        ).strip().upper()
        Classe = request.env["joc.lector.classe"].sudo()

        classe = False
        if str(classe_id or "").strip().lower() in ("", "false", "none", "null", "undefined"):
            classe_id = None

        if classe_id:
            try:
                classe = Classe.search([
                    ("id", "=", int(classe_id)),
                    ("active", "=", True),
                ], limit=1)
            except Exception:
                if not codi_classe:
                    return None, self._error("invalid_class_id", "classe_id ha de ser numeric.", status=400)

        if not classe and codi_classe:
            classe = Classe.search([
                ("access_code", "=", codi_classe),
                ("active", "=", True),
            ], limit=1)

        if not classe and classe_id and not codi_classe:
            classes = self._professor_classes(profile)
            if len(classes) == 1:
                classe = classes[0]

        if not classe_id and not codi_classe and not classe:
            return None, self._error("missing_class", "Cal indicar classe_id o codi_classe.", status=400)

        if not classe:
            return None, self._error(
                "class_not_found",
                "La classe no existeix o l'app conserva un identificador antic. Actualitza les classes i torna-ho a provar.",
                status=404,
            )

        if not self._professor_can_access_class(profile, classe):
            return None, self._error("forbidden", "La classe no pertany al professorat.", status=403)

        return classe, None

    @http.route("/joc_lector/api/professor/classes", type="http", auth="public", methods=["GET", "POST"], csrf=False, cors="*")
    def professor_classes(self, **kwargs):
        profile, professor_token, error = self._professor_profile_token_or_403()
        if error:
            return error

        classes = self._professor_classes(profile)
        _logger.info(
            "Teacher class snapshot url=%s professor_id=%s centre_id=%s count=%s",
            request.httprequest.path,
            profile.id,
            profile.centre_id.id,
            len(classes),
        )
        return self._json({
            "ok": True,
            "count": len(classes),
            "limits": {
                "max_classes_per_professor": MAX_CLASSES_PER_PROFESSOR,
                "max_alumnes_per_classe": MAX_ALUMNES_PER_CLASSE,
            },
            "classes": [self._serialize_classe(classe) for classe in classes],
        })

    @http.route(
        [
            "/joc_lector/api/docent/classes",
            "/joc_lector/api/professor/classes/crear",
            "/joc_lector/api/professor/classe/crear",
        ],
        type="http",
        auth="public",
        methods=["POST"],
        csrf=False,
        cors="*",
    )
    def professor_classe_crear(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error

        Classe = request.env["joc.lector.classe"].sudo()
        Matricula = request.env["joc.lector.matricula"].sudo()
        Alumne = request.env["joc.lector.alumne"].sudo()

        name = str(self._param("name") or self._param("nom") or self._param("classe") or "").strip()
        curs_academic = str(
            self._param("curs_academic")
            or self._param("cursAcademic")
            or self._param("curs")
            or ""
        ).strip() or "2026-2027"
        curs_grup = str(
            self._param("curs_grup")
            or self._param("cursGrup")
            or self._param("grup")
            or self._param("group")
            or curs_academic
            or ""
        ).strip()
        nivell = str(self._param("nivell") or self._param("level") or "").strip()

        if not name:
            return self._error("missing_class_name", "Cal indicar el nom de la classe.")
        if not profile.centre_id:
            return self._error("missing_centre", "El perfil docent no té centre assignat.", status=409)

        domain = [
            ("active", "=", True),
            ("centre_id", "=", profile.centre_id.id),
            ("nom_normalitzat", "=", Classe._normalize_key(name)),
            ("curs_grup_normalitzat", "=", Classe._normalize_key(curs_grup)),
        ]
        classe = Classe.search(domain, limit=1)
        created = False
        if not classe:
            try:
                classe = Classe.create({
                    "name": name,
                    "centre_id": profile.centre_id.id,
                    "curs_academic": curs_academic,
                    "curs_grup": curs_grup,
                    "nivell": nivell or False,
                    "professor_joc_ids": [(4, profile.id)],
                    "professor_ids": [(4, profile.user_id.id)],
                })
                created = True
            except ValidationError as exc:
                return self._error("class_limit_exceeded", str(exc), status=409)

        write_vals = {}
        if profile not in classe.professor_joc_ids:
            write_vals["professor_joc_ids"] = [(4, profile.id)]
        if profile.user_id and profile.user_id not in classe.professor_ids:
            write_vals["professor_ids"] = [(4, profile.user_id.id)]
        if classe not in profile.classe_ids:
            try:
                profile.sudo().write({"classe_ids": [(4, classe.id)]})
            except ValidationError as exc:
                return self._error("class_limit_exceeded", str(exc), status=409)
        if write_vals:
            try:
                classe.write(write_vals)
            except ValidationError as exc:
                return self._error("class_limit_exceeded", str(exc), status=409)

        raw_alumnes = self._student_list_param()
        if isinstance(raw_alumnes, str):
            try:
                raw_alumnes = json.loads(raw_alumnes)
            except Exception:
                raw_alumnes = [line.strip() for line in raw_alumnes.splitlines() if line.strip()]
        raw_alumnes = self._coerce_student_list(raw_alumnes)
        if not raw_alumnes:
            raw_alumnes = self._generated_student_items(self._student_count_param())

        alumnes = request.env["joc.lector.alumne"].sudo().browse()
        errors = []
        if raw_alumnes:
            if not isinstance(raw_alumnes, list):
                return self._error("invalid_students", "La llista d'alumnes no és vàlida.")

            student_vals = []
            for index, item in enumerate(raw_alumnes, start=1):
                vals = self._student_create_vals_from_item(item)
                student_name = vals["name"]
                if len(student_name) < 2:
                    errors.append({"index": index, "error": "invalid_name"})
                    continue
                if len(student_name) > 80:
                    errors.append({"index": index, "name": student_name, "error": "name_too_long"})
                    continue
                student_vals.append(vals)

            active_count = Matricula.search_count([
                ("classe_id", "=", classe.id),
                ("state", "=", "active"),
            ])
            if active_count + len(student_vals) > MAX_ALUMNES_PER_CLASSE:
                return self._error(
                    "class_ratio_too_large",
                    "La classe ja té %s alumnes actius i vols afegir-ne %s. El màxim és %s alumnes per classe."
                    % (active_count, len(student_vals), MAX_ALUMNES_PER_CLASSE),
                    status=409,
                )

            for vals in student_vals:
                alumne = Alumne.create(vals)
                try:
                    Matricula.create({
                        "alumne_id": alumne.id,
                        "classe_id": classe.id,
                    })
                except ValidationError as exc:
                    alumne.unlink()
                    return self._error("class_ratio_too_large", str(exc), status=409)
                alumnes |= alumne

        labels_sent = False
        if alumnes:
            try:
                labels_sent = self._send_student_labels_email(profile, classe, alumnes)
            except Exception:
                _logger.exception("Could not send student labels email to professor %s", profile.id)

        return self._json({
            "ok": True,
            "created": created,
            "message": "Classe creada correctament." if created else "Classe sincronitzada correctament.",
            "classe": self._serialize_classe(classe),
            "created_students_count": len(alumnes),
            "alumnes": [self._serialize_alumne_label(alumne, classe) for alumne in alumnes],
            "errors": errors,
            "labels_sent": labels_sent,
            "email_codis_enviat": labels_sent,
        }, status=201 if created else 200)

    @http.route("/joc_lector/api/professor/alumnes/crear", type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def professor_alumnes_crear(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error

        classe, error = self._professor_class_or_error(profile)
        if error:
            return error

        raw_alumnes = self._student_list_param()
        if isinstance(raw_alumnes, str):
            try:
                raw_alumnes = json.loads(raw_alumnes)
            except Exception:
                raw_alumnes = [line.strip() for line in raw_alumnes.splitlines() if line.strip()]
        raw_alumnes = self._coerce_student_list(raw_alumnes)

        if not isinstance(raw_alumnes, list) or not raw_alumnes:
            return self._error("missing_students", "Cal indicar una llista d'alumnes.")

        Alumne = request.env["joc.lector.alumne"].sudo()
        Matricula = request.env["joc.lector.matricula"].sudo()
        created = request.env["joc.lector.alumne"].sudo().browse()
        errors = []
        valid_vals = []

        for index, item in enumerate(raw_alumnes, start=1):
            vals = self._student_create_vals_from_item(item)
            name = vals["name"]

            if len(name) < 2:
                errors.append({"index": index, "error": "invalid_name"})
                continue
            if len(name) > 80:
                errors.append({"index": index, "name": name, "error": "name_too_long"})
                continue
            valid_vals.append(vals)

        active_count = Matricula.search_count([
            ("classe_id", "=", classe.id),
            ("state", "=", "active"),
        ])
        if active_count + len(valid_vals) > MAX_ALUMNES_PER_CLASSE:
            return self._error(
                "class_ratio_too_large",
                "La classe ja té %s alumnes actius i vols afegir-ne %s. L'app està limitada a %s alumnes per classe; eixa ràtio és massa gran."
                % (active_count, len(valid_vals), MAX_ALUMNES_PER_CLASSE),
                status=409,
            )

        for vals in valid_vals:
            alumne = Alumne.create(vals)
            try:
                Matricula.create({
                    "alumne_id": alumne.id,
                    "classe_id": classe.id,
                })
            except ValidationError as exc:
                alumne.unlink()
                return self._error("class_ratio_too_large", str(exc), status=409)
            created |= alumne

        labels_sent = False
        if created:
            try:
                labels_sent = self._send_student_labels_email(profile, classe, created)
            except Exception:
                _logger.exception("Could not send student labels email to professor %s", profile.id)

        return self._json({
            "ok": bool(created),
            "classe": self._serialize_classe(classe),
            "created_count": len(created),
            "error_count": len(errors),
            "alumnes": [self._serialize_alumne_label(alumne, classe) for alumne in created],
            "errors": errors,
            "labels_sent": labels_sent,
        }, status=201 if created else 400)

    @http.route("/joc_lector/api/professor/classe/alumnes", type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def professor_classe_alumnes(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error

        classe, error = self._professor_class_or_error(profile)
        if error:
            return error

        alumnes = self._active_alumnes_for_class(classe)
        if not alumnes:
            return self._json({"ok": True, "alumnes": []})

        matricules = {}
        for mat in request.env["joc.lector.matricula"].sudo().search([
            ("classe_id", "=", classe.id),
            ("state", "=", "active"),
            ("alumne_id", "in", alumnes.ids),
        ]):
            matricules[mat.alumne_id.id] = mat

        serialized = []
        for idx, alumne in enumerate(alumnes, start=1):
            mat = matricules.get(alumne.id)
            dataActivacio = ""
            if mat and mat.date_start:
                dataActivacio = str(mat.date_start)
            serialized.append({
                "server_id": alumne.id,
                "serverId": alumne.id,
                "matricula_id": mat.id if mat else None,
                "ordre": idx,
                "order": idx,
                "position": idx,
                "idLlista": "id%02d" % idx,
                "studentLocalId": "id%02d" % idx,
                "student_id": "id%02d" % idx,
                "id_llista": "id%02d" % idx,
                "name": alumne.name or "",
                "usuari": alumne.name or "",
                "nom_visible": alumne.name or "",
                "alias": alumne.name or "",
                "animal": alumne.name or "",
                "codi_alumne": alumne.codi_alumne or "",
                "codiAcces": alumne.codi_alumne or "",
                "accessCode": alumne.codi_alumne or "",
                "student_code": alumne.codi_alumne or "",
                "app_uid": alumne.app_uid or "",
                "actiu": True,
                "active": True,
                "dataActivacio": dataActivacio,
                "activatedAt": dataActivacio,
            })

        return self._json({"ok": True, "alumnes": serialized})

    def _active_enrollment_for_professor(self, profile, student_id):
        try:
            student_id = int(student_id)
        except (TypeError, ValueError):
            return False
        matricula = request.env["joc.lector.matricula"].sudo().search([
            ("alumne_id", "=", student_id),
            ("state", "=", "active"),
            ("alumne_id.active", "=", True),
        ], limit=1)
        if not matricula or not self._professor_can_access_class(profile, matricula.classe_id):
            return False
        return matricula

    @http.route(
        "/joc_lector/api/professor/alumne/<int:student_id>/delegated-session",
        type="http", auth="public", methods=["POST"], csrf=False, cors="*",
    )
    def professor_student_delegated_session(self, student_id, **kwargs):
        profile, professor_token, error = self._professor_profile_token_or_403()
        if error:
            return error
        if not professor_token:
            return self._error(
                "teacher_token_required",
                "No s'ha pogut obrir l'espai lector.",
                status=401,
            )
        matricula = self._active_enrollment_for_professor(profile, student_id)
        if not matricula:
            _logger.warning(
                "Denied delegated student access: professor=%s student=%s",
                profile.id, student_id,
            )
            return self._error(
                "forbidden",
                "No tens permís per accedir a este alumne o alumna.",
                status=403,
            )
        raw_token, session = request.env[
            "joc.lector.delegated.student.session"
        ].sudo().create_for_enrollment(profile, professor_token, matricula)
        passaport = request.env["joc.lector.passaport"].sudo().search([
            ("alumne_id", "=", session.alumne_id.id),
        ], limit=1)
        if not passaport:
            passaport = request.env["joc.lector.passaport"].sudo().create({
                "alumne_id": session.alumne_id.id,
            })
        self._assistance_audit(session, "assistance_started")
        return self._json({
            "ok": True,
            "delegated_token": raw_token,
            "mode": session.mode,
            "date_expires": session.date_expires,
            "permissions": session.permission_codes.split(","),
            "student": {
                "id": session.alumne_id.id,
                "name": session.alumne_id.name,
                "class_id": session.classe_id.id,
                "class_name": session.classe_id.name,
                "enrollment_id": session.matricula_id.id,
                "enrollment_state": session.matricula_id.state,
                "centre_id": session.centre_id.id,
                "passport_id": passaport.id,
                "reader_code": session.alumne_id.codi_alumne,
            },
        }, status=201)

    @http.route(
        "/joc_lector/api/professor/delegated-student/home",
        type="http", auth="public", methods=["GET", "POST"], csrf=False, cors="*",
    )
    def professor_delegated_student_home(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error
        session, error = self._delegated_session_or_401(profile)
        if error:
            return error
        alumne = session.alumne_id
        passaport = request.env["joc.lector.passaport"].sudo().search([
            ("alumne_id", "=", alumne.id),
        ], limit=1)
        lectures = request.env["joc.lector.lectura"].sudo().search([
            ("alumne_id", "=", alumne.id),
        ], order="date_start desc, id desc", limit=200)
        movements = request.env["joc.lector.punts.moviment"].sudo().search([
            ("alumne_id", "=", alumne.id),
        ], order="data desc, id desc", limit=100)
        reptes = request.env["joc.lector.repte"].sudo().search([
            ("active", "=", True),
            "|", ("classe_id", "=", session.classe_id.id),
            "|", ("centre_id", "=", session.centre_id.id),
            ("tipus", "=", "global"),
        ], order="data_inici desc, id desc", limit=100)
        return self._json({
            "ok": True,
            "mode": session.mode,
            "date_expires": session.date_expires,
            "student": {
                "id": alumne.id,
                "name": alumne.name,
                "class_name": session.classe_id.name,
                "enrollment_state": session.matricula_id.state,
                "enrollment_date": session.matricula_id.date_start,
            },
            "passport": {
                "points": passaport.punts if passaport else 0,
                "level": passaport.nivell if passaport else 1,
                "books_read": passaport.llibres_llegits if passaport else 0,
            },
            "readings": [self._serialize_lectura(item) for item in lectures],
            "challenges": [self._serialize_repte(item, alumne=alumne) for item in reptes],
            "points_history": [{
                "id": item.id,
                "origin": item.origen,
                "points": item.punts,
                "reason": self._text_or_none(item.motiu),
                "date": item.data,
            } for item in movements],
            "read_only": session.mode == "student_preview",
        })

    @http.route(
        "/joc_lector/api/professor/delegated-student/enable-assistance",
        type="http", auth="public", methods=["POST"], csrf=False, cors="*",
    )
    def professor_delegated_student_enable_assistance(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error
        session, error = self._delegated_session_or_401(profile)
        if error:
            return error
        session.write({
            "mode": "student_assistance",
            "permission_codes": "read_student_space,manage_unsubmitted_drafts",
        })
        self._assistance_audit(session, "assistance_enabled")
        return self._json({
            "ok": True,
            "mode": session.mode,
            "permissions": session.permission_codes.split(","),
        })

    @http.route(
        "/joc_lector/api/professor/delegated-student/close",
        type="http", auth="public", methods=["POST"], csrf=False, cors="*",
    )
    def professor_delegated_student_close(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error
        session, error = self._delegated_session_or_401(profile)
        if error:
            return error
        self._assistance_audit(session, "session_closed")
        session.close_session()
        return self._json({"ok": True})

    @http.route(
        "/joc_lector/api/professor/alumne/<int:student_id>/credential",
        type="http", auth="public", methods=["GET", "POST"], csrf=False, cors="*",
    )
    def professor_student_credential(self, student_id, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error
        matricula = self._active_enrollment_for_professor(profile, student_id)
        if not matricula:
            return self._error(
                "forbidden",
                "No tens permís per accedir a este alumne o alumna.",
                status=403,
            )
        return self._json({
            "ok": True,
            "credential": self._serialize_alumne_label(
                matricula.alumne_id, matricula.classe_id
            ),
        })

    @http.route(
        "/joc_lector/api/professor/alumne/<int:student_id>/regenerate-code",
        type="http", auth="public", methods=["POST"], csrf=False, cors="*",
    )
    def professor_student_regenerate_code(self, student_id, **kwargs):
        profile, professor_token, error = self._professor_profile_token_or_403()
        if error:
            return error
        matricula = self._active_enrollment_for_professor(profile, student_id)
        if not matricula:
            return self._error(
                "forbidden",
                "No tens permís per accedir a este alumne o alumna.",
                status=403,
            )
        alumne = matricula.alumne_id
        old_hint = (alumne.codi_alumne or "")[-3:]
        new_code = alumne._generate_unique_student_code()
        alumne.write({"codi_alumne": new_code})
        request.env["joc.lector.auth.token"].sudo().search([
            ("alumne_id", "=", alumne.id),
            ("active", "=", True),
        ]).write({"active": False})
        sessions = request.env["joc.lector.delegated.student.session"].sudo().search([
            ("alumne_id", "=", alumne.id),
            ("active", "=", True),
        ])
        sessions.write({"active": False, "date_closed": fields.Datetime.now()})
        audit_session = sessions[:1]
        if not audit_session and professor_token:
            _raw, audit_session = request.env[
                "joc.lector.delegated.student.session"
            ].sudo().create_for_enrollment(profile, professor_token, matricula)
            audit_session.close_session()
        if audit_session:
            self._assistance_audit(
                audit_session,
                "student_code_regenerated",
                reason=self._param("reason"),
                target_model="joc.lector.alumne",
                target_record_id=alumne.id,
                summary_before="codi acabat en %s" % old_hint,
                summary_after="codi regenerat",
            )
        return self._json({
            "ok": True,
            "message": "Codi regenerat correctament. El codi anterior ja no és vàlid.",
            "credential": self._serialize_alumne_label(alumne, matricula.classe_id),
        })

    @http.route("/joc_lector/api/professor/classe/eliminar", type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def professor_classe_eliminar(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error

        classe, error = self._professor_class_or_error(profile)
        if error:
            _logger.warning(
                "Teacher class deletion url=%s professor_id=%s centre_id=%s result=rejected",
                request.httprequest.path,
                profile.id,
                profile.centre_id.id,
            )
            return error

        matricules = request.env["joc.lector.matricula"].sudo().search([
            ("classe_id", "=", classe.id),
            ("state", "=", "active"),
        ])
        if matricules:
            affected_students = matricules.mapped("alumne_id")
            matricules.write({
                "state": "closed",
                "date_end": fields.Date.context_today(request.env.user),
            })
            for student in affected_students:
                has_other_enrolment = request.env["joc.lector.matricula"].sudo().search_count([
                    ("alumne_id", "=", student.id),
                    ("state", "=", "active"),
                ])
                if not has_other_enrolment:
                    request.env["joc.lector.auth.token"].sudo().search([
                        ("alumne_id", "=", student.id),
                        ("active", "=", True),
                    ]).write({"active": False})

        request.env["joc.lector.ressenya"].sudo().search([
            ("classe_id", "=", classe.id),
            ("publicable", "=", True),
        ]).action_unpublish(state="withdrawn")

        deleted_class_id = classe.id
        classe.sudo().write({"active": False})
        if classe in profile.classe_ids:
            profile.sudo().write({"classe_ids": [(3, classe.id)]})

        # Return the new authoritative snapshot as well as the deletion result.
        # Clients can replace their complete list immediately and should still
        # issue GET /professor/classes when re-entering or manually refreshing.
        classes = self._professor_classes(profile)
        _logger.info(
            "Teacher class deletion url=%s professor_id=%s centre_id=%s "
            "result=success remaining_count=%s",
            request.httprequest.path,
            profile.id,
            profile.centre_id.id,
            len(classes),
        )

        return self._json({
            "ok": True,
            "message": "Classe desactivada correctament.",
            "closed_matricules": len(matricules),
            "count": len(classes),
            "classes": [self._serialize_classe(item) for item in classes],
            "classe": {
                "id": deleted_class_id,
                "server_id": deleted_class_id,
                "serverId": deleted_class_id,
                "active": classe.active,
            },
        })

    @http.route("/joc_lector/api/professor/classe/credencials/reenviar", type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def professor_classe_credencials_reenviar(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error

        classe, error = self._professor_class_or_error(profile)
        if error:
            return error

        alumnes = self._active_alumnes_for_class(classe)
        if not alumnes:
            return self._error("empty_class", "La classe no té alumnes actius per enviar credencials.", status=404)

        labels_sent = self._send_student_labels_email(profile, classe, alumnes)
        if not labels_sent:
            return self._error(
                "missing_professor_email",
                "El professor no té cap correu configurat per rebre les credencials.",
                status=409,
            )

        return self._json({
            "ok": True,
            "message": "Credencials del grup reenviades al correu del professor.",
            "alumnes_count": len(alumnes),
            "labels_sent": labels_sent,
        })

    @http.route("/joc_lector/api/professor/validacions_pendents", type="http", auth="public", methods=["GET", "POST"], csrf=False, cors="*")
    def professor_validacions_pendents(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error

        classes = self._professor_classes(profile)
        lectures = request.env["joc.lector.lectura"].sudo().search([
            ("classe_id", "in", classes.ids),
            ("estat_validacio", "in", ["pendent", "cal_completar", "no_acceptada"]),
        ], order="id desc", limit=500)

        return self._json({
            "ok": True,
            "count": len(lectures),
            "lectures": [self._serialize_lectura(lectura) for lectura in lectures],
        })

    @http.route("/joc_lector/api/professor/validar_lectura", type="http", auth="public", methods=["POST"], csrf=False, cors="*")
    def professor_validar_lectura(self, **kwargs):
        profile, error = self._professor_profile_or_403()
        if error:
            return error

        lectura_id = int(self._param("lectura_id") or 0)
        decisio = (self._param("decisio") or "").strip()
        visible_publicament = self._as_bool(
            self._param("visible_publicament", False), False
        )
        publication_confirmed = self._as_bool(
            self._param("publication_confirmed", False), False
        )
        comentari = self._param("comentari")

        if not lectura_id or decisio not in ("acceptada", "cal_completar", "no_acceptada"):
            return self._error("invalid_params", "Cal indicar lectura_id i decisio vàlida.")

        classes = self._professor_classes(profile)
        lectura = request.env["joc.lector.lectura"].sudo().search([
            ("id", "=", lectura_id),
            ("classe_id", "in", classes.ids),
        ], limit=1)

        if not lectura:
            return self._error("reading_not_found", "La lectura no pertany a les teues classes.", status=404)

        if visible_publicament and (
            decisio != "acceptada" or not publication_confirmed
        ):
            return self._error(
                "publication_confirmation_required",
                "Cal confirmar la revisió d'anonimat abans de publicar.",
                status=409,
            )

        lectura.action_validar_per_professor(
            profile,
            decisio,
            visible_publicament=False,
            comentari=comentari,
        )

        if visible_publicament:
            review = request.env["joc.lector.ressenya"].sudo().search([
                ("lectura_id", "=", lectura.id),
                ("active", "=", True),
            ], limit=1)
            if review:
                review.action_publish(profile)

        return self._json({
            "ok": True,
            "lectura": self._serialize_lectura(lectura),
        })
