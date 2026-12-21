"""Native charts, matching embedded worksheets, and borderless financial tables."""

from io import BytesIO
from math import ceil

import xlsxwriter
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import (
    XL_CHART_TYPE,
    XL_DATA_LABEL_POSITION,
    XL_LEGEND_POSITION,
    XL_MARKER_STYLE,
    XL_TICK_LABEL_POSITION,
    XL_TICK_MARK,
)
from pptx.enum.text import MSO_ANCHOR
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt

from fonts import CJK, FONT
from layout import INK, PALE, PAPER, RED, RULE, SERIES, SLATE, Run, width
from material import cite
from validate_deck import require, series_values

RGB = RGBColor.from_string
KINDS = {
    "bar": XL_CHART_TYPE.BAR_CLUSTERED,
    "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
    "line": XL_CHART_TYPE.LINE,
}


def solid(fill, color):
    fill.solid()
    fill.fore_color.rgb = RGB(color)


def typeface(font, size, color, bold, family=FONT):
    font.name, font.size, font.bold, font.color.rgb = family, Pt(size), bold, RGB(color)
    rpr = font._rPr
    ea = rpr.find(qn("a:ea"))
    if ea is None:
        ea = OxmlElement("a:ea")
        rpr.insert(rpr.index(rpr.find(qn("a:latin"))) + 1, ea)
    ea.set("typeface", CJK)
    rpr.set("lang", "en-US")
    rpr.set("altLang", "zh-CN")


def scale(spec):
    values = [v for series in spec["series"] for v in series_values(spec, series)]
    lo, hi = min(0, min(values)), max(0, max(values))
    if lo == 0 and hi <= 1 and "%" in spec["format"]:
        return 0, 1.1
    return lo * 1.15, hi * 1.18 or (0 if lo else 1)


def workbook(spec, source):
    # Match CategoryChartData's Sheet1 cell references, with a readable source outside the range.
    stream = BytesIO()
    with xlsxwriter.Workbook(
        stream,
        {"in_memory": True, "strings_to_urls": False, "strings_to_formulas": False},
    ) as book:
        sheet = book.add_worksheet("Sheet1")
        text = book.add_format({"font_name": CJK})
        head = book.add_format(
            {"font_name": CJK, "bold": True, "bg_color": "#" + PAPER}
        )
        number = book.add_format({"font_name": FONT, "num_format": spec["format"]})
        sheet.set_column(0, len(spec["series"]), 28)
        sheet.write_string(0, 0, "类别", head)
        sheet.write_column(1, 0, spec["categories"], text)
        for j, s in enumerate(spec["series"], 1):
            sheet.write_string(0, j, s["name"], head)
            sheet.write_column(1, j, series_values(spec, s), number)
        row = len(spec["categories"]) + 2
        sheet.write_string(row, 0, cite(source), text)
        sheet.write_string(row + 1, 0, source["detail"], text)
        sheet.freeze_panes(1, 1)
    return stream.getvalue()


def chart_color(spec, series, point):
    if len(spec["series"]) > 1:
        return SERIES[series]
    if "focusPoint" in spec:
        return spec["accent"] if point == spec["focusPoint"] else spec["peer"]
    values = spec["series"][series]["values"]
    return RED if point == values.index(max(values)) else SLATE


def add_chart(slide, item, bounds):
    spec = item.data["chart"]
    data = CategoryChartData(number_format=spec["format"])
    data.categories = spec["categories"]
    for s in spec["series"]:
        data.add_series(s["name"], series_values(spec, s), spec["format"])
    frame = slide.shapes.add_chart(KINDS[spec["kind"]], *bounds, data)
    chart = frame.chart
    chart.part.chart_workbook.update_from_xlsx_blob(workbook(spec, item.data["source"]))
    chart.has_title = False
    chart.has_legend = len(spec["series"]) > 1
    if chart.has_legend:
        typeface(chart.legend.font, 12, SLATE, True)
        chart.legend.position = XL_LEGEND_POSITION.TOP
        chart.legend.include_in_layout = True
    plot = chart.plots[0]
    is_line = spec["kind"] == "line"
    is_bar = spec["kind"] == "bar"
    if not is_line:
        plot.gap_width = spec.get("gap", 46 if is_bar else 52)
        plot.vary_by_categories = False
    for axis in (chart.category_axis, chart.value_axis):
        axis.has_major_gridlines = False
        axis.has_minor_gridlines = False
        axis.major_tick_mark = axis.minor_tick_mark = XL_TICK_MARK.NONE
        axis.format.line.fill.background()
        typeface(axis.tick_labels.font, 13, spec.get("axis", SLATE), False)
    chart.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
    chart.category_axis.reverse_order = is_bar
    if not is_bar:
        chart.category_axis.format.line.color.rgb = RGB(spec.get("axisLine", PALE))
        chart.category_axis.format.line.width = Pt(0.7)
    axis = chart.value_axis
    axis.minimum_scale, axis.maximum_scale = scale(spec)
    axis.tick_label_position = XL_TICK_LABEL_POSITION.NONE
    for i, series in enumerate(chart.series):
        if is_line:
            series.smooth = False
            series.format.line.color.rgb = RGB(SERIES[i])
            series.format.line.width = Pt(3.25 if i == 0 else 2.75)
            series.marker.style = XL_MARKER_STYLE.CIRCLE
            series.marker.size = 9
            solid(series.marker.format.fill, SERIES[i])
            series.marker.format.line.fill.background()
        else:
            for j, point in enumerate(series.points):
                solid(point.format.fill, chart_color(spec, i, j))
                point.format.line.fill.background()
    plot.has_data_labels = True
    labels = plot.data_labels
    labels.position = (
        XL_DATA_LABEL_POSITION.ABOVE if is_line else XL_DATA_LABEL_POSITION.OUTSIDE_END
    )
    labels.number_format = spec["format"]
    labels.number_format_is_linked = False
    labels.show_category_name = labels.show_series_name = labels.show_legend_key = False
    labels.show_value = True
    typeface(labels.font, 17 if is_line else 15, spec.get("labels", INK), True)
    # Suppress the chart-area frame and inherited effects in Office and LibreOffice.
    root = chart._chartSpace
    sp = root.find(qn("c:spPr"))
    if sp is None:
        sp = OxmlElement("c:spPr")
        root.insert(1 + root.index(root.find(qn("c:chart"))), sp)
    sp.clear()
    sp.append(OxmlElement("a:noFill"))
    ln = OxmlElement("a:ln")
    ln.append(OxmlElement("a:noFill"))
    sp.append(ln)
    sp.append(OxmlElement("a:effectLst"))
    return frame


def edges(cell, last, rule=RULE):
    props = cell._tc.get_or_add_tcPr()
    for edge in ("B", "T", "R", "L"):
        line = OxmlElement("a:ln" + edge)
        show = edge == "B" and not last
        line.set("w", str(int(Pt(0.6))) if show else "0")
        fill = OxmlElement("a:solidFill" if show else "a:noFill")
        if show:
            rgb = OxmlElement("a:srgbClr")
            rgb.set("val", rule)
            fill.append(rgb)
        line.append(fill)
        props.insert(0, line)


def cell_style(item, i, j):
    t, financial = item.data["table"], item.data["finance"]
    focus = t.get("focus") == j
    total = financial and i in t.get("totals", [len(t["rows"]) - 1])
    bg = PAPER if i == 0 and not focus else None
    color = (
        RED if (focus and not i) or (total and i == len(t["rows"]) - 1 and j) else INK
    )
    if "focusCell" in t:
        bg = None
        color = t["accent"] if (i, j) == t["focusCell"] else t["ink"]
    bold = not i or total or focus or (not financial and j == 0)
    return bg, color, bold, "right" if financial and j else "left"


def measure_tab(width):
    # Each budget line stays one native cell. A fixed stop aligns units and unit costs.
    return width * 0.44


def add_table(slide, item, bounds, write):
    t = item.data["table"]
    rows, widths = t["rows"], t["widths"]
    frame = slide.shapes.add_table(len(rows), len(widths), *bounds)
    table = frame.table
    table.first_row = table.horz_banding = table.vert_banding = False
    properties = table._tbl.tblPr
    for style in properties.findall(qn("a:tableStyleId")):
        properties.remove(style)
    for j, ratio in enumerate(widths):
        table.columns[j].width = Pt(ratio * item.w)
    for i, row in enumerate(rows):
        table.rows[i].height = Pt(item.h / len(rows))
        for j, val in enumerate(row):
            bg, color, bold, align = cell_style(item, i, j)
            cell = table.cell(i, j)
            cell.margin_top = cell.margin_bottom = Pt(2)
            padding = t.get("padding", 18 if t.get("focus") == j else 11)
            cell.margin_left = cell.margin_right = Pt(padding)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            # Explicit no-fill removes Office theming without hiding the optical support.
            if bg:
                solid(cell.fill, bg)
            else:
                cell.fill.background()
            edges(cell, i + 1 == len(rows), t.get("rule", RULE))
            size = item.data["size"]
            require(
                width(val, size, bold) <= widths[j] * item.w - 2 * padding
                and item.h / len(rows) >= ceil(size * 1.5) + 4,
                f"Table cell too small: {val}",
            )
            write(cell.text_frame, [[Run(val, size, color, bold)]], size * 1.3, align)
            if "\t" in val:
                require(
                    item.data["finance"] and j == 0 and val.count("\t") == 1,
                    "One tab is allowed in the first budget column",
                )
                label, units = val.split("\t")
                stop = measure_tab(widths[j] * item.w)
                require(
                    width(label, size, bold) < stop - 5
                    and stop + width(units, size, bold)
                    <= widths[j] * item.w - 2 * padding,
                    f"Budget line does not fit: {val}",
                )
                tabs = OxmlElement("a:tabLst")
                tab = OxmlElement("a:tab")
                tab.set("pos", str(int(Pt(stop))))
                tab.set("algn", "l")
                tabs.append(tab)
                props = cell.text_frame.paragraphs[0]._p.get_or_add_pPr()
                props.insert(props.index(props.find(qn("a:defRPr"))), tabs)
    return frame
