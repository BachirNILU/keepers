from keepers import xmp

FOREIGN = """<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
<rdf:Description rdf:about="" xmlns:xmp="http://ns.adobe.com/xap/1.0/" xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/"
 xmp:Rating="3" crs:Exposure2012="+0.50"/></rdf:RDF></x:xmpmeta>"""


def test_round_trip(tmp_path):
    photo = tmp_path / "IMG_0001.CR3"
    photo.write_bytes(b"raw")
    path = xmp.write(photo, rating=4, keywords=["fjord", "blue hour"], caption="A fjord.", alt_text="Water.")
    assert path.name == "IMG_0001.xmp" and photo.read_bytes() == b"raw"
    assert xmp.read(photo) == {"rating": 4, "keywords": ["fjord", "blue hour"], "caption": "A fjord.",
                               "alt_text": "Water."}  # fmt: skip


def test_other_editors_fields_survive_and_reject_is_minus_one(tmp_path):
    photo = tmp_path / "IMG_0002.NEF"
    (tmp_path / "IMG_0002.xmp").write_text(FOREIGN)
    xmp.write(photo, rating=-1)
    text = (tmp_path / "IMG_0002.xmp").read_text()
    assert "Exposure2012" in text and "+0.50" in text  # someone else's edit is kept
    assert xmp.read(photo)["rating"] == -1
