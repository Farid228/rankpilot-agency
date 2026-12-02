"""Builds .streamlit/secrets.toml from the service-account JSON key.
Usage:  python make_secrets.py "C:\\path\\to\\key.json"
The key is never printed."""
import json, pathlib, sys

SHEET_ID = "1piwKMTV5t685mDDCzKw9z1E2Xuzcedd-tc28sY9nxWA"

if len(sys.argv) != 2:
    sys.exit('Usage: python make_secrets.py "C:\\path\\to\\key.json"')
raw = pathlib.Path(sys.argv[1]).read_text(encoding="utf-8")
info = json.loads(raw)  # validates the file
assert info.get("type") == "service_account", "This is not a service-account key file"
out = pathlib.Path(".streamlit")
out.mkdir(exist_ok=True)
text = f"SHEET_ID = \"{SHEET_ID}\"\nGOOGLE_SERVICE_ACCOUNT_JSON = '''\n{json.dumps(info)}\n'''\n"
(out / "secrets.toml").write_text(text, encoding="utf-8")
print("OK: .streamlit/secrets.toml written for", info["client_email"])
