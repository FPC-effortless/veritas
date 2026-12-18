"""Import an already screened, content-pinned official text split without resplitting."""
import gzip
import hashlib
import json
import tempfile
from pathlib import Path
from .language import canonical, digest, write_json, LanguageRelease, MAX_ROW
from .core import ForgeError


def import_screened_text(source, destination, *, source_id, provenance, license_id,
                         train_target_floor):
    if not source_id or not provenance or not license_id or train_target_floor < 1:
        raise ForgeError("missing provenance or positive train budget")
    if set(source) != {"train", "validation"}:
        raise ForgeError("official train and validation required")
    destination = Path(destination)
    if destination.exists():
        raise ForgeError("destination must be new")
    groups = {}
    payloads = set()
    report = {}
    with tempfile.TemporaryDirectory(dir=destination.parent) as scratch:
        root = Path(scratch) / "release"
        root.mkdir()
        for split, (path, pin) in source.items():
            if digest(path) != pin:
                raise ForgeError("screened source hash mismatch")
            targets = count = 0
            name = f"{split}-text-00000.jsonl"
            with gzip.open(path, "rt", encoding="utf-8") as inp, (root / name).open("wb") as out:
                for line in inp:
                    row = json.loads(line)
                    group = " ".join(row["title"].casefold().split())
                    text = row["text"]
                    if not group or len(text.encode()) < 2:
                        raise ForgeError("invalid title or doc")
                    group = hashlib.sha256(group.encode()).hexdigest()
                    key = hashlib.sha256(text.encode()).hexdigest()
                    if group in groups and groups[group] != split or key in payloads:
                        raise ForgeError("split title overlap or duplicate payload")
                    groups[group] = split
                    payloads.add(key)
                    record = canonical({"kind":"text", "source_id":source_id,
                                        "group":group,"text":text}) + b"\n"
                    if len(record) > MAX_ROW:
                        raise ForgeError("text exceeds Forge row limit")
                    out.write(record)
                    count += 1
                    targets += len(text.encode()) - 1
                    if split == "train" and targets >= train_target_floor:
                        break
            if count == 0 or split == "train" and targets < train_target_floor:
                raise ForgeError("insufficient source targets")
            report[name] = {"sha256":digest(root / name),"bytes":(root / name).stat().st_size,
                            "records":count,"targets":targets,"split":split,"kind":"text"}
        manifest = {"schema":"forge.language.v1","qualification":"NOT_QUALIFIED",
                    "split_method":"preserved-operator-pinned-official-splits",
                    "contamination_screen":"upstream screening plus exact payload and title checks",
                    "source_spec":{"source_id":source_id,"license":license_id,"provenance":provenance,
                                   "source_sha256_by_split":{k:v[1] for k,v in source.items()}},
                    "files":report}
        write_json(root / "manifest.json",manifest)
        pin = digest(root / "manifest.json")
        LanguageRelease(root, pin)
        root.rename(destination)
        return pin
