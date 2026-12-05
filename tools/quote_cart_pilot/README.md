# Offline website quote-cart pilot

Run from the repository root with Python 3:

```text
python tools/quote_cart_pilot/pilot.py --db PATH_TO_A_NEW_DISPOSABLE_SQLITE_FILE
python -m unittest discover -s tools/quote_cart_pilot -v
```

Open http://127.0.0.1:8766 and submit a fictional restaurant request. The server stores a pricing and scope snapshot from catalog IDs, then offers a separate simulated staff review. Repeated submissions of the same request ID preserve the first snapshot. Stop with Ctrl+C. Keep the database outside the repository.

The standalone pilot is loopback-only and uses a disposable SQLite file and simulated staff review.

The application integration is stacked on website workflow PR #49. To review it offline, set `WEBSITE_QUOTE_CART_ENABLED=true` on a local backend using a disposable database. Open `/webdesign/dashboard?template=restaurant-food`, select example services, sign in as a fictional customer, save the request, and choose **Request my quote**. In Django admin, open the submitted website project and select **Prefill proposal scope for review**. Staff still choose the final dollar amount and terms through the existing proposal editor. The prefill link changes only the form's initial contents, and the cart itself never starts checkout.

The gated application catalog uses the draft $500 and $950 package examples with fictional extras. Leave the feature disabled in production. Run `python scripts/check-website-dashboard.py` for the isolated backend suite and `npx playwright test tests/website-quote-cart.spec.js` from `frontend` for the mobile browser fixture. Hosted menu publication and restoration are separate checks. Production hostname rules stay unchanged.
