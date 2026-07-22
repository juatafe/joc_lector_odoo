# Mesures de seguretat comprovades

- HTTPS en la publicació actual; cal mantindre configuració TLS i headers en infraestructura.
- Tokens aleatoris; hash SHA-256 i pista parcial en Odoo; caducitat en tokens d’alumnat, professorat i centre.
- Codis temporals docents amb salt, hash, caducitat i màxim de cinc intents.
- Bloqueig temporal d’intents d’administració de centre.
- Respostes uniformes per a credencials d’alumnat incorrectes; limitació distribuïda d’intents pendent.
- Fluxos antics basats en `app_uid` desactivats per defecte (`legacy_api_enabled=false`); APIs personals de compatibilitat només amb Bearer.
- Regles Odoo per centre/classe i noves regles específiques de ressenyes.
- DTO públic per allowlist; QWeb usa escapament `t-esc`.
- Ressenyes privades per defecte, control docent i retirada immediata.
- Evidència URL desactivada; evidència textual mai en DTO públic.
- Tokens Flutter en SecureStorage en mòbil quan el plugin està disponible; fallback web documentat.
- Logs Flutter sense token hints, codis de classe o llistes d’IDs.

Pendents abans del pilot: rate limiting d’alumnat compartit entre processos, revisió completa de totes les regles Odoo, CSP/headers, inventari de logs, backups xifrats, monitoratge i procediment provat de restauració.
