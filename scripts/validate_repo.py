"""Credential-free static checks for Markdown references and diagram integrity."""
from pathlib import Path
from urllib.parse import unquote_to_bytes
import base64
import hashlib
import re
import struct
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[1]
errors = []
count = 0
for p in root.rglob("*.md"):
    for link in re.findall(r"\]\(([^)\s]+)\)", p.read_text()):
        if re.match(r"^(https?://|mailto:|#)", link):
            continue
        count += 1
        if not (p.parent / link.split("#", 1)[0]).resolve().exists():
            errors.append(f"{p.relative_to(root)}: missing {link}")
icon_dir = root / 'diagrams/icons'
icons = {p.read_bytes() for p in icon_dir.glob('*.svg')}
manifest = (icon_dir / 'README.md').read_text()
for p in icon_dir.glob('*.svg'):
    ET.parse(p)
    digest = hashlib.sha256(p.read_bytes()).hexdigest()
    line = next((line for line in manifest.splitlines() if f"`{p.name}`" in line), "")
    if digest not in line:
        errors.append(f"{p.name}: missing or incorrect provenance hash")
svg_files = sorted((root / 'diagrams').glob('0*.svg'))
if len(svg_files) != 13:
    errors.append(f"Expected 12 core views and 1 supplement, found {len(svg_files)}")
if not (root / "diagrams/04b1-workspace-resources.svg").exists():
    errors.append("Missing managed workspace supplement")
for p in svg_files:
    doc = ET.parse(p).getroot()
    if not doc.tag.endswith('svg'):
        errors.append(f"{p.name}: invalid SVG")
    w, h = int(doc.get('width')), int(doc.get('height'))
    for element in doc.iter():
        if element.tag.endswith('image'):
            data = element.attrib.get("{http://www.w3.org/1999/xlink}href", "")
            if not data.startswith("data:image/svg+xml;base64,") or base64.b64decode(data.split(',', 1)[1]) not in icons:
                errors.append(f"{p.name}: SVG icon does not match source asset")
    source = p.with_suffix('.drawio')
    mx = ET.parse(source).getroot()
    cells = mx.findall('.//mxCell')
    ids = {c.get('id') for c in cells}
    if len(ids) != len(cells):
        errors.append(f"{source.name}: duplicate IDs")
    for c in cells:
        if 'parent' in c.attrib and c.get('parent') not in ids:
            errors.append(f"{source.name}: missing parent")
        geo = c.find("mxGeometry")
        if c.get('edge') == '1':
            for endpoint, point in [('source', 'sourcePoint'), ('target', 'targetPoint')]:
                if c.get(endpoint) not in ids and (geo is None or geo.find(f"mxPoint[@as='{point}']") is None):
                    errors.append(f"{source.name}: undefined {endpoint}")
            for pt in geo.findall(".//mxPoint"):
                if not (0 <= float(pt.get("x")) <= w and 0 <= float(pt.get("y")) <= h):
                    errors.append(f"{source.name}: edge point outside drawing page")
        style = c.get('style', '')
        if 'image=data:image/svg+xml,' in style:
            icon = unquote_to_bytes(style.split('image=data:image/svg+xml,', 1)[1].split(';', 1)[0])
            if icon not in icons:
                errors.append(f"{source.name}: Draw.io icon does not match source asset")
    if 'legend' not in ids:
        errors.append(f"{source.name}: missing legend")
    png = p.with_suffix('.png').read_bytes()
    if png[:8] != b'\x89PNG\r\n\x1a\n':
        errors.append(f"{p.name}: missing PNG signature")
    elif struct.unpack(">II", png[16:24]) != (w, h):
        errors.append(f"{p.name}: PNG dimensions differ from SVG")
print(f"Checked {count} relative Markdown links, {len(svg_files)} SVG/Draw.io/PNG sets, {len(icons)} unique icon files.")
if errors:
    raise SystemExit("\n".join(errors))
print("PASS: local links, provenance hashes, asset bytes and diagram structure.")
