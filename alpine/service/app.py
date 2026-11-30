import asyncio
import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from . import adapters
from .ledger import ROOT, SyncFailure, demo_action, drain, log, receive, reconcile, recover, snapshot, transaction

DATA=Path(os.environ.get("DATA_DIR","data"))
DATA.mkdir(exist_ok=True,parents=True)
KEY=os.environ.get("SESSION_SECRET") or secrets.token_hex(32)
LIVE=os.environ.get("VENDOR_TEST_MODE")=="enabled"
VENDOR=DATA/"vendor.sqlite3"


def scheduler():
    if LIVE:
        with transaction(VENDOR) as db: drain(db,adapters.publish)
    for path in DATA.glob("demo-*.sqlite3"):
        if time.time()-path.stat().st_mtime>86400:
            path.unlink(missing_ok=True)
        else:
            with transaction(path) as db: drain(db)


@asynccontextmanager
async def lifespan(app):
    async def loop():
        while True:
            await asyncio.sleep(30)
            try: await asyncio.to_thread(scheduler)
            except (OSError,SyncFailure) as err:
                import logging
                logging.getLogger("alpine").warning("scheduler: %s",type(err).__name__)
    task=asyncio.create_task(loop())
    yield
    task.cancel()
    with suppress(asyncio.CancelledError): await task


app=FastAPI(title="Alpine field operations",version="1.0",lifespan=lifespan)
app.mount("/assets",StaticFiles(directory=ROOT/"design"),name="assets")


def signed(s):
    return hmac.new(KEY.encode(),s.encode(),hashlib.sha256).hexdigest()


def sandbox(req,res):
    token=req.cookies.get("alpine_demo","")
    sid,_,signature=token.partition(".")
    if not re.fullmatch("[a-f0-9]{32}",sid) or not hmac.compare_digest(signature,signed(sid)):
        if len(list(DATA.glob("demo-*.sqlite3")))>=500:
            raise HTTPException(429,"Demo capacity reached")
        sid=secrets.token_hex(16)
        res.set_cookie("alpine_demo",sid+"."+signed(sid),httponly=True,samesite="strict",secure=req.url.scheme=="https",max_age=86400)
    return DATA/("demo-"+sid+".sqlite3")


@app.get("/")
def dashboard(): return FileResponse(ROOT/"design/dashboard.html")


@app.get("/health")
def health():
    with transaction(DATA/"health.sqlite3") as db: db.execute("SELECT 1").fetchone()
    return {"database":"ready","adapter":"synthetic","vendor_test_enabled":LIVE}


@app.get("/api/demo")
def demo(req:Request,response:Response):
    response.headers["Cache-Control"]="no-store"
    with transaction(sandbox(req,response)) as db: return snapshot(db)


@app.post("/api/demo/{action}")
def operate(action:str,req:Request,response:Response):
    origin=req.headers.get("origin")
    if req.headers.get("x-alpine-demo")!="1" or (origin and urlsplit(origin).netloc!=req.url.netloc):
        raise HTTPException(403,"Same-origin demo request required")
    response.headers["Cache-Control"]="no-store"
    try:
        with transaction(sandbox(req,response)) as db:
            demo_action(db,action)
            return snapshot(db)
    except ValueError as error: raise HTTPException(409,str(error)) from error


def guard(req):
    token=os.environ.get("OPS_TOKEN","")
    if not LIVE or not token or not hmac.compare_digest(req.headers.get("authorization",""),"Bearer "+token):
        raise HTTPException(403,"Operator access required")


@app.get("/api/ops/catalog/{platform}")
def mappings(platform:str,req:Request):
    guard(req)
    if platform not in ("shopify","woo"): raise HTTPException(404)
    return list(adapters.catalog(platform))


@app.post("/api/ops/{action}")
def ops(action:str,req:Request):
    guard(req)
    if action not in ("sync","retry","reconcile"): raise HTTPException(404)
    with transaction(VENDOR) as db:
        if action=="retry": recover(db)
        if action=="reconcile":
            with open(os.environ["SKU_MAP"],encoding="utf-8") as source:
                for sku in json.load(source):
                    db.execute("UPDATE stock SET channel=? WHERE sku=?",(adapters.quantity(sku),sku))
            reconcile(db)
        drain(db,adapters.publish,force=True)
        return snapshot(db)


@app.post("/webhooks/{platform}")
async def webhook(platform:str,req:Request):
    if not LIVE or platform not in ("woo","shopify"): raise HTTPException(404)
    shop=platform=="shopify"
    secret=os.environ.get("SHOPIFY_WEBHOOK_SECRET" if shop else "WOO_WEBHOOK_SECRET","")
    body=bytearray()
    async for chunk in req.stream():
        body.extend(chunk)
        if len(body)>1_000_000: raise HTTPException(413)
    signature=base64.b64encode(hmac.digest(secret.encode(),body,"sha256")).decode()
    if not secret or not hmac.compare_digest(signature,req.headers.get("x-shopify-hmac-sha256" if shop else "x-wc-webhook-signature","")):
        raise HTTPException(401,"Invalid signature")
    topic=req.headers.get("x-shopify-topic" if shop else "x-wc-webhook-topic","")
    if shop and req.headers.get("x-shopify-shop-domain")!=os.environ.get("SHOPIFY_DOMAIN"): raise HTTPException(403)
    if topic not in (("orders/create","orders/fulfilled") if shop else ("order.created","order.updated")): raise HTTPException(422,"Unsupported topic")
    event=req.headers.get("x-shopify-event-id" if shop else "x-wc-webhook-delivery-id")
    try:
        payload=json.loads(body)
        order,items=adapters.normalize(payload)
        with transaction(VENDOR) as db:
            outcome=receive(db,platform,event,order,items)
            if topic=="orders/fulfilled" or payload.get("status")=="completed":
                db.execute("UPDATE orders SET status='fulfilled' WHERE platform=? AND external_id=?",(platform,order))
                log(db,"fulfilled",order,"Vendor fulfillment reported")
            return {"result":outcome}
    except (ValueError,TypeError,KeyError) as error: raise HTTPException(422,"Invalid or unmapped order") from error
