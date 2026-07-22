"""Reconstrucció explícita per a executar amb `odoo shell`.

Per defecte només calcula un resum dry-run. Per aplicar-lo:
    JOC_LECTOR_APPLY_ANONYMOUS_STATS=1 odoo shell -d DATABASE \
      < scripts/rebuild_anonymous_book_statistics.py

Executar primer en staging. No mostra alumnat, centres, classes ni lectures.
"""

import os
from collections import Counter


apply_changes = os.environ.get("JOC_LECTOR_APPLY_ANONYMOUS_STATS") == "1"
Reading = env["joc.lector.lectura"].sudo()  # noqa: F821 - `env` l'aporta odoo shell
readings = Reading.search([
    ("active", "=", True),
    ("state", "=", "finished"),
    ("estat_validacio", "=", "acceptada"),
    ("anonymous_statistics_counted", "=", False),
    ("centre_id.anonymous_book_statistics_enabled", "=", True),
])

summary = Counter()
for reading in readings:
    if not reading._statistics_are_enabled():
        continue
    values = env["joc.lector.anonymous.book.statistic"]._book_values(  # noqa: F821
        reading.llibre_id,
        (str(reading.data_validacio or reading.write_date or "")[:7]),
    )
    summary[(values["bibliographic_key"], values["book_title"], values["period"])] += 1
    if apply_changes:
        reading._lock_anonymous_statistics_state()
        reading._add_to_anonymous_statistics_if_needed()

print("Mode: %s" % ("APLICACIÓ" if apply_changes else "DRY-RUN"))
print("Llibres/períodes afectats: %s" % len(summary))
print("Lectures validades a incorporar: %s" % sum(summary.values()))
for (_key, title, period), count in sorted(summary.items(), key=lambda item: (item[0][2], item[0][1])):
    print("%s | %s | %s" % (period, title, count))
