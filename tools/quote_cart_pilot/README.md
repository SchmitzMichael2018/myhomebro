# Offline website quote-cart pilot

Run from the repository root with Python 3:

```text
python tools/quote_cart_pilot/pilot.py --db PATH_TO_A_NEW_DISPOSABLE_SQLITE_FILE
python -m unittest discover -s tools/quote_cart_pilot -v
```

Open http://127.0.0.1:8766 and submit a fictional restaurant request. The server stores a pricing and scope snapshot from catalog IDs, then offers a separate simulated staff review. Repeated submissions of the same request ID preserve the first snapshot. Stop with Ctrl+C. Keep the database outside the repository.

The sample catalog is fictional. The pilot is loopback-only and uses a stand-alone SQLite file. Staff review is simulated and has no sign-in or proposal integration. Before any integration, agree on the real draft catalog and pre-sale inquiry model, and verify ownership, sign-in continuation, and proposal handoff in the existing app. Use only a fresh fictional restaurant for menu QA. Production hostname rules stay unchanged; staging publication, restoration, and unchanged deployment ID still need separate evidence.
