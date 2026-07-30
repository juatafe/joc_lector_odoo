# Cerca assistida de llibres

Endpoint principal:

```bash
POST /lectures/api/books/lookup
```

Àlies per a l'app docent:

```bash
POST /joc_lector/api/professor/llibres/lookup
POST /joc_lector/api/professor/books/lookup
```

Les rutes requereixen el mateix patró docent que la resta de l'API de professor: capçalera `Authorization: Bearer <token>` o sessió d'usuari Odoo docent.

Cos JSON:

```json
{
  "isbn": "9788491221470",
  "title": "",
  "author": "",
  "q": "",
  "max": 5
}
```

La resposta retorna candidats normalitzats i no crea llibres automàticament. L'app ha de deixar revisar el candidat i després guardar amb:

```bash
POST /joc_lector/api/professor/llibre/guardar
```

Prova ràpida dins del contenidor:

```bash
docker compose exec -T web python3 /mnt/extra-addons/joc_lector/scripts/book_lookup_smoke.py
```

REBECA necessita `yaz-client` i `pymarc` dins del contenidor Odoo. Si no estan disponibles, el servei continua amb Open Library i afegeix el warning `rebeca_unavailable`.


## Token de prova per a curl

```bash
# 1. Obtindre l'ID del primer professor actiu
docker compose exec db psql -U odoo -d <db_name> \
  -c "SELECT id FROM joc_lector_professor WHERE active = true ORDER BY id LIMIT 1;"

# 2. Generar i inserir un token (substituir <prof_id> i <db_name>)
docker compose exec -T web python3 -c "
import hashlib, secrets, datetime, psycopg2
raw = secrets.token_urlsafe(32)
h = hashlib.sha256(raw.encode()).hexdigest()
now = datetime.datetime.now()
conn = psycopg2.connect(host='db', dbname='<db_name>', user='odoo', password='<CONTRASENYA_NO_REAL>')
cur = conn.cursor()
cur.execute(\"\"\"INSERT INTO joc_lector_professor_auth_token
(professor_id, token_hash, token_hint, active, date_created, date_expires, create_uid, write_uid, create_date, write_date)
VALUES (%s, %s, %s, true, %s, %s + interval '30 days', 1, 1, %s, %s)\"\"\",
(<prof_id>, h, raw[-6:], now, now, now))
conn.commit(); cur.close(); conn.close()
print(raw)
"
```

