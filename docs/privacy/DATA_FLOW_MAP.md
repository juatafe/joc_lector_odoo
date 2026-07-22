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
