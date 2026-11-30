"""Build Shopify upload and WordPress Playground packages from native sources."""
import json, zipfile
from pathlib import Path
from urllib.parse import quote
root=Path(__file__).resolve().parents[1]
out=root/"release"
out.mkdir(exist_ok=True)
for name,folder,prefix in [("alpine-shopify","shopify",""),("alpine-field","wordpress/theme","alpine-field/"),("alpine-operations","wordpress/plugin","alpine-field/")]:
    with zipfile.ZipFile(out/(name+".zip"),"w",zipfile.ZIP_DEFLATED) as archive:
        for file in sorted((root/folder).rglob("*")):
            if file.is_file(): archive.write(file,prefix+file.relative_to(root/folder).as_posix())
base="https://raw.githubusercontent.com/SEblakebrown/blake-portfolio/feature/alpine-commerce-showcase/alpine/release/"
steps=[{"step":"installPlugin","pluginData":{"resource":"wordpress.org/plugins","slug":"woocommerce"},"options":{"activate":True}},
       {"step":"installPlugin","pluginData":{"resource":"url","url":base+"alpine-operations.zip"},"options":{"activate":True}},
       {"step":"installTheme","themeData":{"resource":"url","url":base+"alpine-field.zip"},"options":{"activate":True}},
       {"step":"runPHP","code":"<?php require '/wordpress/wp-load.php';\n"+(root/"wordpress/seed.php").read_text(encoding="utf8").split("<?php",1)[1]}]
(out/"blueprint.json").write_text(json.dumps({"landingPage":"/","login":False,"features":{"networking":True},"steps":steps}),encoding="utf8")
