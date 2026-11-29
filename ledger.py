"""Portable, private, provisional developmental journal; not a retention lock."""
import argparse, fcntl, hashlib, json, os, pathlib, tempfile

CATEGORIES = frozenset(("ancestral", "acquired", "communicated", "experience", "institutional",
                        "interpretation", "verified", "commitment", "assignment", "correction"))
KEYS = {"id", "sequence", "time", "category", "subject", "source", "text",
        "supersedes", "previous", "digest"}
ZERO = "0"*64

def encode(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")

def digest(x):
    return hashlib.sha256(encode(x)).hexdigest()

def check(rows):
    ids = set()
    prev = ZERO
    for n, row in enumerate(rows, 1):
        if (set(row) != KEYS or row["sequence"] != n or row["previous"] != prev
            or row["category"] not in CATEGORIES
            or any(not isinstance(row[k], str) or not row[k].strip()
                   for k in ("id", "time", "subject", "source", "text"))
            or row["id"] in ids
            or (row["category"] == "correction") != (row["supersedes"] is not None)
            or (row["supersedes"] is not None and row["supersedes"] not in ids)):
            raise ValueError(f"invalid record structure or ancestry at {n}")
        if digest({k:v for k,v in row.items() if k != "digest"}) != row["digest"]:
            raise ValueError(f"content hash mismatch at {n}")
        ids.add(row["id"])
        prev = row["digest"]
    return {"count": len(rows), "head": prev}

def read(path):
    if not path.exists():
        return []
    raw = path.read_bytes()
    if raw and not raw.endswith(b"\n"):
        raise ValueError("journal missing final newline; possible interrupted transfer")
    rows = [json.loads(line) for line in raw.splitlines()]
    check(rows)
    return rows

def atomic_write(path, rows):
    check(rows)
    fd, tmp = tempfile.mkstemp(prefix=".journal-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            for row in rows:
                f.write(encode(row)+b"\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp,path)
        dfd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def append(path, record, expected=None):
    with open(str(path)+".lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        rows = read(path)
        head = check(rows)["head"]
        if expected is not None and head != expected:
            raise ValueError("stale head, review before retry")
        if set(record) != {"id","time","category","subject","source","text","supersedes"}:
            raise ValueError("unexpected input fields")
        entry = dict(record, sequence=len(rows)+1, previous=head)
        entry["digest"] = digest(entry)
        atomic_write(path, [*rows, entry])
        return check([*rows, entry])

def compare(a,b):
    check(a); check(b)
    n = min(len(a),len(b))
    for i in range(n):
        if a[i]["digest"] != b[i]["digest"]:
            return "diverged", i+1
    if len(a) != len(b):
        return ("left_ahead" if len(a)>len(b) else "right_ahead"), n+1
    return "equal", None

def effective(rows):
    check(rows)
    excluded = {r["supersedes"] for r in rows if r["supersedes"] is not None}
    return [r for r in rows if r["id"] not in excluded]

def verify_receipt(rows, receipt):
    if (set(receipt) != {"count","head"} or type(receipt["count"]) is not int
        or not 0 <= receipt["count"] <= len(rows)
        or check(rows[:receipt["count"]]) != receipt):
        raise ValueError("independently retained receipt does not match available history")
    return check(rows)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("command", choices=["verify","append","compare","effective","recover"])
    p.add_argument("path", type=pathlib.Path)
    p.add_argument("other", type=pathlib.Path, nargs="?")
    p.add_argument("--receipt", type=pathlib.Path)
    p.add_argument("--expect")
    a=p.parse_args()
    if a.command=="append":
        result=append(a.path,json.loads(a.other.read_text()),a.expect)
    else:
        if not a.path.is_file():
            p.error("record file missing")
        rows=read(a.path)
        if a.receipt:
            verify_receipt(rows,json.loads(a.receipt.read_text()))
        if a.command=="verify":
            result=check(rows)
        elif a.command=="effective":
            result=effective(rows)
        elif a.command=="compare":
            if not a.other.is_file():
                p.error("other record file missing")
            state,sequence=compare(rows,read(a.other))
            result={"state":state,"sequence":sequence}
        else:
            if not a.receipt:
                p.error("recovery requires a retained integrity receipt")
            with open(str(a.other)+".lock", "a") as f:
                fcntl.flock(f,fcntl.LOCK_EX)
                if a.other.exists():
                    raise ValueError("will not overwrite; compare and reconcile first")
                atomic_write(a.other, rows)
            result=check(read(a.other))
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=="__main__":
    main()
