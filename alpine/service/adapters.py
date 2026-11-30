"""Server-side clients. Only attach a dedicated synthetic vendor test store."""
import json
import os
from uuid import NAMESPACE_URL, uuid5
import httpx
from .ledger import SyncFailure


def request(method, url, **kwargs):
    if not url.startswith("https://"):
        raise SyncFailure("TLS required")
    try:
        response=httpx.request(method,url,timeout=10,**kwargs)
        if response.status_code==429:
            wait=response.headers.get("Retry-After","2")
            raise SyncFailure("Upstream rate limit",int(wait) if wait.isdigit() else 2)
        if not response.is_success:
            raise SyncFailure(f"Upstream HTTP {response.status_code}")
        return response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise SyncFailure("Invalid or unavailable upstream response") from error


def graphql(query, variables):
    result=request("POST","https://"+os.environ["SHOPIFY_DOMAIN"]+"/admin/api/2026-10/graphql.json",
        headers={"X-Shopify-Access-Token":os.environ["SHOPIFY_TOKEN"]},json={"query":query,"variables":variables})
    if result.get("errors"):
        throttled=any(e.get("extensions",{}).get("code")=="THROTTLED" for e in result["errors"])
        raise SyncFailure("GraphQL throttled" if throttled else "GraphQL request rejected",3 if throttled else 0)
    return result["data"]


def woo(method,path,**kwargs):
    return request(method,os.environ["WOO_URL"].rstrip("/")+"/wp-json/wc/v3/"+path,
        auth=(os.environ["WOO_KEY"],os.environ["WOO_SECRET"]),**kwargs)


def catalog(platform):
    if platform=="woo":
        page=1
        while True:
            products=woo("GET","products",params={"per_page":100,"page":page})
            yield from ({"sku":p["sku"],"id":p["id"]} for p in products)
            if len(products)<100: break
            page+=1
    else:
        after=None
        while True:
            data=graphql("query($after:String){productVariants(first:100,after:$after){nodes{sku inventoryItem{id}} pageInfo{hasNextPage endCursor}}}",{"after":after})["productVariants"]
            yield from ({"sku":v["sku"],"id":v["inventoryItem"]["id"]} for v in data["nodes"])
            if not data["pageInfo"]["hasNextPage"]: break
            after=data["pageInfo"]["endCursor"]


def mapping(sku):
    with open(os.environ["SKU_MAP"], encoding="utf-8") as source:
        entry=json.load(source).get(sku)
    if not entry: raise SyncFailure("Missing vendor mapping")
    return entry


def quantity(sku):
    entry=mapping(sku)
    if entry["platform"]=="woo":
        return int(woo("GET",f"products/{int(entry['id'])}")["stock_quantity"])
    data=graphql("""query($id:ID!,$location:ID!){inventoryItem(id:$id){inventoryLevel(locationId:$location){quantities(names:["available"]){quantity}}}}""",
        {"id":entry["id"],"location":entry["location"]})
    level=(data.get("inventoryItem") or {}).get("inventoryLevel")
    if not level: raise SyncFailure("Inventory level unavailable")
    return level["quantities"][0]["quantity"]


def publish(sku,target):
    entry=mapping(sku)
    previous=quantity(sku)
    if target==previous: return
    if entry["platform"]=="woo":
        updated=woo("PUT",f"products/{int(entry['id'])}",json={"manage_stock":True,"stock_quantity":target})
        if updated["stock_quantity"]!=target: raise SyncFailure("WooCommerce write mismatch")
        return
    # A fresh operation id allows later independent transitions between the same quantities.
    from uuid import uuid4
    key=str(uuid4())
    result=graphql("""mutation($input:InventorySetQuantitiesInput!,$key:String!){
      inventorySetQuantities(input:$input) @idempotent(key:$key){userErrors{code}}}""",
      {"input":{"name":"available","reason":"correction","quantities":[{"inventoryItemId":entry["id"],"locationId":entry["location"],"quantity":target,"changeFromQuantity":previous}]},"key":key})
    if result["inventorySetQuantities"]["userErrors"]: raise SyncFailure("Shopify inventory mutation rejected")


def normalize(payload):
    order=str(int(payload["id"]))
    items={}
    for row in payload["line_items"]:
        sku=row["sku"]
        qty=row["quantity"]
        if not isinstance(sku,str) or type(qty) is not int or qty<=0: raise ValueError("Invalid line")
        items[sku]=items.get(sku,0)+qty
    return order,items
