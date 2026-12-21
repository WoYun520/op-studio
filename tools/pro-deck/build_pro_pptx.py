"""Render an editable, widescreen PowerPoint document from the shared layout."""

from uuid import uuid4

from lxml import etree as ET
from pptx import Presentation
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
from pptx.opc.package import XmlPart
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt

from fonts import CJK, FONT
from layout import GRAY, INK, WHITE, H, Run, W, width
from material import references
from native_evidence import RGB, add_chart, add_table, solid, typeface
from validate_deck import require


def write(frame, rows, lead, align, field=False):
    frame.clear()
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.word_wrap = False
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    for i, line in enumerate(rows):
        p = frame.add_paragraph() if i else frame.paragraphs[0]
        p.space_before = p.space_after = Pt(0)
        p.line_spacing = Pt(lead)
        p.alignment = {
            "left": PP_ALIGN.LEFT,
            "center": PP_ALIGN.CENTER,
            "right": PP_ALIGN.RIGHT,
        }[align]
        # Preserve the chosen typefaces if the user clears and retypes this paragraph.
        typeface(p.font, line[0].size, line[0].color, line[0].bold, line[0].family)
        for j, segment in enumerate(line):
            run = p.add_run()
            run.text = segment.text
            typeface(
                run.font, segment.size, segment.color, segment.bold, segment.family
            )
            if field and not i and not j:
                run._r.tag = qn("a:fld")
                run._r.set("id", "{" + str(uuid4()).upper() + "}")
                run._r.set("type", "slidenum")


def notes(slide, page):
    frame = slide.notes_slide.notes_text_frame
    frame.clear()
    sources = references(page.deck, page.slide)
    if page.slide.get("basis"):
        sources.append(
            f"{page.slide['basis']}，{page.deck['organization']}，{page.deck['asOf']}"
        )
    sections = [("讲解", page.slide["notes"].split("\n")), ("资料来源", sources)]
    for index, (label, strings) in enumerate(sections):
        if not strings:
            continue
        if index:
            frame.add_paragraph()
            frame.add_paragraph()
        heading = frame.add_paragraph() if index else frame.paragraphs[0]
        run = heading.add_run()
        run.text = label
        typeface(run.font, 13, INK, True)
        for text in strings:
            p = frame.add_paragraph()
            bullet = OxmlElement("a:buChar")
            bullet.set("char", "–")
            p._p.get_or_add_pPr().append(bullet)
            run = p.add_run()
            run.text = text
            typeface(run.font, 12, GRAY if index else INK, False)


def shape(slide, e, modules):
    bounds = tuple(Pt(n) for n in (e.x, e.y, e.w, e.h))
    shapes = slide.shapes
    d = e.data
    if e.kind == "chart":
        obj = add_chart(slide, e, bounds)
    elif e.kind == "table":
        obj = add_table(slide, e, bounds, write)
    elif e.kind in ("ellipse", "rectangle"):
        kind = MSO_SHAPE.OVAL if e.kind == "ellipse" else MSO_SHAPE.RECTANGLE
        obj = shapes.add_shape(kind, *bounds)
        solid(obj.fill, d["color"])
        obj.line.fill.background()
    elif e.kind in ("rule", "arrow"):
        obj = shapes.add_connector(
            MSO_CONNECTOR.STRAIGHT, Pt(e.x), Pt(e.y), Pt(e.x + e.w), Pt(e.y)
        )
        arrow = e.kind == "arrow"
        obj.line.color.rgb = RGB(GRAY if arrow else d["color"])
        obj.line.width = Pt(1.5 if arrow else e.h)
        if arrow:
            obj.begin_connect(modules[-2], 3)
            obj.end_connect(modules[-1], 1)
            tip = OxmlElement("a:tailEnd")
            tip.set("type", "triangle")
            obj.line._get_or_add_ln().append(tip)
    elif e.kind == "column":
        n = len(d["labels"])
        for i, val in enumerate(d["labels"]):
            obj = shapes.add_textbox(
                Pt(e.x), Pt(e.y + i * e.h / n), Pt(e.w), Pt(e.h / n)
            )
            obj.name = e.name + str(i + 1)
            require(width(val, d["size"], d["bold"]) < e.w, f"Timeline too long: {val}")
            write(obj.text_frame, [[Run(val, d["size"], INK, d["bold"])]], 19, "left")
        return
    else:
        if e.kind == "text":
            obj = shapes.add_textbox(*bounds)
        else:
            kind = (
                MSO_SHAPE.ROUNDED_RECTANGLE
                if e.kind == "module"
                else MSO_SHAPE.RECTANGLE
            )
            obj = shapes.add_shape(kind, *bounds)
            obj.line.fill.background()
            if d["fill"]:
                solid(obj.fill, d["fill"])
            else:
                obj.fill.background()
            if e.kind == "module":
                obj.adjustments[0] = 0.055
                modules.append(obj)
            for line in d["rows"]:
                require(
                    sum(width(r.text, r.size, r.bold) for r in line) <= e.w - 10,
                    f"Shorten module {e.name}",
                )
        write(obj.text_frame, d["rows"], d["lead"], d["align"], field=e.name == "Folio")
    if e.kind in ("module", "phase", "rule", "arrow", "ellipse", "rectangle"):
        # Remove the theme's preset shadow and line reference.
        style = obj._element.find(qn("p:style"))
        if style is not None:
            obj._element.remove(style)
    obj.name = e.name


def theme_fonts(prs):
    # Both slide and notes masters resolve fonts through theme parts, including the Hans override.
    for part in prs.part.package.iter_parts():
        if not part.content_type.endswith(".theme+xml"):
            continue
        tree = part._element if isinstance(part, XmlPart) else ET.fromstring(part.blob)
        for tag in ("majorFont", "minorFont"):
            for scheme in tree.iter(qn("a:" + tag)):
                for field in scheme:
                    if field.tag == qn("a:latin"):
                        field.set("typeface", FONT)
                    elif field.tag == qn("a:ea") or field.get("script") == "Hans":
                        field.set("typeface", CJK)
        if not isinstance(part, XmlPart):
            part.blob = ET.tostring(
                tree, encoding="UTF-8", xml_declaration=True, standalone=True
            )


def build(pages, path):
    prs = Presentation()
    prs.slide_width, prs.slide_height = Pt(W), Pt(H)
    prs.core_properties.title = pages[0].deck["name"]
    prs.core_properties.author = pages[0].deck["organization"]
    prs.core_properties.last_modified_by = prs.core_properties.author
    # Discard the blank template's stale preview and machine-specific print job.
    package = prs.part.package
    for rel in list(package._rels.values()):
        if rel.reltype == RT.THUMBNAIL:
            package.drop_rel(rel.rId)
    for rel in list(prs.part.rels.values()):
        if rel.reltype == RT.PRINTER_SETTINGS:
            prs.part.drop_rel(rel.rId)
    for page in pages:
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        solid(slide.background.fill, getattr(page, "background", WHITE))
        if page.plate is not None:
            # Lock only the first (rearmost) picture. All business content stays above it.
            picture = slide.shapes.add_picture(str(page.plate), 0, 0, Pt(W), Pt(H))
            picture.name = page.plate.stem
            lock = picture._element.find(".//" + qn("a:picLocks"))
            for key in ("noSelect", "noMove", "noResize", "noRot", "noChangeAspect"):
                lock.set(key, "1")
        modules = []
        for element in page.items:
            shape(slide, element, modules)
        notes(slide, page)
    theme_fonts(prs)
    prs.save(path)
