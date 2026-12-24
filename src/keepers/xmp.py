"""XMP sidecars: the standard any photo editor reads. We only add or replace our own fields."""

import xml.etree.ElementTree as ET
from pathlib import Path

NS = {
    "x": "adobe:ns:meta/",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "xmp": "http://ns.adobe.com/xap/1.0/",
    "dc": "http://purl.org/dc/elements/1.1/",
    "Iptc4xmpCore": "http://iptc.org/std/Iptc4xmpCore/1.0/xmlns/",
    "photoshop": "http://ns.adobe.com/photoshop/1.0/",
    "xml": "http://www.w3.org/XML/1998/namespace",
}
for prefix, uri in NS.items():
    if prefix != "xml":
        ET.register_namespace(prefix, uri)


def q(name: str) -> str:
    prefix, local = name.split(":")
    return f"{{{NS[prefix]}}}{local}"


def sidecar(photo: Path) -> Path:
    """Adobe convention: IMG_0001.CR2 -> IMG_0001.xmp, shared by a RAW+JPEG pair."""
    return photo.with_suffix(".xmp")


def _description(root: ET.Element) -> ET.Element:
    rdf = root.find(q("rdf:RDF"))
    if rdf is None:
        rdf = ET.SubElement(root, q("rdf:RDF"))
    desc = rdf.find(q("rdf:Description"))
    if desc is None:
        desc = ET.SubElement(rdf, q("rdf:Description"), {q("rdf:about"): ""})
    return desc


def _replace(desc: ET.Element, name: str) -> ET.Element:
    for old in desc.findall(q(name)):
        desc.remove(old)
    desc.attrib.pop(q(name), None)
    return ET.SubElement(desc, q(name))


def _alt(desc: ET.Element, name: str, text: str) -> None:
    alt = ET.SubElement(_replace(desc, name), q("rdf:Alt"))
    ET.SubElement(alt, q("rdf:li"), {q("xml:lang"): "x-default"}).text = text


def write(photo: Path, *, rating: int | None = None, keywords: list[str] | None = None,
          caption: str | None = None, alt_text: str | None = None) -> Path:  # fmt: skip
    """Merge our fields into the sidecar. Rating -1 means rejected (Adobe convention)."""
    path = sidecar(photo)
    root = ET.parse(path).getroot() if path.exists() else ET.Element(q("x:xmpmeta"))
    desc = _description(root)
    if rating is not None:
        desc.attrib.pop(q("xmp:Rating"), None)
        _replace(desc, "xmp:Rating").text = str(rating)
    if keywords is not None:
        bag = ET.SubElement(_replace(desc, "dc:subject"), q("rdf:Bag"))
        for k in keywords:
            ET.SubElement(bag, q("rdf:li")).text = k
    if caption is not None:
        _alt(desc, "dc:description", caption)
    if alt_text is not None:
        _alt(desc, "Iptc4xmpCore:AltTextAccessibility", alt_text)
    ET.indent(root)
    tmp = path.with_suffix(".xmp.tmp")
    ET.ElementTree(root).write(tmp, encoding="utf-8", xml_declaration=False)
    tmp.replace(path)
    return path


def read(photo: Path) -> dict:
    path = sidecar(photo)
    if not path.exists():
        return {}
    desc = _description(ET.parse(path).getroot())
    rating = desc.findtext(q("xmp:Rating")) or desc.get(q("xmp:Rating"))
    return {
        "rating": int(rating) if rating else None,
        "keywords": [li.text or "" for li in desc.iterfind(f"{q('dc:subject')}//{q('rdf:li')}")],
        "caption": desc.findtext(f"{q('dc:description')}//{q('rdf:li')}"),
        "alt_text": desc.findtext(f"{q('Iptc4xmpCore:AltTextAccessibility')}//{q('rdf:li')}"),
    }
