"""Generate or verify the corpus using Linux GCC and a pinned Yabause checkout."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
import subprocess
import tempfile

from manual_vectors import vectors as manual_vectors


HERE = Path(__file__).resolve().parent
REVISION = "7e38821dbac265490f115e163c523a939acda759"


def add_ram(vector):
    initial = {}
    memory = {}
    written = set()

    def seed(address, value):
        if memory.setdefault(address, value) != value:
            raise ValueError(f"{vector['name']}: inconsistent read at {address:#x}")
        if address not in written:
            initial[address] = value

    for offset, opcode in enumerate(vector["opcodes"]):
        address = vector["initial"]["pc"] + 2 * offset
        for index, byte in enumerate(opcode.to_bytes(2, "big")):
            seed((address + index) & 0xFFFFFFFF, byte)
    for address, size, value, operation in vector["accesses"]:
        for index, byte in enumerate(value.to_bytes(size, "big")):
            location = (address + index) & 0xFFFFFFFF
            if operation == "read":
                seed(location, byte)
            else:
                written.add(location)
                memory[location] = byte
    vector["initial"]["ram"] = sorted(initial.items())
    vector["final"]["ram"] = sorted(memory.items())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("yabause", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    git = ["git", "-C", str(args.yabause)]
    if subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip() != REVISION:
        parser.error(f"expected Yabause revision {REVISION}")
    if subprocess.check_output(git + ["status", "--porcelain", "--untracked-files=all", "--", "yabause/src"]):
        parser.error("use an unmodified Yabause checkout")

    with tempfile.TemporaryDirectory() as temp:
        executable = Path(temp) / "oracle"
        subprocess.run([
            "gcc", "-O2", "-fwrapv", "-DHAVE_STDINT_H", "-ffunction-sections",
            "-fdata-sections", "-Wl,--gc-sections", "-I", args.yabause / "yabause/src",
            HERE / "sh2_oracle_yabause.c", "-o", executable,
        ], check=True)
        output = subprocess.check_output(
            [executable], input=(HERE / "sh2_oracle.txt").read_bytes()
        )

    groups = defaultdict(list)
    vectors = [json.loads(line) for line in output.splitlines()]
    vectors.extend(manual_vectors())
    for vector in vectors:
        add_ram(vector)
        groups[f"{vector['opcodes'][0]:04X}.json"].append(vector)

    directory = HERE.parent / "v1"
    if args.check:
        if {path.name for path in directory.glob("*.json")} != groups.keys():
            raise SystemExit("vector file list differs")
    else:
        directory.mkdir(exist_ok=True)
        stale = {path.name for path in directory.glob("*.json")} - groups.keys()
        if stale:
            raise SystemExit(f"remove stale files before regenerating: {sorted(stale)}")
    for name, vectors in sorted(groups.items()):
        data = ("[\n  " + ",\n  ".join(json.dumps(v) for v in vectors) + "\n]\n").encode()
        path = directory / name
        if args.check:
            if path.read_bytes() != data:
                raise SystemExit(f"vectors differ: {path}")
        else:
            path.write_bytes(data)
    print(f"{sum(map(len, groups.values()))} vectors in {len(groups)} opcode files")


if __name__ == "__main__":
    main()
