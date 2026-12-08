#!/usr/bin/env python3
"""Build a self-contained plugin ZIP, downloading pinned font assets when needed."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile
import tomllib
from urllib.request import Request, urlopen
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
FONT_CACHE = ROOT / ".cache" / "paper-pdf-font-assets"
PINNED = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*==[A-Za-z0-9][A-Za-z0-9_.!+-]*$")
SKIP_PARTS = {".git", ".venv", "dist", "build", "tests", "__pycache__", ".pytest_cache", ".pyright", ".mypy_cache"}
SKIP_SUFFIXES = {".pyc", ".pyo", ".woff2"}


def dependencies(plugin):
    with (plugin / "pyproject.toml").open("rb") as stream:
        values = tomllib.load(stream).get("project", {}).get("dependencies", [])
    if not isinstance(values, list) or not values or any(
        not isinstance(item, str) or not PINNED.fullmatch(item) for item in values
    ):
        raise ValueError("pyproject.toml project.dependencies must contain only exact name==version pins")
    return values


def font_assets(plugin):
    lock_path = plugin / "fonts" / "assets.lock.json"
    locked = json.loads(lock_path.read_text(encoding="utf-8"))
    expected = {}
    for key, asset in locked.items():
        if not re.fullmatch(r"[a-f0-9]{64}|STIXTwoMath\.woff2", key):
            raise ValueError(f"invalid font asset key: {key}")
        digest = asset.get("sha256")
        url = asset.get("url")
        if not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError(f"invalid SHA-256 for font asset: {key}")
        if not isinstance(url, str) or not url.startswith("https://fonts.gstatic.com/"):
            raise ValueError(f"font asset must use the pinned Google Fonts CDN: {key}")
        relative = "STIXTwoMath.woff2" if key == "STIXTwoMath.woff2" else f"fonts/font-files/{key}.woff2"
        expected[relative] = {"url": url, "sha256": digest}

    references = set()
    for stylesheet in sorted((plugin / "fonts").glob("*.css")):
        references.update(re.findall(r"url\(font-files/([a-f0-9]{64}\.woff2)\)", stylesheet.read_text(encoding="utf-8")))
    locked_references = {Path(path).name for path in expected if path.startswith("fonts/font-files/")}
    if references != locked_references:
        raise ValueError(
            f"font CSS and assets.lock.json differ (unlocked: {sorted(references - locked_references)[:3]}, "
            f"unused: {sorted(locked_references - references)[:3]})"
        )
    if "STIXTwoMath.woff2" not in expected:
        raise ValueError("assets.lock.json must include STIXTwoMath.woff2")
    return expected


def cache_path(cache, relative):
    return cache.joinpath(*PurePosixPath(relative).parts)


def download_asset(relative, metadata, cache):
    destination = cache_path(cache, relative)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_file() and hashlib.sha256(destination.read_bytes()).hexdigest() == metadata["sha256"]:
        return

    request = Request(metadata["url"], headers={"User-Agent": "MDEditor-Paper-PDF-font-bundler/1"})
    with urlopen(request, timeout=60) as response:
        if response.status != 200:
            raise RuntimeError(f"font download failed ({response.status}): {relative}")
        data = response.read()
    actual = hashlib.sha256(data).hexdigest()
    if actual != metadata["sha256"]:
        raise RuntimeError(f"font SHA-256 mismatch for {relative}: expected {metadata['sha256']}, got {actual}")
    with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=".font-", delete=False) as temporary:
        temporary.write(data)
        staged = Path(temporary.name)
    staged.replace(destination)


def prepare_fonts(plugin, cache):
    assets = font_assets(plugin)
    cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=12) as pool:
        futures = [pool.submit(download_asset, path, asset, cache) for path, asset in assets.items()]
        for future in futures:
            future.result()
    return len(assets)


def include(path, plugin):
    relative = path.relative_to(plugin)
    return (
        not any(part in SKIP_PARTS or part.startswith(".") for part in relative.parts)
        and not any(part.endswith(".egg-info") for part in relative.parts)
        and path.is_file()
        and path.suffix not in SKIP_SUFFIXES
    )


def package(name, output, font_cache):
    plugin = ROOT / name
    manifest = json.loads((plugin / "manifest.json").read_text(encoding="utf-8"))
    with (plugin / "pyproject.toml").open("rb") as stream:
        project = tomllib.load(stream).get("project", {})
    if project.get("version") != manifest.get("version"):
        raise ValueError("pyproject.toml and manifest.json versions differ")
    locked = dependencies(plugin)
    assets = font_assets(plugin)
    prepare_fonts(plugin, font_cache)

    output.mkdir(parents=True, exist_ok=True)
    archive = output / f"{manifest['id']}-{manifest['version']}.zip"
    with tempfile.TemporaryDirectory(prefix="mdeditor-plugin-") as temp:
        staging = Path(temp)
        for source in plugin.rglob("*"):
            if include(source, plugin):
                destination = staging / source.relative_to(plugin)
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
        for relative in assets:
            source = cache_path(font_cache, relative)
            destination = staging / PurePosixPath(relative)
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
        (staging / "requirements.lock").write_text("\n".join(locked) + "\n", encoding="utf-8")
        with ZipFile(archive, "w") as bundle:
            for source in sorted(staging.rglob("*")):
                if source.is_file():
                    relative = source.relative_to(staging).as_posix()
                    compression = ZIP_STORED if source.suffix == ".woff2" else ZIP_DEFLATED
                    bundle.write(source, relative, compress_type=compression)
            bundle.write(ROOT / "LICENSE.md", "LICENSE.md", compress_type=ZIP_DEFLATED)
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plugin", help="plugin directory name, for example paper-pdf")
    parser.add_argument("--output", type=Path, help="ZIP output directory (defaults to the repository's dist directory)")
    parser.add_argument("--font-cache", type=Path, default=FONT_CACHE)
    parser.add_argument("--prepare-fonts", action="store_true", help="download and verify pinned font assets only")
    args = parser.parse_args()
    plugin = ROOT / args.plugin
    if args.prepare_fonts:
        count = prepare_fonts(plugin, args.font_cache)
        print(f"Verified {count} font assets in {args.font_cache.resolve()}")
    else:
        destination = args.output or ROOT / "dist"
        print(package(args.plugin, destination, args.font_cache).resolve())
