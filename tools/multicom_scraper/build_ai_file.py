"""Turn the raw scrape into a small file the AI can use for compatibility.

    multicom_products.csv  (raw: full spec table per product, ~3 KB each)
        -> ai_products.csv (compact: part type + the few fields that decide what fits)

No network: this only reads the CSV you already have.
Run:  python build_ai_file.py
"""
import csv
import json
import re
import sys

from scraper import CATEGORY_TYPE, CSV_DELIMITER, CSV_ENCODING, OUTPUT_FILE

AI_FILE = "ai_products.csv"

AI_FIELDS = [
    "type",            # cpu, motherboard, ram, gpu, psu, case, cooler, ssd, hdd, pc
    "name", "price", "availability", "url",
    "socket",          # CPU / motherboard / cooler: "AM5", "LGA1700"  (cooler: comma list)
    "memory_type",     # "DDR5", or "DDR4, DDR5" for CPUs that support both
    "ram_slots",
    "max_ram_gb",
    "ram_gb",          # RAM kit / PC: total size, e.g. "32"
    "ram_modules",     # RAM kit: number of sticks, e.g. "2" (must be <= the board's ram_slots)
    "ram_speed_mts",   # RAM kit: "6000"
    "form_factor",     # motherboard: "ATX"; case: supported board sizes
    "m2_slots",        # motherboard
    "m2_size",         # SSD: "2280"
    "interface",       # SSD/HDD/GPU: "PCI Express 4.0", "Serial ATA III"
    "drive_size",      # HDD: '3.5"'
    "length_mm",       # GPU length, to check against the case
    "case_max_gpu_mm",     # case: longest GPU that fits
    "case_max_cooler_mm",  # case: tallest CPU cooler that fits
    "cooler_height_mm",    # cooler: height, to check against the case (air coolers only)
    "cooler_kind",     # cooler: "air" or "water" (an AIO's radiator goes on a fan slot, so no height check)
    "cpu_power_w",     # CPU base power (or TDP)
    "cpu_max_power_w", # CPU max turbo power
    "psu_w",           # PSU output
    "min_psu_w",       # GPU / PC: recommended minimum PSU
    "has_specs",       # "no" = Multicom had no spec table; the AI only has the name
    "missing",         # compatibility fields this part type needs but we don't have -> AI must say so
]

# The fields each part type needs for the compatibility checks.
# Whatever is empty ends up in the "missing" column. Rule for the AI:
#   if a field it relies on is listed in "missing", it must not guess. It tells the customer
#   it couldn't verify that point and asks them to check (e.g. the manufacturer's page).
REQUIRED = {
    "cpu": ["socket", "memory_type", "cpu_power_w"],
    "motherboard": ["socket", "memory_type", "ram_slots", "form_factor", "m2_slots"],
    "ram": ["memory_type", "ram_gb", "ram_modules"],
    "gpu": ["length_mm", "min_psu_w"],
    "psu": ["psu_w"],
    "case": ["form_factor", "case_max_gpu_mm", "case_max_cooler_mm"],
    "cooler": ["socket", "cooler_height_mm"],
    "ssd": ["interface", "m2_size"],
    "hdd": ["interface", "drive_size"],
    "pc": [],                  # a complete PC: nothing to fit together
}


# ---------- small helpers for reading the spec dict ----------

def find(specs, *names):
    """Value of the first spec row whose name matches one of names exactly (any group), else ""."""
    wanted = [n.lower() for n in names]
    for want in wanted:
        for rows in specs.values():
            for key, value in rows.items():
                if key.lower() == want:
                    return value
    return ""


def find_containing(specs, *parts):
    """Value of the first spec row whose name contains ALL the given parts (case-insensitive), else ""."""
    parts = [p.lower() for p in parts]
    for rows in specs.values():
        for key, value in rows.items():
            if all(p in key.lower() for p in parts):
                return value
    return ""


def number(text):
    """First number in a text, as a string with "." decimals: "319,8 mm" -> "319.8", "750 W" -> "750"."""
    m = re.search(r"\d+(?:[.,]\d+)?", text or "")
    return m.group(0).replace(",", ".") if m else ""


# ---------- normalising values so different products can be compared ----------

def normalise_socket(text):
    """'Sokkel AM5' -> 'AM5', 'LGA 1851 (Socket V1)' -> 'LGA1851', 'LGA 1700, AM4' -> 'LGA1700, AM4'."""
    if not text:
        return ""
    found = []
    for m in re.finditer(r"\b(LGA)\s*(\d{3,4})|\b(AM\d|sTRX4|sTR5|sWRX8|TR4|SP\d)\b", text, re.I):
        sock = (m.group(1) + m.group(2)).upper() if m.group(1) else m.group(3).upper()
        if sock not in found:
            found.append(sock)
    return ", ".join(found)


def normalise_memory(text):
    """'DDR5-SDRAM' -> 'DDR5', 'DDR4-SDRAM, DDR5-SDRAM' -> 'DDR4, DDR5'."""
    found = []
    for m in re.finditer(r"DDR\d", text or "", re.I):
        if m.group(0).upper() not in found:
            found.append(m.group(0).upper())
    return ", ".join(found)


def psu_watt_from_name(name):
    """PSU names usually say the wattage: 'Corsair RM850x 850W' -> '850'."""
    m = re.search(r"(\d{3,4})\s?W\b", name or "")
    return m.group(1) if m else ""


def form_factor_from_name(name):
    """Board sizes mentioned in a name: 'NZXT H5 Elite - mid tower - utvidet ATX (E-ATX)' -> 'E-ATX'.

    Looks for the larger sizes first, so "E-ATX" is not also counted as "ATX".
    """
    text = name or ""
    found = []
    for label, pattern in [("E-ATX", r"E-?ATX"), ("Micro-ATX", r"micro-?ATX|mATX|µATX"),
                           ("Mini-ITX", r"mini-?ITX"), ("ATX", r"(?<![\w-])ATX")]:
        if re.search(pattern, text, re.I):
            found.append(label)
            text = re.sub(pattern, " ", text, flags=re.I)
    return ", ".join(found)


COMPUTER_IN_NAME = re.compile(r"\bNUC\b|barebone|\bmini[ -]?PC\b", re.I)


WATER_COOLER_IN_NAME = re.compile(r"vannkjøl|liquid|\bAIO\b|\bloop\b|radiator", re.I)


def is_water_cooler(category, specs, name):
    """AIO / water cooler: its category, a radiator or pump in the spec table, or its name."""
    if category == "Vannkjøling":
        return True
    if find_containing(specs, "radiator") or find_containing(specs, "pumpe"):
        return True
    return bool(WATER_COOLER_IN_NAME.search(name))


def is_computer(specs, name):
    """True for a NUC kit, barebone or mini PC. Multicom lists these under "Kabinett & strømforsyning".

    A real case has no processor model and no system memory. Without a spec table, the name decides.
    """
    if find(specs, "Prosessormodell", "Internminnetype", "Minnespor"):
        return True
    return bool(COMPUTER_IN_NAME.search(name))


# ---------- one raw row -> one compact row ----------

def extract_compat(row):
    specs = json.loads(row.get("specs") or "{}")
    part = CATEGORY_TYPE.get(row.get("category", ""), "")
    name = row.get("name", "")
    if part == "case" and is_computer(specs, name):
        part = "pc"                                        # export_produkter.py skips complete PCs

    out = {f: "" for f in AI_FIELDS}
    out.update({
        "type": part,
        "name": name,
        "price": row.get("price", ""),
        "availability": row.get("availability", ""),
        "url": row.get("url", ""),
        "has_specs": "yes" if specs else "no",
    })

    out["socket"] = normalise_socket(
        find(specs, "Prosessorstøpsel", "Støttede prosessorkontakter")
        or find_containing(specs, "prosessor", "sokkel")
        or find_containing(specs, "sokkel")
    )
    if part == "cooler":
        # Multicom's cooler socket lists are sometimes outdated (NH-D15: only AM2..LGA2011), while
        # the name lists the current mounting kits. A cooler fits every socket either one names.
        out["socket"] = normalise_socket(f"{out['socket']}, {name}")
    elif not out["socket"] and part in ("cpu", "motherboard"):
        out["socket"] = normalise_socket(name)            # e.g. "... LGA1700 ..." in the name

    out["memory_type"] = normalise_memory(
        find(specs, "Støttede minnetyper", "Minnetyper som støttes av prosessor", "Internminnetype")
        or find_containing(specs, "minnetype")
    )
    if not out["memory_type"] and part == "ram":
        out["memory_type"] = normalise_memory(row.get("category", "") + " " + name)   # "DDR5 RAM"
    if part in ("gpu", "ssd"):
        out["memory_type"] = ""                            # GDDR6 / NAND are not system RAM

    out["ram_slots"] = number(find(specs, "Antall minnespor", "Minnespor"))
    out["max_ram_gb"] = number(find(specs, "Maksimalt internminne", "Maksimalt internminne støttet av prosessor"))
    if part in ("ram", "pc"):
        out["ram_gb"] = number(find(specs, "Internminne"))
    if part == "ram":
        out["ram_modules"] = number(find_containing(specs, "memory layout") or find(specs, "Minnefordeling"))
        out["ram_speed_mts"] = number(find(specs, "Overføringshastighet av minnedata", "Minneklokke-hastighet"))
    out["form_factor"] = find(specs, "Hovedkort formfaktor") or find_containing(specs, "hovedkort", "formfaktor")
    if not out["form_factor"] and part in ("case", "motherboard"):
        out["form_factor"] = form_factor_from_name(name)   # case without spec table: "... utvidet ATX (E-ATX)"
    out["m2_slots"] = number(find(specs, "Antall M.2 (M)-spor"))
    out["m2_size"] = number(find(specs, "M.2 SSD størrelse"))
    out["interface"] = find(specs, "Videoopptaksgrensesnitt", "Type grensesnitt", "SSD drivergrensesnitt")
    out["drive_size"] = find(specs, "HDD-størrelse")
    if part == "gpu":
        out["length_mm"] = number(find(specs, "Lengde"))
    if part == "case":
        # Names not seen yet on Multicom (no case had specs in the first run): best guesses, check later
        out["case_max_gpu_mm"] = number(find_containing(specs, "grafikkort", "lengde")
                                        or find_containing(specs, "skjermkort", "lengde"))
        out["case_max_cooler_mm"] = number(find_containing(specs, "kjøler", "høyde"))
    if part == "cooler":
        water = is_water_cooler(row.get("category", ""), specs, name)
        out["cooler_kind"] = "water" if water else "air"
        if not water:                                  # on an AIO "Høyde" is the radiator length
            out["cooler_height_mm"] = number(find(specs, "Høyde"))
    out["cpu_power_w"] = number(find(specs, "Prosessor grunnkraft", "Termisk designeffekt (TDP)"))
    out["cpu_max_power_w"] = number(find(specs, "Maksimal turbokraft"))
    out["min_psu_w"] = number(find(specs, "Minimum strømforsyning", "Krav til strømforsyning"))
    if part == "psu":
        out["psu_w"] = (number(find(specs, "Total strøm"))
                        or number(find_containing(specs, "total", "effekt"))
                        or psu_watt_from_name(name))

    if part == "ssd" and "2.5" in (find(specs, "SSD-formfaktor") + name):
        needed = ["interface"]                    # a 2.5" SATA SSD has no M.2 size
    elif part == "cooler" and out["cooler_kind"] == "water":
        needed = ["socket"]                       # no height check for a water cooler
    else:
        needed = REQUIRED.get(part, [])
    out["missing"] = ", ".join(f for f in needed if not out[f])
    return out


def main(src=OUTPUT_FILE, dst=AI_FILE):
    with open(src, newline="", encoding=CSV_ENCODING) as f:
        rows = list(csv.DictReader(f, delimiter=CSV_DELIMITER))
    compact = [extract_compat(r) for r in rows]
    with open(dst, "w", newline="", encoding=CSV_ENCODING) as f:
        writer = csv.DictWriter(f, fieldnames=AI_FIELDS, delimiter=CSV_DELIMITER)
        writer.writeheader()
        writer.writerows(compact)

    untyped = sum(1 for r in compact if not r["type"])
    no_specs = sum(1 for r in compact if r["has_specs"] == "no")
    incomplete = sum(1 for r in compact if r["missing"])
    print(f"Wrote {len(compact)} products to {dst}")
    if incomplete:
        print(f"  {incomplete} are missing compatibility fields (see the 'missing' column)")
    if untyped:
        print(f"  {untyped} have no type (empty category: scraped before categories were saved)")
    if no_specs:
        print(f"  {no_specs} have no spec table on Multicom")


if __name__ == "__main__":
    main(*sys.argv[1:])
