#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import sys
from pathlib import Path


ADDONS_ROOT = Path(__file__).resolve().parents[2]
if str(ADDONS_ROOT) not in sys.path:
    sys.path.insert(0, str(ADDONS_ROOT))

import odoo.addons  # noqa: E402

if str(ADDONS_ROOT) not in odoo.addons.__path__:
    odoo.addons.__path__.append(str(ADDONS_ROOT))

from odoo.addons.joc_lector.services.book_lookup_service import lookup_books  # noqa: E402


def print_case(name, result):
    print("\n## %s" % name)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))


def main():
    print_case("ISBN bo", lookup_books(isbn="9788491221470", max_results=5))
    print_case("Cerca lliure", lookup_books(q="fantasma profesor matematicas", max_results=5))
    print_case("Autor", lookup_books(author="Brian Bones", max_results=5))
    print_case("ISBN invàlid", lookup_books(isbn="9788491221479", max_results=5))


if __name__ == "__main__":
    main()
