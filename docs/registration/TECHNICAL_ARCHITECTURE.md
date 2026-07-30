# Arquitectura tècnica

## Visió general

```mermaid
flowchart LR
  F[Aplicació Flutter] -->|API HTTPS| O[Odoo 16]
  O --> P[(PostgreSQL)]
```

Flutter presenta els fluxos per rol i manté estat local mínim. Odoo aplica autenticació, permisos, regles educatives i persistència. PostgreSQL no és accessible directament des del client.

## Estructura educativa

```mermaid
flowchart TD
  C[Centre] --> D[Docent]
  D --> CL[Classe]
  CL --> A[Alumnat pseudonimitzat]
```

El centre disposa d’administració TIC; el professorat autoritzat gestiona classes. L’alumnat accedix amb codi de classe, codi individual i pseudònim, sense identitat digital pròpia.

## Autenticació

```mermaid
sequenceDiagram
  participant U as Usuari
  participant A as Flutter
  participant O as Odoo
  U->>A: Introduïx credencial o codi
  A->>O: Petició HTTPS
  O->>O: Valida codi, rol i àmbit
  O-->>A: Sessió/token temporal
  A->>O: Peticions autenticades
  O-->>A: Dades limitades al rol
```

Els tokens persistents del servidor es desen mitjançant hash segons el codi revisat; Flutter usa emmagatzematge segur per a sessions docents. No s’inclou cap valor real en aquesta documentació.

## Lectura i validació

```mermaid
flowchart LR
  R[Alumne registra lectura] --> E[Estat pendent]
  E --> V{Revisió docent}
  V -->|Valida| P[Punts i progrés]
  V -->|Cal ampliar| C[Retorn a l'alumne]
  V -->|No accepta| N[Sense validació]
```

## Publicació anònima

```mermaid
flowchart LR
  Q[Ressenya privada] --> D[Revisió docent]
  D --> S{Contingut segur?}
  S -->|No| R[Continua privada]
  S -->|Sí i autorització expressa| A[Vista pública sense pseudònim, centre ni classe]
```

## Separació de dades i recomptes

```mermaid
flowchart TD
  E[Dades educatives pseudonimitzades] --> U[Funcions de classe]
  E --> G{Opció del centre activa?}
  G -->|No, valor per defecte| X[Cap contribució al recompte]
  G -->|Sí| M[Agregació bibliogràfica mensual]
  M --> K[Recompte amb llindar mínim]
  K --> B[ISBN, títol, autoria i recompte]
```

La investigació formal, la càrrega d’evidències i l’API antiga estan desactivades. El mecanisme de recomptes bibliogràfics està disponible globalment però cada centre hi participa només si activa expressament el seu camp, desactivat per defecte. No s’activa cap funcionalitat amb aquesta documentació.

## Models principals

Centre, professor, relació professor-centre, classe, alumne pseudonimitzat, matrícula, passaport, llibre, lectura, ressenya, repte, participació, premi, moviment de punts, tarifes de puntuació i tokens d’autenticació. Existeixen models separats per a instantànies bibliogràfiques agregades.

## Seguretat i privacitat

- HTTPS en el transport previst.
- Autorització per rol i àmbit de centre/classe.
- Tokens aleatoris i hash al servidor.
- Publicació de ressenyes privada per defecte i mediada pel docent.
- Minimització d’identificadors de l’alumnat.
- Configuracions d’investigació/evidència/API antiga desactivades.
- Cap secret, IP interna, centre real o dada personal en els diagrames.

## Infraestructura històrica/actual de proves

Durant la fase de desenvolupament i proves s’ha utilitzat un servidor personal connectat a infraestructura de xarxa de la Universitat Politècnica de València amb autorització tècnica per a eixa finalitat. El domini configurat per defecte al client és un domini assumit personalment. No es documenten IPs ni credencials. Una futura producció externa requerirà decisió, contractació, garanties i migració separades.
