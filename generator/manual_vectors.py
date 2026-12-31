"""Directed expectations from the Hitachi SH-2 and SH7604 manuals."""

from copy import deepcopy


PC = 0x1000
VBR = 0x2000
SP = 0x3000
HANDLER = 0x5000


def case(name, *opcodes, sr=0):
    initial = dict(r=[0] * 15 + [SP], pc=PC, sr=sr, pr=0, gbr=0,
                   vbr=VBR, mach=0, macl=0)
    return dict(name=name, opcodes=list(opcodes), initial=initial,
                final=deepcopy(initial), reference_cycles=None, accesses=[],
                source="hitachi-manual")


def registers(vector, *values):
    for index, value in values:
        vector["initial"]["r"][index] = value
        vector["final"]["r"][index] = value


def exception(vector, number, saved_pc, level=None):
    initial, final = vector["initial"], vector["final"]
    final["r"][15] = SP - 8
    final["pc"] = HANDLER
    if level is not None:
        final["sr"] = (initial["sr"] & ~0xF0) | (level << 4)
    vector["accesses"].extend([
        [SP - 4, 4, initial["sr"], "write"],
        [SP - 8, 4, saved_pc, "write"],
        [VBR + 4 * number, 4, HANDLER, "read"],
    ])


def vectors():
    # BRA at 0x1000 targets 0x1022. The slot sees target + 2, aligned
    # down to four bytes for MOVA and MOV.L.
    for opcode, size, address, value, register in (
        (0xC701, 0, 0x1028, 0x1028, 0),
        (0x9101, 2, 0x1026, 0xFEDC, 1),
        (0xD101, 4, 0x1028, 0xFEDCBA98, 1),
    ):
        vector = case(f"A00F-slot-{opcode:04X}", 0xA00F, opcode)
        vector["final"]["pc"] = 0x1022
        vector["final"]["r"][register] = 0xFFFFFEDC if size == 2 else value
        if size:
            vector["accesses"].append([address, size, value, "read"])
        yield vector

    for name, mach, macl, left, right, result_mach, result_macl in (
        ("in-range", 0, 0, 1, 1, 0, 1),
        ("positive-limit", 0x7FFF, 0xFFFFFFFF, 1, 1, 0x7FFF, 0xFFFFFFFF),
        ("negative-limit", 0, 0, 0x80000000, 0x10001, 0x8000, 0),
    ):
        vector = case(f"012F-S1-{name}", 0x012F, sr=2)
        registers(vector, (1, 0x6000), (2, 0x6004))
        vector["initial"].update(mach=mach, macl=macl)
        vector["final"].update(pc=PC + 2, mach=result_mach, macl=result_macl)
        vector["final"]["r"][1:3] = [0x6004, 0x6008]
        vector["accesses"] = [[0x6000, 4, left, "read"], [0x6004, 4, right, "read"]]
        vector["compare_masks"] = {"mach": 0xFFFF}
        yield vector

    for opcode, address, width in ((0x6121, 0x6001, 2), (0x6122, 0x6002, 4)):
        vector = case(f"{opcode:04X}-address-error", opcode)
        registers(vector, (2, address))
        exception(vector, 9, PC + 2)
        vector["fault"] = {"address": address, "size": width, "operation": "read"}
        vector["ignore_final"] = ["r1"]
        yield vector

    for name, mask, level, taken in (
        ("above-mask", 4, 5, True),
        ("equal-mask", 5, 5, False),
        ("below-mask", 6, 5, False),
    ):
        vector = case(f"0009-irq-{name}", 0x0009, sr=(mask << 4) | 1)
        vector["interrupt"] = {"before": 0, "level": level, "vector": 0x45}
        if taken:
            exception(vector, 0x45, PC, level)
        else:
            vector["final"]["pc"] = PC + 2
        yield vector

    vector = case("A00F-irq-in-delay-slot", 0xA00F, 0xE105, sr=0x41)
    vector["interrupt"] = {"before": 1, "level": 5, "vector": 0x45}
    vector["final"]["r"][1] = 5
    exception(vector, 0x45, 0x1022, 5)
    yield vector
