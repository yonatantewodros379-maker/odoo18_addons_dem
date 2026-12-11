import base64
import csv
import io
from datetime import date

from odoo import _, Command, fields, models
from odoo.exceptions import UserError

class CsvBankSyncWizard(models.TransientModel):
    _name = "csv.bank.sync.wizard"
    _description = "CSV Bank Statement Preview Wizard"

    csv_file = fields.Binary(string="CSV File", required=True)
    filename = fields.Char()
    line_ids = fields.One2many("csv.bank.sync.line", "wizard_id", string="Parsed Rows")
    total_amount = fields.Float(compute="_compute_total_amount")

    def _compute_total_amount(self):
        for rec in self:
            rec.total_amount = sum(rec.line_ids.mapped("amount"))

    def _parse_rows(self, raw_bytes):
        try:
            text = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise UserError(_("CSV file must be UTF-8 encoded.")) from exc

        reader = csv.DictReader(io.StringIO(text))
        required = {"date", "reference", "amount"}
        if not reader.fieldnames or not required.issubset({h.strip() for h in reader.fieldnames}):
            raise UserError(_("CSV header must include: date, reference, amount."))

        commands = []
        for idx, row in enumerate(reader, start=2):
            try:
                tx_date = date.fromisoformat((row.get("date") or "").strip())
                amount = float((row.get("amount") or "").strip())
            except ValueError as exc:
                raise UserError(_("Invalid date or amount on line %s.", idx)) from exc

            ref = (row.get("reference") or "").strip()
            if not ref:
                raise UserError(_("Missing reference on line %s.", idx))

            commands.append(Command.create({"tx_date": tx_date, "reference": ref, "amount": amount}))
        return commands

    def action_parse_csv(self):
        self.ensure_one()
        commands = self._parse_rows(base64.b64decode(self.csv_file or b""))
        self.line_ids = [Command.clear(), *commands]
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }

class CsvBankSyncLine(models.TransientModel):
    _name = "csv.bank.sync.line"
    _description = "CSV Bank Statement Preview Line"

    wizard_id = fields.Many2one("csv.bank.sync.wizard", required=True, ondelete="cascade")
    tx_date = fields.Date(required=True)
    reference = fields.Char(required=True)
    amount = fields.Float(required=True)
