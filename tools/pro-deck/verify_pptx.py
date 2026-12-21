"""Check the saved OOXML package, native objects, formulas, caches, and embedded workbooks."""

from collections import Counter
from io import BytesIO
from math import isclose
from posixpath import basename, dirname, join, normpath
from zipfile import ZipFile

from lxml import etree as ET
from pptx import Presentation
from pptx.enum.chart import XL_CHART_TYPE
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.oxml.ns import qn
from pptx.util import Pt

from fonts import CJK, FONT
from layout import H, W, plain
from material import cite, references
from native_evidence import KINDS
from validate_deck import BANNED, require, series_values

OFFICE_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def check_package(archive):
    require(not archive.testzip(), "Bad ZIP checksum")
    names = set(archive.namelist())
    require(len(names) == len(archive.namelist()), "Duplicate ZIP entry")
    rels = {}
    xml = {}
    for name in names:
        if name.endswith((".xml", ".rels")):
            root = ET.fromstring(archive.read(name))
            xml[name] = root
            if name.endswith(".rels"):
                base = dirname(dirname(name))
                owner = join(base, basename(name)[:-5])
                require(not owner or owner in names, f"Unknown part: {owner}")
                lookup = rels[owner] = {}
                for r in root:
                    rid = r.get("Id")
                    target = normpath(join(base, r.get("Target"))).lstrip("/")
                    require(
                        rid
                        and rid not in lookup
                        and target in names
                        and r.get("TargetMode") != "External",
                        f"Broken relationship {name} {rid}",
                    )
                    lookup[rid] = target
    require("" in rels, "Missing package relationships")
    for name, root in xml.items():
        for elem in root.iter():
            for key, val in elem.attrib.items():
                if key.startswith(OFFICE_REL):
                    require(val in rels.get(name, {}), f"Dangling link {val} in {name}")
        if name.startswith("ppt/theme/theme"):
            for tag in ("majorFont", "minorFont"):
                scheme = root.find(".//" + qn("a:" + tag))
                require(
                    scheme.find(qn("a:latin")).get("typeface") == FONT
                    and scheme.find(qn("a:ea")).get("typeface") == CJK
                    and all(
                        f.get("typeface") == CJK
                        for f in scheme
                        if f.get("script") == "Hans"
                    ),
                    f"Default typeface mismatch: {name}",
                )
        if name.startswith(("ppt/slides/", "ppt/notesSlides/", "ppt/charts/")):
            for tag in ("spLocks", "cxnSpLocks", "graphicFrameLocks"):
                for lock in root.iter(qn("a:" + tag)):
                    require(
                        not any(
                            lock.get(k) in ("1", "true")
                            for k in ("noMove", "noResize", "noSelect", "noTextEdit")
                        ),
                        f"Locked foreground object: {name}",
                    )
            require(
                not BANNED.search("".join(root.itertext())), f"Forbidden copy: {name}"
            )
        require(b"C8FF00" not in archive.read(name).upper(), f"Forbidden color: {name}")
    for part in xml["[Content_Types].xml"]:
        if part.get("PartName"):
            require(
                part.get("PartName").lstrip("/") in names, "Missing content type target"
            )
    return len(names)


def sheet(data):
    with ZipFile(BytesIO(data)) as archive:
        check_package(archive)
        strings = [
            "".join(si.itertext())
            for si in ET.fromstring(archive.read("xl/sharedStrings.xml"))
        ]
        cells = {}
        for cell in ET.fromstring(archive.read("xl/worksheets/sheet1.xml")).iterfind(
            ".//{*}c"
        ):
            v = cell.findtext("{*}v")
            cells[cell.get("r")] = strings[int(v)] if cell.get("t") == "s" else float(v)
        return cells


def check_chart(chart, e, books):
    spec = e.data["chart"]
    plot = chart.plots[0]
    expected_type = (
        XL_CHART_TYPE.LINE_MARKERS if spec["kind"] == "line" else KINDS[spec["kind"]]
    )
    require(chart.chart_type == expected_type, f"Chart type mismatch: {e.name}")
    if spec["kind"] == "line":
        require(
            chart.series[0].format.line.width == Pt(3.25),
            f"Incorrect main line weight: {e.name}",
        )
    require(plot.has_data_labels and plot.data_labels.show_value, "Missing data labels")
    workbook = chart.part.chart_workbook.xlsx_part
    path = str(workbook.partname).lstrip("/")
    require(
        path.startswith("ppt/embeddings/")
        and path.endswith(".xlsx")
        and path not in books,
        "Missing or shared workbook",
    )
    books.add(path)
    cells = sheet(workbook.blob)
    require(
        cite(e.data["source"]) in cells.values(), f"Missing worksheet citation {path}"
    )
    categories = spec["categories"]
    require(list(plot.categories) == categories, f"Category cache mismatch: {path}")
    require(len(chart.series) == len(spec["series"]), f"Series count mismatch: {path}")
    for j, (s, actual) in enumerate(zip(spec["series"], chart.series)):
        col, last = chr(ord("B") + j), len(categories) + 1
        formulas = actual._element.xpath(".//c:f/text()")
        require(
            formulas
            == [
                f"Sheet1!${col}$1",
                f"Sheet1!$A$2:$A${last}",
                f"Sheet1!${col}$2:${col}${last}",
            ],
            f"Chart range mismatch: {formulas}",
        )
        require(actual.name == cells[col + "1"] == s["name"], "Series title mismatch")
        values = series_values(spec, s)
        require(len(actual.values) == len(values), "Series length mismatch")
        for i, v in enumerate(values):
            require(
                cells[f"A{i + 2}"] == categories[i]
                and isclose(cells[f"{col}{i + 2}"], v)
                and isclose(actual.values[i], v),
                f"Chart cache or cell mismatch: {path} {col}{i + 2}",
            )
    return len(categories) * len(spec["series"])


def check_text(shape, expected):
    require(
        shape.has_text_frame and shape.text.strip() and shape.text == expected,
        f"Unreadable text in {shape.name}: expected {expected!r}, read {shape.text!r}",
    )


def verify(pages, path):
    counts = Counter()
    books = set()
    with ZipFile(path) as archive:
        counts["parts"] = check_package(archive)
        expected = {n for n in archive.namelist() if n.startswith("ppt/embeddings/")}
    prs = Presentation(path)
    require(
        (prs.slide_width, prs.slide_height) == (Pt(W), Pt(H)), "Wrong widescreen ratio"
    )
    require(len(prs.slides) == len(pages), "Slide count mismatch")
    for p, slide in zip(pages, prs.slides):
        counts["slides"] += 1
        shapes = list(slide.shapes)
        require(
            len({s.shape_id for s in shapes}) == len(shapes),
            f"Duplicate shape ID on slide {p.number}",
        )
        plate = shapes.pop(0)
        locks = plate._element.find(".//" + qn("a:picLocks"))
        require(
            plate.shape_type == MSO_SHAPE_TYPE.PICTURE
            and plate.name == p.plate.stem
            and (plate.left, plate.top, plate.width, plate.height)
            == (0, 0, Pt(W), Pt(H))
            and plate.image.size == (3840, 2160)
            and plate.image.blob == p.plate.read_bytes()
            and locks is not None
            and all(locks.get(k) == "1" for k in ("noMove", "noResize", "noSelect")),
            f"Unlocked, low-resolution or missing stage on slide {p.number}",
        )
        counts["plates"] += 1
        counts["photos"] += int("photo" in p.slide)
        ids = {s.shape_id for s in shapes}
        require(slide.has_notes_slide, "Missing notes")
        notes = slide.notes_slide.notes_text_frame.text
        require(
            p.slide["notes"] in notes
            and all(s in notes for s in references(p.deck, p.slide)),
            f"Missing cues on {p.number}",
        )
        counts["notes"] += 1
        for e in p.items:
            d = e.data
            if e.kind == "column":
                for word in d["labels"]:
                    check_text(shapes.pop(0), word)
                    counts["text_boxes"] += 1
                continue
            shape = shapes.pop(0)
            require(shape.name == e.name, f"Unexpected shape on slide {p.number}")
            require(
                shape.left >= 0
                and shape.top >= 0
                and shape.left + shape.width <= Pt(W)
                and shape.top + shape.height <= Pt(H),
                f"Off slide: {shape.name}",
            )
            if e.kind in ("module", "phase", "text"):
                check_text(shape, plain(d["rows"]))
                counts[
                    {"text": "text_boxes", "module": "modules", "phase": "phases"}[
                        e.kind
                    ]
                ] += 1
                if e.kind == "module":
                    require(
                        shape.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE,
                        "Non-native flow node",
                    )
                if e.kind == "phase":
                    require(
                        shape.shape_type == MSO_SHAPE_TYPE.AUTO_SHAPE
                        and all(
                            abs(a - Pt(b)) < 2
                            for a, b in zip(
                                (shape.left, shape.top, shape.width, shape.height),
                                (e.x, e.y, e.w, e.h),
                            )
                        ),
                        "Misaligned phase",
                    )
            elif e.kind == "table":
                require(shape.has_table, "Table was flattened")
                rows = [[cell.text for cell in row.cells] for row in shape.table.rows]
                require(rows == d["table"]["rows"], f"Cell mismatch: {e.name}")
                counts["tables"] += 1
                counts["cells"] += sum(map(len, rows))
            elif e.kind == "chart":
                require(shape.has_chart, "Chart was flattened")
                counts["chart_values"] += check_chart(shape.chart, e, books)
                counts["charts"] += 1
            elif e.kind == "arrow":
                ends = [
                    shape._element.find(".//" + qn("a:" + k))
                    for k in ("stCxn", "endCxn")
                ]
                require(
                    all(x is not None and int(x.get("id")) in ids for x in ends)
                    and shape._element.find(".//" + qn("a:tailEnd")) is not None,
                    "Detached arrow",
                )
                counts["bound_arrows"] += 1
        require(not shapes, "Unexpected extra shapes")
    require(expected == books, "Unexpected embedded objects")
    counts["xlsx"] = len(books)
    return dict(counts)
