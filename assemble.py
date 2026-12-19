"""Assemble the static Kodi directory using only verified release files."""

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from urllib.request import urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
BASE = "https://tguindehi.github.io/LCARS-Kodi-Repository/"
REPO = "repository.lcars-kodi"
ARTWORK = "resource.images.lcars-kodi"
IDS = {
    ARTWORK,
    REPO,
    "skin.lcars-kodi",
    "service.lcars.stardate",
    "service.lcars.telemetry",
    "screensaver.lcars.console",
    "resource.uisounds.lcars-kodi",
}


# Separate release, optional on Windows x64. Kodi selects the compatible
# version using the binary add-on API dependencies in each original manifest.
DX_TAG = "dx11-0.650.0"
DX_BUILDS = {
    ("visualization.spectrum.native650", "21.0.2"): "7e793c7991ebefb172f2911c40b7d4f273bc33221ff09c820437b843ab132d00",
    ("visualization.spectrum.native650", "22.1.1"): "fdfa6d56333cc933fcaa489f448fc501af594049364e97afd4af3360a15960b9",
    ("visualization.waveform.native650", "21.0.2"): "8dccc717015356eccdd1c547b32ac936df30cf9c146e6882198992d592d8b4ac",
    ("visualization.waveform.native650", "22.1.1"): "c009272b86341ff1dcb0de367b5885d1a7d6dacfb040c9a5a127d3412160535f",
}


def check_visualisation(meta):
    version = meta.get("version")
    aid = meta.get("id")
    api = {"21.0.2": "4.0.0", "22.1.1": "5.0.0"}.get(version)
    dep = meta.find("requires/import[@addon='kodi.binary.instance.visualization']")
    viz = meta.find("extension[@point='xbmc.player.musicviz']")
    if ((aid, version) not in DX_BUILDS or not api or dep is None
            or dep.get("optional", "false") != "false"
            or dep.get("version") != api or dep.get("minversion") != api
            or meta.findtext("extension[@point='xbmc.addon.metadata']/platform") != "windows-x86_64"
            or viz is None or viz.get("library_windows") != aid + ".dll"):
        raise ValueError("Unexpected visualisation target")


GUIDES = {
    "components-en.png": "2d71883a2b8c83d158af4ff228c7a411c9a74f4ff4a8f37797394a0c2ff5b720",
    "components-de.png": "4c04c390590dbcfa9530fb6f56cf29eba50c03e3bcad5956c0804c316b0980a5",
}


def digest(b):
    return hashlib.sha256(b).hexdigest()


def set_download_size(addon, size):
    """Publish the verified ZIP length in Kodi's catalogue metadata."""
    metadata = addon.find("extension[@point='xbmc.addon.metadata']")
    if metadata is None or size <= 0:
        raise ValueError("Missing add-on metadata or empty package")
    for previous in metadata.findall("size"):
        metadata.remove(previous)
    ET.SubElement(metadata, "size").text = str(size)


def verify_installer_link(html, installer):
    # Kodi expects the same filename in the link and its visible label.
    link = f'<a href="{installer}">{installer}</a>'
    if html.count(link) != 1:
        raise ValueError("Installer link mismatch")


def assemble(folder, output):
    spec = json.loads((ROOT / "release.json").read_text(encoding="utf-8"))
    if set(spec["packages"]) != IDS or not re.fullmatch(
        r"v[0-9]+\.[0-9]+\.[0-9]+", spec["tag"]
    ):
        raise ValueError("Unexpected package set")
    output.mkdir(exist_ok=False, parents=True)
    collection = ET.Element("addons")
    sums = []
    builds = [(aid, spec["packages"][aid]["version"], spec["packages"][aid]["sha256"])
              for aid in sorted(IDS)]
    builds.extend((aid, version, sha) for (aid, version), sha in DX_BUILDS.items())
    for aid, version, expected_sha in builds:
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
            raise ValueError("Invalid version")
        package = f"{aid}-{version}.zip"
        folder_out = output / aid
        folder_out.mkdir(exist_ok=True)
        path = folder_out / package
        tag = "artwork-" + version if aid == ARTWORK else spec["tag"]
        if (aid, version) in DX_BUILDS:
            tag = DX_TAG
        if folder is None:
            url = f"https://github.com/tguindehi/LCARS-Kodi-Repository/releases/download/{tag}/{package}"
            with urlopen(url, timeout=120) as response, path.open("xb") as target:
                shutil.copyfileobj(response, target)
        else:
            shutil.copyfile(folder / package, path)
        sha = digest(path.read_bytes())
        if sha != expected_sha:
            raise ValueError(f"Package mismatch {package}")
        path.with_suffix(".zip.sha256").write_bytes(sha.encode())
        sums.append(f"{sha}  {aid}/{package}")
        with ZipFile(path) as archive:
            if archive.testzip():
                raise ValueError("Corrupt ZIP")
            meta = ET.fromstring(archive.read(aid + "/addon.xml"))
            if meta.get("id") != aid or meta.get("version") != version:
                raise ValueError("Incorrect manifest")
            if tag == DX_TAG:
                check_visualisation(meta)
                if aid + "/" + aid + ".dll" not in archive.namelist():
                    raise ValueError("Missing visualisation DLL")
            for asset in meta.findall(".//assets/*"):
                name = asset.text
                if not re.fullmatch(
                    r"(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.(?:jpg|png)", name
                ):
                    raise ValueError("Unexpected asset")
                target = folder_out / name
                target.parent.mkdir(parents=True, exist_ok=True)
                image = archive.read(aid + "/" + name)
                if target.exists() and target.read_bytes() != image:
                    raise ValueError("Conflicting shared catalogue artwork")
                target.write_bytes(image)
            if aid == REPO:
                for k, rel in (
                    ("info", "addons.xml"),
                    ("checksum", "addons.xml.sha256"),
                    ("datadir", ""),
                ):
                    if meta.findtext(".//dir/" + k) != BASE + rel:
                        raise ValueError("Wrong repository location")
            if aid == ARTWORK and meta.find("extension[@point='kodi.resource.images']") is None:
                raise ValueError("Missing image provider")
            if aid == "skin.lcars-kodi":
                imports = meta.findall(f"requires/import[@addon='{ARTWORK}']")
                expected = {"addon": ARTWORK, "version": spec["packages"][ARTWORK]["version"]}
                if len(imports) != 1 or imports[0].attrib != expected:
                    raise ValueError("Wrong artwork dependency")
                for theme in (
                    "tng",
                    "ops",
                    "hybrid",
                    "card",
                    "borg",
                    "klingon",
                    "romulan",
                    "vulcan",
                    "tos",
                    "voyager",
                    "nx",
                ):
                    (output / (theme + ".png")).write_bytes(
                        archive.read(
                            f"{aid}/media/lcars/bridge/{theme}-band-display.png"
                        )
                    )
            set_download_size(meta, path.stat().st_size)
            collection.append(meta)
    ET.indent(collection)
    raw = ET.tostring(collection, encoding="utf-8", xml_declaration=True) + b"\n"
    (output / "addons.xml").write_bytes(raw)
    (output / "addons.xml.sha256").write_bytes(digest(raw).encode())
    (output / "SHA256SUMS").write_bytes(("\n".join(sums) + "\n").encode())
    (output / ".nojekyll").write_bytes(b"")
    for file in ("index.html", "release.json"):
        shutil.copyfile(ROOT / file, output / file)
    # Kodi's HTTP browser recognises a relative href with the identical visible name.
    installer = f"{REPO}-{spec['packages'][REPO]['version']}.zip"
    shutil.copyfile(output / REPO / installer, output / installer)
    html = (output / "index.html").read_text(encoding="utf-8")
    verify_installer_link(html, installer)
    # After browsing this folder for a ZIP, Kodi may reuse its directory cache
    # when opening the catalogue. Both files must appear under their real names.
    for metadata in ("addons.xml", "addons.xml.sha256"):
        if f'<a href="{metadata}">{metadata}</a>' not in html:
            raise ValueError(f"Missing catalogue link for {metadata}")
    for name, expected in GUIDES.items():
        image = (ROOT / name).read_bytes()
        if digest(image) != expected:
            raise ValueError(f"Setup screenshot mismatch {name}")
        (output / name).write_bytes(image)
    if (
        spec["tag"] != "v" + spec["packages"]["skin.lcars-kodi"]["version"]
        or spec["tag"] not in html
    ):
        raise ValueError("Preview version mismatch")
    referenced = set(re.findall(r'<img src="([^"]+)"', html))
    if referenced != {file.name for file in output.glob("*.png")}:
        raise ValueError("Console gallery mismatch")
    print(f"Verified {len(collection)} packages for {spec['tag']}")


if __name__ == "__main__":
    assemble(Path(sys.argv[1]) if len(sys.argv) > 1 else None, ROOT / "site")
