#!/usr/bin/env bash
set -euo pipefail

readonly FLUTTER_REPO="${JOC_FLUTTER_REPO:-/home/juatafe/Documentos/app-joc-lector}"
readonly ODOO_REPO="${JOC_ODOO_REPO:-/home/juatafe/Documentos/joc_lector_odoo}"
readonly OUTPUT_DIR="${JOC_REGISTRATION_OUTPUT:-/home/juatafe/Documentos/joc_lector_registration}"
readonly RPI_BUNDLE_NAME="Joc_Lector_1.0.0_RPI_SOURCE_BUNDLE"
readonly ANECA_BUNDLE_NAME="Joc_Lector_1.0.0_ANECA_EVIDENCE_BUNDLE"
DRY_RUN=false
BUNDLE_KIND="rpi"

usage() {
  echo "Ús: $0 --dry-run [--bundle rpi|aneca] | --build [--bundle rpi|aneca]"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) DRY_RUN=true; shift ;;
    --build) DRY_RUN=false; shift ;;
    --bundle)
      BUNDLE_KIND="${2:-}"
      [[ "$BUNDLE_KIND" == "rpi" || "$BUNDLE_KIND" == "aneca" ]] || { usage; exit 2; }
      shift 2
      ;;
    *) usage; exit 2 ;;
  esac
done
readonly BUNDLE_NAME="$([[ "$BUNDLE_KIND" == "rpi" ]] && echo "$RPI_BUNDLE_NAME" || echo "$ANECA_BUNDLE_NAME")"

for repo in "$FLUTTER_REPO" "$ODOO_REPO"; do
  if [[ ! -d "$repo/.git" ]]; then
    echo "ERROR: no és un repositori Git: $repo" >&2
    exit 1
  fi
done

flutter_commit="$(git -C "$FLUTTER_REPO" rev-parse HEAD)"
odoo_commit="$(git -C "$ODOO_REPO" rev-parse HEAD)"

echo "Joc Lector 1.0.0"
echo "Flutter commit: $flutter_commit"
echo "Odoo commit: $odoo_commit"
echo "Mode: $([[ "$DRY_RUN" == true ]] && echo 'dry-run' || echo 'build')"
echo "Tipus: $BUNDLE_KIND"

echo "Inclou:"
if [[ "$BUNDLE_KIND" == "rpi" ]]; then
  echo "  Flutter: lib/, assets/, web/, plataformes, test/, pubspec.yaml, pubspec.lock, LICENSE, README.md i configuració"
  echo "  Odoo: codi complet del mòdul, tots els scripts, manifests, configuració, proves i documentació"
else
  echo "  ANECA: documentació registral/d'impacte, metadades i hashes; no tot el codi"
fi
echo "Exclou:"
echo "  .git, .env, claus, certificats, secrets, bases de dades, dumps, backups, logs i cachés"
echo "  build, .dart_tool, .gradle, node_modules, filestore, dades/evidències d'usuaris"
echo "  odoo_server_fix_worktree, joc_lector_odoo.code-workspace i PDF/artefactes generats"

scan_file="$(mktemp)"
cleanup() {
  rm -f "$scan_file"
  if [[ -n "${staging_dir:-}" && -d "${staging_dir:-}" ]]; then
    rm -rf "$staging_dir"
  fi
}
trap cleanup EXIT

# Les claus privades i URLs amb credencials bloquegen sempre. Els literals de
# fixtures es detecten separadament i se sanejaran només en la còpia registral.
if rg -l --hidden \
  -g '!.git/**' -g '!build/**' -g '!.dart_tool/**' -g '!.gradle/**' \
  -g '!node_modules/**' -g '!odoo_server_fix_worktree/**' -g '!docs/privacy/**' \
  '(BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY|https?://[^/[:space:]]+:[^/@[:space:]]+@)' \
  "$FLUTTER_REPO" "$ODOO_REPO" >"$scan_file"; then
  echo "ERROR: clau privada o URL amb credencials detectada. Fitxers (contingut ocult):" >&2
  sed "s#^$FLUTTER_REPO/#flutter/#; s#^$ODOO_REPO/#odoo/#" "$scan_file" >&2
  exit 1
fi

literal_files="$(python3 - "$FLUTTER_REPO" "$ODOO_REPO" <<'PY'
import re
import sys
from pathlib import Path
roots = [Path(value) for value in sys.argv[1:]]
skip = {".git", "build", ".dart_tool", ".gradle", "node_modules",
        "odoo_server_fix_worktree"}
rx = re.compile(
    r"(?i)(password|passwd|api[_-]?key|client[_-]?secret|access[_-]?token)"
    r"\s*[:=]\s*['\"]([^'\"]+)['\"]"
)
found = set()
for root in roots:
    for path in root.rglob("*"):
        if not path.is_file() or any(part in skip for part in path.parts):
            continue
        try:
            text = path.read_text()
        except (UnicodeDecodeError, OSError):
            continue
        for match in rx.finditer(text):
            value = match.group(2)
            if value.startswith("<") and value.endswith(">"):
                continue
            found.add(str(path))
for path in sorted(found):
    print(path)
PY
)"
if [[ -n "$literal_files" ]]; then
  echo "Còpies registrals que requerixen sanejament de literals (valors ocults):"
  printf '%s\n' "$literal_files" |
    sed "s#^$FLUTTER_REPO/#  flutter/#; s#^$ODOO_REPO/#  odoo/#"
fi

dangerous_files="$(find "$FLUTTER_REPO" "$ODOO_REPO" \
  -path '*/.git' -prune -o -path '*/build' -prune -o \
  -path '*/.dart_tool' -prune -o -path '*/.gradle' -prune -o \
  -path "$ODOO_REPO/odoo_server_fix_worktree" -prune -o \
  -type f \( -iname '.env' -o -iname '*.pem' -o -iname '*.key' -o \
  -iname '*.p12' -o -iname '*.pfx' -o -iname '*.sql' -o -iname '*.dump' -o \
  -iname '*.backup' -o -iname '*.sqlite*' \) -print)"
if [[ -n "$dangerous_files" ]]; then
  echo "ERROR: fitxers potencialment sensibles detectats fora de les exclusions:" >&2
  printf '%s\n' "$dangerous_files" | sed "s#^$FLUTTER_REPO/#flutter/#; s#^$ODOO_REPO/#odoo/#" >&2
  exit 1
fi

echo "Comprovació automàtica: cap clau privada, URL amb credencials o fitxer de dades prohibit detectat."
if [[ "$DRY_RUN" == true ]]; then
  echo "DRY-RUN complet: no s'ha creat cap directori ni paquet."
  if git -C "$FLUTTER_REPO" rev-parse -q --verify "refs/tags/v1.0.0^{commit}" >/dev/null &&
     git -C "$ODOO_REPO" rev-parse -q --verify "refs/tags/v1.0.0^{commit}" >/dev/null; then
    echo "Tags v1.0.0 disponibles: BUILD_INFO.txt registrarà els commits exactes apuntats."
  else
    echo "Tags v1.0.0 encara inexistents: és l'estat esperat abans de la congelació definitiva."
  fi
  exit 0
fi

flutter_tag_commit="$(git -C "$FLUTTER_REPO" rev-parse -q --verify "refs/tags/v1.0.0^{commit}")" ||
  { echo "ERROR: falta el tag Flutter v1.0.0; BUILD_INFO ha de registrar el commit apuntat." >&2; exit 1; }
odoo_tag_commit="$(git -C "$ODOO_REPO" rev-parse -q --verify "refs/tags/v1.0.0^{commit}")" ||
  { echo "ERROR: falta el tag Odoo v1.0.0; BUILD_INFO ha de registrar el commit apuntat." >&2; exit 1; }

command -v rsync >/dev/null || { echo "ERROR: cal rsync" >&2; exit 1; }
command -v zip >/dev/null || { echo "ERROR: cal zip" >&2; exit 1; }

mkdir -p "$OUTPUT_DIR"
staging_dir="$(mktemp -d)"
bundle_dir="$staging_dir/$BUNDLE_NAME"
mkdir -p "$bundle_dir/flutter" "$bundle_dir/odoo"

common_excludes=(
  --exclude=.git --exclude=.env --exclude='*.pem' --exclude='*.key'
  --exclude='*.p12' --exclude='*.pfx' --exclude='*.sql' --exclude='*.dump'
  --exclude='*.backup' --exclude='*.sqlite*' --exclude='*.log'
  --exclude=build --exclude=.dart_tool --exclude=.gradle --exclude=node_modules
  --exclude=filestore --exclude='__pycache__' --exclude='.idea'
)
if [[ "$BUNDLE_KIND" == "rpi" ]]; then
  rsync -a "${common_excludes[@]}" --exclude='*.pdf' --exclude='.idea' \
    "$FLUTTER_REPO/" "$bundle_dir/flutter/"
  rsync -a "${common_excludes[@]}" --exclude='*.pdf' \
    --exclude='/odoo_server_fix_worktree' \
    --exclude='/joc_lector_odoo.code-workspace' \
    "$ODOO_REPO/" "$bundle_dir/odoo/"

  # Saneja exclusivament la còpia registral; no modifica el codi operatiu.
  python3 - "$bundle_dir" <<'PY'
import re
import sys
from pathlib import Path
root = Path(sys.argv[1])
rx = re.compile(
    r"(?i)(password|passwd|api[_-]?key|client[_-]?secret|access[_-]?token)"
    r"(\s*[:=]\s*)(['\"])([^'\"]+)(\3)"
)
for path in root.rglob("*"):
    if not path.is_file():
        continue
    try:
        text = path.read_text()
    except (UnicodeDecodeError, OSError):
        continue
    clean = rx.sub(lambda m: f"{m.group(1)}{m.group(2)}{m.group(3)}"
                             "<CONFIGURAR_EN_ENTORN_SEGUR>"
                             f"{m.group(5)}", text)
    if clean != text:
        path.write_text(clean)
PY
else
  rsync -a "${common_excludes[@]}" --exclude='*.pdf' \
    --include='/docs/registration/***' --include='/docs/impact/***' \
    --include='/VERSION.yaml' --include='/COPYRIGHT.md' \
    --include='/AUTHORS.md' --include='/CITATION.cff' --include='/README.md' \
    --exclude='*' \
    "$ODOO_REPO/" "$bundle_dir/odoo/"
fi

{
  echo "name=Joc Lector"
  echo "functional_version=1.0.0"
  echo "built_at=$(date --iso-8601=seconds)"
  echo "flutter_source_head_at_build=$flutter_commit"
  echo "odoo_source_head_at_build=$odoo_commit"
  echo "flutter_tag=v1.0.0"
  echo "flutter_tag_commit=$flutter_tag_commit"
  echo "odoo_tag=v1.0.0"
  echo "odoo_tag_commit=$odoo_tag_commit"
} >"$bundle_dir/BUILD_INFO.txt"

(
  cd "$bundle_dir"
  printf '"path","size_bytes","sha256"\n' >FILE_MANIFEST.csv
  find . -type f ! -name FILE_MANIFEST.csv -print0 | sort -z |
    while IFS= read -r -d '' path; do
      size="$(stat -c %s "$path")"
      hash="$(sha256sum "$path" | cut -d ' ' -f1)"
      escaped="${path#./}"; escaped="${escaped//\"/\"\"}"
      printf '"%s","%s","%s"\n' "$escaped" "$size" "$hash" >>FILE_MANIFEST.csv
    done
)

tar_path="$OUTPUT_DIR/$BUNDLE_NAME.tar.gz"
zip_path="$OUTPUT_DIR/$BUNDLE_NAME.zip"
tar -C "$staging_dir" -czf "$tar_path" "$BUNDLE_NAME"
(cd "$staging_dir" && zip -qr "$zip_path" "$BUNDLE_NAME")
(
  cd "$OUTPUT_DIR"
  sha256sum "$(basename "$tar_path")" "$(basename "$zip_path")" >SHA256SUMS.txt
)
cp "$bundle_dir/FILE_MANIFEST.csv" "$OUTPUT_DIR/FILE_MANIFEST.csv"
cp "$bundle_dir/BUILD_INFO.txt" "$OUTPUT_DIR/BUILD_INFO.txt"
echo "Paquet creat en: $OUTPUT_DIR"
