# Mapa de flux de dades

## Funcionament educatiu ordinari

1. El centre crea classes i autoritza professorat en Odoo.
2. Odoo genera codis; la correspondència amb identitats reals queda fora de Joc Lector sota control del centre.
3. Flutter envia credencials per HTTPS i rep un token. Odoo només conserva el hash del token.
4. Flutter guarda lectures/evidència textual localment i les sincronitza amb Odoo.
5. El docent autenticat revisa la lectura. L’alumnat no pot modificar al servidor l’estat docent ni publicar.
6. Una ressenya només passa a `published` mitjançant `action_publish` d’un docent assignat i després del control preventiu.
7. La web/JSON pública consulta únicament ressenyes actives, aprovades, publicables i amb estat `published`; el DTO exclou identitat, classe, centre, dates, punts i evidències.

## Estadístiques de centre

Odoo calcula comptadors operatius per al centre. No són exportacions d’investigació i continuen subjectes als permisos del centre.

## Recomptes bibliogràfics globals

1. Una lectura passa per primera vegada a `acceptada` per decisió docent.
2. Si la flag global i l’opció del centre estan actives —desactivada per defecte en centres nous—, la lectura queda marcada internament com a comptada.
3. Una operació SQL atòmica incrementa la fila `clau bibliogràfica + mes`; no es crea una fila per lectura.
4. La taula agregada no té claus cap a alumnat, lectura, classe, centre, docent o ressenya.
5. Mentre existix la lectura educativa, el marcador manté la possibilitat tècnica de corregir el recompte si s’anul·la o canvia el llibre.
6. En finalitzar el mes es crea una instantània immutable: només incorpora files que en el moment del tancament tenen almenys 10 lectures.
7. L’API requerix el rol estadístic específic, consulta només la instantània i no accepta filtres o granularitats alternatives.

La resposta destinatària no conté textos, trajectòries, identitats, clau bibliogràfica interna ni IDs. El procés d’origen continua dins del context educatiu pseudonimitzat i no activa el mode d’investigació.

## Investigació

`research_approved=false` i `research_enabled=false` per defecte. Una investigació futura amb dades personals, pseudonimitzades, textos o trajectòries no es pot executar fins que les dos banderes estiguen autoritzades. Açò és independent dels recomptes bibliogràfics anònims ordinaris.

## Fluxos externs comprovats

- Flutter → `https://provestalens.es`.
- Backend → Open Library per metadades bibliogràfiques.
- Odoo → SMTP configurat per correus transaccionals. El proveïdor concret no consta al repositori.
- Navegador → URL de portada d’Open Library quan el catàleg usa eixa font.

## Inventari per frontera i protecció

| Origen → destinatari | Dades | Finalitat | Protecció / exclusió |
|---|---|---|---|
| alumnat → Flutter | codis, pseudònim, lectures i text opcional | activitat educativa | sense nom/correu; cache purgada en logout |
| Flutter → Odoo | token, lectures, progrés i ressenyes | sincronització | HTTPS; Bearer; l'alumnat no fixa validació/publicació |
| docent → Odoo | credencial, decisions i comentaris | revisió educativa | autorització de classe; sessió amb caducitat |
| Odoo → web pública | ressenya aprovada i bibliografia | difusió educativa opcional | allowlist; sense persona, centre, classe o data precisa |
| Odoo educatiu → comptador viu | bibliografia, mes i increment | agregació global opcional | opt-in; operació atòmica; sense FK educativa al comptador |
| comptador viu → instantània | camps bibliogràfics i total | consulta estadística | mes tancat; supressió <10; sense historial |
| instantània → rol global | allowlist de set camps | millora global | autenticació específica; sense filtres ni IDs |
| Odoo → Open Library | consulta bibliogràfica | completar metadades | no enviar pseudònim, codi, ressenya o evidència |
| Odoo → SMTP | correu transaccional | invitacions i avisos | proveïdor, contracte i retenció pendents |
| infraestructura → logs/backups | trànsit i còpia de dades | seguretat/recuperació | accés, xifrat i retenció pendents de verificar |

## Cicle de vida resumit

| Fase | Estat de la dada | Acció de control |
|---|---|---|
| alta | pseudònim i codis actius | centre custodia la correspondència externa |
| ús | lectura pseudonimitzada | permisos d'alumne i classe |
| revisió | decisió docent | autoria i estat protegits |
| publicació opcional | ressenya seleccionada | revisió humana i DTO mínim |
| contribució opcional | marcador en lectura + total agregat | centre opt-in; idempotència |
| tancament mensual | instantània ≥10 | congelació, retard i accés exclusiu |
| baixa | accés revocat i contingut retirat | conservació/supressió segons instrucció aprovada |

## Punts de confiança i riscos residuals

La separació entre el centre i Joc Lector reduïx identificadors directes, però el centre pot reidentificar el pseudònim. El dispositiu, els logs i els backups poden contindre dades personals. El text lliure pot revelar identitat malgrat els avisos. Els recomptes publicables no tenen identificadors, però llibres singulars poden crear inferències contextuals. Estes fronteres justifiquen controls organitzatius, retenció i revisió del DPD a més dels controls de codi.
