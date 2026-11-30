import asyncio
import base64
import hashlib
import hmac
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
import httpx
from service import app as api
from service import adapters
from service.ledger import demo_action, drain, receive, recover, snapshot, transaction

class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db=Path(self.temp.name)/"case.db"

    def test_incident(self):
        with transaction(self.db) as db:
            demo_action(db,"failure")
            receive(db,"shopify","E001","T001",{"AC-PACK":2},"club")
            drain(db)
            self.assertEqual(snapshot(db)["queue"][0]["status"],"retry")
            self.assertEqual(receive(db,"shopify","E001","T001",{"AC-PACK":2},"club"),"duplicate")
            self.assertEqual(db.execute("SELECT erp,channel FROM stock WHERE sku='AC-PACK'").fetchone()[:],(22,24))
            demo_action(db,"retry")
        with transaction(self.db) as db:
            state=snapshot(db)
            self.assertEqual(state["metrics"],dict(orders=1,successes=1,failures=1,discrepancies=0))
            self.assertEqual(state["validation"][0]["line_total"],23040)
            self.assertEqual(state["validation"][0]["total_cents"],23040)
            self.assertEqual(state["queue"],[])
            self.assertEqual({r["kind"] for r in state["events"]},{"fault","accepted","failure","duplicate","synchronized"})

    def test_concurrent_business_duplicate(self):
        with transaction(self.db): pass
        def deliver(i):
            with transaction(self.db) as db: return receive(db,"woo",str(i),"1",{"AC-WALK":1})
        with ThreadPoolExecutor(4) as pool: results=list(pool.map(deliver,range(12)))
        self.assertEqual(results.count("accepted"),1)
        with transaction(self.db) as db:
            self.assertEqual(db.execute("SELECT erp FROM stock WHERE sku='AC-WALK'").fetchone()[0],7)

    def test_atomic_rollback(self):
        with self.assertRaises(ValueError),transaction(self.db) as db:
            receive(db,"shopify","1","a",{"AC-PACK":1,"UNKNOWN":1})
        with transaction(self.db) as db:
            self.assertEqual(snapshot(db)["orders"],[])
            self.assertEqual(db.execute("SELECT count(*) FROM receipts").fetchone()[0],0)

    def test_dead_letter_recovery(self):
        with transaction(self.db) as db:
            receive(db,"shopify","1","a",{"AC-PACK":1})
            db.execute("UPDATE controls SET value=4")
            for _ in range(4): drain(db,force=True)
            self.assertEqual(snapshot(db)["queue"][0]["status"],"dead")
            recover(db);drain(db)
            self.assertEqual(snapshot(db)["queue"],[])

    def test_drift(self):
        with transaction(self.db) as db:
            demo_action(db,"drift")
            self.assertEqual(snapshot(db)["metrics"]["discrepancies"],1)
            demo_action(db,"reconcile")
            self.assertEqual(snapshot(db)["metrics"]["discrepancies"],0)

    def test_woo_pagination(self):
        with patch.object(adapters,"woo",side_effect=[[{"sku":"A","id":1}]*100,[{"sku":"B","id":2}]]) as client:
            self.assertEqual(len(list(adapters.catalog("woo"))),101)
            self.assertEqual(client.call_args.kwargs["params"]["page"],2)

    def test_http(self):
        async def check():
            with patch.object(api,"DATA",Path(self.temp.name)),patch.object(api,"VENDOR",self.db),patch.object(api,"LIVE",True),patch.dict("os.environ",{"SHOPIFY_WEBHOOK_SECRET":"synthetic-fixture","SHOPIFY_DOMAIN":"example.myshopify.com"}):
                transport=httpx.ASGITransport(app=api.app)
                async with httpx.AsyncClient(transport=transport,base_url="http://test") as c:
                    self.assertEqual((await c.get("/health")).status_code,200)
                    await c.get("/api/demo")
                    self.assertEqual((await c.post("/api/demo/order")).status_code,403)
                    self.assertEqual((await c.post("/api/demo/order",headers={"x-alpine-demo":"1"})).json()["metrics"]["orders"],1)
                    c.cookies.clear()
                    self.assertEqual((await c.get("/api/demo")).json()["metrics"]["orders"],0)
                    self.assertEqual((await c.post("/api/ops/sync")).status_code,403)
                    body=b'{"id":123,"line_items":[{"sku":"AC-PACK","quantity":2}]}'
                    hdr={"x-shopify-event-id":"evt","x-shopify-shop-domain":"example.myshopify.com","x-shopify-topic":"orders/create"}
                    self.assertEqual((await c.post("/webhooks/shopify",content=body,headers=hdr)).status_code,401)
                    hdr["x-shopify-hmac-sha256"]=base64.b64encode(hmac.digest(b"synthetic-fixture",body,"sha256")).decode()
                    for expected in ["accepted","duplicate"]:
                        self.assertEqual((await c.post("/webhooks/shopify",content=body,headers=hdr)).json()["result"],expected)
        asyncio.run(check())
