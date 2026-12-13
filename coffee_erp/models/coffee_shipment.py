import base64
import io
import re
try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None
from odoo import models, fields, api
from odoo.exceptions import ValidationError


class HrEmployeeInherit(models.Model):
    _inherit = 'hr.employee'

    is_user_checked_in = fields.Boolean(string='Currently Checked In', compute='_compute_user_attendance_status')

    def _compute_user_attendance_status(self):
        for rec in self:
            emp = rec if rec._name == 'hr.employee' else self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
            rec.is_user_checked_in = bool(emp and emp.attendance_state == 'checked_in')

    def action_erp_check_in(self):
        emp = self if (self._name == 'hr.employee' and len(self) == 1) else self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
        if not emp:
            raise ValidationError(f"Attendance Policy: User '{self.env.user.name}' is not linked to an Employee! Go to Employees -> HR Settings -> Related User.")
        if emp.attendance_state == 'checked_in':
            raise ValidationError(f"{emp.name} is already Checked In!")
        self.env['hr.attendance'].create({'employee_id': emp.id, 'check_in': fields.Datetime.now()})
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'title': 'Checked In', 'message': f"{emp.name} checked in!", 'type': 'success', 'sticky': False}}

    def action_erp_check_out(self):
        emp = self if (self._name == 'hr.employee' and len(self) == 1) else self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
        if not emp:
            raise ValidationError(f"Attendance Policy: User '{self.env.user.name}' is not linked to an Employee!")
        open_att = self.env['hr.attendance'].search([('employee_id', '=', emp.id), ('check_out', '=', False)], limit=1)
        if not open_att:
            raise ValidationError(f"{emp.name} is not currently Checked In!")
        open_att.write({'check_out': fields.Datetime.now()})
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'title': 'Checked Out', 'message': f"{emp.name} checked out ({open_att.worked_hours:.2f} hrs).", 'type': 'warning', 'sticky': False}}
    employed_date = fields.Date(string='Employed Date', tracking=True)
    ethiopian_tin = fields.Char(string='Ethiopian TIN Number', tracking=True)

    @api.constrains('name', 'job_title', 'department_id')
    def _check_letters_only(self):
        for rec in self:
            for text_val in (rec.name, rec.job_title, rec.department_id.name):
                if text_val:
                    if text_val.replace(' ', '').isalpha() == False:
                        raise ValidationError("Name, job title, and department must contain letters only!")


class CoffeeShipment(models.Model):
    _name = 'coffee.shipment'
    _description = 'Coffee Export Shipment'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'name'
    name = fields.Char(string='Shipment Ref', compute='_compute_shipment_name', store=True)
    _order = 'id desc'

    state = fields.Selection([
        ('draft', 'Draft'),
        ('verified', 'Verified'),
        ('exported', 'Exported'),
    ], string='Status', default='draft', required=True, tracking=True)

    is_user_checked_in = fields.Boolean(string='Currently Checked In', compute='_compute_user_attendance_status')

    def _compute_user_attendance_status(self):
        for rec in self:
            emp = rec if rec._name == 'hr.employee' else self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
            rec.is_user_checked_in = bool(emp and emp.attendance_state == 'checked_in')

    def action_erp_check_in(self):
        emp = self if (self._name == 'hr.employee' and len(self) == 1) else self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
        if not emp:
            raise ValidationError(f"Attendance Policy: User '{self.env.user.name}' is not linked to an Employee! Go to Employees -> HR Settings -> Related User.")
        if emp.attendance_state == 'checked_in':
            raise ValidationError(f"{emp.name} is already Checked In!")
        self.env['hr.attendance'].create({'employee_id': emp.id, 'check_in': fields.Datetime.now()})
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'title': 'Checked In', 'message': f"{emp.name} checked in!", 'type': 'success', 'sticky': False}}

    def action_erp_check_out(self):
        emp = self if (self._name == 'hr.employee' and len(self) == 1) else self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
        if not emp:
            raise ValidationError(f"Attendance Policy: User '{self.env.user.name}' is not linked to an Employee!")
        open_att = self.env['hr.attendance'].search([('employee_id', '=', emp.id), ('check_out', '=', False)], limit=1)
        if not open_att:
            raise ValidationError(f"{emp.name} is not currently Checked In!")
        open_att.write({'check_out': fields.Datetime.now()})
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'title': 'Checked Out', 'message': f"{emp.name} checked out ({open_att.worked_hours:.2f} hrs).", 'type': 'warning', 'sticky': False}}
    coffee_exporter_name = fields.Char(string='Exporter Name', required=True, tracking=True)
    c_origin = fields.Char(string='Coffee Origin', required=True, tracking=True)
    c_destination = fields.Char(string='Coffee Destination', required=True, tracking=True)
    bag_num = fields.Integer(string='Number of Bags', required=True, tracking=True)
    bag_single_inkg = fields.Integer(string='Weight per Bag (kg)', default=106, tracking=True)
    clerk_name = fields.Char(string='Clerk Name', tracking=True, required=True)
    total_weight_kg = fields.Integer(string='Total Weight (kg)', compute='_compute_total_kg', store=True)
    shipment_date = fields.Datetime(string='Logged Time', default=fields.Datetime.now, readonly=True)

    # Warehouse Clerk links Purchase Order & clicks Vendor Bill Received right from Shipments
    purchase_order_id = fields.Many2one(
        'purchase.order',
        string='Purchase Order Ref',
        domain="[('state', '=', 'purchase')]",
        tracking=True,
    )
    vendor_bill_received = fields.Boolean(string='Vendor Bill Received', readonly=True, tracking=True)

    @api.depends('c_origin', 'c_destination')
    def _compute_shipment_name(self):
        for rec in self:
            rec.name = f'SHP/{rec.id:04d} ({rec.c_origin} -> {rec.c_destination})' if rec.id else 'New Shipment'

    @api.depends('bag_num', 'bag_single_inkg')
    def _compute_total_kg(self):
        for rec in self:
            rec.total_weight_kg = rec.bag_num * rec.bag_single_inkg

    @api.constrains('bag_num', 'bag_single_inkg', 'coffee_exporter_name', 'c_origin', 'c_destination', 'clerk_name')
    def _check_all_bankt1_rules(self):
        for rec in self:
            authorized_clerk = self.env['hr.employee'].search([
                ('name', '=ilike', (rec.clerk_name or '').strip()),
                ('job_title', 'ilike', 'clerk'),
            ], limit=1)

            if not authorized_clerk:
                raise ValidationError(
                    f"Access Denied: '{rec.clerk_name}' must be a registered employee with 'Clerk' in their Job Title!"
                )

            if rec.bag_num <= 0 or rec.bag_num >= 1736:
                raise ValidationError("Invalid bag number: must be between 1 and 1735!")
            if rec.bag_single_inkg <= 0:
                raise ValidationError("Single bag weight must be greater than 0 kg!")

            for text_val in (rec.coffee_exporter_name, rec.c_origin, rec.c_destination, rec.clerk_name):
                if text_val:
                    if text_val.replace(' ', '').isalpha() == False:
                        raise ValidationError("Enter letters only!")

    def action_verify(self):
        for rec in self:
            rec.state = 'verified'

    def action_export(self):
        for rec in self:
            rec.state = 'exported'

    def action_vendor_bill_received(self):
        for rec in self:
            if not rec.purchase_order_id:
                raise ValidationError("Warehouse Policy: Select the Purchase Order Ref on this Shipment before clicking Vendor Bill Received!")
            rec.vendor_bill_received = True
            po = rec.purchase_order_id
            po.write({
                'linked_shipment_id': rec.id,
                'vendor_bill_received': True,
            })
            # Update 'Received' on PO lines to match what the Warehouse Clerk entered
            entered_qty = float(rec.bag_num or 0)
            for line in po.order_line:
                line.qty_received = entered_qty if entered_qty > 0 else line.product_qty

            po.activity_schedule(
                'mail.mail_activity_data_todo',
                summary=f"Vendor Bill Received at Warehouse for {po.name}",
                note=f"Shipment Log #{rec.id} ({rec.bag_num} bags, {rec.total_weight_kg} kg) recorded by {rec.clerk_name}. Finance Clerk: upload the emailed Vendor Bill and click Create Bill.",
                user_id=po.user_id.id or self.env.user.id,
            )

class EthiopianPurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    # 1. SUPPLIER TAX & SOURCING DETAILS
    is_user_checked_in = fields.Boolean(string='Currently Checked In', compute='_compute_user_attendance_status')

    def _compute_user_attendance_status(self):
        for rec in self:
            emp = rec if rec._name == 'hr.employee' else self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
            rec.is_user_checked_in = bool(emp and emp.attendance_state == 'checked_in')

    def action_erp_check_in(self):
        emp = self if (self._name == 'hr.employee' and len(self) == 1) else self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
        if not emp:
            raise ValidationError(f"Attendance Policy: User '{self.env.user.name}' is not linked to an Employee! Go to Employees -> HR Settings -> Related User.")
        if emp.attendance_state == 'checked_in':
            raise ValidationError(f"{emp.name} is already Checked In!")
        self.env['hr.attendance'].create({'employee_id': emp.id, 'check_in': fields.Datetime.now()})
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'title': 'Checked In', 'message': f"{emp.name} checked in!", 'type': 'success', 'sticky': False}}

    def action_erp_check_out(self):
        emp = self if (self._name == 'hr.employee' and len(self) == 1) else self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
        if not emp:
            raise ValidationError(f"Attendance Policy: User '{self.env.user.name}' is not linked to an Employee!")
        open_att = self.env['hr.attendance'].search([('employee_id', '=', emp.id), ('check_out', '=', False)], limit=1)
        if not open_att:
            raise ValidationError(f"{emp.name} is not currently Checked In!")
        open_att.write({'check_out': fields.Datetime.now()})
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'title': 'Checked Out', 'message': f"{emp.name} checked out ({open_att.worked_hours:.2f} hrs).", 'type': 'warning', 'sticky': False}}
    supplier_tin = fields.Char(related='partner_id.vat', string='Supplier TIN (10 Digits)', readonly=True)
    purchase_type = fields.Selection([
        ('goods', 'Local Goods (2% WHT > 10,000 ETB)'),
        ('service', 'Local Services (2% WHT > 3,000 ETB)'),
        ('import', 'Foreign Import (LC / CAD)'),
    ], string='Purchase Category', default='goods', required=True, tracking=True)

    proforma_ref = fields.Char(string='Proforma Invoice Ref', tracking=True)
    ecx_lot_number = fields.Char(string='ECX / Union Lot Number', tracking=True)
    procurement_category = fields.Selection([
        ('raw', 'Raw Material'),
        ('office', 'Office Supplies'),
    ], string='Procurement Category', default='raw', required=True, tracking=True)

    # 2. GENERAL MANAGER APPROVAL
    gm_approved = fields.Boolean(string='GM Approved (> 50,000 ETB)', readonly=True, tracking=True)

    linked_shipment_id = fields.Many2one('coffee.shipment', string='Warehouse Shipment Log', tracking=True)
    vendor_bill_received = fields.Boolean(string='Vendor Bill Received at Warehouse', readonly=True, tracking=True)

    withholding_tax = fields.Float(string='Withholding Tax (ETB)', compute='_compute_ethiopian_wht', store=True)
    net_payable_etb = fields.Float(string='Net Payable After WHT (ETB)', compute='_compute_ethiopian_wht', store=True)

    @api.constrains('supplier_tin', 'proforma_ref', 'ecx_lot_number')
    def supplier_tin_verifica(self):
        for order in self:
            if (order.proforma_ref or order.ecx_lot_number) and order.supplier_tin:
                if len(order.supplier_tin) != 10 or not order.supplier_tin.isdigit():
                    raise ValidationError("you should input onl num")
        return True

    @api.depends('amount_untaxed', 'amount_total', 'supplier_tin', 'purchase_type')
    def _compute_ethiopian_wht(self):
        for order in self:
            thresholdgood = 10000.0
            thresholdservice = 3000.0
            rate = 0.02
            if order.purchase_type and order.amount_untaxed:
                if order.supplier_tin and order.supplier_tin_verifica():
                    if order.purchase_type == 'goods' and order.amount_untaxed > thresholdgood:
                        order.withholding_tax = order.amount_untaxed * rate
                        order.net_payable_etb = order.amount_total - order.withholding_tax
                    elif order.purchase_type == 'service' and order.amount_untaxed > thresholdservice:
                        order.withholding_tax = order.amount_untaxed * rate
                        order.net_payable_etb = order.amount_total - order.withholding_tax
                    else:
                        order.withholding_tax = 0.0
                        order.net_payable_etb = order.amount_total - order.withholding_tax
                else:
                    order.withholding_tax = 0.0
                    order.net_payable_etb = order.amount_total
            else:
                order.withholding_tax = 0.0
                order.net_payable_etb = order.amount_total

    def button_confirm(self):
        for order in self:
            if order.amount_untaxed > 5000.0 and not order.proforma_ref:
                raise ValidationError("Audit Policy: Orders above 5,000 ETB require a Proforma Invoice Reference!")

            if order.amount_untaxed > 50000.0 and not order.gm_approved:
                raise ValidationError("Finance Control: Orders above 50,000 ETB require General Manager approval!")

        return super(EthiopianPurchaseOrder, self).button_confirm()

    def action_gm_approve(self):
        for order in self:
            if not self.env.user.has_group('purchase.group_purchase_manager'):
                raise ValidationError("Access Denied: Only the General Manager can approve orders above 50,000 ETB!")
            order.gm_approved = True

            

    # Automatically copies the Warehouse Shipment Log onto the Vendor Bill when 'Create Bill' is clicked!
    def _prepare_invoice(self):
        invoice_vals = super(EthiopianPurchaseOrder, self)._prepare_invoice()
        invoice_vals['is_coffee_erp'] = True
        if self.linked_shipment_id:
            invoice_vals['coffee_shipment_id'] = self.linked_shipment_id.id
        return invoice_vals


class ProductTemplateInherit(models.Model):
    _inherit = 'product.template'

    procurement_category = fields.Selection([
        ('raw', 'Raw Material'),
        ('office', 'Office Supplies'),
    ], string='Procurement Category', tracking=True)


class ResPartnerInherit(models.Model):
    _inherit = 'res.partner'

    procurement_category = fields.Selection([
        ('raw', 'Raw Material'),
        ('office', 'Office Supplies'),
    ], string='Procurement Category', tracking=True)

class EthiopianAccountMove(models.Model):
    _inherit = 'account.move'

    is_user_checked_in = fields.Boolean(string='Currently Checked In', compute='_compute_user_attendance_status')

    def _compute_user_attendance_status(self):
        for rec in self:
            emp = rec if rec._name == 'hr.employee' else self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
            rec.is_user_checked_in = bool(emp and emp.attendance_state == 'checked_in')

    def action_erp_check_in(self):
        emp = self if (self._name == 'hr.employee' and len(self) == 1) else self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
        if not emp:
            raise ValidationError(f"Attendance Policy: User '{self.env.user.name}' is not linked to an Employee! Go to Employees -> HR Settings -> Related User.")
        if emp.attendance_state == 'checked_in':
            raise ValidationError(f"{emp.name} is already Checked In!")
        self.env['hr.attendance'].create({'employee_id': emp.id, 'check_in': fields.Datetime.now()})
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'title': 'Checked In', 'message': f"{emp.name} checked in!", 'type': 'success', 'sticky': False}}

    def action_erp_check_out(self):
        emp = self if (self._name == 'hr.employee' and len(self) == 1) else self.env['hr.employee'].search([('user_id', '=', self.env.uid)], limit=1)
        if not emp:
            raise ValidationError(f"Attendance Policy: User '{self.env.user.name}' is not linked to an Employee!")
        open_att = self.env['hr.attendance'].search([('employee_id', '=', emp.id), ('check_out', '=', False)], limit=1)
        if not open_att:
            raise ValidationError(f"{emp.name} is not currently Checked In!")
        open_att.write({'check_out': fields.Datetime.now()})
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': {'title': 'Checked Out', 'message': f"{emp.name} checked out ({open_att.worked_hours:.2f} hrs).", 'type': 'warning', 'sticky': False}}
    is_coffee_erp = fields.Boolean(string='Coffee ERP Record', default=True)

    coffee_shipment_id = fields.Many2one('coffee.shipment', string='Shipment Log Ref', tracking=True)
    coffee_exporter_name = fields.Char(related='coffee_shipment_id.coffee_exporter_name', string='Exporter Name', readonly=True)
    coffee_origin = fields.Char(related='coffee_shipment_id.c_origin', string='Coffee Origin', readonly=True)
    coffee_destination = fields.Char(related='coffee_shipment_id.c_destination', string='Coffee Destination', readonly=True)
    coffee_bags = fields.Integer(related='coffee_shipment_id.bag_num', string='Logged Bags', readonly=True)
    coffee_bag_weight_kg = fields.Integer(related='coffee_shipment_id.bag_single_inkg', string='Weight per Bag (kg)', readonly=True)
    coffee_weight_kg = fields.Integer(related='coffee_shipment_id.total_weight_kg', string='Total Logged Weight (kg)', readonly=True)
    coffee_clerk_name = fields.Char(related='coffee_shipment_id.clerk_name', string='Warehouse Clerk', readonly=True)
    coffee_shipment_date = fields.Datetime(related='coffee_shipment_id.shipment_date', string='Warehouse Logged Time', readonly=True)
    coffee_shipment_state = fields.Selection(related='coffee_shipment_id.state', string='Shipment Status', readonly=True)

    partner_tin = fields.Char(related='partner_id.vat', string='Customer / Vendor TIN (10 Digits)', readonly=True)
    nbe_export_permit = fields.Char(string='NBE Export Permit No.', tracking=True)

    vendor_bill_pdf = fields.Binary(string='Uploaded Vendor Bill (PDF)', attachment=True)
    vendor_bill_filename = fields.Char(string='Vendor Bill File Name')

    finance_review_state = fields.Selection([
        ('draft', '1. Finance Clerk Upload'),
        ('officer_review', '2. Finance Officer Verification'),
        ('manager_ready', '3. Finance Manager Payment'),
    ], string='Finance Approval Stage', default='draft', readonly=True, tracking=True)

    stage_confirmed = fields.Boolean(string='Stage Confirmed', default=False, readonly=True, tracking=True)

    ethiopian_wht = fields.Float(string='Withholding Tax 2% (ETB)', compute='_compute_invoice_wht', store=True)
    net_receivable_etb = fields.Float(string='Net Amount After WHT (ETB)', compute='_compute_invoice_wht', store=True)

    @api.onchange('vendor_bill_pdf')
    def _onchange_vendor_bill_pdf(self):
        if not self.vendor_bill_pdf:
            return
        self.is_coffee_erp = True
        if not self.invoice_date:
            self.invoice_date = fields.Date.context_today(self)
        if not PdfReader:
            return
        try:
            pdf_bytes = base64.b64decode(self.vendor_bill_pdf)
            reader = PdfReader(io.BytesIO(pdf_bytes))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)

            tin_match = re.search(r'\b\d{10}\b', text)
            if tin_match and not self.partner_id:
                vendor = self.env['res.partner'].search([
                    ('vat', '=', tin_match.group(0)),
                    ('supplier_rank', '>', 0),
                ], limit=1)
                if vendor:
                    self.partner_id = vendor.id

            amt_match = re.search(r'(?:Total|Grand Total|Amount Due|ETB)\s*[:\-]?\s*([\d,]+\.\d{2})', text, re.IGNORECASE)
            if amt_match and not self.invoice_line_ids:
                amount = float(amt_match.group(1).replace(',', ''))
                self.invoice_line_ids = [(0, 0, {
                    'name': self.vendor_bill_filename or 'Vendor Bill Item',
                    'quantity': 1.0,
                    'price_unit': amount,
                })]
        except Exception:
            pass

    @api.depends('amount_untaxed', 'amount_total', 'partner_tin', 'move_type')
    def _compute_invoice_wht(self):
        for inv in self:
            if inv.move_type in ('out_invoice', 'in_invoice') and inv.amount_untaxed > 10000.0 and inv.partner_tin:
                inv.ethiopian_wht = inv.amount_untaxed * 0.02
            else:
                inv.ethiopian_wht = 0.0
            inv.net_receivable_etb = inv.amount_total - inv.ethiopian_wht

    def action_confirm_stage(self):
        for inv in self:
            if inv.finance_review_state == 'draft':
                if not inv.vendor_bill_pdf:
                    raise ValidationError("Upload the Vendor Bill PDF before confirming!")
                if not inv.partner_id or not inv.invoice_line_ids:
                    raise ValidationError("Ensure Vendor and Bill Lines are filled before confirming!")
            inv.stage_confirmed = True

    def action_send_to_finance_officer(self):
        for inv in self:
            if not inv.stage_confirmed:
                raise ValidationError("Click 'Confirm' first before clicking Finance Clerk Uploaded!")
            inv.finance_review_state = 'officer_review'
            inv.stage_confirmed = False
            inv.activity_schedule(
                'mail.mail_activity_data_todo',
                summary=f"Finance Officer Check: Vendor Bill {inv.name or ''}",
                note="Finance Clerk confirmed and uploaded the Vendor Bill. Verify against Shipment Log.",
                user_id=self.env.user.id,
            )

    def action_send_to_finance_manager(self):
        for inv in self:
            if not inv.stage_confirmed:
                raise ValidationError("Click 'Confirm' first before clicking Finance Officer Verified!")
            inv.finance_review_state = 'manager_ready'
            inv.stage_confirmed = False
            inv.activity_schedule(
                'mail.mail_activity_data_todo',
                summary=f"Finance Manager Pay: Vendor Bill {inv.name or ''}",
                note="Finance Officer confirmed and verified Shipment Log match. Ready for payment.",
                user_id=self.env.user.id,
            )

    def action_manager_pay_and_post(self):
        for inv in self:
            if not inv.stage_confirmed:
                raise ValidationError("Finance Manager must click 'Confirm' before clicking Pay!")
            if inv.state == 'draft':
                inv.action_post()
            action = inv.action_register_payment()
            if inv.ethiopian_wht > 0 and inv.net_receivable_etb > 0:
                ctx = dict(action.get('context') or {})
                ctx['default_amount'] = inv.net_receivable_etb
                action['context'] = ctx
            return action

    def action_post(self):
        for inv in self:
            if inv.move_type == 'in_invoice' and inv.is_coffee_erp and (inv.finance_review_state != 'manager_ready' or not inv.stage_confirmed):
                raise ValidationError("Finance Control: Vendor Bill must be confirmed by Clerk, Officer, and Manager before Posting!")
        return super(EthiopianAccountMove, self).action_post()


class EthiopianPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    def action_create_payments(self):
        for wizard in self:
            if wizard.payment_type == 'outbound' and not wizard.partner_bank_id:
                raise ValidationError("Finance Policy: Select or enter the Vendor Bank Account before clicking Make Payment!")
        return super(EthiopianPaymentRegister, self).action_create_payments()

