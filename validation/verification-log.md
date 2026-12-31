# Verification log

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
