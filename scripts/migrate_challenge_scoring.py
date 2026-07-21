# -*- coding: utf-8 -*-
"""Report and migrate legacy challenge scoring without changing earned points."""

DRY_RUN = globals().get("DRY_RUN", True)
Challenge = env["joc.lector.repte"].sudo().with_context(active_test=False)
legacy = Challenge.search([
    "|", ("reward_policy", "=", "legacy_manual"),
    ("scoring_rule_version", "=", False),
])
summary = {"legacy": len(legacy), "migratable": 0, "frozen_with_progress": 0}

for challenge in legacy:
    if challenge.participacio_ids:
        summary["frozen_with_progress"] += 1
        if not DRY_RUN and not challenge.scoring_rule_version:
            challenge.scoring_rule_version = "legacy-manual"
        continue
    summary["migratable"] += 1
    if not DRY_RUN:
        if challenge.tipus == "bingo":
            challenge.scoring_type = "bingo"
        challenge._apply_central_scoring()

print("CHALLENGE SCORING MIGRATION", "DRY RUN" if DRY_RUN else "APPLIED", summary)
