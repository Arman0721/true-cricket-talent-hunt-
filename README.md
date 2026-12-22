# True Cricket Talent Hunt

The Python application serves the public website, trial registration, payment status, results and the administration panel. It supports managed PostgreSQL on Vercel and a local PostgreSQL instance for development. GitHub Pages cannot run the Python server.

## Deploy on Vercel

The original host `true-cricket-talent-hunt.vercel.app` temporarily redirects to the same path on `true-cricket-talent-hunt-hg7f.vercel.app`, the production deployment connected to Neon. The rule in `vercel.json` applies only to the original host. Manage database and checkout settings on the destination project. If moving back, verify the original project's database connection on its deployment URL before removing the redirect.

1. Import the repository root with Python auto-detection. Leave the build command and output directory at their defaults. Vercel loads the top-level `handler` class from `server.py`. The images, styles and scripts are in `assets/` so the handler can serve CMS overrides at the same URLs.
2. Connect a dedicated PostgreSQL database through Vercel Storage (for example Neon). In Settings → Environment Variables, set `DATABASE_URL` or `POSTGRES_URL` to its provider-supplied connection string with TLS. Prefer a pooled URL. The role needs permission to create and update tables. Keep production data separate from preview deployments.
3. Set `TCTH_ADMIN_PASSWORD` to a unique secret of at least 12 characters for the first start. Use the production environment for production secrets. Keep credentials out of Git. Redeploy after setting the variables.
4. Visit `/` to initialize the database, then log in at `/admin/` as `admin123`. Set up UPI receiving details before accepting payments. Check the registration form, `/status/` and the admin dashboard. Once initialized, changing the environment value does not reset the password. Use the admin password screen.
5. Configure backups at the PostgreSQL provider. A Git push deploys code only. Existing registrations, uploaded media and private settings require a separate secure migration if moving databases.

Without database configuration, the public pages display the bundled site with registration disabled. Admin sign-in, player queries and writes require a working PostgreSQL connection. Requests that exceed Vercel's function payload limit may be rejected before reaching the app. Reduce image or spreadsheet sizes if uploads fail.

Run `python vercel_test.py` after installing local requirements to check the handler with temporary test data and no external services.

### Neon connection checks

If login is unavailable, check the production project that serves your domain. Under Storage, confirm that its Neon integration applies to Production. In Environment Variables verify that the project receives a database URL, then redeploy the latest commit. Admin login shows a persistent setup message and a retry button. A sign-in prompt on the dashboard API (HTTP 401 without a session) means database initialization completed.

Use `DATABASE_URL` as the preferred setting. Other supported settings include `POSTGRES_URL`, `DATABASE_URL_UNPOOLED`, `POSTGRES_URL_NON_POOLING`, Neon or Storage prefixed URLs and complete `PGHOST`, `PGDATABASE`, `PGUSER`, `PGPASSWORD` sets. Set only credentials for the target database. Updating a different Vercel project or a preview environment does not change Production.

## Run a clean checkout

Use a Linux x86-64 machine, Python 3.12 and an ordinary non-root account. Keep the checkout in a short path for PostgreSQL's Unix socket. Run the commands from the repository root.

```sh
python -m pip install --target vendor -r requirements-local.txt
python server.py
```

On first start, set a unique password when prompted. For unattended setup supply TCTH_ADMIN_PASSWORD through your hosting provider's secret store on first run. The login ID is admin123. Restarting with a different environment value does not change an existing password.

Open http://localhost:3000/ for the site, /status/ for players and /admin/ for administration. The server listens on all interfaces. Use an isolated development machine or a protected network and HTTPS before exposing it. Do not serve the checkout as static files.

A fresh database loads public site content from site.json. Later CMS edits live in PostgreSQL. No player records, private payment settings or credentials are included. Configure your receiving account in UPI settings and verify it before enabling checkout. The optional DB_FILE variable is for a trusted legacy SQLite import into a new installation only. Leave it unset for normal use.

## Local operations

The PostgreSQL data directory is .pg. Keep its permissions at 0700. The original players.sqlite is a migration source only. Do not overwrite or delete .pg to reset the app. The server checks for a missing daily UTC backup on startup and hourly while running. The newest 14 custom format dumps are retained in .pg-backups on the same machine. Use pg_restore into a separate database to test recovery. Arrange offsite backup and a managed production database before public deployment.

Change the initial administrator password under Password before wider use. The administrator can review UPI settings, turn off checkout, update site content and manage records. Sign out on shared devices. Player ID and mobile number grant access to a profile. They should be treated as private. There is no SMS verification or email delivery.

## Registration options

Full payment collects the role fee online. The player owes nothing at the ground. Partial payment collects a separate ₹199 token, with the entire role fee due at the ground. At the current rates the partial totals are ₹1,198 or ₹1,398. Both plans include one free T-shirt at the ground after approval. Role fees are stored per registration. Pre-existing registrations retain their original charges.

In Registrations, open the player’s payment tab to record the ground receipt and T-shirt collection after approving the online payment. Verify the separate ground receipt before marking the balance paid. A full payment cannot be charged a ground fee. Changes appear on Payment Status. Keep the cash and bank records for reconciliation.

The player guides at /policies/ cover the minimum age of 12, registration by guardians for players under 18, the selection process and individual refund review. Set a public support contact in Site settings. Until then, players are directed to their trial invitation.

## Reconciliation

A player gets a unique ID before payment. Look up existing player IDs under Registrations. A reference is a claim, not proof of credit. Use Payments to match the recipient, exact credited amount and 12-digit UTR against a successful entry in the receiving bank's own records. Never approve based on a screenshot alone. Use Decline for a mismatch. Approve and Decline act immediately. The submitted UTR is visible in the authenticated administrator panel only. Only approval completes a paid registration. Setting a fee to zero makes that role free. Manual review does not initiate transfers or refunds. Verify the configured receiving UPI ID and display name before accepting funds.

Pending reviews cannot be archived. Archived profiles are disabled and can be restored. Delete is available for every registration in Registrations and Archive. Confirm with the current administrator password. The server checks the record version, revokes status and receipt access, removes attendance and results and reserves the old player ID. Financial records, proofs and audit history are retained. Linked registrations are anonymised and cannot be restored. Review incoming payments before deleting. Past backups expire separately.

After payment approval, use Payment Status, enter the registration ID, open View receipt, confirm the registered mobile number and choose Download Receipt. The PDF is generated on demand with the current registration, payment, schedule and ground fee details. Receipt data is private and excluded from the public ID lookup.

Ask TCTH is a browser-based trial assistant. It fits a TF-IDF nearest-neighbour classifier to labelled questions, the current FAQs and public guide headings from /assistant. It answers trial questions using published information and offers a WhatsApp handoff. It has no external model charges or API key. Unknown topics may require the team.

The conversation stays in the browser. The assistant uses the same public registration, payment status and result endpoints as the ordinary website. Only a confirmed registration creates an application. The checkout and approval process is unchanged. Use Clear conversation when sharing a device. The assistant cannot view the roster, approve payments or use staff operations.

Site settings → WhatsApp support controls WhatsApp. Set a ten-digit Indian mobile number or an international number with country code. Leave the field blank to hide the widget. Quick answers run locally. The player chooses whether to open WhatsApp and send a message to the support team.


## Website controls

Use Registrations → Add player for staff entries. In UPI settings add one row per receiving account and select a single active ID. An optional saved QR must match the active account’s UPI ID and have no fixed amount. Checkout always generates a new amount-specific QR and UPI link for the active ID. The server decodes uploaded QR images locally using Pillow and zxing-cpp. It checks the UPI payment address but cannot verify ownership or bank settlement.

Site settings controls public registration, contact details, announcements and carousel timing. Homepage publishes 1–12 slides together. Use Custom pages for footer pages and Page editor for per-page photo overrides and additional sections. Photo uploads allow 2.5 MB per file. Save batches below 12 MB. Site changes appear on open pages after the next refresh check when no form is active.

## Registrations and trial results

Use Registrations → Add player to register a player. Choose the correct payment option and mark the displayed amount received only after confirming the funds. Click a row to edit the player or record a payment later. Payment methods include Cash, UPI, Bank transfer and Other. UPI requires a 12-digit reference. Keep the phone number current because it protects payment access. Submitted UPI payments must be approved or declined before a manual correction. An approved payment keeps its original amount through a role correction. Review the fee separately under Payment.

Use Result Maker to enter a score out of 100, a manual grade, or both for a player who completed a trial. One registration has one result. Save draft keeps a result private and withdraws a previously published result. Result Check at /status/#result takes a 10-digit registered mobile number without OTP. Anyone with the number can see player names, grades and scores for published results. For shared numbers, multiple published results include the last two ID digits. Blank, archived and unpublished results remain private. Payment Status at /status/ takes the six digits, including leading zeroes, with or without TCTH. It displays the registered name and trial cities alongside payment and registration status.

No grade boundaries are preconfigured. Add each minimum score and its grade, including a row for 0. The highest qualifying minimum wins. Auto-grade shown scores previews filtered players with a score and no manual override. Publish to apply the preview. Saving new boundaries alone leaves live results unchanged.

Download the Excel roster in Result Maker. Fill Score and/or Grade on the first worksheet, then import the .xlsx or a UTF-8 .csv with matching headers. The spreadsheet reader uses openpyxl 3.1.5. Use values in place of formulas. Blank Score and Grade together skip a row. A filled Grade is a manual override. An imported row replaces the result for that ID. An unknown ID, duplicate, invalid score or stale revision stops the batch. Review the preview before publishing. Files are limited to 3 MB and 5,000 data rows per batch.


## Attendance and reports

In Attendance, choose a city, search for players, and mark them Present or Absent. Unmarked clears that city's entry. Apply to shown affects the filtered list. Save attendance commits the pending edits for the selected city together. Attendance changes are logged, and stale writes require a refresh. A registration with several trial cities has separate attendance for each city. The overview counts a player once if present in any registered city.

Use the city, role and attendance filters in Registrations, Payments and Result Maker. With no city selected, attendance matches any of a player's trial cities. CSV exports contain the filtered records and include private data. Keep these files restricted to authorised staff.

## City filters

Use the trial city selector or a city button in Overview, Registrations, Payments or Result Maker. The selected city follows you between those screens during the session. The number on each city button is the registration count before other filters. Each player appears once in All cities and once in each city they chose. Overview's City comparison and its download cover every city. City row shortcuts open the matching registrations or results.

More filters & saved views lets you combine dropdowns and registration dates (inclusive Indian calendar days). Views are stored by screen in this browser and exclude the search text. Reset filters shows all entries. Result counts, the results CSV and automatic grading use the displayed list. The Excel template covers all cities. When importing while a city is selected, include scores only for players currently shown.

Run `python smoke_test.py` to test a separate temporary database, the admin login, the Excel template and both payment options for each role. This test makes no external payment requests.

## Pre-release checks

Install the local requirements and run these commands from the repository root as a non-root user. Each script uses a separate disposable PostgreSQL database.

```sh
python smoke_test.py
python vercel_test.py
python production_test.py
node --check assets/app.js
node --check assets/admin.js
```

The production regression suite submits synthetic forms concurrently, decodes generated QR images, checks recipient switches and duplicate payment references, edits sample content, and exercises 5,000-row result and attendance batches. The Vercel checks include an upgrade from the original schema and session persistence after restart. No test contacts a bank or makes a transfer.

On release, confirm the live recipient in UPI Settings and check the bank statement before approving any reference. A submitted UTR alone does not establish payment. Keep the admin password unique, review the published-results privacy settings with players, and verify the database provider's restore window before opening registrations.

For optional browser coverage, install Playwright with `python -m pip install playwright`, then run `python -m playwright install chromium` and `python browser_test.py`. Set `CHROMIUM_PATH` to use an existing Chromium executable. This checks internal pages at two viewport widths, registration from each status tab, and a delayed dashboard response after logout.

## Player payments and provider controls

Open `/admin/#upi` and use **UPI settings → Payment gateways**. The admin password is required to enable a provider or disable the current one. Enabling PhonePe PG, Direct UPI or YouPI-PG replaces the previous provider for new checkouts. The saved account list is shared and retained. An administrator can pause new payments and still reconcile existing references.

Each authenticated player checkout uses the configured role fee or separate ₹199 token. YouPI generates a payment ID, amount-specific QR and UPI intent. Direct UPI keeps its original flow. Neon stores the order ID, original recipient, amount, provider, time and receipt state in `tcth_live_payments`. An open payment ID can still receive its matching claim after a provider switch. Admin decisions update the order, registration, player status and audit log together.

**Manual verification is required for Direct UPI and YouPI-PG.** The site checks that the 12-digit UTR is not already claimed, and matches the player, payment ID, amount and receiving account against the stored order. Only the receiving bank can confirm credit. Match the UTR, recipient and amount to a successful credit before choosing Approve in Payments or `/gateway/admin/`. Decline allows a new attempt. A UPI ID does not provide bank API access. This integration does not use SMS observers or automatically approve transfers.

## YouPI implementation

The server runs the manual session repository, money, UPI URI and state modules of [YouPI-PG 405327c](https://github.com/youpi-pg/YouPI-PG/tree/405327c27d78ae9d0dccdb1e2d2426cefc359477) in an isolated QuickJS runtime. The source is loaded from a sibling checkout or pinned GitHub revision and verified against SHA-256 digests. Verified modules are cached in private PostgreSQL storage. Temporary SQLite holds one session for the duration of a request. Neon retains the session across deployments. YouPI is experimental. Enabling it first checks the QR parameters and manual review transition without making a transfer.

The test checkout has been retired. `/gateway/` opens the player payment page. `/gateway/admin/` lists live orders for authenticated staff.

## PhonePe PG automatic confirmation

This integration uses [PhonePe Standard Checkout v2](https://developer.phonepe.com/payment-gateway/website-integration/standard-checkout/api-integration/api-integration-website) for one direct merchant. Configure payment methods and the settlement bank in PhonePe Business. Transferring money directly to a saved UPI ID or bank account does not generate a PhonePe PG order.

1. In the PhonePe Business production dashboard, open Developer Settings. Create a [SHA webhook](https://developer.phonepe.com/payment-gateway/website-integration/standard-checkout/api-integration/api-reference/webhook) at `https://true-cricket-talent-hunt-hg7f.vercel.app/api/phonepe/webhook` for `checkout.order.completed` and `checkout.order.failed`. Use dedicated webhook credentials.
2. In the Vercel project serving this domain, add the six Production variables below. Keep secrets private. Redeploy.
3. Open `/admin/#upi` and enable PhonePe PG with the admin password. The server requests a production OAuth token before switching. An authentication failure keeps the previous checkout. Verify webhook delivery and compare a controlled payment with the live merchant dashboard before relying on it. If the site domain changes, update ORIGIN in phonepe.py and the registered webhook together.
4. Review pending orders at `/gateway/admin/`. Check status requests a fresh provider lookup subject to a ten-second cooldown. Keep the same merchant credentials until outstanding orders finish, even after pausing or switching. Never collect a second payment for an unresolved debit.

| Production variable | Source |
| --- | --- |
| PHONEPE_CLIENT_ID | PhonePe live API client |
| PHONEPE_CLIENT_SECRET | Live client secret |
| PHONEPE_CLIENT_VERSION | Numeric client version |
| PHONEPE_MERCHANT_ID | Same account's merchant ID |
| PHONEPE_WEBHOOK_USERNAME | Dedicated SHA webhook username |
| PHONEPE_WEBHOOK_PASSWORD | Dedicated SHA webhook password |

The backend computes the amount in paise from the saved registration. A webhook or returning player's payment page triggers the [Order Status API](https://developer.phonepe.com/payment-gateway/website-integration/standard-checkout/api-integration/api-reference/order-status). Approval requires a matching completed order and completed payment with a unique transaction ID and exact amount. The server records the receipt, verification timestamp and audit event in one database transaction. The live ledger displays times in IST. Failed attempts permit retry. Webhooks never grant credit on their own. A payment confirmation is distinct from settlement, refunds and disputes, which are managed through PhonePe.

Run `python live_payment_test.py` and `python gateway_test.py` with the browser test prerequisites. These checks use disposable data and simulated PhonePe responses without sending money.

## Bank transfers and collections

Use **UPI settings → Bank transfer** to save a receiving account, confirm its number and IFSC and opt in. Transfers appear alongside Direct UPI or YouPI when checkout is enabled. The site validates the format only. Verify the beneficiary separately before enabling. The account is shown to registered players who select bank transfer. Match every IMPS or NEFT reference with the actual credit before approval. For offline collections, select the player’s payment tab to record cash, card terminal, bank transfer or UPI receipts. Never enter card numbers, OTPs or PINs.

The gateway shows confirmed receipts across registrations, including archived receipts. The ledger and CSV filters apply to the latest 500 records with pending reviews prioritised. A manual payment correction can leave an earlier receipt marked Adjusted. Staff and ground receipts are listed separately.

Manual UPI checkouts display a five-minute timer based on the saved order. Expiry hides payment actions until the player requests another QR. It cannot revoke a UPI address or an intent copied into a third-party app. Already-paid players can still submit their reference. New PhonePe PG orders request a five-minute provider expiry.

Players may attach a payment screenshot when submitting their reference or during manual review. Screenshots are resized, re-encoded and kept in private storage. Only authenticated administrators can read them. Compare the exact amount, recipient and reference with the actual bank credit. A screenshot alone cannot confirm a payment.

Run `python collections_test.py` with the browser prerequisites to check checkout expiry, bank transfers, screenshot handling and ground fees using disposable records.
