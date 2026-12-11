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
    url = root.findtext(
        ".//kml:NetworkLink/kml:Link/kml:href",
        namespaces=NS
    )

    if not url:
        raise ValueError("Missing NetworkLink URL")

    with urlopen(url.strip(), timeout=60) as response:
        remote_root = read_kml(BytesIO(response.read()))

    discrepancies = []

    for placemark in remote_root.findall(".//kml:Placemark", NS):
        name = placemark.findtext(
            "kml:name", default="Unnamed", namespaces=NS
        )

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

        if dates != images:
            discrepancies.append((kmz.stem, name, dates, images))
            print(f"Mismatch: {kmz.stem} / {name}: "
                  f"{dates} dates, {images} images")

    return discrepancies


def escape_markdown(text):
    return text.replace("|", r"\|").replace("\n", " ").replace("\r", "")


def main():
    discrepancies = []
    errors = []

    kmz_files = sorted(ROOT.glob("*.kmz"))

    if not kmz_files:
        errors.append("No KMZ files found.")

    for kmz in kmz_files:
        print(f"Checking {kmz.name}")

        try:
            discrepancies.extend(check_kmz(kmz))
        except Exception as e:
            errors.append(f"{kmz.name}: {e}")
            print(f"ERROR: {kmz.name}: {e}")

    if errors:
        print("Validation incomplete:")
        for error in errors:
            print(error)
        sys.exit(1)

    status = "mismatch" if discrepancies else "match"

    (ROOT / "image_count_status.txt").write_text(
        status, encoding="utf-8"
    )

    if discrepancies:
        lines = [
            "The following stickers have mismatching date "
            "and image counts in Google My Maps.",
            "",
            "| Map | Sticker | Dates | Images | Difference |",
            "|---|---|---:|---:|---:|",
        ]

        for map_name, name, dates, images in sorted(discrepancies):
            lines.append(
                f"| {escape_markdown(map_name)} "
                f"| {escape_markdown(name)} "
                f"| {dates} | {images} | {images - dates:+d} |"
            )

        lines.extend([
            "",
            f"**Total affected stickers: {len(discrepancies)}**",
            "",
            "This issue is automatically updated and will be "
            "closed when all discrepancies are resolved.",
        ])

        (ROOT / "image_count_issue.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )

    print(f"Result: {status}")
    print(f"Affected stickers: {len(discrepancies)}")


if __name__ == "__main__":
    main()
