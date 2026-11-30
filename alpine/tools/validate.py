"""Check catalog invariants, section schemas and template references."""
import csv,json,re
from pathlib import Path
root=Path(__file__).resolve().parents[1]
theme=root/"shopify"
for path in theme.rglob("*.json"):
    obj=json.loads(path.read_text(encoding="utf8"))
    if path.parent.name=="templates":
        for name in obj["order"]: assert (theme/"sections"/(obj["sections"][name]["type"]+".liquid")).exists()
for path in (theme/"sections").glob("*.liquid"):
    json.loads(re.search(r"{% schema %}(.*?){% endschema %}",path.read_text(encoding="utf8"),re.S)[1])
with (root/"catalog/shopify-products.csv").open() as source: products=list(csv.DictReader(source))
assert len({p["Handle"] for p in products})==12
assert len({p["Variant SKU"] for p in products})==len(products)
for product in products:
    if product["Type"]: assert (theme/"assets"/("product-"+product["Type"]+".webp")).exists()
print(f"Validated {len(products)} SKU rows, 12 product handles, template dependencies and JSON settings.")

