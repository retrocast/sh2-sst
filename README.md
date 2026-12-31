# SH-2 Single-Step Tests

Deterministic, emulator-derived Hitachi SH-2 instruction vectors for
[Retrocast issue #73 P1](https://github.com/retrocast/retrocast/issues/73)
and other SH-2 implementations.

## Format

Each `v1/XXXX.json` contains an array of cases whose first opcode is
`XXXX` in hexadecimal. Each case contains:

- `name` — Stable case identifier.
- `opcodes` — One or two 16-bit instruction words at the initial PC,
  in execution order. A second word can be a delay slot or the next
  sequential instruction. Stop after executing the listed words.
- `initial` and `final` — R0–R15 in `r`, plus `pc`, `sr`, `pr`,
  `gbr`, `vbr`, `mach`, `macl`, and sparse byte-addressed `ram` as
  `[address, byte]` pairs. Load the initial bytes and compare the final bytes.
- `accesses` — Ordered data-bus operations as
  `[address, size_in_bytes, value, "read" or "write"]`. Instruction fetches
  are implicit. Values use big-endian byte order.
- `reference_cycles` — The interpreter's cycle count for the sequence,
  suitable for emulator regression comparisons.

## Source and coverage

The seed corpus and C harness are adapted from
[Segarecomp's SH-2 oracle](https://github.com/marinocg/segarecomp/tree/03c9d84280201d1a97d6496706a670a1c281e47e/tests).
The generator runs the unmodified [Yabause SH-2 interpreter](https://github.com/Yabause/yabause/tree/7e38821dbac265490f115e163c523a939acda759)
as a separate executable. The scope is instruction behavior, including
aligned memory accesses, branch delay slots, `TRAPA`, and `RTE`.

Known gaps include PC-relative instructions in taken delay slots, saturated
`MAC.L`, misaligned accesses, asynchronous interrupts, and hardware timing.
Console hardware and peripherals belong in the corresponding Retrocast system
tests.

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
