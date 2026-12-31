# Independent core replay

The directed vectors can be replayed against the erings SH-2 interpreter.
The adapter uses its test bus and instruction step API. It compares retired
opcodes, final registers, sparse RAM, and ordered data accesses. It also
checks interrupt acceptance and address-error handling. The adapter uses
flat, uncached test RAM and leaves timing outside the comparison.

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
