import base64

from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase

class TestCsvBankSyncWizard(TransactionCase):
    def test_parse_valid_csv(self):
        sample = b"date,reference,amount\n2026-12-01,REF-001,125.50\n2026-12-02,REF-002,-25.50\n"
        wiz = self.env["csv.bank.sync.wizard"].create({
            "csv_file": base64.b64encode(sample),
            "filename": "sample.csv",
        })
        wiz.action_parse_csv()
        self.assertEqual(len(wiz.line_ids), 2)
        self.assertAlmostEqual(wiz.total_amount, 100.0)

    def test_reject_bad_header(self):
        wiz = self.env["csv.bank.sync.wizard"].create({
            "csv_file": base64.b64encode(b"wrong,header\n1,2\n"),
            "filename": "bad.csv",
        })
        with self.assertRaises(UserError):
            wiz.action_parse_csv()
