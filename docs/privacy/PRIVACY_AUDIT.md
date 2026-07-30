# Auditoria tècnica de privacitat de Joc Lector

Data de revisió del codi: 2026-07-22. Abast: mòdul Odoo `joc_lector_odoo` i app Flutter `app-joc-lector`. Este document descriu el codi inspeccionat; no acredita compliment jurídic ni l’estat de la infraestructura de producció.

| Dada | Persona | Origen | Finalitat actual | Emmagatzematge | Accés | Endpoint principal | Obligatòria | Conservació actual | Risc / acció |
|---|---|---|---|---|---|---|---|---|---|
| Codi individual, `app_uid`, pseudònim | alumnat | centre/app | autenticació pseudonimitzada | Odoo `joc.lector.alumne`; context local Flutter | alumnat autenticat i docents de la classe | `alumne/entrar_classe` | sí | sense purga automàtica | Alta: codi persistent en clar; limitar intents i definir rotació |
| Token d’alumnat | alumnat | Odoo | sessió API | hash SHA-256 en Odoo; SecureStorage on siga compatible i fallback web | titular | APIs d’alumnat | sí | fins 365 dies o revocació | Logout revoca al servidor i purga local; queda pendent reduir la caducitat |
| Token docent/admin centre | professorat/centre | Odoo | sessió API | hash en Odoo; SecureStorage mòbil, fallback web | titular | APIs docent/institucional | sí | 30 dies docent; 7 dies admin | Corregit: admin mòbil passa a SecureStorage; verificar en pilot tots els fluxos de revocació remota |
| Correu i nom docent | professorat | sol·licitud/centre | autorització i avisos | Odoo | centre i personal autoritzat | API institucional | sí | sense termini automàtic | Definir baixa i retenció; hi ha desactivació i revocació de tokens |
| Centre, classes, matrícules | centre/alumnat | centre/docent | organització educativa | Odoo; caches Flutter | centre/docents assignats | APIs institucional/docent | sí | desactivació, sense purga | Regles Odoo revisades; afegides regles de ressenya; auditar resta de models |
| Lectures, progrés, punts i reptes | alumnat | app/docent | passaport lector | Odoo i SharedPreferences | alumnat i docents autoritzats | `sync/lectures`, reptes, passaport | sí | sense termini automàtic | Alta: moltes dades locals; ara s’esborren en logout d’alumnat |
| Text de ressenya | alumnat | app | revisió educativa; publicació opcional | Odoo i cache local | privat per defecte | sync/validació/web pública | opcional | sense termini automàtic | Corregit: publicació només docent, estat explícit i detector preventiu |
| Evidència textual | alumnat | app | comprovar lectura | Odoo `evidencia_text` i local | alumnat/docent | `sync/lectures` | opcional | sense termini automàtic | Privada; exclosa del DTO públic i investigació |
| URL/foto d’evidència | alumnat | client | no hi ha magatzem segur implementat | camp `evidencia_url`; no hi ha binari d’imatge de lectura | indeterminat | `sync/lectures` | no | indeterminat | Crítica: entrada desactivada; falta magatzem privat, MIME, mida, EXIF i descàrrega autoritzada |
| IP, user-agent i ruta | totes | Apache/Odoo | operació i seguretat | logs d’infraestructura | administració tècnica | totes | automàtica | no comprovada | Alta: definir minimització, accés i rotació amb l’operador |
| Còpies de seguretat | totes | infraestructura | recuperació | servidor/operador | administració tècnica | no aplica | automàtica | no comprovada | Alta: no hi ha purga automàtica demostrada; bloqueig abans del pilot |
| Consultes bibliogràfiques | usuari | cerca de llibre | completar catàleg | Open Library rep la consulta des del servidor | servici extern | book lookup | opcional | segons tercer | Documentar Open Library i evitar incloure pseudònims/codis en la consulta |
| Correus transaccionals/PDF | professorat/centre | Odoo | codis, invitacions i reptes | Odoo `mail.mail`, SMTP configurat | destinataris i operador | endpoints de correu | segons acció | segons Odoo/SMTP | Contracte i retenció SMTP pendents; no documentar proveïdor no verificat |
| Recompte bibliogràfic agregat | resultat destinatari sense identificadors personals | primera validació docent d’una lectura pseudonimitzada | conéixer interés global per llibres i millorar catàleg/reptes | magatzem intern `joc.lector.anonymous.book.statistic` i instantània mensual | només rol estadístic específic; files ≥10 | `api/public/anonymous-book-statistics`, autenticat malgrat la ruta històrica | opt-in del centre, `false` per defecte | sense termini automàtic aprovat | El magatzem viu és mutable; la consulta només usa mesos tancats, sense filtres, IDs, clau interna ni historial |
| Marcador de comptabilització | alumnat pseudonimitzat | Odoo | idempotència i correcció del recompte | lectura educativa original | mateixos permisos que la lectura | cap endpoint estadístic | tècnic | vida de la lectura | Manté una relació tècnica amb la contribució mentre existix la lectura; no s’exposa en la instantània consultable |

## Troballes prioritàries

1. **Crítica, corregida en codi:** l’API antiga acceptava autenticació provisional per `app_uid`; ara les operacions personals exigixen Bearer i els fluxos antics de login/alta/recuperació estan desactivats per defecte. El DTO públic és una allowlist de cinc camps.
2. **Crítica, corregida en codi:** l’alumnat podia enviar `publicable` i estat de validació. El servidor els força a privat/pendent.
3. **Alta, corregida en codi:** no hi havia estat de publicació ni validació docent vinculada. Ara hi ha `publication_state`, docent i data de revisió.
4. **Alta, parcial:** les evidències URL queden desactivades; falta una implementació privada completa.
5. **Alta, pendent:** no s’ha verificat política de backups, logs, SMTP ni contractes/subencarregats.
6. **Alta, pendent:** falta limitació d’intents distribuïda per a l’entrada de l’alumnat; s’han uniformitzat errors per reduir enumeració.
7. **Mitjana, corregida:** logs client mostraven pistes de token i IDs; eliminats.
8. **Mitjana, corregida:** logout d’alumnat conservava lectures i passaport locals; ara es purguen claus de sessió.
9. **Mitjana, parcial:** els nous slugs públics usen un valor aleatori i ja no l’ID Odoo; cal rotar de manera controlada els slugs històrics abans del pilot si n’existixen.
10. **Corregit:** els recomptes globals tenen flag independent, opt-in del centre, comptador atòmic i instantànies mensuals tancades accessibles només amb un rol específic.

## Metodologia i límits

La revisió ha inclòs models, controladors, regles i grups Odoo; servicis de sessió i privacitat Flutter; DTO públic; documentació; migració i proves automatitzades. També s'ha verificat el desplegament funcional, però no s'ha inspeccionat contractualment el proveïdor, la configuració completa de PostgreSQL, els backups, SMTP, rotació de logs ni dispositius dels centres. Les conclusions sobre estos elements són pendents, no controls negatius demostrats.

Escala: **crítica** permet accés, alteració o divulgació personal significativa; **alta** afecta menors o controls estructurals; **mitjana** reduïx defensa o transparència; **baixa** és millora de maduresa.

## Controls comprovats

| Àrea | Control actual | Estat | Evidència / seguiment |
|---|---|---|---|
| Minimització | accés d'alumnat sense identitat directa | implementat | models, DTO i política |
| Autenticació | Bearer en operacions personals; hash del token | implementat | controladors i models de token |
| Autorització | separació per centre/classe i rol estadístic exclusiu | implementat | regles, grups i proves HTTP |
| Ressenyes | privades; publicació docent explícita | implementat | estat de publicació i accions |
| Evidències | foto/URL desactivada | contenció implementada | no activar sense projecte específic |
| Dispositiu | purga local en logout | implementat | tests Flutter |
| Estadística global | opt-in, agregació, retard, llindar i allowlist | implementat | models, endpoint i proves |
| Investigació | doble bandera desactivada | implementat | configuració i proves |
| Retenció | política provisional | pendent | requerix decisió i automatització |
| Proveïdors | inventari documental inicial | pendent de contractes | bloqueig administratiu |
| Incidents i drets | procediments documentats | parcial | simular casos i assignar responsables |

## Pla de tractament prioritzat

1. **Abans del pilot:** completar responsable/DPD, article 28, subencarregats, transferències, retenció, backup, logs, SMTP i base jurídica.
2. **Abans d'activar recomptes:** dictamen DPD, prova de singularitat interna, aprovació de dimensions i llindar, assignació nominal del rol i tancament mensual controlat.
3. **Durant el pilot:** revisar accessos, revocacions, intents d'entrada, ressenyes publicades i incidències; registrar les decisions.
4. **Abans d'escalar:** valorar EIPD completa, ENS aplicable, automatitzar retenció i fer prova de restauració i resposta a drets.

## Conclusió

El codi ha reduït de manera substancial els riscos immediats i separa funcionament educatiu, recomptes bibliogràfics i investigació. L'estat tècnic és compatible amb un pilot controlat **només després** de tancar els bloquejos organitzatius. No es pot declarar compliment integral ni autorització del tractament únicament amb esta auditoria.
