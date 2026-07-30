# Revisió de seguretat del paquet registrable

**Data:** 2026-07-30  
**Abast:** comprovació no destructiva dels dos repositoris; no és una auditoria general de privacitat.

No s’han mostrat valors sensibles ni s’ha modificat cap credencial.

| Fitxer | Tipus d’indici | Valoració i acció recomanada |
|---|---|---|
| `docs/api_v2_curl_collection.md` | exemples de token/contrasenya | Revisar manualment que siguen marcadors ficticis abans d’empaquetar; la documentació API general no s’inclou per defecte. |
| `docs/book_lookup.md` | contrasenya literal en un exemple local | Resolt: substituïda per `<CONTRASENYA_NO_REAL>`; no era una clau privada ni un token. |
| `scripts/setup_teacher_fixture.sh` | credencials de fixture o valors per defecte | Incloure una còpia registral sanejada; no copiar els literals al paquet. |
| `scripts/smoke_api_v2.sh` | token/contrasenya de prova | Incloure una còpia registral sanejada; no copiar els literals al paquet. |
| `models/joc_professor_invitation.py` | variables de token generat | Codi de generació, no secret fix detectat; incloïble. |
| `models/joc_professor_solicitud.py` | variables de token generat | Codi de generació, no secret fix detectat; incloïble. |
| `lib/models/docent_session.dart` | camp de token de sessió | Model de dades, no secret fix detectat; incloïble. |
| `lib/services/docent_auth_service.dart` | tractament de token/contrasenya | Lògica d’autenticació, no secret fix detectat; incloïble. |

No s’han localitzat, fora de directoris exclosos, fitxers `.env`, claus privades, certificats, dumps SQL o bases de dades amb les extensions buscades. Hi ha artefactes i cachés de compilació sota `.dart_tool/`, `build/` i `.gradle/`, que s’exclouen.

El directori local no versionat `odoo_server_fix_worktree/` conté fulls de càlcul i configuració d’entorn i queda completament fora de l’abast i del paquet. Els PDF de privacitat són evidències derivades i no formen part del repositori ni del paquet font.

## Limitacions

La detecció per patrons pot produir falsos positius i no prova l’absència absoluta de secrets o dades personals. Abans del paquet definitiu cal revisar manualment els actius gràfics, executar el `--dry-run` sobre un arbre net o confirmat i inspeccionar el manifest. Si es trobara un secret versionat, caldria retirar-lo de futures versions, avaluar l’historial i rotar-lo; no s’ha de “solucionar” només esborrant el text actual.

El constructor definitiu treballa sobre snapshots dels tags, saneja exemples únicament en una còpia temporal i valida tant ZIP com TAR.GZ. Les metadades i hashes tenen prefix `RPI_` o `ANECA_` per evitar sobreescriptures; `SHA256SUMS_ALL.txt` verifica el conjunt complet.
