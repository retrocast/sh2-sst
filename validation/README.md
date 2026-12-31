# Independent core replay

## erings

The directed vectors can be replayed against the erings SH-2 interpreter.
The adapter uses its test bus and instruction step API. It compares retired
opcodes, final registers, sparse RAM, and ordered data accesses. It also
checks interrupt acceptance, address-error handling, and paired locked
`TAS.B` callbacks. The adapter uses flat, uncached test RAM and leaves
timing and contention between CPUs outside the comparison.

Run with Go 1.26 or later from the sh2-sst checkout. Use a disposable
erings checkout because the adapter is copied into its test package.

```sh
sst_root=$(pwd)
git clone https://github.com/user-none/erings.git /tmp/erings-sh2-sst
git -C /tmp/erings-sh2-sst checkout --detach f18279708a48af5acc0cea8573eb6bcb28aa93f1
cp validation/erings_test.go /tmp/erings-sh2-sst/core/sh2/retrocast_sst_test.go
cd /tmp/erings-sh2-sst
RETROCAST_SH2_SST="$sst_root/v1" go test ./core/sh2 -run '^TestRetrocastSH2SST$' -count=1 -v
```

## ares

The slot-illegal cases use the ares SH-2 interpreter's decode and exception
entry functions. The adapter checks which vector is read, the saved PC/SR
frame, the handler address at entry, and the final registers and RAM. It
stops when the core enters the exception, before the interpreter epilogue.

Run on Linux with GCC 15 and Python 3:

```sh
git clone --filter=blob:none --no-checkout https://github.com/ares-emulator/ares.git /tmp/ares-sh2-sst
git -C /tmp/ares-sh2-sst sparse-checkout set ares/ares ares/component/processor/sh2 libco nall thirdparty
git -C /tmp/ares-sh2-sst checkout --detach 49419c7d7a1244480740b7b5f9e928c4a126398f
python3 validation/ares_slot.py /tmp/ares-sh2-sst
```
