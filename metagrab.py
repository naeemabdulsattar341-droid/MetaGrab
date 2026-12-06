#!/usr/bin/env python3
"""MetaGrab - Your Own Metadata Extraction Tool.

Extracts EXIF metadata from images, document metadata from PDF and DOCX
files, flags sensitive findings (GPS coordinates, author names, edit
history), and produces a clean per-file report.

Usage:
    python metagrab.py <file_or_folder> [-o OUTPUT.txt] [-j OUTPUT.json] [-r]
"""

import argparse
import json
import os
import sys
from datetime import datetime

from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS
from pypdf import PdfReader
from docx import Document

SENSITIVE_KEYWORDS = ("gps", "author", "artist", "last modified by", "revision", "creator")

SEPARATOR = "=" * 62
SUBSEP = "-" * 62


def dms_to_decimal(dms, ref):
    """Convert GPS degrees/minutes/seconds to decimal degrees."""
    degrees = float(dms[0])
    minutes = float(dms[1])
    seconds = float(dms[2]) if len(dms) > 2 else 0.0
    decimal = degrees + minutes / 60.0 + seconds / 3600.0
    if ref in ("S", "W"):
        decimal = -decimal
    return round(decimal, 6)


def gps_to_map_link(lat_dms, lat_ref, lon_dms, lon_ref):
    """Convert raw GPS DMS values to a Google Maps link."""
    lat = dms_to_decimal(lat_dms, lat_ref)
    lon = dms_to_decimal(lon_dms, lon_ref)
    return f"https://www.google.com/maps?q={lat},{lon}", lat, lon


def extract_image_metadata(filepath):
    """Extract EXIF metadata from an image using Pillow."""
    findings = {}
    with Image.open(filepath) as img:
        findings["Format"] = img.format
        findings["Size"] = f"{img.width} x {img.height} px"
        exif = img.getexif()
        if not exif:
            findings["Note"] = "No EXIF data found"
            return findings

        # Basic EXIF tags
        for tag_id, value in exif.items():
            tag = TAGS.get(tag_id, tag_id)
            findings[str(tag)] = str(value)

        # GPS data
        gps_info = exif.get_ifd(0x8825)
        if gps_info:
            gps = {}
            for tag_id, value in gps_info.items():
                tag = GPSTAGS.get(tag_id, tag_id)
                gps[str(tag)] = value

            lat_dms = gps.get("GPSLatitude")
            lat_ref = gps.get("GPSLatitudeRef")
            lon_dms = gps.get("GPSLongitude")
            lon_ref = gps.get("GPSLongitudeRef")

            if lat_dms and lat_ref and lon_dms and lon_ref:
                map_link, lat, lon = gps_to_map_link(lat_dms, lat_ref, lon_dms, lon_ref)
                findings["GPS Latitude (decimal)"] = str(lat)
                findings["GPS Longitude (decimal)"] = str(lon)
                findings["GPS Map Link"] = map_link
            else:
                findings["GPS"] = "Partial GPS data present but incomplete"
        else:
            findings["GPS"] = "No GPS data"

    return findings


def extract_pdf_metadata(filepath):
    """Extract document metadata from a PDF using pypdf."""
    findings = {}
    reader = PdfReader(filepath)
    info = reader.metadata
    if info is None:
        findings["Note"] = "No metadata found in PDF"
        return findings

    for key, value in info.items():
        clean_key = str(key).lstrip("/")
        findings[clean_key] = str(value) if value else "Not set"

    findings["Pages"] = str(len(reader.pages))
    return findings


def extract_docx_metadata(filepath):
    """Extract core properties from a DOCX using python-docx."""
    findings = {}
    doc = Document(filepath)
    props = doc.core_properties

    field_map = {
        "Author": props.author,
        "Last Modified By": props.last_modified_by,
        "Created": str(props.created) if props.created else "Not set",
        "Modified": str(props.modified) if props.modified else "Not set",
        "Revision": str(props.revision) if props.revision else "Not set",
        "Title": props.title or "Not set",
        "Subject": props.subject or "Not set",
        "Comments": props.comments or "Not set",
        "Category": props.category or "Not set",
        "Keywords": props.keywords or "Not set",
    }

    for key, value in field_map.items():
        findings[key] = str(value) if value else "Not set"

    return findings


def is_sensitive(key):
    """Check whether a metadata key is a sensitive finding."""
    return any(word in key.lower() for word in SENSITIVE_KEYWORDS)


def collect_files(path, recursive=False):
    """Collect the list of files to examine from a path."""
    if os.path.isfile(path):
        return [path]
    if os.path.isdir(path):
        if recursive:
            return [os.path.join(root, f) for root, _, files in os.walk(path) for f in files
                    if not os.path.abspath(os.path.join(root, f)).startswith(os.path.abspath(path + "/output/"))]
        return [os.path.join(path, f) for f in os.listdir(path)
                if os.path.isfile(os.path.join(path, f))
                and not f.endswith((".txt", ".json"))]
    return []


SUPPORTED_EXTENSIONS = (".jpg", ".jpeg", ".png", ".tiff", ".tif", ".pdf", ".docx")


def get_extractor(filepath):
    """Return the correct extractor function for a file, or None."""
    ext = os.path.splitext(filepath)[1].lower()
    if ext in (".jpg", ".jpeg", ".png", ".tiff", ".tif"):
        return extract_image_metadata
    if ext == ".pdf":
        return extract_pdf_metadata
    if ext == ".docx":
        return extract_docx_metadata
    return None


def build_report_line(key, value, sensitive):
    flag = "  [FLAGGED]" if sensitive else ""
    return f"  {key}: {value}{flag}"


def run_metagrab(target, report_file=None, json_file=None, recursive=False):
    """Main driver: collect files, extract metadata, build report."""
    files = collect_files(target, recursive)
    if not files:
        print(f"[!] No files found at: {target}")
        return

    report_lines = [
        SEPARATOR,
        "  MetaGrab - Metadata Extraction Report",
        f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"  Target: {os.path.abspath(target)}",
        SEPARATOR,
        "",
    ]

    all_findings = []
    files_examined = 0
    files_flagged = 0
    errors = 0

    for filepath in sorted(files):
        ext = os.path.splitext(filepath)[1].lower()
        if ext not in SUPPORTED_EXTENSIONS:
            print(f"  [SKIP] Unsupported file: {filepath}")
            errors += 1
            continue

        extractor = get_extractor(filepath)
        if extractor is None:
            continue

        filename = os.path.basename(filepath)
        report_lines.append(SUBSEP)
        report_lines.append(f"  FILE: {filename}")
        report_lines.append(SUBSEP)

        try:
            findings = extractor(filepath)
            files_examined += 1
            file_has_flag = False
            entry = {"file": filename, "metadata": {}}

            for key, value in sorted(findings.items()):
                sensitive = is_sensitive(key) and str(value) not in ("Not set", "No GPS data", "No EXIF data found")
                line = build_report_line(key, value, sensitive)
                report_lines.append(line)
                entry["metadata"][key] = {"value": value, "flagged": sensitive}
                if sensitive:
                    file_has_flag = True

            if file_has_flag:
                files_flagged += 1

            all_findings.append(entry)

        except Exception as exc:
            report_lines.append(f"  [ERROR] Could not read this file: {exc}")
            errors += 1
            all_findings.append({"file": filename, "error": str(exc)})

        report_lines.append("")

    # Summary
    report_lines.append(SEPARATOR)
    report_lines.append("  SUMMARY")
    report_lines.append(SEPARATOR)
    report_lines.append(f"  Files examined:       {files_examined}")
    report_lines.append(f"  Files with findings:  {files_flagged}")
    report_lines.append(f"  Errors/Skipped:       {errors}")
    report_lines.append(SEPARATOR)

    report_text = "\n".join(report_lines)
    print(report_text)

    if report_file:
        with open(report_file, "w", encoding="utf-8") as fh:
            fh.write(report_text + "\n")
        print(f"\n[+] Report saved to: {report_file}")

    if json_file:
        with open(json_file, "w", encoding="utf-8") as fh:
            json.dump(all_findings, fh, indent=2, ensure_ascii=False)
        print(f"[+] JSON saved to: {json_file}")


def main():
    parser = argparse.ArgumentParser(
        description="MetaGrab - Extract metadata from images, PDFs and DOCX files."
    )
    parser.add_argument("target", help="File or folder to scan")
    parser.add_argument("-o", "--output", default="output/report.txt",
                        help="Text report output file (default: output/report.txt)")
    parser.add_argument("-j", "--json", dest="json_output", default=None,
                        help="JSON output file (optional)")
    parser.add_argument("-r", "--recursive", action="store_true",
                        help="Recursively scan subfolders")
    args = parser.parse_args()

    if not os.path.exists(args.target):
        print(f"[!] Path does not exist: {args.target}")
        sys.exit(1)

    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)

    run_metagrab(args.target, report_file=args.output,
                 json_file=args.json_output, recursive=args.recursive)


if __name__ == "__main__":
    main()
