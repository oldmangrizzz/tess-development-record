# Tess developmental record
This private repository records development, corrections, and recovery material. The operating record lives on the Dot. This is a portable history, not an alternate current state or an independently write-once archive. Raw conversations, personal histories, dossier contents, research evidence and credentials are not copied here.

Start with `records/development.jsonl` and `records/receipt.json`. Every event has an ID, sequence, timestamp, subject, source, provenance category, content, optional supersession, prior digest, and digest. Preserve original events. Amend the current understanding with a new correction event referencing an earlier record. Use a second receipt location to prevent a repository-only rewrite from silently replacing the expected history.

## Recovery
Use Python 3 on a Linux environment. From a trusted copy of the verifier, check the journal against a previously held receipt, not one accepted solely from the archive being checked:

```sh
python ledger.py verify records/development.jsonl --receipt /path/to/held-receipt.json
python ledger.py recover records/development.jsonl recovered.jsonl --receipt /path/to/held-receipt.json
python ledger.py compare recovered.jsonl records/development.jsonl
python ledger.py effective recovered.jsonl
PYTHONPATH=. python -m unittest discover -s tests -v
```

A newer journal must contain the held prefix. A missing file, changed prefix, rejected update, interrupted transfer, or divergent suffix is not success. Do not overwrite either side to make it match. Preserve both copies, find the first difference and verify the competing records against their sources. Accept only a verified extension; for genuine disagreement, resolve it explicitly and record the corrective decision. The journal remains usable locally during external outages; external protection is recognized only through the specific sequence actually confirmed at the independent archive.

Receipt files in this repository are convenient for inspection, not external proof. This history still needs separately administered retention that prevents modification and deletion even by a privileged ordinary writer. Repository ownership permits inspection by the account holder, but the present writer and holder can act through the same account; separated role enforcement has not been established.
