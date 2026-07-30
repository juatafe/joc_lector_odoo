# Components de tercers

**Inventari a 2026-07-30.** Les llicències s’han d’acreditar amb els textos i metadades de cada versió abans de distribuir. “Inclòs” diferencia codi/actiu empaquetat de dependències només declarades o obtingudes durant la compilació.

## Flutter i Dart

| Component (versió bloquejada) | Origen / ús | Llicència habitual declarada pel projecte d’origen | Inclòs | Obligacions i risc |
|---|---|---|---|---|
| Flutter/Dart SDK | Google; framework i runtime | BSD-3-Clause (amb components de tercers) | No, només referenciat | Conservar avisos en distribucions del runtime. Verificar `flutter --version` i notices de l’SDK usat. |
| `cupertino_icons` 1.0.9 | pub.dev; icones | MIT | Sí com a dependència/actiu compilat | Conservar avís; risc baix. |
| `shared_preferences` 2.5.5 | pub.dev; preferències locals | BSD-3-Clause | Declaració | Conservar avís; dades locals a considerar en manuals. |
| `http` 1.6.0 | pub.dev; client HTTP | BSD-3-Clause | Declaració | Conservar avís; risc baix. |
| `flutter_secure_storage` 9.2.4 | pub.dev; credencials locals segures | BSD-3-Clause | Declaració + plugins | Conservar avís; la seguretat varia per plataforma. |
| `url_launcher` 6.3.2 | pub.dev; obrir URLs/correus | BSD-3-Clause | Declaració + plugins | Conservar avís. |
| `image_picker` 1.2.2 | pub.dev; selecció d’imatges/evidències | Apache-2.0 | Declaració + plugins | Incloure avisos Apache; l’evidència està desactivada en configuració. |
| `qr_flutter` 4.1.0 / `qr` 3.0.2 | pub.dev; QR | BSD-3-Clause / MIT (a verificar) | Declaració | Conservar avisos. |
| `flutter_localizations` / `flutter_test` | SDK; localització i proves | Llicència Flutter | No, SDK | Avisos del SDK. |
| `flutter_lints` 5.0.0 | pub.dev; anàlisi en desenvolupament | BSD-3-Clause | No en runtime | Conservar metadades si es redistribuïx. |
| Material Icons | Flutter/Google; icones UI | Apache-2.0 | Actiu compilat | Reproduir avisos aplicables. |

El `pubspec.lock` inclou, a més, dependències transitives: `async`, `characters`, `collection`, `cross_file`, `ffi`, `file`, selectors de fitxers, plugins per plataforma, `intl`, `js`, `meta`, `mime`, `path`, `path_provider`, `platform`, `plugin_platform_interface`, `typed_data`, `vector_math`, `web`, `win32`, `xdg_directories` i paquets de prova. Predominen BSD-3-Clause, MIT i Apache-2.0, però cal generar un informe de llicències des de la caché exacta abans de distribuir. No s’ha trobat cap tipografia personalitzada declarada.

## Actius Flutter

| Recurs | Origen | Llicència | Inclòs | Risc |
|---|---|---|---|---|
| `assets/images/escola_publica.png` | Generació amb assistència d’IA sota indicacions i selecció de Juan Bautista Talens Felis | Condicions de la ferramenta a conservar; integrat en el repositori GPL | Sí | No reivindicar com a obra gràfica humana independent. |
| `joc_lector_icon.svg` | Disseny vectorial creat des de zero dins del projecte | GPL-3.0-only | Sí | No deriva de la il·lustració generativa. |
| Favicon i icones PNG | Exportacions de l’SVG amb Inkscape | Hereten GPL-3.0-only | Sí | Conservar l’SVG com a font preferent. |
| Recursos estàndard Android/iOS/macOS/Windows generats per Flutter | Plantilla Flutter i eines de plataforma | Diverses | Sí en arbres de plataforma | Verificar notices de cada plantilla/SDK. |

## Odoo

| Component | Origen / ús | Llicència | Inclòs | Obligacions i risc |
|---|---|---|---|---|
| Mòdul `joc_lector` 16.0.5.0.0 | Codi original; manifest | `LGPL-3` declarada | Sí | No canviar sense decisió; incloure avís i permetre els drets exigits per LGPL. |
| Odoo 16 (`base`, `mail`, `website`, `portal`) | Odoo S.A./comunitat; framework | LGPL-3 per Community, amb possibles components diferenciats | No | No empaquetar Odoo; documentar versió de desplegament. |
| PostgreSQL | PostgreSQL Global Development Group; persistència | PostgreSQL License | No | Risc baix; no incloure bases de dades. |
| Python 3 | Python Software Foundation | PSF License | No | Avisos si es redistribuïx runtime. |
| `psycopg2` | Python/PostgreSQL; errors DB | LGPL amb excepcions (verificar versió d’Odoo) | No | Depén de l’entorn Odoo. |
| `python-dateutil` | proves | Apache-2.0/BSD dual (verificar) | Només referència en proves | Conservar avisos si s’empaqueta. |
| Biblioteca estàndard Python | Python | PSF | No | Risc baix. |
| Open Library API | Internet Archive; consulta bibliogràfica | Condicions/dades diverses | No codi; consum extern | Revisar condicions, atribució i drets sobre metadades/portades. |
| REBECA | servei/catàleg bibliogràfic extern invocat per script | Condicions pendents de verificar | No | Revisar permís, atribució i executable extern. |

No s’han identificat llibreries JavaScript o CSS de tercers pròpies dins del mòdul ni actius sota `static/`. Les plantilles XML/QWeb són codi del mòdul, subjecte a confirmació d’autoria. Els scripts de migració, reconstrucció i fixtures s’exclouen del paquet mínim perquè no són necessaris per descriure la versió i alguns operen sobre dades.

## Conclusió sobre les llicències declarades

El `LICENSE` GPL-3.0 del repositori Flutter va ser afegit com a únic fitxer del commit inicial `be899fc...`, abans de la incorporació del codi de l’aplicació. No hi ha mencions GPL, capçaleres SPDX ni avisos copyleft en `lib/`, `test/`, `pubspec.yaml` o `README.md`. Git atribuïx tots els commits a identitats de `juatafe` o al nom complet de Juan Bautista Talens Felis; no apareixen altres contribuïdors. Açò no permet determinar per què es va triar GPL-3.0 ni provar per si sol que cada fragment siga original, però no s’ha identificat codi copyleft incorporat que obligue independentment a mantindre GPL.

La decisió final és mantindre el codi original Flutter sota **GPL-3.0-only**. L’exemple “or any later version” inclòs en les instruccions genèriques del text oficial no és un avís aplicat a Joc Lector.

El mòdul Odoo manté `LGPL-3` en `__manifest__.py`, documentada com **LGPL-3.0-only** perquè no consta una clàusula “or later”. És coherent amb un mòdul instal·lable sobre Odoo 16 Community. No s’han trobat capçaleres o atribucions que indiquen còpia d’un mòdul OCA o d’un altre autor.

Flutter i Odoo són components separats, en repositoris diferents i comunicats per una API HTTP/JSON. Amb la informació revisada, la diferència GPL-3.0/LGPL-3 **és real com a declaració**, però no s’ha identificat una incompatibilitat efectiva que impedisca la comunicació o la distribució separada. La distribució conjunta i qualsevol canvi de llicència necessiten revisió jurídica.

## Incompatibilitats o riscos principals

1. Falta d’un fitxer de notices consolidat amb totes les dependències transitives.
2. Condicions de la ferramenta utilitzada per a la il·lustració generativa, si són recuperables.
3. Condicions de catàlegs bibliogràfics externs pendents de verificar.
4. Versions efectives d’Odoo, Python, PostgreSQL i dependències del servidor no estan fixades dins del repositori.

No s’ha detectat cap incompatibilitat efectiva. Es manté GPL-3.0-only per a Flutter i LGPL-3.0-only per a Odoo com a política diferenciada per components.
