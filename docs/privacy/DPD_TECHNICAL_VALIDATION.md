# Informe tècnic per a validació del DPD

Data de preparació: 2026-07-22.

**Este document no és una aprovació del DPD ni una resolució jurídica.** Recull evidències tècniques perquè el responsable i el DPD puguen validar o rebutjar el disseny.

## Abast comprovat

- L’origen continua sent una lectura educativa pseudonimitzada sotmesa als permisos del centre.
- La lectura conserva `anonymous_statistics_counted`, `anonymous_statistics_period` i la relació amb el llibre; per tant, el procés intern no es qualifica d’irrevocable.
- El magatzem viu només conté bibliografia, mes i recompte, sense claus foranes educatives.
- La consulta externa usa una instantània mensual tancada i no el comptador viu.
- El mes actual, els valors d’1 a 9, els zeros, la clau bibliogràfica interna, els IDs i les dates d’actualització no es retornen.
- La consulta no admet filtres ni agrupacions alternatives.
- L’accés requerix el grup independent `group_joc_lector_global_statistics_reader`, sense permisos educatius heretats.
- Els centres nous tenen la contribució desactivada per defecte.
- `research_enabled=false` i `research_approved=false` continuen desactivats.

## Decisions tècniques proposades al DPD

| Qüestió | Mesura implementada | Valoració pendent |
|---|---|---|
| Llindar | supressió definitiva si hi ha menys de 10 lectures en tancar el mes | confirmar que 10 és suficient per al volum pilot |
| Temporalitat | instantània mensual, mai el mes obert | confirmar si cal retard addicional |
| Diferenciació | una única granularitat, sense filtres ni historial | revisar risc de llibres singulars |
| Dimensions | ISBN, títol, autoria, llengua i categoria | valorar retirar llengua o categoria de la resposta |
| Correccions | el magatzem viu es corregix; la instantània tancada no es reescriu | validar equilibri entre exactitud i resistència diferencial |
| Activació | opt-in administratiu del centre, `false` per defecte | aprovar text informatiu i governança |
| Accés | rol exclusiu assignat manualment | designar persones, revisió periòdica i revocació |
| Conservació | encara sense termini automàtic aprovat | fixar termini del magatzem i instantànies |

## Limitacions que impedixen declarar aprovació

- No consta signatura o dictamen del DPD.
- No s’ha determinat el volum real per llibre i mes del pilot.
- No s’ha executat encara una prova de singularitat sobre dades de producció, que no s’ha d’exportar per fer-la.
- El tancament mensual es genera en el primer accés autoritzat; convé valorar una tasca programada controlada.
- Backups, logs i terminis d’infraestructura continuen pendents de validació administrativa.

## Proposta de resolució

Abans d’habilitar centres en producció, el DPD hauria de deixar constància de: llindar aprovat, dimensions publicables, regla de congelació, termini, persones amb rol estadístic i periodicitat de revisió. Fins aleshores, els centres continuen amb `anonymous_book_statistics_enabled=false`.
