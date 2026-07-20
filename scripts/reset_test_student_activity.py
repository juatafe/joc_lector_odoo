#!/usr/bin/env python3
"""Reset test reading activity with the Odoo ORM; dry-run by default."""

import argparse
import sys

import odoo
from odoo import api, SUPERUSER_ID
from odoo.modules.registry import Registry


CONFIRMATION = "RESET-TEST-STUDENT-ACTIVITY"


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", "-d", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--apply", action="store_true")
    parser.add_argument("--confirm", default="")
    return parser.parse_args()


def snapshot(env):
    readings = env["joc.lector.lectura"].sudo().search([])
    reviews = env["joc.lector.ressenya"].sudo().search([
        ("lectura_id", "in", readings.ids),
    ]) if readings else env["joc.lector.ressenya"].browse()
    participations = env["joc.lector.repte.participacio"].sudo().search([
        ("lectura_ids", "in", readings.ids),
    ]) if readings else env["joc.lector.repte.participacio"].browse()
    # En este reset global totes les participacions i premis són activitat de prova.
    participations |= env["joc.lector.repte.participacio"].sudo().search([])
    prizes = env["joc.lector.repte.premi"].sudo().search([])
    point_moves = env["joc.lector.punts.moviment"].sudo().search([
        ("origen", "in", ["lectura", "repte"]),
    ])
    attachments = env["ir.attachment"].sudo().search([
        "|",
        "&", ("res_model", "=", "joc.lector.lectura"), ("res_id", "in", readings.ids),
        "&", ("res_model", "=", "joc.lector.ressenya"), ("res_id", "in", reviews.ids),
    ]) if readings or reviews else env["ir.attachment"].browse()
    students = readings.mapped("alumne_id") | participations.mapped("alumne_id")
    classes = readings.mapped("classe_id") | participations.mapped("classe_id")
    return {
        "readings": readings,
        "reviews": reviews,
        "participations": participations,
        "completed_cells": sum(len(item.bingo_casella_ids) for item in participations),
        "prizes": prizes,
        "point_moves": point_moves,
        "attachments": attachments,
        "students": students,
        "classes": classes,
    }


def report(database, data, mode):
    print("Base de dades: %s" % database)
    print("Mode: %s" % mode)
    for key in ("readings", "reviews", "attachments", "point_moves", "participations", "prizes"):
        print("%-24s %s" % (key + ":", len(data[key])))
    print("caselles completades:     %s" % data["completed_cells"])
    print("alumnat afectat:          %s" % len(data["students"]))
    print("classes afectades:        %s" % len(data["classes"]))
    print("alumnes: %s" % ", ".join(data["students"].mapped("name")))
    print("classes: %s" % ", ".join(data["classes"].mapped("name")))
    print("Es conservaran centres, professorat, classes, alumnat, matrícules, codis, catàleg i reptes.")
    print("Es conservaran els moviments manuals de punts: %s" %
          len(data["point_moves"].search([("origen", "=", "ajust_manual")])))


def apply_reset(env, data):
    students = env["joc.lector.alumne"].sudo().search([])
    data["point_moves"].unlink()
    data["prizes"].unlink()
    data["participations"].unlink()
    data["attachments"].unlink()
    data["reviews"].unlink()
    data["readings"].with_context(skip_lectura_rewards=True).unlink()
    PointMove = env["joc.lector.punts.moviment"].sudo()
    for student in students:
        PointMove._refresh_passaport(student)
    env.invalidate_all()


def main():
    args = parse_args()
    if args.apply and args.confirm != CONFIRMATION:
        print("ERROR: --apply exigix --confirm %s" % CONFIRMATION, file=sys.stderr)
        return 2
    odoo.tools.config.parse_config(["-c", "/etc/odoo/odoo.conf", "-d", args.database])
    registry = Registry(args.database)
    with registry.cursor() as cr:
        env = api.Environment(cr, SUPERUSER_ID, {})
        before = snapshot(env)
        report(args.database, before, "APPLY" if args.apply else "DRY-RUN")
        if not args.apply:
            cr.rollback()
            print("Cap registre eliminat.")
            return 0
        try:
            apply_reset(env, before)
            after = snapshot(env)
            if after["readings"] or after["point_moves"] or after["participations"]:
                raise RuntimeError("La verificació posterior no ha quedat a zero")
            cr.commit()
        except Exception:
            cr.rollback()
            raise
        print("Neteja aplicada i transacció confirmada.")
        report(args.database, after, "RESULTAT")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
