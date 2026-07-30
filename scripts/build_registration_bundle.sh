#!/usr/bin/env bash
set -euo pipefail

readonly FLUTTER_REPO="${JOC_FLUTTER_REPO:-/home/juatafe/Documentos/app-joc-lector}"
readonly ODOO_REPO="${JOC_ODOO_REPO:-/home/juatafe/Documentos/joc_lector_odoo}"
readonly OUTPUT_DIR="${JOC_REGISTRATION_OUTPUT:-/home/juatafe/Documentos/joc_lector_registration}"
readonly VERSION="1.0.0"
readonly TAG="v1.0.0"

MODE=""
BUNDLE_KIND=""

usage() {
  echo "Ús: $0 --dry-run|--build --bundle rpi|aneca"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run) MODE="dry-run"; shift ;;
    --build) MODE="build"; shift ;;
    --bundle)
      BUNDLE_KIND="${2:-}"
      shift 2
      ;;
    *) usage; exit 2 ;;
  esac
done

[[ "$MODE" == "dry-run" || "$MODE" == "build" ]] || { usage; exit 2; }
[[ "$BUNDLE_KIND" == "rpi" || "$BUNDLE_KIND" == "aneca" ]] || { usage; exit 2; }

for command_name in git python3 rsync tar gzip zip unzip sha256sum rg; do
  command -v "$command_name" >/dev/null ||
    { echo "ERROR: falta la ferramenta $command_name" >&2; exit 1; }
done
for repo in "$FLUTTER_REPO" "$ODOO_REPO"; do
  [[ -d "$repo/.git" ]] ||
    { echo "ERROR: no és un repositori Git: $repo" >&2; exit 1; }
done

if [[ "$BUNDLE_KIND" == "rpi" ]]; then
  readonly PREFIX="RPI"
  readonly BUNDLE_NAME="Joc_Lector_${VERSION}_RPI_SOURCE_BUNDLE"
else
  readonly PREFIX="ANECA"
  readonly BUNDLE_NAME="Joc_Lector_${VERSION}_ANECA_EVIDENCE_BUNDLE"
fi
readonly MANIFEST_NAME="${PREFIX}_FILE_MANIFEST.csv"
readonly BUILD_INFO_NAME="${PREFIX}_BUILD_INFO.txt"
readonly HASH_NAME="${PREFIX}_SHA256SUMS.txt"

temp_root="$(mktemp -d)"
keep_temp=false
cleanup() {
  if [[ "$keep_temp" == true ]]; then
    echo "Directori temporal conservat per a diagnòstic: $temp_root" >&2
  else
    rm -rf "$temp_root"
  fi
}
trap cleanup EXIT

snapshot_root="$temp_root/snapshots"
bundle_parent="$temp_root/bundle"
bundle_dir="$bundle_parent/$BUNDLE_NAME"
result_dir="$temp_root/results"
mkdir -p "$snapshot_root/flutter" "$snapshot_root/odoo" "$bundle_dir" "$result_dir"

flutter_tag_commit="$(git -C "$FLUTTER_REPO" rev-parse -q --verify "refs/tags/$TAG^{commit}")" ||
  { echo "ERROR: falta el tag Flutter $TAG" >&2; exit 1; }
odoo_tag_commit="$(git -C "$ODOO_REPO" rev-parse -q --verify "refs/tags/$TAG^{commit}")" ||
  { echo "ERROR: falta el tag Odoo $TAG" >&2; exit 1; }
flutter_head="$(git -C "$FLUTTER_REPO" rev-parse HEAD)"
odoo_head="$(git -C "$ODOO_REPO" rev-parse HEAD)"

git -C "$FLUTTER_REPO" archive "$TAG" | tar -xf - -C "$snapshot_root/flutter"
git -C "$ODOO_REPO" archive "$TAG" | tar -xf - -C "$snapshot_root/odoo"

common_excludes=(
  --exclude='.git' --exclude='.env' --exclude='.env.*'
  --exclude='*.pem' --exclude='*.key' --exclude='*.p12' --exclude='*.pfx'
  --exclude='*.sql' --exclude='*.dump' --exclude='*.backup' --exclude='*.bak'
  --exclude='*.sqlite' --exclude='*.sqlite3' --exclude='*.db' --exclude='*.log'
  --exclude='build' --exclude='.dart_tool' --exclude='.gradle'
  --exclude='node_modules' --exclude='filestore' --exclude='__pycache__'
  --exclude='.idea' --exclude='.vscode' --exclude='.github'
  --exclude='*.iml' --exclude='.DS_Store' --exclude='*.tmp' --exclude='*.swp'
  --exclude='*.pdf' --exclude='.flutter-plugins-dependencies'
  --exclude='joc_lector_odoo.code-workspace' --exclude='odoo_server_fix_worktree'
)

if [[ "$BUNDLE_KIND" == "rpi" ]]; then
  mkdir -p "$bundle_dir/flutter" "$bundle_dir/odoo"
  rsync -a "${common_excludes[@]}" "$snapshot_root/flutter/" "$bundle_dir/flutter/"
  rsync -a "${common_excludes[@]}" "$snapshot_root/odoo/" "$bundle_dir/odoo/"
else
  mkdir -p "$bundle_dir/odoo/docs/registration" \
    "$bundle_dir/odoo/docs/impact" "$bundle_dir/odoo/docs/privacy"
  rsync -a \
    --include='/AUTHORS.md' --include='/CITATION.cff' --include='/COPYRIGHT.md' \
    --include='/README.md' --include='/VERSION.yaml' \
    --exclude='*' "$snapshot_root/odoo/" "$bundle_dir/odoo/"
  rsync -a --include='*.md' --include='*.css' --exclude='*' \
    "$snapshot_root/odoo/docs/registration/" "$bundle_dir/odoo/docs/registration/"
  rsync -a --include='*.md' --exclude='*' \
    "$snapshot_root/odoo/docs/impact/" "$bundle_dir/odoo/docs/impact/"
  rsync -a --include='*.md' --include='*.css' --exclude='*' \
    "$snapshot_root/odoo/docs/privacy/" "$bundle_dir/odoo/docs/privacy/"
fi

# Sanejament exclusiu de la còpia registral. Els originals no es modifiquen.
sanitized_list="$temp_root/sanitized_files.txt"
: >"$sanitized_list"
python3 - "$bundle_dir" "$sanitized_list" <<'PY'
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
report = Path(sys.argv[2])
targets = {
    "odoo/docs/api_v2_curl_collection.md",
    "odoo/scripts/setup_teacher_fixture.sh",
    "odoo/scripts/smoke_api_v2.sh",
}
assignment = re.compile(
    r"(?i)(password|passwd|api[_-]?key|client[_-]?secret|access[_-]?token)"
    r"(\s*[:=]\s*)(['\"])([^'\"]+)(\3)"
)
shell_default = re.compile(
    r"(?i)(PASSWORD|PASSWD|API_KEY|CLIENT_SECRET|ACCESS_TOKEN)"
    r"(\s*=\s*['\"]?)\$\{[^}]+:-[^}]+\}(['\"]?)"
)
changed = []
for relative in sorted(targets):
    path = root / relative
    if not path.exists():
        continue
    text = path.read_text()
    clean = assignment.sub(
        lambda m: f"{m.group(1)}{m.group(2)}{m.group(3)}"
                  "<CONFIGURAR_EN_ENTORN_SEGUR>"
                  f"{m.group(5)}",
        text,
    )
    clean = shell_default.sub(
        lambda m: f'{m.group(1)}{m.group(2)}'
                  '<CONFIGURAR_EN_ENTORN_SEGUR>'
                  f'{m.group(3)}',
        clean,
    )
    if clean != text:
        path.write_text(clean)
        changed.append(relative)
report.write_text("\n".join(changed) + ("\n" if changed else ""))
PY

sanitized_csv="$(paste -sd, "$sanitized_list")"
[[ -n "$sanitized_csv" ]] || sanitized_csv="none"
source_epoch="$(git -C "$ODOO_REPO" show -s --format=%ct "$odoo_tag_commit")"
{
  echo "name=Joc Lector"
  echo "functional_version=$VERSION"
  echo "bundle_kind=$BUNDLE_KIND"
  echo "source_date_epoch=$source_epoch"
  echo "flutter_head_at_build=$flutter_head"
  echo "odoo_head_at_build=$odoo_head"
  echo "flutter_tag=$TAG"
  echo "flutter_tag_commit=$flutter_tag_commit"
  echo "odoo_tag=$TAG"
  echo "odoo_tag_commit=$odoo_tag_commit"
  echo "sanitized_registry_copies=$sanitized_csv"
  echo "manifest_scope=all regular payload files except the manifest itself"
  echo "specific_hash_scope=tar.gz, zip, external manifest and external build info"
  echo "reproducibility=normalized order, ownership and timestamps; gzip and zip metadata stripped"
} >"$bundle_dir/$BUILD_INFO_NAME"

required_rpi=(
  "flutter/LICENSE" "flutter/AUTHORS.md" "flutter/CITATION.cff"
  "flutter/README.md" "flutter/pubspec.yaml" "flutter/pubspec.lock"
  "flutter/lib/main.dart" "flutter/test/widget_test.dart"
  "flutter/assets/images/escola_publica.png" "flutter/web/icons/joc_lector_icon.svg"
  "odoo/AUTHORS.md" "odoo/CITATION.cff" "odoo/README.md" "odoo/VERSION.yaml"
  "odoo/LICENSE"
  "odoo/__manifest__.py" "odoo/controllers/api_v2.py" "odoo/models/joc_lectura.py"
  "odoo/services/privacy.py" "odoo/security/ir.model.access.csv"
  "odoo/views/joc_lector_menu.xml" "odoo/scripts/build_registration_bundle.sh"
  "odoo/tests/test_privacy_guards.py"
  "odoo/docs/registration/RPI_SOFTWARE_MEMORY.md"
)
required_aneca=(
  "odoo/VERSION.yaml" "odoo/AUTHORS.md" "odoo/CITATION.cff"
  "odoo/COPYRIGHT.md" "odoo/README.md"
  "odoo/docs/registration/RPI_SOFTWARE_MEMORY.md"
  "odoo/docs/registration/EXECUTIVE_SUMMARY.md"
  "odoo/docs/registration/AUTHORSHIP_AND_PROVENANCE.md"
  "odoo/docs/impact/ANECA_EVIDENCE_PLAN.md"
  "odoo/docs/impact/EVIDENCE_REGISTER_TEMPLATE.md"
  "odoo/docs/privacy/PRIVACY_POLICY.md"
)
if [[ "$BUNDLE_KIND" == "rpi" ]]; then
  required_paths=("${required_rpi[@]}")
else
  required_paths=("${required_aneca[@]}")
fi
for relative in "${required_paths[@]}"; do
  [[ -f "$bundle_dir/$relative" ]] ||
    { echo "ERROR: falta la ruta obligatòria $relative" >&2; exit 1; }
done
if [[ "$BUNDLE_KIND" == "rpi" ]]; then
  python3 - "$bundle_dir/flutter/LICENSE" "$bundle_dir/odoo/LICENSE" <<'PY'
import sys
from pathlib import Path

flutter_license = Path(sys.argv[1])
odoo_license = Path(sys.argv[2])
if not flutter_license.is_file():
    raise SystemExit("ERROR: falta flutter/LICENSE")
if not odoo_license.is_file():
    raise SystemExit("ERROR: falta odoo/LICENSE")
text = odoo_license.read_text()
lines = text.splitlines()
if len(lines) < 2 or lines[0].strip() != "GNU LESSER GENERAL PUBLIC LICENSE":
    raise SystemExit("ERROR: odoo/LICENSE no s'identifica com GNU LGPL")
if lines[1].strip() != "Version 3, 29 June 2007":
    raise SystemExit("ERROR: odoo/LICENSE no s'identifica com LGPL versió 3")
if "This version of the GNU Lesser General Public License incorporates" not in text:
    raise SystemExit("ERROR: odoo/LICENSE no conté el text canònic esperat")
PY
fi

for forbidden in \
  '.git' '.env' '.dart_tool' 'build' '.gradle' '.idea' '.vscode' '.github' \
  'node_modules' 'filestore' '.flutter-plugins-dependencies' \
  'joc_lector_odoo.code-workspace' 'odoo_server_fix_worktree'; do
  if find "$bundle_dir" -name "$forbidden" -print -quit | grep -q .; then
    echo "ERROR: element prohibit inclòs: $forbidden" >&2
    exit 1
  fi
done
if find "$bundle_dir" -type f \( \
  -iname '*.pdf' -o -iname '*.pem' -o -iname '*.key' -o -iname '*.p12' -o \
  -iname '*.pfx' -o -iname '*.sql' -o -iname '*.dump' -o -iname '*.backup' -o \
  -iname '*.bak' -o -iname '*.sqlite' -o -iname '*.sqlite3' -o -iname '*.db' -o \
  -iname '*.log' -o -iname '*.iml' -o -iname '*.tmp' -o -iname '*.swp' \
  \) -print -quit | grep -q .; then
  echo "ERROR: fitxer prohibit inclòs" >&2
  exit 1
fi
if find "$bundle_dir" -type l -o ! -type d ! -type f | grep -q .; then
  echo "ERROR: enllaç o fitxer especial inclòs" >&2
  exit 1
fi

# No mostra coincidències: només noms de fitxer i tipus general.
secret_hits="$temp_root/secret_hits.txt"
if rg -l --hidden \
  '(BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY|https?://[^/[:space:]]+:[^/@[:space:]]+@|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,})' \
  "$bundle_dir" >"$secret_hits"; then
  echo "ERROR: possible secret en la còpia registral:" >&2
  sed "s#^$bundle_dir/##" "$secret_hits" >&2
  exit 1
fi

(
  cd "$bundle_dir"
  printf '"path","size_bytes","sha256"\n' >"$MANIFEST_NAME"
  find . -type f ! -name "$MANIFEST_NAME" -print0 | sort -z |
    while IFS= read -r -d '' path; do
      size="$(stat -c %s "$path")"
      hash="$(sha256sum "$path" | cut -d ' ' -f1)"
      escaped="${path#./}"
      escaped="${escaped//\"/\"\"}"
      printf '"%s","%s","%s"\n' "$escaped" "$size" "$hash"
    done >>"$MANIFEST_NAME"
)

python3 - "$bundle_dir" "$MANIFEST_NAME" <<'PY'
import csv
import hashlib
import sys
from pathlib import Path
root = Path(sys.argv[1])
manifest = sys.argv[2]
rows = list(csv.DictReader((root / manifest).open()))
listed = {row["path"] for row in rows}
actual = {
    str(path.relative_to(root))
    for path in root.rglob("*")
    if path.is_file() and path.name != manifest
}
if listed != actual:
    raise SystemExit("ERROR: el manifest no coincidix amb el payload")
for row in rows:
    path = root / row["path"]
    if path.stat().st_size != int(row["size_bytes"]):
        raise SystemExit(f"ERROR: mida incorrecta en manifest: {row['path']}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != row["sha256"]:
        raise SystemExit(f"ERROR: hash incorrecte en manifest: {row['path']}")
PY

file_count="$(find "$bundle_dir" -type f | wc -l)"
payload_size="$(du -sb "$bundle_dir" | cut -f1)"
echo "Fitxers previstos ($file_count; $payload_size bytes):"
find "$bundle_dir" -type f -printf '%P\n' | sort
echo "Rutes obligatòries verificades: ${required_paths[*]}"

if [[ "$MODE" == "dry-run" ]]; then
  echo "DRY-RUN correcte: còpia temporal validada; no s'ha publicat cap artefacte."
  exit 0
fi

# Normalitza el payload abans de comprimir per fer la construcció repetible.
find "$bundle_parent" -exec touch -h -d "@$source_epoch" {} +
tar_path="$result_dir/$BUNDLE_NAME.tar.gz"
zip_path="$result_dir/$BUNDLE_NAME.zip"
(
  cd "$bundle_parent"
  tar --sort=name --mtime="@$source_epoch" --owner=0 --group=0 --numeric-owner \
    -cf - "$BUNDLE_NAME" | gzip -n >"$tar_path"
  find "$BUNDLE_NAME" -print | LC_ALL=C sort |
    zip -X -q "$zip_path" -@
)

cp "$bundle_dir/$MANIFEST_NAME" "$result_dir/$MANIFEST_NAME"
cp "$bundle_dir/$BUILD_INFO_NAME" "$result_dir/$BUILD_INFO_NAME"

python3 - "$tar_path" "$zip_path" "$bundle_dir" <<'PY'
import sys
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

tar_path, zip_path, root = map(Path, sys.argv[1:])
prefix = root.name + "/"
expected = {
    str(path.relative_to(root))
    for path in root.rglob("*")
    if path.is_file()
}
def safe(name):
    p = PurePosixPath(name)
    return not p.is_absolute() and ".." not in p.parts
with tarfile.open(tar_path, "r:gz") as archive:
    members = archive.getmembers()
    if any(not safe(m.name) for m in members):
        raise SystemExit("ERROR: ruta insegura en TAR")
    if any(not (m.isfile() or m.isdir()) for m in members):
        raise SystemExit("ERROR: element especial o enllaç en TAR")
    tar_files = {
        m.name[len(prefix):] for m in members
        if m.isfile() and m.name.startswith(prefix)
    }
with zipfile.ZipFile(zip_path) as archive:
    infos = archive.infolist()
    if any(not safe(i.filename) for i in infos):
        raise SystemExit("ERROR: ruta insegura en ZIP")
    zip_files = {
        i.filename[len(prefix):] for i in infos
        if not i.is_dir() and i.filename.startswith(prefix)
    }
if tar_files != zip_files:
    raise SystemExit("ERROR: ZIP i TAR no contenen els mateixos fitxers")
if tar_files != expected:
    raise SystemExit("ERROR: els arxius no coincidixen amb el payload validat")
PY

(
  cd "$result_dir"
  sha256sum \
    "$(basename "$tar_path")" "$(basename "$zip_path")" \
    "$MANIFEST_NAME" "$BUILD_INFO_NAME" >"$HASH_NAME"
  sha256sum -c "$HASH_NAME"
)

mkdir -p "$OUTPUT_DIR"
for name in \
  "$(basename "$tar_path")" "$(basename "$zip_path")" \
  "$MANIFEST_NAME" "$BUILD_INFO_NAME" "$HASH_NAME"; do
  mv -f "$result_dir/$name" "$OUTPUT_DIR/$name"
done

all_names=(
  "Joc_Lector_${VERSION}_RPI_SOURCE_BUNDLE.tar.gz"
  "Joc_Lector_${VERSION}_RPI_SOURCE_BUNDLE.zip"
  "Joc_Lector_${VERSION}_ANECA_EVIDENCE_BUNDLE.tar.gz"
  "Joc_Lector_${VERSION}_ANECA_EVIDENCE_BUNDLE.zip"
  "RPI_FILE_MANIFEST.csv" "RPI_BUILD_INFO.txt" "RPI_SHA256SUMS.txt"
  "ANECA_FILE_MANIFEST.csv" "ANECA_BUILD_INFO.txt" "ANECA_SHA256SUMS.txt"
)
all_available=true
for name in "${all_names[@]}"; do
  [[ -f "$OUTPUT_DIR/$name" ]] || all_available=false
done
if [[ "$all_available" == true ]]; then
  (
    cd "$OUTPUT_DIR"
    sha256sum "${all_names[@]}" >SHA256SUMS_ALL.txt
    sha256sum -c SHA256SUMS_ALL.txt
  )
fi
echo "Construcció $PREFIX publicada atòmicament en $OUTPUT_DIR"
