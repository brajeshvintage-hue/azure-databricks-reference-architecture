"""Credential-free local checks for Markdown references and diagram integrity."""
from pathlib import Path
import base64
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
        target = (p.parent / link.split("#", 1)[0]).resolve()
        if not target.exists():
            errors.append(f"{p.relative_to(root)}: missing {link}")
icons = {p.read_bytes() for p in (root / 'diagrams/icons').glob('*.svg')}
svg_files = list((root / 'diagrams').glob('0*.svg'))
for p in svg_files:
    doc = ET.parse(p).getroot()
    if not doc.tag.endswith('svg'):
        errors.append(f"{p.name}: invalid SVG")
    for element in doc.iter():
        if element.tag.endswith('image'):
            data = element.attrib.get("{http://www.w3.org/1999/xlink}href", "")
            if not data.startswith("data:image/svg+xml;base64,") or base64.b64decode(data.split(',', 1)[1]) not in icons:
                errors.append(f"{p.name}: embedded asset does not match local SVG")
    source = p.with_suffix('.drawio')
    mx = ET.parse(source).getroot()
    cells = mx.findall('.//mxCell')
    ids = {c.get('id') for c in cells}
    for c in cells:
        if c.get('edge') == '1' and (c.get('source') not in ids or c.get('target') not in ids):
            errors.append(f"{source.name}: undefined edge endpoint")
    if 'legend' not in ids:
        errors.append(f"{source.name}: missing legend")
    png = p.with_suffix('.png').read_bytes()
    if png[:8] != b'\x89PNG\r\n\x1a\n':
        errors.append(f"{p.name}: missing PNG signature")
    elif struct.unpack(">II", png[16:24]) != (int(doc.get('width')), int(doc.get('height'))):
        errors.append(f"{p.name}: PNG dimensions differ from SVG")
for p in (root / "diagrams/icons").glob("*.svg"):
    ET.parse(p)
print(f"Checked {count} relative Markdown links, {len(svg_files)} SVG/Draw.io/PNG sets, {len(icons)} unique icon files.")
if errors:
    raise SystemExit("\n".join(errors))
print("PASS: local links and asset structure.")
