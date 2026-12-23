"""Package the reviewed exploratory reports offline, without private worksheets."""

import json
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from agentwatch.history import digest

BASE = Path("reports/m6/aw18")
FILES = (
    *(
        BASE / "phase3" / name
        for name in (
            "manifest.json",
            "cases.jsonl",
            "metrics.json",
            "failures.md",
            "comparison.md",
        )
    ),
    BASE / "phase4/README.md",
    BASE / "phase4/demo.json",
    Path("docs/aw18-phase3.md"),
)
OUT = Path(".agentwatch/aw18-exploratory.zip")


def payload():
    data = {p.as_posix(): p.read_text(encoding="utf8").encode() for p in FILES}

    def read(name):
        return data[(BASE / "phase3" / name).as_posix()]

    metrics = json.loads(read("metrics.json"))
    lock = json.loads(read("manifest.json"))
    entries = [json.loads(line) for line in read("cases.jsonl").splitlines()]
    if (
        len(entries) != 120
        or digest(entries) != metrics["journal"]
        or digest(lock) != metrics["attempt"]["freeze"]
        or digest([r["id"] for r in entries]) != lock["revision"]["order"]
        or metrics["release"] != "hold"
        or any(set(r) != {"id", "effects_ms", "reply", "scores"} for r in entries)
    ):
        raise ValueError("unexpected evidence or release status")
    for name, content in data.items():
        if any(
            marker in content.lower()
            for marker in (
                b"secret_marker",
                b"c:\\users\\",
                b"/home/",
                b"-----begin private key",
                b"authorization: bearer",
            )
        ):
            raise ValueError(f"review sensitive marker in {name}")
    data["SHA256SUMS.txt"] = "".join(
        f"{sha256(content).hexdigest()}  {name}\n" for name, content in data.items()
    ).encode()
    return data


def build(output):
    data = payload()
    output.parent.mkdir(parents=True, exist_ok=True)
    if not output.exists():
        with ZipFile(output, "x") as archive:
            for name, content in data.items():
                archive.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)
    with ZipFile(output) as archive:
        if archive.namelist() != list(data) or any(
            archive.read(k) != v for k, v in data.items()
        ):
            raise ValueError("archive differs from current reports")
    return sha256(output.read_bytes()).hexdigest()


if __name__ == "__main__":
    print(OUT, build(OUT))
