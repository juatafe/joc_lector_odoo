# Manual funcional de Joc Lector 1.0.0

Aquest manual descriu només fluxos identificats en el codi Flutter i els controladors Odoo. Els noms exactes poden variar lleument segons rol i amplària de pantalla.

## Centre i administració TIC

1. Des de la selecció de rol, entrar a l’accés de centre.
2. En “Registrar centre”, introduir les dades institucionals sol·licitades. El backend valida el correu i crea el procés d’accés.
3. La persona responsable TIC entra al panell amb el mecanisme de codi d’administració, que es pot validar o reenviar.
4. Des del panell consulta configuració, professorat, sol·licituds i classes. Pot convidar professorat, acceptar o rebutjar sol·licituds, assignar rol o desactivar accessos.
5. La configuració inclou opcions de privacitat. Els recomptes bibliogràfics anònims són voluntaris per centre i estan desactivats per defecte. No s’han d’activar investigació, evidències ni API antiga.

## Professorat

1. El docent sol·licita accés a un centre o usa una invitació.
2. Després de l’aprovació, inicia sessió amb correu professional i codi de verificació.
3. En “Classes” crea una classe i consulta el detall. El sistema genera el codi de classe.
4. En alumnat pot crear credencials pseudonimitzades i mostrar o reenviar la informació d’accés. El docent conserva fora de la plataforma la correspondència amb l’alumne real.
5. Pot tancar o eliminar una classe segons les accions disponibles; el backend desactiva registres relacionats en els fluxos de baixa. L’eliminació definitiva de dades dependents no s’ha de donar per garantida si la interfície només fa baixa lògica.

## Accés de l’alumnat i passaport

1. L’alumne entra des del rol corresponent o l’entrada directa de passaport.
2. Introduïx codi de classe, codi individual i, quan es demana, pseudònim visible.
3. En la primera vinculació revisa i accepta la informació de privacitat. Per a menors de 14 anys, la pantalla indica que família o representant legal hauria de revisar-la.
4. El passaport mostra lectures, estat de revisió, pàgines validades, punts i accessos a reptes/rànquing quan hi ha vinculació amb centre.
5. També hi ha importació del passaport i espai local; les funcions amb punts i validació docent exigixen connexió amb classe.

## Registrar una lectura i ressenya

1. En el passaport, prémer l’acció d’afegir llibre.
2. Introduir o seleccionar dades bibliogràfiques; el codi contempla consulta de catàlegs externs i vinculació amb el catàleg.
3. Completar seguiment, pàgines i, si escau, ressenya. L’evidència fotogràfica existeix com a pantalla/flux però la càrrega d’evidències està desactivada per configuració i no s’ha d’activar.
4. Enviar la lectura per a revisió. L’estat passa a pendent.

## Validació docent, punts i reptes

1. El docent obri “Validacions pendents” i el detall de la lectura.
2. Pot validar, demanar ampliació o no acceptar. La validació actualitza la lectura.
3. Els punts es calculen mitjançant la tarifa i el servici de puntuació del backend; les lectures validades alimenten progrés i rànquing.
4. El docent pot crear i gestionar reptes de llibres, pàgines, ressenyes, període, col·lecció, lectures concretes, gimcana, enigma, bingo o personalitzat, segons el formulari implementat.
5. L’alumnat consulta reptes actius i el seu progrés. No s’afirma cap recompensa no reflectida en la configuració.

## Publicació de ressenyes

Les ressenyes són privades per defecte. El docent revisa el text i només pot autoritzar-ne la publicació si no identifica persones. La vista pública serialitza dades bibliogràfiques i text validat, sense pseudònim, centre, classe, professorat, codis, punts, dates precises o evidències.

## Baixes i eliminació

- El client permet esborrar dades locals i tancar sessions.
- Hi ha accions de desactivar professorat, eliminar classes i donar de baixa un centre.
- Diverses operacions són baixes lògiques (`active = False`); no equivalen necessàriament a esborrat físic immediat.
- Les peticions de drets i eliminació s’han de coordinar amb el centre responsable i la política aplicable.

## Privacitat

La pantalla “Privacitat i ús educatiu” explica rols, dades, finalitats, publicació, conservació, seguretat i contacte. La configuració ha de mantindre investigació, evidències i API antiga desactivades. Qualsevol canvi de finalitat o ús amb alumnat real requerix validació prèvia del centre i, si correspon, del DPD.
