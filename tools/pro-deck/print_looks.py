"""Flat process colors and measured display faces for the editable monthly report."""

from dataclasses import dataclass

from fonts import DISPLAY_FACE, LIGHT_FACE, SERIF_FACE, metrics


@dataclass(frozen=True)
class PrintLook:
    ink: str
    hot: str
    paper: str
    stone: str
    reverse: str
    flare: str
    slate: str
    dim: str
    track: str
    shade: str
    counter: str
    neutral: str
    pale: str
    muted: str
    face: str
    bold: bool

    def ground(self, page):
        if page in (1, 4, 8):
            return self.ink
        if page in (2, 7):
            return self.hot
        return self.stone if page == 5 else self.paper

    def focus(self, page):
        if page in (1, 4, 8):
            return self.flare
        return self.reverse if page in (2, 7) else self.hot

    def text(self, page):
        if page in (1, 4, 8):
            return self.reverse
        return self.counter if page in (2, 7) else self.ink

    def tier_color(self, i, leader):
        if i == leader:
            return self.hot
        return self.pale if i == (1 if leader == 2 else 2) else self.neutral


LOOKS = {
    "signal": PrintLook(
        ink="0C1B33",
        hot="DF3418",
        paper="F7F5F0",
        stone="EFECE6",
        reverse="FFF8F2",
        flare="FF4D2E",
        slate="637994",
        dim="BCCCE1",
        track="475E79",
        shade="A42410",
        counter="0C1B33",
        neutral="A7B7CB",
        pale="DAE1E8",
        muted="48586E",
        face=LIGHT_FACE,
        bold=False,
    ),
    "ledger": PrintLook(
        ink="231814",
        hot="B8261C",
        paper="F6F1E7",
        stone="EDE4D5",
        reverse="FFF8EC",
        flare="FF7252",
        slate="987869",
        dim="D7BEAE",
        track="76594A",
        shade="76160D",
        counter="FFD1B1",
        neutral="CDAE92",
        pale="E8D9C5",
        muted="614638",
        face=SERIF_FACE,
        bold=True,
    ),
    "marine": PrintLook(
        ink="07173D",
        hot="1745E5",
        paper="F4F7FB",
        stone="DFEBFC",
        reverse="F4F7FB",
        flare="93C5FD",
        slate="365BC1",
        dim="B4D4FF",
        track="325392",
        shade="0B299A",
        counter="93C5FD",
        neutral="93C5FD",
        pale="C3DEFF",
        muted="304D78",
        face=DISPLAY_FACE,
        bold=True,
    ),
}


def measure(text, family, bold):
    font = metrics(family, bold, 500)
    return (
        font.getlength(text) / 500
        if font
        else sum(0.91 if c == "%" else 0.57 for c in text)
    )
