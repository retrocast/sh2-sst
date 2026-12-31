# SH-2 Single-Step Tests

Deterministic Hitachi SH-2 instruction and CPU exception vectors for
[Retrocast issue #73 P1](https://github.com/retrocast/retrocast/issues/73)
and other SH-2 implementations.

## Format

Each `v1/XXXX.json` contains an array of cases whose first opcode is
`XXXX` in hexadecimal. Each case contains:

- `name` — Stable case identifier.
- `opcodes` — One or two 16-bit instruction words at the initial PC,
  in execution order. A second word can be a delay slot or the next
  sequential instruction. Stop after executing the listed words or entering
  the expected exception.
- `initial` and `final` — R0–R15 in `r`, plus `pc`, `sr`, `pr`,
  `gbr`, `vbr`, `mach`, `macl`, and sparse byte-addressed `ram` as
  `[address, byte]` pairs. Load the initial bytes and compare the final bytes.
- `accesses` — Ordered data-bus operations as
  `[address, size_in_bytes, value, "read" or "write"]`. Instruction fetches
  are implicit. Values use big-endian byte order.
- `reference_cycles` — The interpreter's cycle count for the sequence,
  suitable for emulator regression comparisons. Manual-derived cases use null.
- `source` — Present on manual-derived cases. Cases without this field come
  from Yabause.
- `compare_masks` — Optional bit masks for individual final state fields.
  The `MAC.L` cases compare the low 16 bits of MACH, which are part of the
  documented 48-bit result.
- `fault` — Optional misaligned data access specification. Check the address
  error frame and vector fetch. The faulting data transfer is outside the
  `accesses` comparison. `ignore_final` lists final registers to skip
  comparing when the fault leaves their contents unspecified by the test.
- `exception_vector` — The required exception vector when specified. The
  illegal delay-slot cases require vector 6 and stop at exception entry.
- `interrupt` — Optional pending interrupt with a level and vector. Assert it
  immediately before the zero-based opcode index in `before` and keep it
  pending through the tested boundary. After a delay slot or an instruction
  that defers the interrupt, check acceptance before executing the next
  instruction.
- `locked_rmw` — When true, the listed read and write belong to one locked
  bus transaction. For `TAS.B`, the interpreter replay checks the lock
  through the reference core's paired bus callbacks.

## Source and coverage

The seed corpus and C harness are adapted from
[Segarecomp's SH-2 oracle](https://github.com/marinocg/segarecomp/tree/03c9d84280201d1a97d6496706a670a1c281e47e/tests).
The generator runs the unmodified [Yabause SH-2 interpreter](https://github.com/Yabause/yabause/tree/7e38821dbac265490f115e163c523a939acda759)
as a separate executable. The scope is instruction behavior, including
aligned memory accesses, branch delay slots, `TRAPA`, and `RTE`.

Directed cases use the [SH-1/SH-2 Programming Manual](https://www.bitsavers.org/components/hitachi/superH/1995_SH1_SH2_Programming_Manual_3rd_Edition.pdf)
for taken-slot PC-relative instructions and saturated `MAC.L`. Misaligned
word and longword loads and stores, illegal delay slots, IRQ masking, and
IRQ deferral use sections 4 and 5 of the
[SH7604 Hardware Manual](https://antime.kapsi.fi/sega/files/sh7604.pdf).
Arithmetic cases cover carry, borrow and signed overflow with aliased and
distinct register operands. The `TAS.B` cases cover every input byte and
both incoming T values.
The directed expectations still need physical-hardware validation. Bus and
pipeline timing require a separate hardware trace. Console hardware and
peripherals, bus arbitration with a second CPU, and cache coherency belong
in Retrocast system tests.

## Regenerate or verify

Run on Linux with Git, GCC and Python 3:

```sh
git clone https://github.com/Yabause/yabause.git /tmp/yabause
git -C /tmp/yabause checkout --detach 7e38821dbac265490f115e163c523a939acda759
python3 generator/generate.py /tmp/yabause
python3 generator/generate.py /tmp/yabause --check
```

The generator and corpus use MPL-2.0. The separately fetched Yabause source
retains its upstream license.
