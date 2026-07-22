# Servicis i possibles subencarregats detectats

Només s’enumeren components trobats al codi; la condició contractual de subencarregat s’ha de verificar.

| Servici | Ús observat | Dades enviades | Estat contractual |
|---|---|---|---|
| Servidor `provestalens.es` / Apache / Odoo / PostgreSQL | allotjament app i backend | dades de Joc Lector i logs tècnics | operador, ubicació, contracte i backups pendents de documentar |
| Servici SMTP configurat en Odoo | codis docents, invitacions, credencials i PDFs | correu destinatari i contingut transaccional | proveïdor no visible al repositori; verificar abans del pilot |
| Open Library (`openlibrary.org`, `covers.openlibrary.org`) | metadades i portades de llibres | ISBN/títol/autoria i IP del servidor o navegador per portades | verificar termes, privacitat i transferències; no enviar dades d’alumnat |

No s’han trobat SDK d’analítica, publicitat, Firebase o Sentry al projecte inspeccionat.
