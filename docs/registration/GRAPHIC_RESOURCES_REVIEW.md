# Revisió de recursos gràfics

| Ruta | Autoria/origen conegut | Llicència | Original o generatiu | Inclusió RPI |
|---|---|---|---|---|
| `assets/images/escola_publica.png` | Generat amb assistència d’IA sota indicacions i selecció de Juan Bautista Talens Felis | Recurs integrat en l’aplicació GPL; possibles condicions de la ferramenta generativa pendents de conservar | Generatiu; no es reivindica com una obra gràfica humana independent | Sí, com a recurs necessari, clarament diferenciat del codi original humà. |
| `web/icons/joc_lector_icon.svg` | Disseny vectorial creat des de zero dins del projecte sota direcció de Juan Bautista Talens Felis | GPL-3.0-only com a recurs propi del repositori Flutter | No deriva de `escola_publica.png`; no és una conversió ni traçat de la il·lustració | Sí. |
| `web/favicon.png` | Exportació rasteritzada de `joc_lector_icon.svg`; metadada Inkscape | Hereta GPL-3.0-only | Derivat tècnic de l’SVG, no d’IA | Sí. |
| `web/icons/Icon-192.png` | Exportació rasteritzada de l’SVG; metadada Inkscape | Hereta GPL-3.0-only | Derivat tècnic de l’SVG | Sí. |
| `web/icons/Icon-512.png` | Exportació rasteritzada de l’SVG; metadada Inkscape | Hereta GPL-3.0-only | Derivat tècnic de l’SVG | Sí. |
| `web/icons/Icon-maskable-192.png` | Exportació rasteritzada de l’SVG; metadada Inkscape | Hereta GPL-3.0-only | Derivat tècnic de l’SVG | Sí. |
| `web/icons/Icon-maskable-512.png` | Exportació rasteritzada de l’SVG; metadada Inkscape | Hereta GPL-3.0-only | Derivat tècnic de l’SVG | Sí. |
| Material Icons i Cupertino Icons | Flutter/Google i paquet `cupertino_icons` | Apache-2.0 / MIT | Tercers | Incloïbles respectant notices; no reclamar-ne autoria. |

No hi ha tipografies personalitzades declarades ni fitxers TTF/OTF propis. No s’han trobat portades o imatges de demostració versionades diferents de `escola_publica.png`. Les portades obtingudes en execució des de catàlegs externs no formen part del repositori ni del paquet font.

La comparació visual i estructural confirma que l’SVG no deriva de la il·lustració: representa un llibre i una estrela mitjançant un rectangle, un cercle i traçats vectorials, mentre que el PNG és una escena d’aula rasteritzada. L’SVG va entrar complet en un únic commit i el repositori no conserva fases intermèdies; el procés documentable és construcció directa amb primitives/traçats SVG i exportació posterior dels PNG amb Inkscape.

Convé conservar, si existixen, prompts, captures o justificants de la ferramenta usada per generar `escola_publica.png`. La seua absència no impedix incloure el recurs necessari, però limita qualsevol reivindicació separada sobre la il·lustració.
