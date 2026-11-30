"""Single-writer transactional inventory ledger and durable outbox for test stores."""
import csv
import json
import logging
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
LOG = logging.getLogger("alpine")


@contextmanager
def transaction(path):
    db = sqlite3.connect(path, timeout=20)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        if db.execute("PRAGMA user_version").fetchone()[0] < 1:
            db.executescript((ROOT / "service/001.sql").read_text())
        db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM stock LIMIT 1").fetchone():
            with (ROOT / "catalog/shopify-products.csv").open() as source:
                items = [(p["Variant SKU"], 24, 24, int(p["Variant Price"])*100) for p in csv.DictReader(source)]
            items += [("AC-WALK",8,8,4800),("AC-STUDIO",6,6,6500),("AC-CLUB",20,20,9500)]
            db.executemany("INSERT INTO stock VALUES(?,?,?,?)", items)
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def log(db, kind, ref, detail):
    db.execute("INSERT INTO audit(kind,ref,detail) VALUES(?,?,?)", (kind,str(ref),detail))
    LOG.info(json.dumps({"kind":kind,"ref":str(ref),"detail":detail}))


def receive(db, platform, event, order, items, tier="retail"):
    if not event or not order or not items or tier not in ("retail","club"):
        raise ValueError("Invalid order envelope")
    receipt = db.execute("SELECT external_id FROM receipts WHERE platform=? AND event_id=?", (platform,event)).fetchone()
    if receipt and receipt[0] != order:
        raise ValueError("Event identity conflict")
    db.execute("INSERT OR IGNORE INTO receipts VALUES(?,?,?)",(platform,event,order))
    if db.execute("SELECT 1 FROM orders WHERE platform=? AND external_id=?",(platform,order)).fetchone():
        log(db,"duplicate",event,"Order already recorded")
        return "duplicate"
    db.execute("INSERT INTO orders(platform,external_id,total_cents) VALUES(?,?,0)",(platform,order))
    total=0
    for sku,quantity in items.items():
        if type(quantity) is not int or not 1 <= quantity <= 1000:
            raise ValueError("Invalid quantity")
        row=db.execute("SELECT cents FROM stock WHERE sku=? AND erp>=?",(sku,quantity)).fetchone()
        if not row:
            raise ValueError("Unmapped SKU or insufficient stock")
        unit=row[0] * (90 if tier=="club" else 100) // 100
        total+=quantity*unit
        db.execute("INSERT INTO lines VALUES(?,?,?,?,?)",(platform,order,sku,quantity,unit))
        db.execute("UPDATE stock SET erp=erp-? WHERE sku=?",(quantity,sku))
        db.execute("INSERT INTO jobs(sku) VALUES(?)",(sku,))
    db.execute("UPDATE orders SET total_cents=? WHERE platform=? AND external_id=?",(total,platform,order))
    log(db,"accepted",order,"ERP quantities and outbox committed together")
    return "accepted"


class SyncFailure(Exception):
    def __init__(self, reason, delay=0):
        super().__init__(reason)
        self.delay = delay


def drain(db, publish=None, force=False):
    now=time.time()
    jobs=db.execute("SELECT * FROM jobs WHERE status IN ('queued','retry') AND (due<=? OR ?) ORDER BY id LIMIT 50",(now,force)).fetchall()
    for job in jobs:
        sku=job["sku"]
        qty=db.execute("SELECT erp FROM stock WHERE sku=?",(sku,)).fetchone()[0]
        attempt=job["attempts"]+1
        try:
            if db.execute("SELECT value FROM controls WHERE name='fail_next'").fetchone()[0]:
                db.execute("UPDATE controls SET value=value-1 WHERE name='fail_next'")
                raise SyncFailure("Synthetic upstream 503")
            if publish: publish(sku,qty)
            db.execute("UPDATE stock SET channel=? WHERE sku=?",(qty,sku))
            db.execute("UPDATE jobs SET status='done',attempts=?,error='' WHERE id=?",(attempt,job["id"]))
            log(db,"synchronized",job["id"],f"{sku} = {qty}")
        except SyncFailure as error:
            status="dead" if attempt>=4 else "retry"
            db.execute("UPDATE jobs SET status=?,attempts=?,due=?,error=? WHERE id=?",(status,attempt,now+max(error.delay,2**attempt),str(error),job["id"]))
            log(db,"failure",job["id"],str(error))


def recover(db):
    db.execute("UPDATE jobs SET status='queued',attempts=0,due=0 WHERE status='dead'")


def reconcile(db):
    for row in db.execute("SELECT sku FROM reconciliation WHERE difference<>0"):
        if not db.execute("SELECT 1 FROM jobs WHERE sku=? AND status IN ('retry','queued','dead')",(row[0],)).fetchone():
            db.execute("INSERT INTO jobs(sku) VALUES(?)",(row[0],))


def snapshot(db):
    def rows(sql):
        return [dict(row) for row in db.execute(sql)]
    return {"metrics":dict(db.execute("""SELECT (SELECT count(*) FROM orders) orders,
        (SELECT count(*) FROM audit WHERE kind='synchronized') successes,
        (SELECT count(*) FROM audit WHERE kind='failure') failures,
        (SELECT count(*) FROM reconciliation WHERE difference<>0) discrepancies""").fetchone()),
        "inventory":rows("SELECT * FROM reconciliation ORDER BY sku"),
        "orders":rows("SELECT * FROM orders ORDER BY rowid DESC LIMIT 40"),
        "validation":rows("SELECT * FROM order_reconciliation ORDER BY external_id DESC LIMIT 40"),
        "events":rows("SELECT * FROM audit ORDER BY id DESC LIMIT 60"),
        "queue":rows("SELECT * FROM jobs WHERE status<>'done' ORDER BY id DESC LIMIT 40")}


def demo_action(db, action):
    sku="AC-PACK"
    if action=="order":
        ref=uuid4().hex[:12]
        receive(db,"shopify","evt-"+ref,ref,{sku:2},"club")
        drain(db)
    elif action=="duplicate":
        row=db.execute("SELECT event_id,external_id FROM receipts WHERE platform='shopify' ORDER BY rowid DESC LIMIT 1").fetchone()
        if not row: raise ValueError("Place an order first")
        receive(db,"shopify",*row,{sku:2})
    elif action=="failure":
        db.execute("UPDATE controls SET value=1 WHERE name='fail_next'")
        log(db,"fault","sandbox","Next inventory write will return 503")
    elif action=="inventory":
        db.execute("UPDATE stock SET erp=erp+5 WHERE sku=?",(sku,))
        db.execute("INSERT INTO jobs(sku) VALUES(?)",(sku,))
        drain(db)
    elif action=="drift":
        db.execute("UPDATE stock SET channel=channel+3 WHERE sku=?",(sku,))
        log(db,"drift",sku,"Synthetic channel adjustment +3")
    elif action in ("retry","reconcile"):
        recover(db)
        if action=="reconcile": reconcile(db)
        drain(db,force=True)
    elif action=="fulfill":
        row=db.execute("SELECT external_id FROM orders WHERE status='received' ORDER BY rowid LIMIT 1").fetchone()
        if not row: raise ValueError("Place an unfulfilled order first")
        db.execute("UPDATE orders SET status='fulfilled' WHERE platform='shopify' AND external_id=?",row)
        log(db,"fulfilled",row[0],"Demo shipment recorded")
    else: raise ValueError("Unknown action")
