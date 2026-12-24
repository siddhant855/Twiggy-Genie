"""Generate server-only settings locally without echoing credentials."""

import getpass
import os
import secrets
from urllib.parse import urlsplit

from app.catalogue import ROOT


def main():
    path=ROOT/".env"
    if path.exists():
        raise SystemExit(".env already exists. Edit it manually to preserve your credentials.")
    url=getpass.getpass("Supabase session pooler URI with encoded password (hidden): ").strip()
    uri=urlsplit(url)
    if uri.scheme not in ("postgres","postgresql") or not uri.hostname or not uri.password:
        raise SystemExit("Expected a PostgreSQL connection URI including a password.")
    if "[" in url or "]" in url or any(c.isspace() for c in url) or uri.fragment or "'" in url:
        raise SystemExit("Replace password placeholders and URL-encode reserved characters first.")
    if uri.hostname not in ("localhost","127.0.0.1") and "sslmode=" not in uri.query:
        url+=("&" if uri.query else "?")+"sslmode=require"
    groq=getpass.getpass("Groq API key (hidden, Enter for local-only mode): ").strip()
    if any(c.isspace() for c in groq) or "'" in groq:
        raise SystemExit("Unexpected characters in Groq key.")
    text=(ROOT/".env.example").read_text(encoding="utf-8")
    settings={"DATABASE_URL":url,"JWT_SECRET":secrets.token_urlsafe(48),"GROQ_API_KEY":groq}
    for key,value in settings.items():
        text=text.replace("\n"+key+"=\n","\n"+key+"='"+value+"'\n")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:
        f.write(text)
    print("Saved private .env. Never share it or commit it.")


if __name__=="__main__":
    main()
