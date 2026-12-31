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


WORD_MASK = 0xFFFFFFFF


def signed(value):
    return value if value < 0x80000000 else value - 0x100000000


def arithmetic_boundaries():
    edges = (0, 1, 0x7FFFFFFE, 0x7FFFFFFF, 0x80000000, 0x80000001, 0xFFFFFFFE, WORD_MASK)
    pairs = ((0, 0), (0, WORD_MASK), (1, WORD_MASK), (WORD_MASK, 1),
             (0x7FFFFFFF, 1), (0x80000000, 1), (0x80000000, WORD_MASK),
             (0x7FFFFFFF, 0x80000000), (0x80000000, 0x80000000))
    for sub, subtract, carry in ((0xE, False, True), (0xA, True, True),
                                  (0xF, False, False), (0xB, True, False)):
        for n in range(16):
            for m, inputs in ((n, [(edge, edge) for edge in edges]), ((n + 1) % 16, pairs)):
                opcode = 0x3000 | n << 8 | m << 4 | sub
                for index, (left, right) in enumerate(inputs):
                    for t in (0, 1):
                        sr = 0x3A2 | t
                        vector = case(f"{opcode:04X}-boundary-{index}-t{t}", opcode, sr=sr)
                        registers(vector, (n, left), (m, right))
                        if carry:
                            wide = left - right - t if subtract else left + right + t
                            flag = not 0 <= wide <= WORD_MASK
                        else:
                            wide = signed(left) - signed(right) if subtract else signed(left) + signed(right)
                            flag = not -(1 << 31) <= wide < 1 << 31
                        vector["final"]["pc"] = PC + 2
                        vector["final"]["r"][n] = wide & WORD_MASK
                        vector["final"]["sr"] = (sr & ~1) | flag
                        yield vector


def exception_boundaries():
    for branch in (0xA00F, 0xB00F, 0x8D0F):
        for slot in (0x0000, 0x000B, 0x8900, 0xA000):
            vector = case(f"{branch:04X}-illegal-slot-{slot:04X}", branch, slot, sr=0x31)
            if branch == 0xB00F:
                vector["final"]["pr"] = PC + 4
            vector["exception_vector"] = 6
            exception(vector, 6, 0x1022)
            yield vector

    for sub, width in ((1, 2), (2, 4)):
        for offset in range(1, width):
            address = 0x6000 + offset
            for opcode, operation in ((0x6340 | sub, "read"), (0x2430 | sub, "write")):
                vector = case(f"{opcode:04X}-{operation}-misaligned-{offset}", opcode, sr=0x271)
                registers(vector, (3, 0x89ABCDEF), (4, address))
                exception(vector, 9, PC + 2)
                vector["fault"] = {"address": address, "size": width, "operation": operation}
                if operation == "read":
                    vector["ignore_final"] = ["r3"]
                yield vector


def irq_boundaries():
    for mask in range(16):
        for level in range(max(1, mask - 1), min(15, mask + 1) + 1):
            vector = case(f"0009-irq-mask{mask}-level{level}", 0x0009, sr=(mask << 4) | 2)
            vector["interrupt"] = {"before": 0, "level": level, "vector": 0x45}
            if level > mask:
                exception(vector, 0x45, PC, level)
            else:
                vector["final"]["pc"] = PC + 2
            yield vector

    for branch in (0xB00F, 0x8D0F, 0x8F0F):
        for mask in (4, 5, 6):
            vector = case(f"{branch:04X}-irq-in-slot-mask{mask}", branch, 0xE205,
                          sr=(mask << 4) | (branch != 0x8F0F))
            vector["interrupt"] = {"before": 1, "level": 5, "vector": 0x45}
            vector["final"]["r"][2] = 5
            if branch == 0xB00F:
                vector["final"]["pr"] = PC + 4
            if mask < 5:
                exception(vector, 0x45, 0x1022, 5)
            else:
                vector["final"]["pc"] = 0x1022
            yield vector

    for opcode in (0x0102, 0x0112, 0x0122, 0x010A, 0x011A, 0x012A):
        vector = case(f"{opcode:04X}-irq-after-register-transfer", opcode, 0xE205, sr=0x41)
        for state in ("initial", "final"):
            vector[state].update(gbr=0x42, pr=0x43, mach=0x44, macl=0x45)
        source = ("sr", "gbr", "vbr") if opcode & 15 == 2 else ("mach", "macl", "pr")
        vector["final"]["r"][1] = vector["initial"][source[(opcode >> 4) & 15]]
        vector["final"]["r"][2] = 5
        vector["interrupt"] = {"before": 1, "level": 5, "vector": 0x45}
        exception(vector, 0x45, PC + 4, 5)
        yield vector


def tas_boundaries():
    for byte in range(256):
        register = byte % 16
        address = 0x6100 + byte
        opcode = 0x401B | register << 8
        for t in (0, 1):
            vector = case(f"{opcode:04X}-tas-{byte:02X}-t{t}", opcode, sr=0x2F2 | t)
            registers(vector, (register, address))
            vector["final"].update(pc=PC + 2, sr=0x2F2 | (byte == 0))
            vector["accesses"] = [[address, 1, byte, "read"], [address, 1, byte | 0x80, "write"]]
            vector["locked_rmw"] = True
            yield vector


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

    yield from arithmetic_boundaries()
    yield from exception_boundaries()
    yield from irq_boundaries()
    yield from tas_boundaries()
