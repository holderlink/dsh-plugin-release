#!/usr/bin/env python3
"""Bundle Doctor: preflight a DSH plugin bundle before publishing it.

Checks the package manifest, cordis patch, exports/files, icon, locale, detail
document and (optionally) the public GitHub repo. Generates the awesome-dsh-plugin
YAML entry. Local first; only the repo check touches the network.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


def add(checks, level, name, detail):
    checks.append({"level": level, "name": name, "detail": detail})


def read_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def repo_slug(value):
    if not value:
        return None
    value = value.strip().rstrip("/")
    m = re.match(r"^https?://github\.com/([^/]+)/([^/#?]+)", value)
    if m:
        return m.group(1), m.group(2).removesuffix(".git")
    if re.match(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", value):
        owner, name = value.split("/", 1)
        return owner, name.removesuffix(".git")
    return None


def github_repo(owner, name, checks):
    url = f"https://api.github.com/repos/{owner}/{name}"
    req = urllib.request.Request(url, headers={"User-Agent": "dsh-bundle-doctor", "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.load(r)
    except Exception as e:
        add(checks, "warn", "github repo", f"could not read {owner}/{name}: {e}")
        return None
    add(checks, "pass" if not data.get("private") else "fail", "repo visibility",
        "private" if data.get("private") else "public")
    created = datetime.fromisoformat(data["created_at"].replace("Z", "+00:00"))
    age = datetime.now(timezone.utc) - created
    add(checks, "pass" if age >= timedelta(days=1) else "warn", "repo age",
        f"{age.days}d {age.seconds//3600}h" + ("" if age >= timedelta(days=1) else " (market requires 1 day)"))
    topics = data.get("topics") or []
    add(checks, "pass" if "dsh-plugin" in topics else "warn", "dsh-plugin topic",
        ", ".join(topics) if topics else "none")
    return data


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--path", required=True)
    ap.add_argument("--repo")
    ap.add_argument("--category", default="tools")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    checks = []
    root = Path(args.path).expanduser().resolve()
    report = {"path": str(root), "checks": checks}
    if not root.is_dir():
        print(f"FAIL path is not a directory: {root}")
        return 0

    pkg_path = root / "package.json"
    if not pkg_path.is_file():
        print(f"FAIL no package.json in {root}")
        return 0
    try:
        pkg = read_json(pkg_path)
    except Exception as e:
        print(f"FAIL package.json invalid: {e}")
        return 0
    name = pkg.get("name", "")
    version = pkg.get("version", "")
    report["package"] = {"name": name, "version": version}
    add(checks, "pass" if name else "fail", "package name", name or "missing")
    add(checks, "pass" if re.match(r"^\d+\.\d+\.\d+", str(version)) else "warn", "version", str(version) or "missing")
    dsh = pkg.get("dsh") or {}
    patch = (dsh.get("bundle") or {}).get("patch")
    add(checks, "pass" if patch else "fail", "dsh.bundle.patch", str(patch) if patch else "missing (dsh.client alone is not installable)")
    if patch:
        patch_path = root / patch
        add(checks, "pass" if patch_path.is_file() else "fail", "patch file", patch if patch_path.is_file() else f"missing {patch_path}")
        if patch_path.is_file():
            text = patch_path.read_text(encoding="utf-8", errors="replace")
            add(checks, "pass" if "insert:" in text or "patch:" in text else "warn", "patch content", "looks like a Loader patch" if "insert:" in text else "no insert/patch key found")
            add(checks, "pass" if name in text else "warn", "patch package name", "row name matches package" if name in text else f"package name {name!r} not found in patch")

    entry = root / "index.js"
    add(checks, "pass" if entry.is_file() else "fail", "index.js", "present" if entry.is_file() else "missing")
    if entry.is_file():
        node = os.environ.get("NODE_EXECUTABLE") or "node"
        try:
            p = subprocess.run([node, "--check", str(entry)], capture_output=True, text=True, timeout=20)
            add(checks, "pass" if p.returncode == 0 else "fail", "index.js syntax",
                "ok" if p.returncode == 0 else (p.stderr.strip()[:300] or "node --check failed"))
        except Exception as e:
            add(checks, "warn", "index.js syntax", f"could not run node --check: {e}")

    exports = pkg.get("exports") or {}
    add(checks, "pass" if "./icon" in exports or pkg.get("icon") else "warn", "icon export",
        "present" if ("./icon" in exports or pkg.get("icon")) else "no ./icon export")
    add(checks, "pass" if "./locale/*.json" in exports else "warn", "locale export",
        "present" if "./locale/*.json" in exports else "no ./locale/*.json export")

    icon_value = pkg.get("icon") or (exports.get("./icon") if isinstance(exports.get("./icon"), str) else None)
    if isinstance(icon_value, str):
        icon_path = (root / icon_value).resolve()
        if icon_path.is_file():
            size = icon_path.stat().st_size
            add(checks, "pass" if size <= 256 * 1024 else "warn", "icon size",
                f"{size/1024:.1f} KiB" + ("" if size <= 256 * 1024 else " (over 256 KiB)"))
            if icon_path.suffix.lower() == ".svg":
                add(checks, "warn", "market icon", "DSH accepts SVG; awesome-dsh-plugin storefront requires a raster PNG/JPEG/WebP")
            else:
                add(checks, "pass", "market icon", f"raster {icon_path.suffix.lower()}")
        else:
            add(checks, "fail", "icon file", f"missing {icon_value}")

    locales = sorted((root / "locale").glob("*.json")) if (root / "locale").is_dir() else []
    if not locales:
        add(checks, "warn", "locale", "no locale/*.json")
    for loc in locales:
        try:
            data = read_json(loc)
            meta = data.get("meta") or {}
            lang = loc.stem
            add(checks, "pass" if meta.get("title") and meta.get("description") else "warn", f"locale {lang}",
                "title/description present" if meta.get("title") and meta.get("description") else "missing meta.title or meta.description")
            detail = meta.get("detail")
            if detail:
                add(checks, "pass" if (root / detail).is_file() else "fail", f"detail {lang}", str(detail) if (root / detail).is_file() else f"missing {detail}")
        except Exception as e:
            add(checks, "fail", f"locale {loc.name}", str(e))

    add(checks, "pass" if (root / "README.md").is_file() else "warn", "README", "present" if (root / "README.md").is_file() else "missing")
    files = pkg.get("files") or []
    for required in ["index.js", "cordis.patch.yml", "locale", "icon"]:
        if not any(str(x).startswith(required) for x in files):
            add(checks, "warn", "files list", f"{required} not obviously in files[]")

    slug = repo_slug(args.repo)
    if slug:
        gh = github_repo(slug[0], slug[1], checks)
        if gh:
            report["repo"] = {"owner": slug[0], "name": slug[1], "url": gh.get("html_url")}
    else:
        add(checks, "warn", "github repo", "not checked; pass --repo owner/name")

    # market yaml from locale/en + zh
    en = {}; zh = {}
    try:
        en = (read_json(root / "locale" / "en.json").get("meta") or {})
        zh = (read_json(root / "locale" / "zh.json").get("meta") or {})
    except Exception:
        pass
    desc_en = (en.get("description") or "").strip().replace("\n", " ")
    desc_zh = (zh.get("description") or "").strip().replace("\n", " ")
    if desc_en and not desc_en.endswith((".", "!", "?")):
        desc_en += "."
    yaml = None
    if slug:
        yaml = (
            f"url: https://github.com/{slug[0]}/{slug[1]}\n"
            f"name: {slug[0]}/{slug[1]}\n"
            f"category: {args.category}\n"
            "description:\n"
            f"  en: {json.dumps(desc_en or 'One-line description.', ensure_ascii=False)}\n"
            f"  zh: {json.dumps(desc_zh or '一句话描述。', ensure_ascii=False)}\n"
        )
        report["market_yaml"] = yaml
    elif desc_en:
        report["market_yaml"] = "pass --repo owner/name to generate the awesome-dsh-plugin entry."

    fails = sum(1 for c in checks if c["level"] == "fail")
    warns = sum(1 for c in checks if c["level"] == "warn")
    report["summary"] = {"pass": sum(1 for c in checks if c["level"] == "pass"), "warn": warns, "fail": fails}
    report["verdict"] = "FAIL" if fails else ("WARN" if warns else "PASS")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    print(f"{report['verdict']}  {name} {version}")
    print(f"path: {root}")
    print("")
    for c in checks:
        print(f"[{c['level'].upper():4}] {c['name']}: {c['detail']}")
    print("")
    if yaml:
        print("--- awesome-dsh-plugin entry ---")
        print(yaml)
    print(f"summary: {report['summary']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

