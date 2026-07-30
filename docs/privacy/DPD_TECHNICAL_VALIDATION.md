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

## Identificació i traçabilitat de l'evidència

| Element | Evidència revisada | Resultat tècnic |
|---|---|---|
| Configuració d'investigació | `services/privacy.py` i configuració Flutter | desactivada per defecte i dependent de doble bandera |
| Contribució del centre | model i formulari de centre | opt-in independent, `false` per a centres nous |
| Idempotència | `models/joc_lectura.py` | bloqueig de lectura, marcador i increment/decrement segur |
| Magatzem agregat | `models/joc_anonymous_book_statistic.py` | sense relacions educatives ni metadades d'accés |
| Publicació | models d'instantània i `controllers/public.py` | només mesos tancats, llindar 10 i allowlist |
| Autorització | `security/security.xml` i proves HTTP | grup exclusiu sense herència de rols educatius |
| Client | servicis de privacitat i logout Flutter | sessió protegida segons plataforma i purga local |
| Proves | suites Odoo i Flutter executades el 22-07-2026 | Odoo real: 20 casos/24 proves, 0 errors; controls Flutter superats |

## Criteris de validació proposats

El dictamen del DPD pot considerar **apte amb condicions** el pilot únicament si, abans d'activar el primer centre, queden documentats: responsable i encarregat; base jurídica; acord de l'article 28; inventari de subencarregats; ubicació i garanties; terminis de dades, logs i backups; persones amb rol estadístic; protocol de drets i incidents; i prova de singularitat feta dins de producció sense exportar lectures individuals.

Són criteris de no acceptació: habilitar estadístiques per defecte; assignar el rol global a docents o administradors generals; publicar el mes obert; reduir el llindar; afegir filtres territorials o educatius; activar investigació; o activar evidències fotogràfiques sense disseny específic.

## Resultat de la validació tècnica

**Resultat: favorable condicionat des del punt de vista tècnic.** Les salvaguardes descrites estan implementades i provades, però no resolen les decisions organitzatives i jurídiques enumerades. Este resultat no equival a aprovació del DPD, EIPD completa, certificació ENS ni autorització institucional.

## Full de resolució del DPD

| Decisió | Opció / observacions | Data i signatura |
|---|---|---|
| Pilot educatiu | ☐ favorable ☐ favorable amb condicions ☐ desfavorable | |
| Recomptes globals | ☐ autoritzats ☐ ajornats ☐ no autoritzats | |
| Llindar i dimensions | | |
| Retenció aprovada | | |
| Rol estadístic autoritzat a | | |
| EIPD completa | ☐ necessària ☐ no necessària; motivació: | |
