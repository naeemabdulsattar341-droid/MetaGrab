# MetaGrab — Your Own Metadata Extraction Tool

MetaGrab is a command-line metadata extraction tool written in Python. You give it a file or a folder, and it:

- Extracts **EXIF metadata** from images (camera make, model, timestamps, GPS coordinates)
- Extracts **document metadata** from PDF files (author, creation/modification dates, producer)
- Extracts **document metadata** from DOCX files (author, dates, last modified by, revision)
- **Flags sensitive findings** — GPS location, author names, and edit history — so they stand out
- Produces a clean per-file report printed to the terminal and saved to a text file
- Converts GPS degrees/minutes/seconds to **decimal degrees** and prints a **Google Maps link**
- Supports **recursive folder scanning** with a summary count
- Writes findings to a structured **JSON file** (optional)
- Handles corrupt or unsupported files gracefully without crashing

## Why This Matters

Running someone else's metadata tool proves you can type a command. Building your own proves you understand digital forensics and OSINT — where metadata hides inside a file, what it reveals about a device or a person, and why it must be handled carefully.

## How It Works

1. Read the file or folder path from the command line and collect the list of files
2. For each **image**, read EXIF tags with Pillow (camera make/model, timestamps, GPS)
3. For each **PDF**, read the document information dictionary (author, dates, producer)
4. For each **DOCX**, read core properties (author, dates, last modified by, revision)
5. Check every finding against the sensitive list (GPS, author, revision) and flag matches
6. Print a clean report to the terminal and save it to a text file
7. End with a summary count of files examined and findings flagged

## How to Run

```bash
# Install dependencies
pip install -r requirements.txt

# Scan a single file
python metagrab.py sample_files/lab_photo.jpg

# Scan a folder (saves report to output/report.txt by default)
python metagrab.py sample_files/

# Scan a folder with JSON output
python metagrab.py sample_files/ -j output/findings.json

# Recursive folder scan
python metagrab.py sample_files/ -r

# Custom report output location
python metagrab.py sample_files/ -o my_report.txt
```

## Command-Line Arguments

| Argument | Description | Default |
|----------|-------------|---------|
| `target` | File or folder path to scan | Required |
| `-o, --output` | Text report output file | `output/report.txt` |
| `-j, --json` | JSON output file | None (off) |
| `-r, --recursive` | Recursively scan subfolders | Off |

## Sample Output

```
--------------------------------------------------------------
  FILE: lab_photo.jpg
--------------------------------------------------------------
  Artist: Siddique Ahmed  [FLAGGED]
  DateTime: 2024:11:15 10:30:00
  GPS Latitude (decimal): 31.525  [FLAGGED]
  GPS Longitude (decimal): 74.333333  [FLAGGED]
  GPS Map Link: https://www.google.com/maps?q=31.525,74.333333  [FLAGGED]
  Make: Canon
  Model: Canon EOS R5
  Size: 400 x 300 px
```

## Finding Note: GPS Coordinates in Images

Smartphone cameras embed GPS coordinates inside every photo's EXIF data. This means anyone you share a photo with can see exactly where you took it — often to within a few metres. MetaGrab converts the raw degrees/minutes/seconds GPS values into decimal degrees and generates a direct Google Maps link, making it obvious how much location data a photo carries. This is why stripping metadata before sharing images online is critical for personal privacy.

## Lab Rules

Build and test MetaGrab only on sample files created in a lab environment. Never analyze files belonging to real people without their explicit permission. Metadata can reveal where someone was, what device they use, and who wrote a document.
