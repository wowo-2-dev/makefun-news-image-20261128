#!/usr/bin/env python3
"""The World in One Day -- Saturday 28 November 2026.

A program that draws one 1024x1024 newspaper-style image summing up the
world news of Saturday 28 November 2026, using only the Python standard
library. No network, no fonts on disk, no randomness: two runs write the
same bytes. The picture is painted pixel by pixel with a tiny 3x5 bitmap
font drawn from the glyph table below, over a coarse world map, a UTC
timeline, and thirty-nine dated stories in ten regions.
"""

import hashlib
import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024

PAPER = (247, 243, 232)
INK = (26, 26, 26)
GREY = (74, 74, 74)
NAVY = (20, 33, 61)
NAVY2 = (30, 58, 95)
RED = (185, 28, 28)
ORANGE = (214, 110, 30)
GREEN_BG = (227, 240, 218)
GREEN_INK = (30, 70, 32)
GREEN = (46, 125, 50)
SKY = (232, 237, 243)
LAND = (74, 107, 138)
WHITE = (247, 243, 232)
GOLD = (176, 141, 44)

# A 3-wide by 5-tall bitmap font. Each value holds 15 bits, row by row from
# the top, three bits per row, most significant bit first (bit 14 is the
# top-left pixel, bit 0 the bottom-right). A set bit paints a pixel.
GLYPHS = {
    "A": 0b010101111101101, "B": 0b110101110101110,
    "C": 0b011100100100011, "D": 0b110101101101110,
    "E": 0b111100110100111, "F": 0b111100110100100,
    "G": 0b011100101101011, "H": 0b101101111101101,
    "I": 0b111010010010111, "J": 0b001001001101010,
    "K": 0b101101110101101, "L": 0b100100100100111,
    "M": 0b101111111101101, "N": 0b101111101101101,
    "O": 0b010101101101010, "P": 0b110101110100100,
    "Q": 0b010101101010001, "R": 0b110101110101101,
    "S": 0b011100010001110, "T": 0b111010010010010,
    "U": 0b101101101101111, "V": 0b101101101101010,
    "W": 0b101101111111101, "X": 0b101101010101101,
    "Y": 0b101101010010010, "Z": 0b111001010100111,
    "0": 0b111101101101111, "1": 0b010110010010111,
    "2": 0b111001111100111, "3": 0b111001011001111,
    "4": 0b101101111001001, "5": 0b111100111001111,
    "6": 0b011100111101011, "7": 0b111001010010010,
    "8": 0b011101011101011, "9": 0b011101011001110,
    " ": 0b000000000000000, ".": 0b000000000000010,
    ",": 0b000000000010100, ":": 0b000010000010000,
    ";": 0b000010000010100, "'": 0b010010000000000,
    '"': 0b101101000000000, "(": 0b001010010010001,
    ")": 0b100010010010100, "/": 0b001001010100100,
    "%": 0b101001010100101, "+": 0b000010111010000,
    "-": 0b000000111000000, "?": 0b111001011000010,
    "!": 0b010010010000010, "$": 0b010111010111010,
    "=": 0b000111000111000, "*": 0b000101111101000,
    "|": 0b010010010010010,
}


class Sheet:
    """An RGB canvas painted with rectangles, discs, lines and bitmap text."""

    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bg[0] for _ in range(w * h * 3))
        for i in range(w * h):
            self.px[i * 3] = bg[0]
            self.px[i * 3 + 1] = bg[1]
            self.px[i * 3 + 2] = bg[2]

    def dot(self, x, y, rgb):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = rgb[0]
            self.px[i + 1] = rgb[1]
            self.px[i + 2] = rgb[2]

    def rect(self, x, y, w, h, rgb):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.px[i] = rgb[0]
                self.px[i + 1] = rgb[1]
                self.px[i + 2] = rgb[2]

    def frame(self, x, y, w, h, rgb, t=2):
        self.rect(x, y, w, t, rgb)
        self.rect(x, y + h - t, w, t, rgb)
        self.rect(x, y, t, h, rgb)
        self.rect(x + w - t, y, t, h, rgb)

    def disc(self, cx, cy, r, rgb):
        for dy in range(-r, r + 1):
            dx = int((r * r - dy * dy) ** 0.5)
            for xx in range(cx - dx, cx + dx + 1):
                self.dot(xx, cy + dy, rgb)

    def line(self, x0, y0, x1, y1, rgb):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        while True:
            self.dot(x, y, rgb)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def glyph(self, x, y, ch, scale, rgb):
        bits = GLYPHS.get(ch)
        if bits is None:
            bits = GLYPHS["?"]
        for r in range(5):
            for c in range(3):
                if bits >> (14 - (r * 3 + c)) & 1:
                    self.rect(x + c * scale, y + r * scale, scale, scale, rgb)

    def text(self, x, y, s, scale, rgb):
        # The font holds capitals only, so every string is set in caps.
        s = s.upper()
        cx = x
        for ch in s:
            self.glyph(cx, y, ch, scale, rgb)
            cx += 4 * scale
        return cx

    def text_w(self, s, scale):
        return max(0, len(s) * 4 * scale - scale)

    def wrap(self, s, max_chars):
        """Greedy word wrap to lines of at most max_chars characters."""
        words = s.split(" ")
        lines = []
        cur = ""
        for word in words:
            if not cur:
                cur = word
            elif len(cur) + 1 + len(word) <= max_chars:
                cur += " " + word
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        return lines


def encode_png(sheet):
    """Encode the sheet as a PNG (colour type 2, filter 0, zlib level 9)."""
    raw = bytearray()
    stride = sheet.w * 3
    for y in range(sheet.h):
        raw.append(0)
        raw += sheet.px[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        return out + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", sheet.w, sheet.h, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", comp)
        + chunk(b"IEND", b"")
    )

# --- World map ---------------------------------------------------------------
# Land is a set of horizontal spans per row: MAP_SPANS[row] holds
# (first_col, last_col) pairs on a 96-column by 34-row grid. Row 0 is the
# far north, row 33 the far south; column 0 is the far west.
MAP_SPANS = {
    2: [(29, 33)],
    3: [(8, 24), (56, 88)],
    4: [(7, 26), (28, 32), (44, 50), (54, 90)],
    5: [(6, 26), (42, 43), (44, 52), (54, 90)],
    6: [(6, 25), (45, 52), (55, 89)],
    7: [(7, 24), (46, 52), (56, 62), (63, 88)],
    8: [(8, 23), (45, 58), (59, 63), (66, 70), (72, 84)],
    9: [(9, 23), (44, 58), (59, 63), (66, 70), (74, 80)],
    10: [(10, 23), (44, 57), (59, 63), (67, 69), (74, 79), (83, 84)],
    11: [(11, 22), (44, 59), (59, 62), (67, 68), (74, 78), (84, 84)],
    12: [(15, 20), (45, 60), (74, 82)],
    13: [(17, 21), (45, 59), (75, 84)],
    14: [(19, 22), (46, 58), (76, 83)],
    15: [(22, 29), (46, 57)],
    16: [(22, 30), (47, 56)],
    17: [(23, 30), (47, 56)],
    18: [(23, 30), (48, 54)],
    19: [(23, 30), (48, 53)],
    20: [(23, 29), (48, 52)],
    21: [(25, 29), (48, 51)],
    22: [(25, 28)],
    23: [(26, 28), (80, 88)],
    24: [(26, 28), (79, 89)],
    25: [(26, 27), (79, 89)],
    26: [(26, 27), (80, 88)],
    27: [(27, 27), (81, 88)],
    28: [(82, 86)],
    29: [(92, 93)],
    30: [(92, 93)],
    31: [(92, 92)],
}

# Numbered pins on the map: (grid_col, grid_row, number, label).
MAP_PINS = [
    (68, 8, "1", "KUNAR"),
    (84, 10, "2", "TAIPEI"),
    (77, 12, "3", "MOE BYE"),
    (61, 10, "4", "RIYADH"),
    (55, 5, "5", "KYIV"),
    (50, 4, "6", "BERLIN"),
    (56, 17, "7", "MOMBASA"),
    (20, 7, "8", "NEW YORK"),
    (23, 20, "9", "VRAEM"),
    (87, 26, "10", "MELBOURNE"),
]

# --- The day's stories --------------------------------------------------------
# (region, place, headline, detail). Every headline and detail was checked
# against live reports dated Saturday 28 November 2026. Headlines stay
# under 60 characters, details under 62, so each fits one line at scale 2
# in a 500-pixel column; the renderer wraps anything longer.
REGIONS = [
    ("1 SOUTH ASIA", [
        ("KUNAR, AFGHANISTAN",
         "School blast kills 10, wounds 110",
         "Mining depot in Asadabad; most hurt are children."),
        ("BHOPAL, INDIA",
         "India beat China 3-1 to win hockey crown",
         "Record fourth Asian Champions Trophy, sealed Saturday."),
        ("NEW DELHI, INDIA",
         "Cabinet clears Rs 11,000-crore plan",
         "Incentives of 8-13% on sales for construction gear makers."),
    ]),
    ("2 EAST ASIA", [
        ("TAIPEI, TAIWAN",
         "KMT holds Taipei as Taiwan votes",
         "Chiang Wan-an re-elected with 53.7%; DPP doubles seats."),
        ("TAIWAN",
         "Voters back nuclear power in referendum",
         "7.43m yes, 4.56m no; turnout 62.8% ends nuclear-free rule."),
        ("TAIWAN STRAIT",
         "China sends 33 warplanes, 8 warships",
         "Military pressure around the island on election day."),
        ("BEIJING, CHINA",
         "Budget down jackets outsell premium",
         "Jackets under 500 yuan sell briskly as shoppers go cheap."),
    ]),
    ("3 SOUTHEAST ASIA", [
        ("MOE BYE, MYANMAR",
         "Wedding airstrike kills 21, 5 children",
         "40+ wounded at a venue for two displaced people."),
        ("MRAUK-U, MYANMAR",
         "Evening strike on town kills 10+",
         "Homes hit in Rakhine at 8pm local; third strike today."),
        ("HANOI, VIETNAM",
         "CPTPP opens talks with 3 newcomers",
         "Indonesia, the Philippines and the UAE invited to join bloc."),
        ("JAKARTA, INDONESIA",
         "Nvidia halts AI server shipments",
         "Dell and Super Micro told to stop under US export rules."),
    ]),
    ("4 MIDDLE EAST", [
        ("RIYADH, SAUDI ARABIA",
         "Saudi downs Houthi missile at capital",
         "Third weapon type fired at the kingdom in 72 hours."),
        ("GAZA CITY, GAZA",
         "MSF says two staff killed in strike",
         "Medical charity says its Gaza staff toll reaches 17."),
        ("JERUSALEM, ISRAEL",
         "Netanyahu offers rival first turn as PM",
         "Unity-government offer to Eisenkot as his grip weakens."),
        ("GULF OF OMAN",
         "US fires on ship in Iran blockade row",
         "Palau-flagged Pacific Archer disabled; Iran vows to respond."),
    ]),
    ("5 EUROPE", [
        ("KYIV, UKRAINE",
         "Russia claims 1,246 drones downed",
         "Record claim, unverified; Kyiv says Russia launched 162."),
        ("KYIV, UKRAINE",
         "Ukraine offers Black Sea ceasefire",
         "Kyiv proposes a pause so grain can flow; Moscow silent."),
        ("BERLIN, GERMANY",
         "Bundestag passes record EUR 556bn budget",
         "Approved 317-260 for 2027, with EUR 210.4bn new borrowing."),
        ("MADRID, SPAIN",
         "Spain votes Sunday in snap election",
         "Final polls put the conservative PP ahead of Socialists."),
        ("PARIS, FRANCE",
         "INSEE confirms France in recession",
         "Q3 GDP down 0.2%, the second straight quarterly fall."),
    ]),
    ("6 AFRICA", [
        ("MOMBASA, KENYA",
         "Cult leader guilty over 123 deaths",
         "Mackenzie told followers to fast to death in Shakahola."),
        ("JUBA, SOUTH SUDAN",
         "Voter sign-up closes for first polls",
         "3,161 centres shut; voting due 11 February 2027."),
        ("KORDOFAN, SUDAN",
         "383,000 displaced in Kordofan",
         "Fighting drives a new wave of displacement, monitors say."),
        ("UGANDA",
         "Africa's first mRNA Ebola trial begins",
         "Uganda starts the continent's first trial of the vaccine."),
    ]),
    ("7 NORTH AMERICA", [
        ("NEW YORK, USA",
         "Black Friday online spend hits $13.1bn",
         "Up 11% on last year, Adobe says; toys and AI gadgets lead."),
        ("WASHINGTON, USA",
         "Trump-backed token falls about 50%",
         "World Liberty token loses half its value overnight."),
        ("IOWA, USA",
         "Blast water tests show no lead in water",
         "EPA: first samples after Army blast are clean."),
    ]),
    ("8 SOUTH AMERICA", [
        ("VRAEM, PERU",
         "Air Force helicopter crash kills 8",
         "Pilot Enzo Espinoza Roque is the sole survivor."),
        ("PERU AND ECUADOR",
         "El Nino floods hit Peru and Ecuador",
         "Floods linked to El Nino strike both countries Saturday."),
        ("SAO PAULO, BRAZIL",
         "Recruiters lured Brazilians to war",
         "Men say their pay was stolen after being recruited."),
        ("BRASILIA, BRAZIL",
         "Brazil names new finance minister",
         "New finance minister named in Brasilia on Saturday."),
    ]),
    ("9 OCEANIA", [
        ("MELBOURNE, AUSTRALIA",
         "Coalition wins Victoria landslide",
         "Ends 12 years of Labor rule; ABC calls it after 7.30pm."),
        ("MELBOURNE, AUSTRALIA",
         "Jess Wilson, 36, to be premier",
         "First woman elected premier of the state; youngest too."),
        ("MELBOURNE, AUSTRALIA",
         "Premier Carroll loses his seat",
         "Niddrie falls after 50 years in Labor hands."),
        ("VICTORIA, AUSTRALIA",
         "One Nation takes 21% of vote",
         "Anti-immigration surge; preferences limit its seat wins."),
    ]),
    ("10 MARKETS, SPORT AND CULTURE", [
        ("MARKETS",
         "Stocks rally; gold hits $3,668.50",
         "US stocks up 1.6%, Nasdaq up 2.3%; Brent down 4%."),
        ("MANCHESTER, ENGLAND",
         "Brentford thrash Man Utd 4-0",
         "Callum Wilson scores twice; Pochettino home debut sours."),
        ("LONDON, ENGLAND",
         "Princess Kate's cancer film airs",
         "Film follows her climbs and her fight with cancer."),
        ("CHINA",
         "Saudi action film '7 Dogs' opens",
         "The kingdom's biggest-budget action movie hits cinemas."),
    ]),
]

# --- The day in UTC -----------------------------------------------------------
# (hour of day, clock label, short label). Hours come from the reports:
# Kunar 10:00 local (AFT, UTC+4:30); Taiwan polls close 16:00 local
# (CST, UTC+8); ABC call 19:30 AEDT (UTC+11); Carroll concedes before
# 20:30 AEDT; Mrauk-U 20:00 local (MMT, UTC+6:30); AFP wedding toll
# published 13:43 UTC; Reuters schedule 22:00 GMT.
TIMELINE = [
    (0.5, "NIGHT DRONES"),
    (5.5, "05:30 KUNAR"),
    (8.0, "08:00 TAIWAN"),
    (8.5, "08:30 VICTORIA"),
    (13.5, "13:30 MRAUK-U"),
    (22.0, "22:00 BLACK FRI"),
]

# --- Layout -------------------------------------------------------------------

def draw_masthead(s):
    s.rect(0, 0, W, 64, NAVY)
    s.text(16, 8, "THE WORLD IN ONE DAY", 5, WHITE)
    date = "SATURDAY 28 NOVEMBER 2026"
    s.text(W - 16 - s.text_w(date, 3), 10, date, 3, WHITE)
    s.text(16, 42, "39 STORIES | 10 REGIONS | ALL DATED SAT 28 NOV 2026", 2, WHITE)
    right = "ONE IMAGE - ONE DAY"
    s.text(W - 16 - s.text_w(right, 2), 42, right, 2, GOLD)


def draw_datecheck(s):
    s.rect(0, 64, W, 24, GREEN_BG)
    # A hand-drawn tick.
    s.line(22, 78, 28, 84, GREEN)
    s.line(23, 78, 29, 84, GREEN)
    s.line(28, 84, 40, 70, GREEN)
    s.line(29, 84, 41, 70, GREEN)
    s.text(48, 72,
           "DATE CHECK: EVERY STORY BELOW HAPPENED ON, OR WAS FIRST REPORTED ON, "
           "SATURDAY 28 NOVEMBER 2026",
           2, GREEN_INK)


def draw_hero(s):
    s.text(16, 98, "LEAD STORY", 2, RED)
    head = s.wrap("BLAST BESIDE SCHOOL KILLS 10, WOUNDS 110", 29)
    y = 116
    for line in head:
        s.text(16, y, line, 3, INK)
        y += 18
    facts = [
        "KUNAR, AFGHANISTAN - ASADABAD",
        "Mining depot blast, 10:00 local",
        "Most of the 110 hurt are children",
        "Officials blame depot negligence",
    ]
    y = 158
    for fact in facts:
        s.text(16, y, fact, 2, GREY)
        y += 12
    s.text(16, 222, "ALSO: TAIWAN VOTES - VICTORIA LANDSLIDE", 2, RED)
    # Pictogram: a school under a blast star.
    cx, cy = 440, 122
    for k in range(8):
        ang = k * 3.14159265 / 4.0
        x1 = int(cx + 10 * math.cos(ang))
        y1 = int(cy + 10 * math.sin(ang))
        x2 = int(cx + 20 * math.cos(ang))
        y2 = int(cy + 20 * math.sin(ang))
        s.line(x1, y1, x2, y2, ORANGE)
    s.disc(cx, cy, 6, RED)
    s.line(400, 150, 440, 132, RED)
    s.line(440, 132, 480, 150, RED)
    s.rect(404, 150, 72, 44, NAVY2)
    s.rect(412, 158, 10, 10, GOLD)
    s.rect(458, 158, 10, 10, GOLD)
    s.rect(434, 172, 12, 22, PAPER)


def draw_map(s):
    s.text(516, 98, "WHERE IT HAPPENED", 2, INK)
    ox, oy = 516, 114
    cw, ch = 5, 4
    for row, spans in MAP_SPANS.items():
        for a, b in spans:
            s.rect(ox + a * cw, oy + row * ch, (b - a + 1) * cw, ch, LAND)
    for col, row, num, _label in MAP_PINS:
        px = ox + col * cw
        py = oy + row * ch
        w = 11 if len(num) == 1 else 15
        s.rect(px - w // 2, py - 5, w, 11, RED)
        s.text(px - s.text_w(num, 1) // 2, py - 2, num, 1, WHITE)


def draw_timeline(s):
    s.text(16, 258, "THE DAY IN UTC", 2, INK)
    for h in (0, 6, 12, 18, 24):
        x = 16 + int(h / 24.0 * 992)
        s.text(x - 8, 274, "%02d" % h, 2, GREY)
    s.rect(16, 288, 992, 2, GREY)
    for i, (hour, label) in enumerate(TIMELINE):
        x = 16 + int(hour / 24.0 * 992)
        s.disc(x, 289, 5, RED)
        row_y = 300 if i % 2 == 0 else 314
        lx = x
        if i == len(TIMELINE) - 1:
            lx = 1008 - s.text_w(label, 2)
        s.text(lx, row_y, label, 2, INK)


def draw_stories(s):
    left = REGIONS[:5]
    right = REGIONS[5:]
    ends = []
    for x0, groups in ((8, left), (520, right)):
        y = 330
        for name, stories in groups:
            s.rect(x0, y, 496, 18, NAVY)
            s.text(x0 + 8, y + 4, name, 2, WHITE)
            y += 18
            for place, head, detail in stories:
                line = place + " - " + head
                for part in s.wrap(line, 60):
                    s.text(x0 + 8, y, part, 2, INK)
                    y += 11
                for part in s.wrap(detail, 60):
                    s.text(x0 + 8, y, part, 2, GREY)
                    y += 11
                y += 3
            y += 6
        ends.append(y)
        print("column at x=%d ends at y=%d" % (x0, y), file=sys.stderr)
    s.rect(512, 330, 2, 658, GREY)
    return ends


def draw_footer(s):
    s.rect(0, 990, W, 34, NAVY)
    s.text(16, 1002,
           "SOURCES: AP - REUTERS - BBC - AFP - AL JAZEERA - ABC - CNA - ALL TIMES UTC",
           2, WHITE)
    tail = "SAT 28 NOV 2026"
    s.text(W - 16 - s.text_w(tail, 2), 1002, tail, 2, GOLD)


def build():
    s = Sheet(W, H, PAPER)
    draw_masthead(s)
    draw_datecheck(s)
    draw_hero(s)
    draw_map(s)
    draw_timeline(s)
    draw_stories(s)
    draw_footer(s)
    return s


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = encode_png(build())
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes, sha256 %s)"
          % (path, len(data), hashlib.sha256(data).hexdigest()))


if __name__ == "__main__":
    main()
