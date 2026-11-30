"""Capture real ledger evidence to stdout from a fresh temporary database."""
import json
import tempfile
from pathlib import Path
from service.ledger import transaction,demo_action,receive,drain,snapshot
with tempfile.TemporaryDirectory() as temp, transaction(Path(temp)/"case.db") as db:
    def checkpoint(name):
        row=db.execute("SELECT * FROM reconciliation WHERE sku='AC-PACK'").fetchone()
        print(json.dumps({"stage":name,"inventory":dict(row),"metrics":snapshot(db)["metrics"]}))
    checkpoint("initial")
    demo_action(db,"failure")
    receive(db,"shopify","demo-event-01","demo-order-01",{"AC-PACK":2},"club")
    drain(db);checkpoint("503")
    receive(db,"shopify","demo-event-01","demo-order-01",{"AC-PACK":2},"club")
    checkpoint("duplicate")
    demo_action(db,"retry");checkpoint("recovered")
    print(json.dumps(snapshot(db)["validation"]))
    for row in reversed(snapshot(db)["events"]): print(json.dumps(row))
