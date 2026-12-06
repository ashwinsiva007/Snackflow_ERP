# SnackFlow ERP — 8-Minute Demo Script (`docs/DEMO_SCRIPT.md`)

Follows the exact Section 5 benchmark end-to-end on `http://localhost:3000`.

## Scene 1 — Purchase Raw Material (`production`, Desktop, 1:00)
1. Open `/login`, click **Production** (`production` / `prod123`), sign in.
2. Click **Record Purchase** (`/production/purchases/new`).
3. Select **Kaveri Agro Flour Mills**, item **Flour**, enter Qty `60`, Unit `kg`, Rate `45.00`, click **Post Purchase**.
4. In **Inventory** (`/inventory`), confirm Flour closing = `160.000 kg` and Weighted Avg Rate = `₹43.1250`.

## Scene 2 — Production Run, Variance Preview & Costing (`production`, Desktop, 2:00)
1. Click **Log Run** (`/production/runs/new`). Toggle **தமிழ் / English** briefly to demonstrate Tamil shop-floor labels, then switch back.
2. Select **Murukku 200 g**, Batches `1`, Actual Good Output `188`, Damaged Pouches `6`, Cartons Used `9`.
3. Under Material Issues, enter: Flour `40 kg`, Cooking oil `10.5 L`, Salt and spice mix `1.2 kg`.
4. Click **Preview Variance & Flags**:
   - Point out Yield `-6.0000%` (**FLAGGED**), Cooking oil `+5.0000%` (**FLAGGED**), Cartons `-10.0000%` (**FLAGGED**), and Pouches `194 vs 200 = -3.0000%` (**OK** because tolerance is strictly `> 3%`).
5. Click **Post Production Run**.
6. On the Run Detail page, add overheads:
   - `LABOUR` = `1200.00`
   - `GAS_POWER` = `600.00`
7. Point out Cost Summary: Total `₹5,855.00`, Cost per Good Packet = **`₹31.14`**.
8. Open **Inventory** (`/inventory`): Flour `120`, Oil `19.5`, Spice `3.8`, Pouches `306`, Cartons `21`, Murukku 200 g `238`.

## Scene 3 — Salesman Mobile PWA Order Capture (`salesman_a`, 360px Mobile, 1:30)
1. Sign out and open Chrome DevTools mobile view (`360 x 800`).
2. Log in as **Salesman A** (`salesman_a` / `sales123`).
3. On **New Order**, tap **Retailer A**, tap `+50` three times on **Murukku 200 g** (`150` packets, running total `₹7,500.00`), tap **Submit Order**.
4. Optional offline demo: toggle **Offline** in DevTools Network tab, submit a quick test order, show **Pending Sync** badge on **My Orders**, go back **Online**, and watch auto-sync via `client_uuid`.

## Scene 4 — Admin Approval, GST Invoice & Dispatch (`admin`, Desktop, 1:30)
1. Switch to Desktop view, log in as **Admin** (`admin` / `admin123`).
2. Open **Orders** -> click Retailer A's order (`150` packets).
3. Show Live Stock Check (`Available 238`, `Required 150`, `Sufficient stock`).
4. Click **Approve & Raise GST Invoice**, then **View Invoice** (`2026-27/0001`).
5. Verify intra-state Tamil Nadu GST: Taxable `₹7,500.00` + CGST `₹187.50` + SGST `₹187.50` = **`₹7,875.00`**.
6. Click **Download PDF** and highlight **WhatsApp** / **Email** share buttons.
7. Click **Dispatch Goods** -> Finished goods drop `238 -> 88`.

## Scene 5 — Stock Shortage & Inter-State IGST (`salesman_b` + `admin`, 1:00)
1. Log in as **Salesman B** (`salesman_b` / `sales123`) and submit an order for **Distributor B (Karnataka)** for `120` packets.
2. Log in as **Admin**, open Distributor B's order:
   - Point out the red Stock Sufficiency banner: **`Shortage of 32 packets`** (`Required 120`, `Available 88`).
3. Click **Hold Pending Production**, then **Approve & Raise GST Invoice** (`2026-27/0002`) to show inter-state **IGST** (`Taxable ₹6,000.00 + IGST ₹300.00 = ₹6,300.00`).
4. Click **Dispatch Goods** on `2026-27/0002` -> rejected (`409`) because negative stock is blocked.

## Scene 6 — Payment, Reports, Owner Dashboard & Reconcile (`admin`, `accountant`, `owner`, 1:00)
1. As **Admin**, open **Payments** (`/admin/payments`), record `₹4,000.00` (`UPI`) from **Retailer A** allocated to `2026-27/0001` -> Retailer A outstanding = **`₹3,875.00`**.
2. Log in as **Accountant** (`accountant` / `acct123`) -> **Reports Hub** (`/reports`): show `GST GSTR-1`, `GST GSTR-3B`, `Cost & Product Margins` (`₹31.14` cost, `₹18.86` margin), and export `CSV / XLSX / PDF`.
3. Open **Audit Log** (`/audit`) and click **Run Ledger Reconcile** -> `0` differences.
4. Log in as **Owner** (`owner` / `owner123`) -> **Owner Dashboard** (`/owner`) showing today's orders, variance alerts, margins, and total dues (`₹10,175.00`).
