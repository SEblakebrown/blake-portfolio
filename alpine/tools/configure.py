"""Generate unique local-only bootstrap credentials without printing them."""
from pathlib import Path
import secrets
root=Path(__file__).resolve().parents[1]
with (root/".env").open("x") as dest:
    for line in (root/".env.example").read_text().splitlines():
        if line.split("=")[0] in {"DB_PASSWORD","ADMIN_PASSWORD","SESSION_SECRET","OPS_TOKEN"}:
            line+=secrets.token_urlsafe(32)
        dest.write(line+"\n")
print("Created .env. Keep this file private.")
