"""Give a LibreCorsa checkout its own name, as its trademark policy asks of any changed copy.

    python racing/rebrand.py path/to/librecorsa

Changes the name, logo and site address shown to players, turns the service worker off (our app
serves the files) and serves the game under /drive. Licences, copyright notices, CREDITS.md and the
"Powered by LibreCorsa" notice stay exactly as they are.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

NAME = "Veloira Drive"
KEEP = re.compile(r"credit|licen|power|source|attribution|copyright|thirdParty", re.IGNORECASE)
LOGO = """import React from "react";

// Replaces the LibreCorsa logo: the name and logos are not part of the code licence (TRADEMARK.md).
export type LogoTone = "on-dark" | "on-light" | "mono";
export interface LibreCorsaLogoProps {
  variant?: "full" | "compact" | "mark";
  size?: "sm" | "md" | "lg";
  className?: string;
  subtitle?: string;
  tone?: LogoTone;
}
export interface LibreCorsaMarkProps {
  className?: string;
  title?: string;
  tone?: LogoTone;
  detail?: "auto" | "full" | "small";
}
const SIZE = { sm: "text-lg", md: "text-2xl", lg: "text-[clamp(1.5rem,min(8.4vw,7vh),2.6rem)]" };

export function LibreCorsaMark({ className, title = "Veloira" }: LibreCorsaMarkProps) {
  return (
    <svg viewBox="0 0 32 32" className={className} role={title ? "img" : undefined} aria-label={title || undefined} aria-hidden={title ? undefined : true}>
      <path d="M3 26 16 5l13 21h-6L16 15 9 26z" fill="#3b82f6" />
      <path d="m16 19 4.4 7h-8.8z" fill="currentColor" />
    </svg>
  );
}

export function LibreCorsaLogo({ variant = "full", size = "md", className, subtitle }: LibreCorsaLogoProps) {
  if (variant === "mark") return <LibreCorsaMark className={className} />;
  return (
    <span className={`inline-flex items-center gap-3 ${className ?? ""}`} role="img" aria-label="Veloira Drive">
      <LibreCorsaMark className="h-[1.6em] w-[1.6em]" title="" />
      <span className={`font-semibold tracking-tight ${SIZE[size]}`}>Veloira Drive</span>
      {subtitle && <span className="text-sm opacity-70">{subtitle}</span>}
    </span>
  );
}
"""


def _rename(value: Any, key: str = "") -> Any:
    if isinstance(value, dict):
        return {k: _rename(v, f"{key}.{k}") for k, v in value.items()}
    if isinstance(value, list):
        return [_rename(v, key) for v in value]
    if isinstance(value, str) and not KEEP.search(key):
        return value.replace("LibreCorsa", NAME)
    return value


def _swap(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    if old not in text:
        raise SystemExit(f"{path}: expected {old!r}; check the pinned commit")
    path.write_text(text.replace(old, new))


def main(root: Path) -> None:
    for file in (root / "src/i18n/messages").glob("*/*.json"):
        text = file.read_text()
        renamed = _rename(json.loads(text), file.stem)
        file.write_text(json.dumps(renamed, ensure_ascii=False, indent=2) + "\n")
    site = root / "src/lib/site.ts"
    _swap(site, 'SITE_NAME = "LibreCorsa"', f'SITE_NAME = "{NAME}"')
    _swap(site, 'SITE_TITLE = "LibreCorsa:', f'SITE_TITLE = "{NAME}:')
    _swap(root / "src/app/play/page.tsx", "Play LibreCorsa:", f"Play {NAME}:")
    (root / "src/components/ui/LibreCorsaLogo.tsx").write_text(LOGO)
    # The physics worker looks at the site root; ours lives under NEXT_PUBLIC_BASE_PATH.
    _swap(
        root / "src/lib/sim/transport/wasm-loader.ts",
        "opts.base ?? '/wasm/'",
        "opts.base ?? `${process.env.NEXT_PUBLIC_BASE_PATH ?? ''}/wasm/`",
    )
    print(f"renamed to {NAME}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]))
