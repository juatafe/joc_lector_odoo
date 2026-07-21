# -*- coding: utf-8 -*-
"""Backfill idempotent 10-point movements for validated readings.

Run first as a dry run in an Odoo shell:
    exec(open('scripts/migrate_reading_points.py').read(), {'env': env, 'DRY_RUN': True})

After taking a database backup, run with ``DRY_RUN=False``.  The script only
normalises basic reading movements; challenge bonuses remain untouched.
"""

DRY_RUN = globals().get("DRY_RUN", True)
Lectura = env["joc.lector.lectura"].sudo().with_context(active_test=False)
Moviment = env["joc.lector.punts.moviment"].sudo().with_context(active_test=False)

readings = Lectura.search([
    ("active", "=", True),
    ("state", "=", "finished"),
    ("estat_validacio", "=", "acceptada"),
])
summary = {
    "validated_readings": len(readings),
    "create": 0,
    "normalise": 0,
    "unchanged": 0,
    "classify_movements": 0,
}

for movement in Moviment.search([]):
    expected_type = movement.tipus
    if movement.origen == "lectura":
        expected_type = "lectura_validada"
    elif movement.repte_premi_id:
        expected_type = (
            "linia_repte"
            if movement.repte_premi_id.milestone == "line"
            else "repte_complet"
        )
    elif movement.origen == "repte":
        expected_type = "repte_complet"
    elif movement.punts < 0:
        expected_type = "anullacio"
    else:
        expected_type = "ajust_docent"
    expected_operation = movement.operation_uid or "legacy:movement:%s" % movement.id
    if expected_type != movement.tipus or not movement.operation_uid:
        summary["classify_movements"] += 1
        if not DRY_RUN:
            movement.write({
                "tipus": expected_type,
                "operation_uid": expected_operation,
            })

for reading in readings:
    movement = Moviment.search([("lectura_id", "=", reading.id)], limit=1)
    if not movement:
        summary["create"] += 1
        if not DRY_RUN:
            reading.write({"punts_generats": 10, "punts_obtinguts": 10})
            Moviment.create_from_lectura(reading)
        continue
    expected_reference = "reading:%s" % reading.id
    needs_update = (
        movement.punts != 10
        or movement.tipus != "lectura_validada"
        or movement.reference_key != expected_reference
    )
    if needs_update:
        summary["normalise"] += 1
        if not DRY_RUN:
            reading.write({"punts_generats": 10, "punts_obtinguts": 10})
            movement.write({
                "punts": 10,
                "tipus": "lectura_validada",
                "reference_key": expected_reference,
                "operation_uid": movement.operation_uid or "%s:validated" % expected_reference,
                "professor_id": reading.professor_validador_id.id or False,
            })
            Moviment._refresh_passaport(reading.alumne_id)
    else:
        summary["unchanged"] += 1

print("READING POINTS MIGRATION", "DRY RUN" if DRY_RUN else "APPLIED", summary)
