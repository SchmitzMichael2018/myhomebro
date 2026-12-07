# Quote-first website design release

The production quote cart and website-request owner SMS are separately disabled by default. The self-service menu editor is selectable only by authenticated staging customers with a restaurant inquiry for a compatible existing site. Website checkout initiation and reconciliation remain unavailable in production for this release.

| Setting | Production rollout |
| --- | --- |
| `DEPLOYMENT_ENVIRONMENT` | Confirm the app reports `production` |
| `WEBSITE_QUOTE_CART_PRODUCTION_ENABLED` | Enable only after launch approval |
| `WEBSITE_REQUEST_STAFF_EMAIL` | Configure the approved staff inbox and verify the existing Postmark sender and server |
| `WEBSITE_REQUEST_OWNER_SMS_PRODUCTION_ENABLED` | Enable only after approval, verified sender scope, consent, routing, and cost |
| `WEBSITE_REQUEST_OWNER_SMS_TO` | Configure the approved E.164 recipient through the private production environment |
| `WEBSITE_SERVICE_STRIPE_LIVE_ENABLED` | Keep false |

Use the approved production Postmark and Twilio credentials already provided by the deployment environment. Verify the selected sender or Messaging Service and the recipient’s consent in production. Keep Twilio request-body logging disabled. Keep staging secrets separate. The website request SMS audit records the project ID and status, with a blank recipient field. The staging flags do not activate these features in production.

## Database and deployment

Review the production migration plan and the existing migration ledger. Against the repository baseline, this candidate introduces website workspace migrations 0335–0338 for proposal and payment metadata and the quote snapshot. Staging already used a divergent migration graph. If production also has newer migrations or a competing leaf, reconcile the graph in the candidate and rehearse the exact migration plan from a copy before deployment. Do not use fake migrations to skip schema verification.

Before deploying, back up the database, private web-design uploads, the current frontend assets and Vite manifest, and deployment configuration. Verify restore access and record the deployed code revision. Build the frontend from the approved candidate. Apply the preflighted migrations, load the assets, and verify production health with both new switches off.

## After approval

Enable the quote cart and, once the messaging preflight passes, the owner SMS switch. Submit one designated fictional brief from the live website. Confirm one staff-review record and one audit event per channel. Ask the owner to confirm exactly one email and one text reached them. Verify the project has no checkout action. Keep checkout, tax, and payment receipt reconciliation for the separate release.

The SMS switch can be turned off independently by setting `WEBSITE_REQUEST_OWNER_SMS_PRODUCTION_ENABLED=false` and reloading the production worker. For rollback of availability, turn off the quote cart switch and reload. Preserve the database and saved quote snapshots. If a code rollback is needed, restore the prior deployment revision and assets as a unit and leave the additive schema in place if compatible. A database restore requires reconciliation of writes since the backup.

The planned provider traffic is one staff email, the existing customer confirmation email, and one owner SMS per new submitted brief. Check actual account pricing before a paid smoke test.
