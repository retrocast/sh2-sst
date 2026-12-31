"""Replay the slot-illegal vectors against the pinned ares SH-2 interpreter."""

import argparse
import json
from pathlib import Path
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
REVISION = "49419c7d7a1244480740b7b5f9e928c4a126398f"
REGISTERS = ("pc", "sr", "pr", "gbr", "vbr", "mach", "macl")


def register_words(state):
    return [*(state[name] for name in REGISTERS), *state["r"]]


def request(case):
    initial = case["initial"]
    ram = initial["ram"]
    return [*register_words(initial), len(ram), *(value for pair in ram for value in pair)]


def expectation(case):
    accesses = case["accesses"]
    ram = case["final"]["ram"]
    return [
        *register_words(case["final"]), len(accesses),
        *(value for address, width, data, kind in accesses
          for value in (address, width, data, int(kind == "write"))),
        len(ram), *(value for pair in ram for value in pair),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ares", type=Path)
    args = parser.parse_args()
    ares = args.ares.resolve()
    git = ["git", "-C", str(ares)]
    if subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip() != REVISION:
        parser.error(f"expected ares revision {REVISION}")
    if subprocess.check_output(git + ["status", "--porcelain", "--untracked-files=all"]):
        parser.error("use an unmodified ares checkout")

    cases = [case for path in sorted((HERE.parent / "v1").glob("*.json"))
             for case in json.loads(path.read_bytes()) if case.get("exception_vector") == 6]
    if not cases:
        raise SystemExit("no slot-illegal vectors found")
    payload = "\n".join(" ".join(map(str, request(case))) for case in cases) + "\n"
    with tempfile.TemporaryDirectory() as temp:
        executable = Path(temp) / "ares-slot"
        sljit = Path(temp) / "sljit.o"
        subprocess.run([
            "gcc", "-O2", "-ffunction-sections", "-fdata-sections",
            "-DSLJIT_HAVE_CONFIG_PRE=1", "-DSLJIT_HAVE_CONFIG_POST=1",
            f"-I{ares / 'thirdparty'}", "-c",
            ares / "thirdparty/sljit/sljit_src/sljitLir.c", "-o", sljit,
        ], check=True)
        subprocess.run([
            "g++", "-std=c++23", "-O1", "-Wno-deprecated-literal-operator", "-Wno-unused-result",
            "-Wno-deprecated-enum-float-conversion", "-Wno-trigraphs",
            "-DSLJIT_HAVE_CONFIG_PRE=1", "-DSLJIT_HAVE_CONFIG_POST=1",
            "-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections",
            *(f"-I{path}" for path in (ares, ares / "ares", ares / "nall", ares / "thirdparty")),
            HERE / "ares_slot.cpp", ares / "ares/component/processor/sh2/sh2.cpp",
            ares / "nall/nall/nall.cpp", sljit, "-pthread", "-o", executable,
        ], check=True)
        output = subprocess.check_output([executable], input=payload, text=True)
    results = [line.removeprefix("case ") for line in output.splitlines() if line.startswith("case ")]
    for case, line in zip(cases, results, strict=True):
        actual = list(map(int, line.split()))
        expected = expectation(case)
        if actual != expected:
            raise SystemExit(f"{case['name']}: got {actual}, expected {expected}")
    print(f"{len(cases)} slot-illegal exception entries matched ares {REVISION}")


if __name__ == "__main__":
    main()
