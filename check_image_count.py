from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
from urllib.request import urlopen
import xml.etree.ElementTree as ET
import re
import sys

ROOT = Path(__file__).resolve().parent
NS = {"kml": "http://www.opengis.net/kml/2.2"}
PATTERN = re.compile(r"[0-9]{4}[.] ")
IMAGE_HOST = "mymaps.usercontent.google.com"


def read_kml(source):
    with ZipFile(source) as kmz:
        return ET.fromstring(kmz.read("doc.kml"))


def check_kmz(kmz):
    root = read_kml(kmz)
    url = root.findtext(".//kml:NetworkLink/kml:Link/kml:href", namespaces=NS)

    if not url:
        raise ValueError("Missing NetworkLink URL")

    with urlopen(url.strip(), timeout=60) as response:
        remote_root = read_kml(BytesIO(response.read()))

    failed = False
    total_dates = 0
    total_images = 0

    for placemark in remote_root.findall(".//kml:Placemark", NS):
        name = placemark.findtext("kml:name", default="Unnamed", namespaces=NS)
        description = placemark.findtext(
            "kml:description", default="", namespaces=NS
        )

        values = placemark.findall(
            "kml:ExtendedData/kml:Data/kml:value", NS
        )

        dates = len(PATTERN.findall(description))
        images = sum(
            (value.text or "").count(IMAGE_HOST)
            for value in values
        )

        total_dates += dates
        total_images += images

        if dates != images:
            print(f"  FAIL: {name} - {dates} dates, {images} images")
            failed = True

    print(f"  Total: {total_dates} dates, {total_images} images")
    print(f"  Result: {'FAIL' if failed else 'OK'}")

    return not failed


failed = False

for kmz in sorted(ROOT.glob("*.kmz")):
    print(f"\nChecking {kmz.name}")

    try:
        if not check_kmz(kmz):
            failed = True
    except Exception as e:
        print(f"  ERROR: {e}")
        failed = True

sys.exit(1 if failed else 0)
