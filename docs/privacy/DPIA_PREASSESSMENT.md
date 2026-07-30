# ESBORRANY — Preavaluació d’impacte (EIPD)

**Pendent de validació pel responsable i el DPD. No és una EIPD aprovada.**

Factors observats: persones menors d’edat, seguiment sistemàtic d’activitat educativa, pseudonimització reversible fora del sistema pel centre, textos lliures i possible publicació. Factors reductors: absència d’identificadors directes d’alumnat, separació de la taula de correspondència, permisos per classe, publicació privada per defecte i investigació desactivada.

Els recomptes bibliogràfics estan separats en un magatzem agregat intern i una instantània mensual consultable. La lectura educativa pseudonimitzada conserva un marcador tècnic per a idempotència i correccions; per tant, no s’afirma que tot el procés siga irreversible mentre esta relació existix. La instantània només mostra períodes tancats i files ≥10, sense filtres educatius, claus internes o historial. Cal validar amb el DPD el risc de diferenciació, llibres singulars, regla de congelació i combinacions bibliogràfiques abans del pilot.

Conclusió preliminar: cal consulta formal al DPD per decidir si és obligatòria una EIPD completa abans del pilot. Cal aportar arquitectura, responsables, base jurídica, volums, infraestructura, backups, logs, proveïdors, retenció, exercici de drets, proves de permisos i escenaris d’abús.

## Cribratge de necessitat

| Criteri orientatiu | Presència | Motiu |
|---|---|---|
| persones vulnerables | sí | alumnat, previsiblement menor d'edat |
| observació sistemàtica | sí | trajectòria lectora, progrés i validacions |
| perfil o avaluació | parcial | puntuació i seguiment educatiu, no comercial |
| dades a gran escala | per determinar | depén de centres, alumnat, duració i volum del pilot |
| combinació de conjunts | limitada | centre conserva separadament la correspondència real |
| ús innovador / nova tecnologia | moderat | app educativa amb sincronització i publicació opcional |
| impediment d'un dret o servici | baix-moderat | cal aclarir conseqüències educatives i alternatives |
| dades especialment protegides | no previstes | el text lliure podria introduir-les accidentalment |

La concurrència de menors, seguiment sistemàtic i volum encara desconegut fa prudent presumir que una EIPD completa pot ser necessària fins que el DPD motive el contrari.

## Necessitat i proporcionalitat

La finalitat educativa pot assolir-se sense identitat directa en la plataforma, però continua requerint activitat pseudonimitzada perquè alumne i docent recuperen el passaport i corregisquen lectures. Els recomptes globals no necessiten trajectòries: s'han separat en totals bibliogràfics, amb contribució del centre desactivada per defecte. Les evidències fotogràfiques no són necessàries en l'estat actual i romanen desactivades.

Abans del pilot s'ha de justificar per què cada camp, data, termini i accés és necessari; confirmar que no hi ha una alternativa menys intrusiva; i documentar com pot continuar l'activitat educativa quan el centre no contribuïx als recomptes.

## Escenaris de risc

| Risc | Prob. | Impacte | Mesures existents | Risc residual / decisió |
|---|---|---|---|---|
| accés creuat entre centres/classes | baixa-mitjana | alt | regles, rols i tests | revisar permisos després de cada migració |
| robatori de token/dispositiu | mitjana | alt | hash, SecureStorage compatible, caducitat, logout | reduir vigència alumnat i provar revocació |
| identificació en text públic | mitjana | alt | privat per defecte, revisió docent, detector | formació i mostreig periòdic |
| força bruta de codis | mitjana | alt | errors uniformes | falta limitació distribuïda i monitoratge |
| exposició en logs/backups | desconeguda | alt | controls no auditats | bloqueig contractual i tècnic abans del pilot |
| inferència per llibre singular | baixa-mitjana | mitjà-alt | ≥10, mes tancat, sense filtres/historial | DPD ha d'aprovar dimensions i prova de singularitat |
| reutilització com a investigació | baixa | alt | doble bandera false i separació funcional | governança i revisió de canvis |
| conservació excessiva | alta si no es resol | alt | baixa/revocació i política provisional | fixar terminis i automatitzar purga |
| tercer bibliogràfic o SMTP | desconeguda | mitjà | minimització de consulta | inventari, contractes i transferències |

## Pla de consulta i decisió

El responsable ha d'entregar al DPD: volum i edats; registre d'activitats; base jurídica; contracte d'encàrrec; inventari de proveïdors; arquitectura i fluxos; matriu de permisos; terminis; configuració de logs/backups; procediments de drets i incidents; resultat de proves; i mostra de la informació per a famílies.

El DPD haurà de decidir motivadament: (a) si cal EIPD completa; (b) condicions del pilot; (c) si s'activen recomptes; (d) llindar, dimensions i retenció; i (e) si cal consulta prèvia a l'autoritat quan persistisca risc alt no mitigable.

## Conclusió de la preavaluació

**Recomanació: efectuar una EIPD completa o obtindre una decisió formal i motivada del DPD abans de tractar dades reals d'un pilot ampli.** El codi incorpora mesures rellevants, però els riscos de menors, text lliure, autenticació per codis, infraestructura no auditada i conservació sense termini impedixen tancar favorablement l'avaluació només amb mesures de software.
