# Odoo 18 Addons Demo

Three Odoo 18 Community modules demonstrating clean manifests, XML view inheritance, ACLs, QWeb PDF reports, TransientModel wizards, and multi-stage approval workflows.

- **`invoice_summary_qweb`**: QWeb PDF summary report on `account.move` (`display_type == 'product'` filter).
- **`csv_bank_sync_wizard`**: `TransientModel` CSV parser (`date,reference,amount`) with `UserError` validation.
- **`coffee_erp`**: Purchase & Accounting extension for coffee export workflows (shipment tracking sequence, 2% withholding tax calculation, QWeb invoice/bill WHT summary, `pypdf` vendor bill TIN extraction, and 3-stage finance approval).
