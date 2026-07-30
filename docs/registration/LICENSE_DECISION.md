# Decisió de llicència

La decisió adoptada per a Joc Lector 1.0.0 és mantindre dos components separats:

- aplicació Flutter: `GPL-3.0-only`;
- mòdul Odoo: `LGPL-3.0-only`, expressada com `LGPL-3` en `__manifest__.py`.

No s’unifiquen les llicències. Els components es comuniquen mitjançant HTTP/JSON.

## Abast de “only”

El text GPL inclòs al repositori Flutter conté, dins de les instruccions genèriques “How to Apply These Terms”, un exemple “either version 3 ... or any later version”. Joc Lector no havia aplicat eixa fórmula al seu propi avís. No es deduïx “or later” d’un exemple del text oficial; la decisió explícita és GPL-3.0-only.

El manifest Odoo indica `LGPL-3` i no conté una clàusula “or later”; per a la citació i documentació de la congelació s’identifica prudentment com LGPL-3.0-only.

El repositori Odoo incorpora en `LICENSE` el text canònic complet de la GNU Lesser General Public License versió 3, obtingut de la còpia local del sistema `/usr/share/common-licenses/LGPL-3`. La presència del text oficial no modifica la decisió `LGPL-3.0-only` ni afig una clàusula pròpia “or later”.

No s’ha identificat una incompatibilitat efectiva entre aquestes llicències en l’esquema separat. Les dependències i recursos de tercers continuen sotmesos a les seues pròpies llicències.

## Citació

`CITATION.cff` i els README formulen la citació acadèmica com una petició recomanada. No és una condició ni una restricció addicional de GPL o LGPL.

La decisió de llicència no resol per si sola la titularitat jurídica dels drets d’explotació i no substituïx revisió jurídica.
