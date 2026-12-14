"""The board's circuit as data: every part (symbol, footprint, value, MPN, LCSC part) and every net.

Read by make_pcb.py, which writes the KiCad schematic and PCB from it, so the two always agree.
The pin map must match docs/pages/hardware.md and firmware/Darko_MP3_Firmware_Source/config.h; make_pcb.py checks the GPIO list against
config.h. Pins are given by number (= footprint pad number); make_pcb.py checks each one exists in the
symbol and prints its name, and software/tools/make_pcb.py --pins lists them per part.

Placement: big parts come from board_layout.py; small parts are given relative to the part they serve.
Coordinates are board millimetres, origin bottom-left, +y up (as in board_layout.py).
"""

from dataclasses import dataclass, field

import board_layout as L


@dataclass
class Part:
    ref: str
    symbol: str  # KiCad library symbol "Lib:Name"
    footprint: str  # KiCad footprint "Lib:Name"
    value: str
    mpn: str = ""
    lcsc: str = ""  # JLCPCB/LCSC part number for assembly (C...)
    x: float = 0.0  # centre, board mm
    y: float = 0.0
    rot: float = 0.0  # degrees, counter-clockwise
    side: str = "top"
    fit: bool = True  # False: on the BOM as do-not-fit
    pins: dict = field(default_factory=dict)  # pad number -> net


PARTS = {}


def part(ref, symbol, footprint, value, x, y, rot=0.0, mpn="", lcsc="", **pins):
    """pins: pad=net, with pads given as p1, pA6 ... (prefix 'p' so numbers are valid keyword names)."""
    p = Part(ref, symbol, footprint, value, mpn, lcsc, x, y, rot)
    p.pins = {k[1:]: v for k, v in pins.items()}
    PARTS[ref] = p
    return p


def R(ref, value, a, b, x, y, rot=0.0, size="0603"):
    fp = {"0402": "Resistor_SMD:R_0402_1005Metric", "0603": "Resistor_SMD:R_0603_1608Metric"}[size]
    return part(ref, "Device:R", fp, value, x, y, rot, p1=a, p2=b)


def C(ref, value, a, b, x, y, rot=0.0, size="0402"):
    fp = {
        "0402": "Capacitor_SMD:C_0402_1005Metric",
        "0603": "Capacitor_SMD:C_0603_1608Metric",
        "0805": "Capacitor_SMD:C_0805_2012Metric",
    }[size]
    return part(ref, "Device:C", fp, value, x, y, rot, p1=a, p2=b)


# ---- Nets ----------------------------------------------------------------------------------------
GND, VBUS, V3 = "GND", "VBUS", "+3V3"
I2S_BCLK, I2S_LRC, I2S_DOUT = "I2S_BCLK", "I2S_LRC", "I2S_DOUT"
SD_CS, SD_MOSI, SD_SCK, SD_MISO = "SD_CS", "SD_MOSI", "SD_SCK", "SD_MISO"

# Button ports (port, connector, switch GPIO, LED GPIO): docs/pages/hardware.md, firmware/Darko_MP3_Firmware_Source/config.h
PORTS = [
    (1, "J7", 7, 15),
    (2, "J8", 16, 17),
    (3, "J9", 18, 8),
    (4, "J10", 9, 14),
    (5, "J11", 21, 47),
    (6, "J12", 39, 40),
    (7, "J13", 41, 42),
    (8, "J14", 1, 2),
    (9, "J15", 38, 48),
    (10, "J16", 44, 43),
]

# ESP32-S3-WROOM-1 module pin -> GPIO (datasheet pin layout)
WROOM_GPIO = {
    4: 4, 5: 5, 6: 6, 7: 7, 8: 15, 9: 16, 10: 17, 11: 18, 12: 8, 13: 19, 14: 20, 15: 3, 16: 46, 17: 9,
    18: 10, 19: 11, 20: 12, 21: 13, 22: 14, 23: 21, 24: 47, 25: 48, 26: 45, 27: 0, 28: 35, 29: 36, 30: 37,
    31: 38, 32: 39, 33: 40, 34: 41, 35: 42, 36: 44, 37: 43, 38: 2, 39: 1,
}  # fmt: skip
GPIO_NET = {
    4: I2S_BCLK, 5: I2S_LRC, 6: I2S_DOUT, 10: SD_CS, 11: SD_MOSI, 12: SD_SCK, 13: SD_MISO,
    0: "BOOT", 46: "STATUS", 19: "USB_DN", 20: "USB_DP",
}  # fmt: skip
for _port, _j, _sw, _led in PORTS:
    GPIO_NET[_sw] = f"BTN{_port}"
    GPIO_NET[_led] = f"LED{_port}"


def _u1_pins():
    pins = {"p1": GND, "p40": GND, "p41": GND, "p2": V3, "p3": "EN"}
    for pin, gpio in WROOM_GPIO.items():
        pins[f"p{pin}"] = GPIO_NET.get(gpio, "")
    return pins


# ---- Parts ----------------------------------------------------------------------------------------
u1 = L.U1
U1X, U1Y = (u1.x0 + u1.x1) / 2, (u1.y0 + L.HEIGHT) / 2  # whole module incl. antenna, 18 x 25.5
part(
    "U1", "RF_Module:ESP32-S3-WROOM-1", "RF_Module:ESP32-S3-WROOM-1", "ESP32-S3-WROOM-1-N8", U1X, U1Y, 0,
    mpn="ESP32-S3-WROOM-1-N8", **_u1_pins(),
)  # fmt: skip
# Module power and reset, just below the module
C("C3", "22u", V3, GND, U1X - 6.0, u1.y0 - 2.0, 0, "0805")
C("C4", "100n", V3, GND, U1X - 2.5, u1.y0 - 1.6, 0)
R("R3", "10k", V3, "EN", U1X + 2.5, u1.y0 - 1.6, 0)
C("C5", "1u", "EN", GND, U1X + 6.0, u1.y0 - 1.6, 0, "0603")

# USB-C power and data (J1, left edge)
j1 = next(c for c in L.CONNECTORS if c.ref == "J1")
part(
    "J1", "Connector:USB_C_Receptacle_USB2.0_16P",
    "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", "USB4105-GF-A", 0, j1.center, -90,
    mpn="USB4105-GF-A",
    pA1=GND, pA12=GND, pB1=GND, pB12=GND, pA4=VBUS, pA9=VBUS, pB4=VBUS, pB9=VBUS, pA5="CC1", pB5="CC2",
    pA6="USB_DP", pB6="USB_DP", pA7="USB_DN", pB7="USB_DN", pA8="", pB8="", pSH=GND,
)  # fmt: skip
u4 = next(p for p in L.OTHER_PARTS if p.ref == "U4")
part(
    "U4", "Power_Protection:USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", "USBLC6-2SC6",
    (u4.x0 + u4.x1) / 2, (u4.y0 + u4.y1) / 2, 90, mpn="USBLC6-2SC6",
    p1="USB_DP", p6="USB_DP", p3="USB_DN", p4="USB_DN", p2=GND, p5=VBUS,
)  # fmt: skip
R("R1", "5.1k", "CC1", GND, 11.0, j1.center - 1.0, 90)
R("R2", "5.1k", "CC2", GND, 12.7, j1.center - 1.0, 90)
C("C1", "10u", VBUS, GND, 15.2, j1.center - 2.0, 90, "0805")

# 3.3 V LDO
u3 = next(p for p in L.OTHER_PARTS if p.ref == "U3")
part(
    "U3", "Regulator_Linear:AP2112K-3.3", "Package_TO_SOT_SMD:SOT-23-5", "AP2112K-3.3",
    (u3.x0 + u3.x1) / 2, (u3.y0 + u3.y1) / 2, 90, mpn="AP2112K-3.3TRG1",
    p1=VBUS, p2=GND, p3=VBUS, p4="", p5=V3,
)  # fmt: skip
C("C2", "10u", V3, GND, 15.2, (u3.y0 + u3.y1) / 2 - 1.5, 90, "0805")

# microSD (J2, left edge)
j2 = next(c for c in L.CONNECTORS if c.ref == "J2")
part(
    "J2", "Connector:Micro_SD_Card_Det1", "Connector_Card:microSD_HC_Molex_104031-0811", "104031-0811",
    7.0, j2.center, 90, mpn="1040310811",
    p1="SD_DAT2", p2=SD_CS, p3=SD_MOSI, p4=V3, p5=SD_SCK, p6=GND, p7=SD_MISO, p8="SD_DAT1", p9="", p10="", pSH=GND,
)  # fmt: skip
for _k, (_ref, _net) in enumerate(
    [("R4", SD_MOSI), ("R5", SD_MISO), ("R6", "SD_DAT1"), ("R7", "SD_DAT2"), ("R8", SD_CS)]
):
    R(_ref, "10k", _net, V3, 3.4 + 1.6 * _k, j2.center - 10.0, 90)
C("C8", "10u", V3, GND, 12.2, j2.center - 10.0, 90, "0805")
C("C9", "100n", V3, GND, 14.2, j2.center - 10.0, 90)

# Status LEDs, BOOT and RESET (the lid row)
part("D1", "Device:LED", "LED_SMD:LED_0603_1608Metric", "red", L.FEATURE_X[0], L.FEATURE_Y, 0,
     mpn="0603 red", p1=GND, p2="PWR_LED")  # fmt: skip
R("R10", "1k", V3, "PWR_LED", L.FEATURE_X[0] - 3.0, L.FEATURE_Y, 0)
part("D2", "Device:LED", "LED_SMD:LED_0603_1608Metric", "green", L.FEATURE_X[1], L.FEATURE_Y, 0,
     mpn="0603 green", p1=GND, p2="STATUS_LED")  # fmt: skip
R("R35", "1k", "STATUS", "STATUS_LED", L.FEATURE_X[1] - 3.0, L.FEATURE_Y, 0)
SW_FP = "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A"
part("SW2", "Switch:SW_Push", SW_FP, "BOOT", L.FEATURE_X[2], L.FEATURE_Y, 0, mpn="TS-1187A-B-A-B",
     p1="BOOT", p2=GND)  # fmt: skip
part("SW3", "Switch:SW_Push", SW_FP, "RESET", L.FEATURE_X[3], L.FEATURE_Y, 0, mpn="TS-1187A-B-A-B",
     p1="EN", p2=GND)  # fmt: skip

# Audio: PCM5102A DAC (U6) behind J5/J6
u6 = next(p for p in L.OTHER_PARTS if p.ref == "U6")
U6X, U6Y = (u6.x0 + u6.x1) / 2, (u6.y0 + u6.y1) / 2
part(
    "U6", "Audio:PCM5102", "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", "PCM5102APWR", U6X, U6Y, -90,
    mpn="PCM5102APWR",
    p1=V3, p2="CAPP", p3=GND, p4="CAPM", p5="VNEG", p6="DAC_L", p7="DAC_R", p8="AVDD", p9=GND, p10=GND,
    p11=GND, p12=GND, p13=I2S_BCLK, p14=I2S_DOUT, p15=I2S_LRC, p16=GND, p17="XSMT", p18="LDOO", p19=GND, p20=V3,
)  # fmt: skip
# Rotated -90: pins 1-10 along the top (right to left: CPVDD .. OUTL, OUTR, AVDD .. DEMP), 11-20 along the bottom
_T, _B, _S = U6Y + 5.5, U6Y - 5.5, 4.9  # rows above and below, column offset left and right
C("C18", "2.2u", "VNEG", GND, U6X + 1.3, _T, 90, "0603")
R("R32", "470", "DAC_L", "LINE_L", U6X - 0.4, _T, 90)
R("R33", "470", "DAC_R", "LINE_R", U6X - 2.1, _T, 90)
C("C19", "2.2n", "LINE_L", GND, U6X - 3.8, _T, 90, "0603")
C("C20", "2.2n", "LINE_R", GND, U6X - 5.5, _T, 90, "0603")
C("C14", "100n", V3, GND, U6X + _S, U6Y + 2.6, 90)
C("C17", "2.2u", "CAPP", "CAPM", U6X + _S, U6Y, 90, "0603")
C("C13", "100n", V3, GND, U6X + _S, U6Y - 2.6, 90)
C("C12", "100n", "AVDD", GND, U6X - _S, U6Y + 2.2, 90)
C("C15", "10u", "AVDD", GND, U6X - _S, U6Y - 1.4, 90, "0805")
C("C16", "1u", "LDOO", GND, U6X + 1.6, _B, 90, "0603")
R("R34", "10k", "XSMT", V3, U6X - 1.75, _B, 90)
part("FB1", "Device:FerriteBead_Small", "Inductor_SMD:L_0603_1608Metric", "600R@100MHz", U6X - 3.9, _B, 90,
     mpn="BLM18AG601SN1D", p1=V3, p2="AVDD")  # fmt: skip

# Line out: J5 3.5 mm jack and J6 XH header on the back edge
j5 = next(c for c in L.CONNECTORS if c.ref == "J5")
part(
    "J5", "Connector_Audio:AudioJack3", "Connector_Audio:Jack_3.5mm_CUI_SJ-3523-SMT_Horizontal", "SJ-3523-SMT",
    j5.center, L.HEIGHT, 0, mpn="SJ-3523-SMT-TR", pS=GND, pT="LINE_L", pR="LINE_R",
)  # fmt: skip
j6 = next(c for c in L.CONNECTORS if c.ref == "J6")
part(
    "J6", "Connector_Generic:Conn_01x03", "Connector_JST:JST_XH_S3B-XH-A_1x03_P2.50mm_Horizontal", "S3B-XH-A",
    j6.center, L.HEIGHT, 180, mpn="S3B-XH-A(LF)(SN)", p1="LINE_L", p2=GND, p3="LINE_R",
)  # fmt: skip

# Speaker amplifiers: MAX98357A U2 -> J3, U5 -> J4
for amp, j, rsd, cb, cd, side in (("U2", "J3", "R9", "C6", "C7", "L"), ("U5", "J4", "R31", "C10", "C11", "R")):
    a = next(p for p in L.OTHER_PARTS if p.ref == amp)
    ax, ay = (a.x0 + a.x1) / 2, (a.y0 + a.y1) / 2 - 1.0
    part(
        amp, "Audio:MAX98357A", "Package_DFN_QFN:TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm_ThermalVias", "MAX98357A", ax, ay, 0,
        mpn="MAX98357AETE+T",
        p1=I2S_DOUT, p2="", p3=GND, p4=f"SD_MODE_{side}", p5="", p6="", p7=VBUS, p8=VBUS, p9=f"SPK{side}+",
        p10=f"SPK{side}-", p11=GND, p12="", p13="", p14=I2S_LRC, p15=GND, p16=I2S_BCLK, p17=GND,
    )  # fmt: skip
    C(cb, "10u", VBUS, GND, ax - 4.2, ay, 90, "0805")
    C(cd, "100n", VBUS, GND, ax - 2.6, ay - 2.6, 0)
    R(rsd, "1M", f"SD_MODE_{side}", VBUS, ax + 3.4, ay - 2.4, 90)
    jc = next(c for c in L.CONNECTORS if c.ref == j)
    part(
        j, "Connector_Generic:Conn_01x02", "Connector_JST:JST_PH_S2B-PH-K_1x02_P2.00mm_Horizontal", "S2B-PH-K-S",
        jc.center, L.HEIGHT, 180, mpn="S2B-PH-K-S(LF)(SN)", p1=f"SPK{side}+", p2=f"SPK{side}-",
    )  # fmt: skip

# Button ports: header, MOSFET, gate resistor, gate pull-down
for port, j, sw, led in PORTS:
    c = next(c for c in L.CONNECTORS if c.ref == j)
    part(
        j, "Connector_Generic:Conn_01x04", "Connector_JST:JST_XH_B4B-XH-A_1x04_P2.50mm_Vertical", "B4B-XH-A",
        c.center, c.cy, 0, mpn="B4B-XH-A(LF)(SN)", p1=f"BTN{port}", p2=GND, p3=VBUS, p4=f"LED{port}_K",
    )  # fmt: skip
    back = port <= 5
    qy = c.cy + (6.0 if back else -6.0)
    q = f"Q{port}"
    part(q, "Transistor_FET:AO3400A", "Package_TO_SOT_SMD:SOT-23", "AO3400A", c.center, qy, 0 if back else 180,
         mpn="AO3400A", p1=f"LED{port}_G", p2=GND, p3=f"LED{port}_K")  # fmt: skip
    R(f"R{10 + port}", "100", f"LED{port}", f"LED{port}_G", c.center - 3.2, qy, 90)
    R(f"R{20 + port}", "100k", f"LED{port}_G", GND, c.center + 3.2, qy, 90)

# Mounting holes
for ref, hx, hy in L.HOLES:
    part(ref, "Mechanical:MountingHole_Pad", "MountingHole:MountingHole_3.2mm_M3_Pad", "M3", hx, hy, 0, p1=GND)


def nets():
    """net -> [(ref, pad)], unconnected pads left out."""
    out = {}
    for p in PARTS.values():
        for pad, net in p.pins.items():
            if net:
                out.setdefault(net, []).append((p.ref, pad))
    return out


def check():
    """Basic netlist sanity: every net has 2+ pads, GPIOs match config.h, refs match the BOM."""
    problems = []
    for net, pads in nets().items():
        if len(pads) < 2:
            problems.append(f"net {net} has only one pad: {pads}")
    import re
    from pathlib import Path

    cfg = (Path(__file__).resolve().parents[2] / "firmware" / "Darko_MP3_Firmware_Source" / "config.h").read_text(
        encoding="utf-8"
    )
    btn = {int(n): int(g) for n, g in re.findall(r"Button BUTTON_(\d+)\{\d+, GPIO_(\d+)\}", cfg)}
    led = {int(n): int(g) for n, g in re.findall(r"Led LED_(\d+)\{\d+, GPIO_(\d+)\}", cfg)}
    for port, _, sw, ld in PORTS:
        if btn.get(port) != sw or led.get(port) != ld:
            problems.append(f"port {port}: config.h has button GPIO{btn.get(port)}, LED GPIO{led.get(port)}")
    for name, net in (
        ("I2S_BCLK", I2S_BCLK),
        ("I2S_LRC", I2S_LRC),
        ("I2S_DOUT", I2S_DOUT),
        ("SD_CS", SD_CS),
        ("SD_MOSI", SD_MOSI),
        ("SD_SCK", SD_SCK),
        ("SD_MISO", SD_MISO),
        ("STATUS_LED", "STATUS"),
    ):
        m = re.search(rf"{name}_GPIO = GPIO_(\d+)", cfg)
        if not m or GPIO_NET.get(int(m.group(1))) != net:
            problems.append(f"{name}: config.h GPIO doesn't match the netlist")
    return problems
