# Recomptes bibliogràfics agregats

## Finalitat i separació

El sistema permet conéixer globalment quins llibres validats desperten interés per millorar el catàleg, els reptes i el funcionament general. La flag global és independent de `research_enabled=false` i `research_approved=false`. No habilita investigació ni accés a dades educatives.

Durant el pilot, cada centre nou té `anonymous_book_statistics_enabled=false`. L’administració del centre pot activar l’aportació després de llegir-ne l’explicació. No és un consentiment de l’alumnat, una participació en investigació, una cessió a la UPV ni una acceptació comercial.

## Informació d’origen

L’origen és una lectura educativa pseudonimitzada. Conserva alumnat, classe, centre, llibre i estat de validació sota els permisos educatius ordinaris. Quan es comptabilitza, també conserva `anonymous_statistics_counted`, `anonymous_statistics_period` i la relació amb el llibre. Per això no es descriu tot el procés intern com una anonimització irreversible.

## Transformació

En la primera validació docent, una operació protegida amb `SELECT … FOR UPDATE` incrementa atòmicament la combinació `clau bibliogràfica + mes`. Repetir la validació no duplica. Canviar el llibre mou el recompte. Anul·lar, abandonar, desactivar o eliminar la lectura decrementa el magatzem viu si encara conserva el marcador.

Desactivar l’opció del centre impedix contribucions noves i no altera les funcions educatives. Els recomptes ja incorporats no s’extrauen per centre o persona. Una retirada posterior corregix el magatzem viu mentre la lectura i el marcador existixen; una instantània mensual que ja havia sigut tancada no es reescriu ni revela l’historial del canvi.

## Magatzem agregat intern

`joc.lector.anonymous.book.statistic` és el magatzem de recomptes bibliogràfics agregats. Conté ISBN, clau bibliogràfica interna, títol, autoria, llengua, categoria, mes i total. No té claus cap a lectura, alumne, classe, centre, docent o ressenya. `_log_access=False` evita creadors i dates/hores tècniques exactes.

El magatzem és intern i mutable per permetre correccions. No és la resposta consultable i no s’ha de presentar com a irreversible fora de tot context.

## Instantània consultable i retard temporal

La consulta usa `joc.lector.book.statistic.snapshot`, no el comptador viu. Un mes només es tanca quan ja ha finalitzat. En el primer tancament es congelen les files que arriben al llindar i es registra el mes en `joc.lector.book.statistic.snapshot.period`, fins i tot si totes les files queden suprimides.

Este retard impedix mostrar recomptes provisionals o el mes actual. La instantània no guarda historial de canvis, moment d’actualització ni files amb valors de l’1 al 9. Una vegada tancat un mes, consultes posteriors retornen la mateixa instantània.

## Destinatari i control d’accés

L’endpoint `/joc_lector/api/public/anonymous-book-statistics` conserva la ruta per compatibilitat, però ja no és públic: requerix una sessió Odoo i el grup independent `group_joc_lector_global_statistics_reader`. Este grup no implica grups docents, de centre o d’administració.

La consulta és fixa. No accepta filtres per centre, classe, docent, alumne o territori, ni granularitats alternatives. La resposta només conté `isbn`, `book_title`, `book_author`, `language`, `category`, `period` i `validated_reading_count`. No retorna `bibliographic_key`, IDs Odoo, zeros o dates d’actualització.

## Llindar, diferenciació i reidentificació

El llindar mínim és 10 per llibre i mes. Si una combinació no hi arriba quan es tanca el període, no es publica ni s’indica que existix. No s’intenta completar el grup amb informació de centres o classes.

La instantània única per mes, el retard temporal, l’absència de filtres, la supressió definitiva de grups menuts i la falta d’historial reduïxen els atacs per diferències entre consultes. No eliminen qualsevol risc contextual: un llibre singular o una combinació bibliogràfica inusual encara requerix revisió periòdica del DPD.

## Limitacions i reconstrucció històrica

No hi ha encara una tasca programada que tanque automàticament el mes immediatament després de finalitzar; el primer usuari autoritzat que consulta genera el tancament immutable. Cal valorar un cron controlat abans de producció.

`scripts/rebuild_anonymous_book_statistics.py` continua en dry-run per defecte. Només incorpora lectures històriques al magatzem viu quan s’activa explícitament i no s’ha d’executar en producció sense validació prèvia en staging.

## Proves

Les proves cobreixen flags d’investigació, opt-in del centre, idempotència, retirades, canvi de llibre, no-negativitat, llindar, mes obert, instantània tancada, allowlist, absència de filtres i control d’accés específic. Les proves HTTP Odoo requerixen el runtime real per considerar-se superades.
