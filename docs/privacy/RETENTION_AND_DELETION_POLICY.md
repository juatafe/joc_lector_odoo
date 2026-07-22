# Política de conservació i eliminació

No hi ha terminis automàtics complets demostrats; per tant, este document és una política tècnica provisional i no promet terminis que el sistema no complix.

| Element | Comportament actual | Acció necessària |
|---|---|---|
| Compte/pseudònim lector | `active=False`, tancament de matrícules i revocació de tokens en fluxos de baixa/exportació | acordar quan anonimitzar o eliminar definitivament |
| Classe | es desactiva i tanca matrícules; no fa cascada destructiva | definir revisió i purga posterior |
| Lectura/ressenya | es conserva; ressenya pública es pot retirar immediatament | definir termini educatiu i purga/anonimització |
| Evidència textual | vinculada a lectura | eliminar amb la lectura o abans segons instrucció del centre |
| Evidència fotogràfica | càrrega desactivada | no activar sense termini, EXIF, MIME, mida i descàrrega privada |
| Punts/reptes | es conserven per coherència del passaport | decidir anonimització en baixa |
| Tokens | caducitat/revocació; hash al servidor | afegir revocació remota en logout |
| Cache Flutter alumnat | passaport, lectures, seguiments i notificacions | s’elimina en logout des d’esta intervenció |
| Logs | configuració externa no auditada | bloqueig: acordar accés i rotació amb l’operador |
| Backups | configuració externa no auditada | bloqueig: inventari, xifrat, restauració i purga automàtica |
| Magatzem de recomptes bibliogràfics | bibliografia normalitzada, mes i recompte; mutable per correccions | acordar termini global i revisió del risc residual |
| Instantània mensual consultable | només períodes tancats i files ≥10; queda congelada sense historial de canvis | acordar termini de publicació i eliminació global, no individual |
| Marcador estadístic en lectura | booleà i mes tècnic per evitar duplicats i corregir anul·lacions | s’elimina o anonimitza amb la lectura educativa segons la decisió del responsable |

Cap baixa ha d’executar un `cascade` nou sense una prova de dependències. Primer es revoca l’accés i es retira el contingut públic; després el responsable decidix conservació, anonimització o eliminació.

El magatzem agregat i la instantània no tenen claus cap a persones, però la lectura educativa conserva temporalment el marcador que permet corregir la seua contribució. Si es declara no vàlida abans del tancament mensual, el recompte viu es decrementa. Si el mes ja està congelat, la instantània no es reescriu: així no revela diferències successives, però cal que el responsable i el DPD validen esta regla de conservació.
