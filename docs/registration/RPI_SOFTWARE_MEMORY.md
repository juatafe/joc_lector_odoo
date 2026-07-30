# Memòria tècnica de programari

## 1. Títol de l’obra

**Joc Lector**.

## 2. Versió

Versió funcional 1.0.0. Versió Flutter declarada `1.0.0+2`; versió tècnica del mòdul Odoo `16.0.5.0.0`. La congelació és conceptual i no implica encara tag o assentament registral.

## 3. Autor

Juan Bautista Talens Felis, autor, impulsor i desenvolupador principal del programari original. Aquesta menció no és una determinació jurídica definitiva dels drets d’explotació.

## 4. Data

30 de juliol de 2026, data de la congelació documental. L’historial Git comença l’1 de juliol de 2026 en Odoo i el 3 de juliol de 2026 en Flutter.

## 5. Finalitat

Facilitar l’acompanyament de l’hàbit lector mitjançant un passaport de lectures, revisió docent, punts, reptes i ressenyes privades o publicades de manera anonimitzada.

## 6. Descripció general

Solució client-servidor formada per una aplicació Flutter i un mòdul Odoo 16 amb PostgreSQL. Presenta espais diferenciats per a centre, administració TIC, professorat i alumnat.

## 7. Problema educatiu

Centralitza el seguiment lector i la retroalimentació docent, evita registres dispersos i aporta activitats motivadores. Reduïx la necessitat d’identitat digital de l’alumnat.

## 8. Perfils d’usuari

Administració TIC del centre, professorat autoritzat, alumnat pseudonimitzat i visitants de contingut públic anonimitzat.

## 9. Funcionalitats principals

Alta i configuració de centre, gestió de professorat, classes i credencials, passaport, registre i importació de lectures, ressenyes, validació docent, punts, rànquing, reptes, catàleg públic i controls de baixa/privacitat.

## 10. Arquitectura Flutter + Odoo

Flutter consumix una API HTTPS d’Odoo. Odoo autentica, aplica regles i persistix en PostgreSQL. Vegeu `TECHNICAL_ARCHITECTURE.md`.

## 11. Tecnologies i llenguatges

Dart, Flutter, Python 3, Odoo 16, XML/QWeb, CSV, HTTP/JSON, HTML/CSS de plataforma i PostgreSQL.

## 12. Estructura dels repositoris

Flutter: `lib/config`, `i18n`, `models`, `screens`, `services`, `theme`, `widgets`, plataformes, `assets`, `web` i `test`. Odoo: `controllers`, `models`, `services`, `views`, `security`, `data`, `scripts`, `tests` i `docs`.

## 13. Models principals

Centre, professor, relació professor-centre, classe, alumne, matrícula, passaport, llibre, lectura, ressenya, repte, participació, premi, moviment de punts, tarifa, sessions/tokens i recomptes bibliogràfics agregats.

## 14. Flux de centre, docent i alumnat

El centre registra l’accés TIC; l’administració aprova professorat; el docent crea classes i credencials; l’alumne entra amb codis i pseudònim. La correspondència amb identitat real queda fora de Joc Lector.

## 15. Lectura i validació

L’alumne registra llibre, pàgines i ressenya i envia la lectura. El docent valida, demana ampliació o no accepta. La validació desencadena punts i progrés segons regles configurades.

## 16. Publicació de ressenyes

Privada per defecte. Requerix revisió i autorització docent. La resposta pública elimina identificadors educatius i personals i conserva únicament dades bibliogràfiques i text admés.

## 17. Mesures de privacitat

Minimització, pseudonimització, separació de la taula d’identitats, informació per rols, publicació mediada, configuracions restrictives i recomptes agregats amb llindar. No s’efectua una nova auditoria general en aquesta memòria.

## 18. Mesures de seguretat

HTTPS previst, tokens aleatoris, hash de tokens persistents, emmagatzematge segur al client, autorització per rol i àmbit, revocació de sessions i validacions del servidor. No s’afirma certificació ENS.

## 19. Estadístiques agregades

No hi ha analítica educativa general activa per defecte. El codi conté recomptes bibliogràfics agregats: l’interruptor tècnic global està disponible, però cada centre té la participació desactivada per defecte i l’hauria d’activar expressament. Aquesta versió documental no activa ni reconstruïx recomptes.

## 20. Investigació

La investigació formal està desactivada i no aprovada en la configuració. La càrrega d’evidències i l’API antiga també estan desactivades. No s’han implementat canvis en aquestes funcions.

## 21. Entorn de desenvolupament

Repositoris Git locals. Durant la fase de desenvolupament i proves s’ha utilitzat un servidor personal connectat a infraestructura de xarxa de la Universitat Politècnica de València amb autorització tècnica per a eixa finalitat. No s’ha iniciat un servici ordinari amb alumnat real.

## 22. Dependències de tercers

Flutter/Dart i paquets de pub.dev; Odoo, PostgreSQL, Python, llibreries del servidor i servicis bibliogràfics. Vegeu `THIRD_PARTY_COMPONENTS.md`.

## 23. Elements originals

Juan Bautista Talens Felis ha concebut, dirigit, integrat, revisat i validat la lògica Flutter, els models i controladors Odoo, els fluxos educatius, servicis, textos, proves i documentació amb assistència auxiliar de ferramentes d’IA. No s’han identificat altres desenvolupadors humans. La il·lustració `escola_publica.png` és generativa i no es reivindica com a obra gràfica humana independent; la icona SVG és un disseny vectorial creat des de zero dins del projecte i les icones raster en deriven.

## 24. Limitacions actuals

Validació externa pendent; absència de servici ordinari; política i titularitat per formalitzar; procedència d’actius pendent; entorn de proves personal; dependències del servidor no fixades; baixes que poden ser lògiques i no esborrat físic; cap afirmació de conformitat o aval institucional.

## 25. Estat del projecte

Desenvolupament i validació externa. Aplicació gratuïta en fase prèvia a una possible transferència. No oficial, patrocinada o avalada per UPV o GVA.

## 26. Relació de fitxers aportats

El paquet RPI proposat conté el codi font Flutter, el mòdul Odoo complet, tots els scripts tècnics —incloses migracions, reconstrucció, proves i helpers—, manifests, dependències, configuracions sense secrets, recursos amb procedència confirmada, proves i documentació registral. Els literals sensibles de fixtures o exemples se sanejaran únicament en la còpia registral. `RPI_FILE_MANIFEST.csv`, `RPI_BUILD_INFO.txt` i `RPI_SHA256SUMS.txt` descriuen específicament aquest paquet.

El paquet ANECA manté metadades independents (`ANECA_FILE_MANIFEST.csv`, `ANECA_BUILD_INFO.txt` i `ANECA_SHA256SUMS.txt`). Quan existixen les dues construccions, `SHA256SUMS_ALL.txt` cobreix els quatre arxius comprimits i les sis metadades específiques. Cada construcció es prepara i valida en un directori temporal i només es publica després de comprovar payload, rutes obligatòries, secrets, equivalència ZIP/TAR i hashes.

Només s’exclouen repositoris Git, secrets, cachés, compilacions, dades, logs, còpies, evidències pujades, metadades de repositori no necessàries i artefactes temporals.

## Reserva

Aquesta memòria descriu tècnicament l’obra i la informació facilitada. No substituïx assessorament jurídic, no confirma titularitat exclusiva i no acredita patrocini, aprovació o caràcter oficial.
