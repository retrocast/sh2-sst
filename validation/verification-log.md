# Verification log

## 2026-12-31 · Expanded CPU boundary coverage

- Added 2,767 cases for arithmetic boundaries and register aliasing (2,176),
  IRQ masking and deferral (59), illegal delay slots (12), misaligned loads
  and stores (8), and `TAS.B` byte and T-flag inputs (512).
- Replayed 2,767 manual-derived cases against erings
  `f18279708a48af5acc0cea8573eb6bcb28aa93f1` with Go 1.26.0. All passed,
  including the 12 cases from v1.1.0 and 2,755 new cases.
- Replayed all 12 new illegal-slot cases at exception entry against ares
  `49419c7d7a1244480740b7b5f9e928c4a126398f` with GCC 15.2.0. All passed.
  The [replay commands](README.md) run on Ubuntu under WSL.
- The generator reproduced 4,515 vectors in 337 opcode files byte for byte.
  The original 1,748 cases still match the v1.1.0 corpus.
- Physical hardware, ares execution after exception entry, timing, shared
  bus contention, and cache coherency were outside this check.

## 2026-12-31 · Directed SH-2 cases

- Replayed all 12 manual-derived cases against the erings SH-2 interpreter
  at `f18279708a48af5acc0cea8573eb6bcb28aa93f1` using Go 1.26.0 on Ubuntu
  under WSL. See the [replay command](README.md).
- All 12 passed, including retired opcodes, final architectural state, data
  accesses, exception frames, interrupt acceptance, and final RAM.
- Regenerated all 1,748 vectors with the pinned Yabause source and confirmed
  that the original 1,736 vectors still match the v1.0.0 corpus.
- Physical hardware, bus and pipeline timing, and the original corpus's
  behavior on erings were outside this check.
