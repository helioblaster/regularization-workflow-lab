"""Fictional operations workflow. No external integrations."""
import argparse
import json
import sqlite3
from pathlib import Path

SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS cases (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK(kind IN ('registration','renewal')),
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved')),
  version INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS evidence (
  case_id TEXT NOT NULL REFERENCES cases(id),
  doc TEXT NOT NULL,
  PRIMARY KEY(case_id, doc)
);
CREATE TABLE IF NOT EXISTS events (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  case_id TEXT NOT NULL REFERENCES cases(id),
  action TEXT NOT NULL,
  actor TEXT NOT NULL,
  details TEXT NOT NULL
);
"""
REQUIRED = {
    "registration": {"form", "identity"},
    "renewal": {"form", "previous_certificate"},
}
DOCS = set.union(*REQUIRED.values())

class DomainError(Exception):
    pass

def connect(path):
    c = sqlite3.connect(path, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    return c

def row_of(c, case_id):
    row = c.execute("SELECT * FROM cases WHERE id=?", (case_id,)).fetchone()
    if row is None:
        raise DomainError("Caso inexistente.")
    return row

def event(c, case_id, action, actor, details):
    c.execute("INSERT INTO events(case_id,action,actor,details) VALUES(?,?,?,?)",
              (case_id, action, actor, json.dumps(details, sort_keys=True)))

def assess(c, case_id):
    case = row_of(c, case_id)
    present = {row[0] for row in c.execute("SELECT doc FROM evidence WHERE case_id=?", (case_id,))}
    missing = sorted(REQUIRED[case["kind"]] - present)
    return {"case_id": case_id, "status": case["status"], "version": case["version"],
            "missing": missing, "present": sorted(present),
            "suggestion": "human_review" if not missing else "request_evidence"}

def mutate(c, action):
    c.execute("BEGIN IMMEDIATE")
    try:
        result = action()
        c.commit()
        return result
    except Exception:
        c.rollback()
        raise

def create(c, case_id, kind):
    if not case_id.strip() or kind not in REQUIRED:
        raise DomainError("Código ou tipo inválido.")
    def operation():
        if c.execute("SELECT 1 FROM cases WHERE id=?", (case_id,)).fetchone():
            raise DomainError("Código duplicado.")
        c.execute("INSERT INTO cases(id,kind) VALUES(?,?)", (case_id,kind))
        event(c, case_id, "created", "system", {"kind": kind})
        return assess(c,case_id)
    return mutate(c, operation)

def add_evidence(c, case_id, doc):
    def operation():
        case = row_of(c,case_id)
        if case["status"] != "pending":
            raise DomainError("Caso encerrado.")
        if doc not in REQUIRED[case["kind"]]:
            raise DomainError("Documento não reconhecido para este tipo de caso.")
        cursor = c.execute("INSERT OR IGNORE INTO evidence(case_id,doc) VALUES(?,?)",
                           (case_id,doc))
        if cursor.rowcount:
            c.execute("UPDATE cases SET version=version+1 WHERE id=?", (case_id,))
            event(c,case_id,"evidence_added","system",{"doc": doc})
        return assess(c,case_id)
    return mutate(c,operation)

def approve(c,case_id,reviewer,expected_version):
    if not reviewer.strip():
        raise DomainError("Informe um revisor humano fictício.")
    def operation():
        current = assess(c,case_id)
        if current["status"] != "pending":
            raise DomainError("Caso encerrado.")
        if current["version"] != expected_version:
            raise DomainError("Revisão desatualizada: reavalie o caso.")
        if current["missing"]:
            raise DomainError("Documentação incompleta.")
        c.execute("UPDATE cases SET status='approved',version=version+1 WHERE id=?", (case_id,))
        event(c,case_id,"approved",reviewer,{"reviewed_version": expected_version})
        return assess(c,case_id)
    return mutate(c,operation)

def audit(c,case_id):
    row_of(c,case_id)
    records = c.execute("SELECT seq,action,actor,details FROM events WHERE case_id=? ORDER BY seq", (case_id,))
    return [{**dict(r),"details":json.loads(r["details"])} for r in records]

def cli(argv=None):
    parser = argparse.ArgumentParser(description="Lab de fluxo fictício")
    parser.add_argument("--db", type=Path, default=Path("lab.sqlite"))
    sub = parser.add_subparsers(dest="command",required=True)
    for command in ("create","evidence","assess","approve","audit"):
        p=sub.add_parser(command)
        p.add_argument("case_id")
        if command=="create": p.add_argument("kind",choices=sorted(REQUIRED))
        if command=="evidence": p.add_argument("doc",choices=sorted(DOCS))
        if command=="approve":
            p.add_argument("--reviewer",required=True)
            p.add_argument("--version",required=True,type=int)
    args=parser.parse_args(argv)
    c=connect(args.db)
    try:
        methods={
          "create": lambda: create(c,args.case_id,args.kind),
          "evidence": lambda: add_evidence(c,args.case_id,args.doc),
          "assess": lambda: assess(c,args.case_id),
          "approve": lambda: approve(c,args.case_id,args.reviewer,args.version),
          "audit": lambda: audit(c,args.case_id)
        }
        try:
            print(json.dumps(methods[args.command](),ensure_ascii=False))
            return 0
        except DomainError as e:
            print(json.dumps({"error":str(e)},ensure_ascii=False))
            return 2
    finally:
        c.close()

if __name__=="__main__":
    raise SystemExit(cli())
