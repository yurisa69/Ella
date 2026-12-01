#!/usr/bin/env python3
"""Apply Ella product branding to the checked-out Brave Android source."""

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
BRAVE = ROOT / "src" / "brave"


def replace_message(source: str, name: str, old: str, new: str) -> str:
    pattern = re.compile(
        rf'(<message name="{re.escape(name)}"[^>]*>\s*)'
        rf'{re.escape(old)}'
        rf'(\s*</message>)'
    )
    updated, count = pattern.subn(
        lambda match: f"{match.group(1)}{new}{match.group(2)}",
        source,
    )
    if count != 1:
        raise RuntimeError(
            f"Expected exactly one {name} message containing {old!r}; found {count}"
        )
    return updated


def replace_branding_line(source: str, key: str, old: str, new: str) -> str:
    pattern = re.compile(rf"^{re.escape(key)}={re.escape(old)}$", re.MULTILINE)
    updated, count = pattern.subn(f"{key}={new}", source)
    if count != 1:
        raise RuntimeError(
            f"Expected exactly one {key}={old!r} branding entry; found {count}"
        )
    return updated


def main() -> int:
    strings_path = BRAVE / "app" / "brave_strings.grd"
    branding_path = BRAVE / "app" / "theme" / "brave" / "BRANDING"

    for path in (strings_path, branding_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required Brave branding file not found: {path}")

    strings = strings_path.read_text(encoding="utf-8")
    strings = replace_message(strings, "IDS_PRODUCT_NAME", "Brave", "Ella")
    strings = replace_message(strings, "IDS_SHORT_PRODUCT_NAME", "Brave", "Ella")

    branding = branding_path.read_text(encoding="utf-8")
    branding = replace_branding_line(
        branding, "PRODUCT_FULLNAME", "Brave Browser", "Ella Browser"
    )
    branding = replace_branding_line(
        branding, "PRODUCT_SHORTNAME", "Brave", "Ella"
    )

    strings_path.write_text(strings, encoding="utf-8")
    branding_path.write_text(branding, encoding="utf-8")

    print("Ella Android branding applied:")
    print("  Product name: Ella")
    print("  Short product name: Ella")
    print("  Product full name: Ella Browser")
    print("  Android application ID: com.ella.browser (set by GN at build time)")
    print("  Brave attribution and license notices remain unchanged.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"::error::{error}", file=sys.stderr)
        raise
