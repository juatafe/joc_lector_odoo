# Bingo configurable i premis

Els reptes de bingo guarden explícitament `bingo_rows` i `bingo_columns`
(entre 2 i 6), a més de les caselles ordenades. L'editor conserva les caselles
quan amplia la graella i demana confirmació abans de reduir-la. Si ja hi ha
participacions, l'API rebutja qualsevol substitució de caselles.

La línia i el cartó complet són fites independents. Cada fita pot premiar totes
les persones o només la primera de cada classe, centre o repte. Les files,
columnes i diagonals que compten es configuren al repte.

## Concurrència i punts

Odoo determina les fites després d'una lectura acceptada. Cada adjudicació crea
un `joc.lector.repte.premi`; la restricció única sobre repte, fita i clau
d'àmbit evita que dos reintents o peticions simultànies adjudiquen el mateix
premi. El moviment de punts també referencia el premi amb una restricció única.
No s'utilitza l'hora ni l'estat local del dispositiu.

Des de la versió `16.0.3.4.0`, els bingos nous usen una tarifa oficial
versionada (`official_bingo`). Odoo calcula la recompensa segons la mida,
la fita, la modalitat i l'àmbit, i guarda en el repte i en cada premi la tarifa,
versió, punts i data del càlcul. Flutter només mostra esta instantània.

Els reptes anteriors conserven `reward_policy = legacy_manual`: els punts
històrics no es recalculen ni es retiren. Una actualització futura de la tarifa
tampoc modifica premis ja concedits.

## Actualització

Abans d'actualitzar producció, feu una còpia de PostgreSQL. Després actualitzeu
el mòdul:

```bash
docker compose exec odoo odoo -d falla -u joc_lector --stop-after-init
docker compose restart odoo
```

Reconstruïu l'app:

```bash
flutter test
flutter build web --release --base-href=/lectures/app/
scp -r build/web/* talens@provestalens.es:/var/www/joclector/lectures/app/
```

Comproveu `/web/login`, l'API de reptes i la creació d'un bingo 3 × 3 en
esborrany abans de publicar-lo.

## Tornar arrere

Desplegueu el commit anterior dels dos repositoris i restaureu la còpia de la
base de dades si el mòdul ja s'havia actualitzat. No elimineu manualment les
taules de premis: la restauració manté coherents punts i guanyadors.
