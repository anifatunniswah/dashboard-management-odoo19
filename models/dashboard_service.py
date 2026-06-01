from odoo import api, fields, models
from datetime import date, timedelta
from dateutil.relativedelta import relativedelta


class BltiDashboardService(models.Model):
    _name = "blti.dashboard.service"
    _description = "BLTI Dashboard Service"
    _auto = False
    _log_access = False

    def init(self):
        pass

    # ------------------------------------------------------------
    # Helper: konversi period_key ke date range
    # ------------------------------------------------------------
    @api.model
    def _get_date_range(self, period_key):
        today = fields.Date.context_today(self)
        if period_key == "last_7_days":
            return today - timedelta(days=7), today
        if period_key == "last_30_days":
            return today - timedelta(days=30), today
        if period_key == "last_90_days":
            return today - timedelta(days=90), today
        if period_key == "this_month":
            return today.replace(day=1), today
        if period_key == "this_year":
            return date(today.year, 1, 1), today
        # default 30 days
        return today - timedelta(days=30), today

    # ------------------------------------------------------------
    # SALES: langsung dari sale.order
    # ------------------------------------------------------------
    @api.model
    def _get_sales_data(self, period_key):
        date_from, date_to = self._get_date_range(period_key)
        SaleOrder = self.env['sale.order']
        currency = self.env.company.currency_id

        # domain dasar untuk penjualan yang sudah confirmed (sale/done)
        domain_confirmed = [
            ('state', 'in', ['sale', 'done']),
            ('date_order', '>=', date_from),
            ('date_order', '<=', date_to + timedelta(days=1))
        ]
        domain_quotation = [
            ('state', 'in', ['draft', 'sent']),
            ('date_order', '>=', date_from),
            ('date_order', '<=', date_to + timedelta(days=1))
        ]

        confirmed_orders = SaleOrder.search(domain_confirmed)
        quotations = SaleOrder.search_count(domain_quotation)

        total_revenue = sum(confirmed_orders.mapped('amount_total'))
        total_orders = len(confirmed_orders)
        avg_order = total_revenue / total_orders if total_orders else 0.0

        # Pipeline by salesperson: dari sale.order confirmed group by user
        pipeline_data = []
        if confirmed_orders:
            grouped = SaleOrder.read_group(
                domain_confirmed,
                ['amount_total:sum', 'user_id'],
                ['user_id'],
                lazy=False
            )
            for row in grouped:
                if row['user_id']:
                    pipeline_data.append({
                        'user_name': row['user_id'][1],
                        'value': row['amount_total']
                    })
            pipeline_data.sort(key=lambda x: x['value'], reverse=True)

        # Top salespersons (dari pipeline, ambil 5 besar)
        top_sales = {item['user_name']: item['value'] for item in pipeline_data[:5]}

        # Total orders by salesperson
        orders_by_sales = {}
        for order in confirmed_orders:
            user = order.user_id
            if user:
                orders_by_sales[user.name] = orders_by_sales.get(user.name, 0) + 1
        # urutkan
        sorted_orders = sorted(orders_by_sales.items(), key=lambda x: x[1], reverse=True)
        top_orders_by_sales = dict(sorted_orders[:5])

        # Monthly revenue (last 12 months)
        today = fields.Date.context_today(self)
        monthly_revenue = []
        for i in range(11, -1, -1):
            month_date = today + relativedelta(months=-i)
            month_start = month_date.replace(day=1)
            month_end = (month_start + relativedelta(months=1)) - timedelta(days=1)
            month_orders = SaleOrder.search([
                ('state', 'in', ['sale', 'done']),
                ('date_order', '>=', month_start),
                ('date_order', '<=', month_end)
            ])
            revenue = sum(month_orders.mapped('amount_total'))
            monthly_revenue.append({
                'month': month_date.strftime('%b %Y'),
                'value': revenue
            })

        return {
            'available': True,
            'currency_symbol': 'Rp',
            'total_revenue': total_revenue,
            'total_sales_orders': total_orders,
            'total_quotations': quotations,
            'average_order': avg_order,
            'pipeline_by_salespersons': pipeline_data,
            'top_salespersons': top_sales,
            'total_orders_by_salesperson': top_orders_by_sales,
            'monthly_revenue': monthly_revenue,
        }

    # ------------------------------------------------------------
    # PURCHASE: langsung dari purchase.order dan stock.picking
    # ------------------------------------------------------------
    @api.model
    def _get_purchase_data(self, period_key):
        date_from, date_to = self._get_date_range(period_key)
        PurchaseOrder = self.env['purchase.order']
        StockPicking = self.env['stock.picking']
        currency = self.env.company.currency_id

        # RFQ: draft + sent
        rfq_domain = [
            ('state', 'in', ['draft', 'sent']),
            ('date_order', '>=', date_from),
            ('date_order', '<=', date_to + timedelta(days=1))
        ]
        total_rfq = PurchaseOrder.search_count(rfq_domain)

        # Late RFQ: draft/sent yang create_date lebih dari 7 hari yang lalu
        cutoff = fields.Date.context_today(self) - timedelta(days=7)
        late_rfq = PurchaseOrder.search_count([
            ('state', 'in', ['draft', 'sent']),
            ('create_date', '<', cutoff),
            ('date_order', '>=', date_from),
            ('date_order', '<=', date_to + timedelta(days=1))
        ])

        # Purchase Orders: state purchase/done
        po_domain = [
            ('state', 'in', ['purchase', 'done']),
            ('date_order', '>=', date_from),
            ('date_order', '<=', date_to + timedelta(days=1))
        ]
        total_po = PurchaseOrder.search_count(po_domain)
        po_orders = PurchaseOrder.search(po_domain)
        total_purchase_value = sum(po_orders.mapped('amount_total'))

        # List RFQ terbaru (10 terakhir)
        rfq_orders = PurchaseOrder.search(rfq_domain, order='date_order desc, id desc', limit=10)
        rfq_list = [{
            'id': rfq.id,
            'name': rfq.name,
            'vendor': rfq.partner_id.name or '-',
            'amount_total': rfq.amount_total,
        } for rfq in rfq_orders]

        # Receipt status (incoming pickings)
        receipt_status = {
            'draft': StockPicking.search_count([('picking_type_code', '=', 'incoming'), ('state', '=', 'draft')]),
            'ready': StockPicking.search_count([('picking_type_code', '=', 'incoming'), ('state', 'in', ['confirmed', 'assigned'])]),
            'done': StockPicking.search_count([('picking_type_code', '=', 'incoming'), ('state', '=', 'done')]),
            'cancel': StockPicking.search_count([('picking_type_code', '=', 'incoming'), ('state', '=', 'cancel')]),
        }

        # Late receipts: incoming pickings yang terlambat (scheduled_date < today dan state belum done)
        today = fields.Date.context_today(self)
        late_receipts = []
        late_pickings = StockPicking.search([
            ('picking_type_code', '=', 'incoming'),
            ('scheduled_date', '<', today),
            ('state', 'not in', ['done', 'cancel'])
        ])
        for p in late_pickings[:5]:
            late_receipts.append({
                'id': p.id,
                'name': p.name,
                'delay': (today - p.scheduled_date.date()).days if p.scheduled_date else 0,
            })

        # Vendor purchase: group by partner
        vendor_group = PurchaseOrder.read_group(
            po_domain,
            ['amount_total:sum', 'partner_id'],
            ['partner_id'],
            lazy=False,
            orderby='amount_total desc',
            limit=5
        )
        vendor_labels = []
        vendor_values = []
        for v in vendor_group:
            if v['partner_id']:
                vendor_labels.append(v['partner_id'][1])
                vendor_values.append(v['amount_total'])

        return {
            'available': True,
            'currency_symbol': 'Rp',
            'total_rfq': total_rfq,
            'late_rfq': late_rfq,
            'total_purchase_orders': total_po,
            'total_purchase_value': total_purchase_value,
            'rfq_list': rfq_list,
            'receipt_status': receipt_status,
            'late_receipts': late_receipts,
            'vendor_purchase': {
                'labels': vendor_labels,
                'values': vendor_values,
            },
        }

    # ------------------------------------------------------------
    # INVENTORY: langsung dari stock.picking dan stock.quant
    # ------------------------------------------------------------
    @api.model
    def _get_inventory_data(self, period_key):
        date_from, date_to = self._get_date_range(period_key)
        StockPicking = self.env['stock.picking']
        StockQuant = self.env['stock.quant']
        currency = self.env.company.currency_id

        # Delivery done (outgoing)
        delivery_done = StockPicking.search_count([
            ('state', '=', 'done'),
            ('picking_type_code', '=', 'outgoing'),
            ('date_done', '>=', date_from),
            ('date_done', '<=', date_to + timedelta(days=1))
        ])

        # Receipt done (incoming)
        receipt_done = StockPicking.search_count([
            ('state', '=', 'done'),
            ('picking_type_code', '=', 'incoming'),
            ('date_done', '>=', date_from),
            ('date_done', '<=', date_to + timedelta(days=1))
        ])

        # Internal transfer done
        internal_done = StockPicking.search_count([
            ('state', '=', 'done'),
            ('picking_type_code', '=', 'internal'),
            ('date_done', '>=', date_from),
            ('date_done', '<=', date_to + timedelta(days=1))
        ])

        # Total stock value
        quants = StockQuant.search([('location_id.usage', '=', 'internal'), ('quantity', '>', 0)])
        stock_value = sum(q.quantity * q.product_id.standard_price for q in quants)

        return {
            'available': True,
            'currency_symbol': 'Rp',
            'total_delivery_done': delivery_done,
            'total_receipt_done': receipt_done,
            'total_internal_transfer_done': internal_done,
            'total_stock_value': stock_value,
        }

    # ------------------------------------------------------------
    # INVOICING: dari account.move dan hr.expense
    # ------------------------------------------------------------
    @api.model
    def _get_invoicing_data(self, period_key):
        date_from, date_to = self._get_date_range(period_key)
        AccountMove = self.env['account.move']
        HrExpense = self.env['hr.expense']
        currency = self.env.company.currency_id

        # Customer invoices (out_invoice, posted)
        inv_domain = [
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', date_from),
            ('invoice_date', '<=', date_to)
        ]
        customer_invoices = AccountMove.search(inv_domain)
        total_receivable = sum(customer_invoices.mapped('amount_residual'))  # outstanding

        # Vendor bills (in_invoice, posted)
        bill_domain = [
            ('move_type', '=', 'in_invoice'),
            ('state', '=', 'posted'),
            ('invoice_date', '>=', date_from),
            ('invoice_date', '<=', date_to)
        ]
        vendor_bills = AccountMove.search(bill_domain)
        total_payable = sum(vendor_bills.mapped('amount_residual'))

        # Expenses (fund requests & reimbursements) - semua expense dalam periode
        exp_domain = [
            ('date', '>=', date_from),
            ('date', '<=', date_to)
        ]
        expenses = HrExpense.search(exp_domain)
        total_expenses = sum(expenses.mapped('total_amount'))
        reimbursements = sum(expenses.filtered(lambda e: e.state in ['approved', 'done', 'post']).mapped('total_amount'))
        fund_requests = total_expenses

        # Averages
        inv_count = len(customer_invoices)
        bill_count = len(vendor_bills)
        exp_count = len(expenses)
        reimb_count = len(expenses.filtered(lambda e: e.state in ['approved', 'done', 'post']))

        avg_invoice = total_receivable / inv_count if inv_count else 0.0
        avg_bill = total_payable / bill_count if bill_count else 0.0
        avg_fund_request = total_expenses / exp_count if exp_count else 0.0
        avg_reimbursement = reimbursements / reimb_count if reimb_count else 0.0

        return {
            'available': True,
            'currency_symbol': 'Rp',
            'total_receivable': total_receivable,
            'total_payable': total_payable,
            'fund_requests': fund_requests,
            'reimbursements': reimbursements,
            'avg_invoice': avg_invoice,
            'avg_bill': avg_bill,
            'avg_fund_request': avg_fund_request,
            'avg_reimbursement': avg_reimbursement,
        }

    # ------------------------------------------------------------
    # PROJECT: dari project.project dan project.task
    # ------------------------------------------------------------
    @api.model
    def _get_project_data(self, period_key):
        date_from, date_to = self._get_date_range(period_key)
        Project = self.env['project.project']
        Task = self.env['project.task']

        # Project aktif (tidak done/cancelled)
        project_domain = [
            ('active', '=', True),
            ('stage_id.name', 'not in', ['Done', 'Cancelled']),
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to + timedelta(days=1))
        ]
        total_projects = Project.search_count(project_domain)

        # Project cancelled
        cancelled_domain = [
            ('stage_id.name', '=', 'Cancelled'),
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to + timedelta(days=1))
        ]
        project_cancelled = Project.search_count(cancelled_domain)

        # Total tasks (aktif, dari project aktif)
        task_domain = [
            ('active', '=', True),
            ('project_id.active', '=', True),
            ('project_id.stage_id.name', 'not in', ['Done', 'Cancelled']),
            ('create_date', '>=', date_from),
            ('create_date', '<=', date_to + timedelta(days=1))
        ]
        total_tasks = Task.search_count(task_domain)

        # Overdue tasks (belum selesai, deadline < today)
        today = fields.Date.context_today(self)
        overdue_domain = task_domain + [
            ('date_deadline', '<', today),
            ('date_deadline', '!=', False),
            ('stage_id.fold', '=', False)
        ]
        overdue_tasks = Task.search_count(overdue_domain)

        return {
            'available': True,
            'currency_symbol': 'Rp',  # not used but for consistency
            'total_projects': total_projects,
            'project_cancelled': project_cancelled,
            'total_tasks': total_tasks,
            'overdue_tasks': overdue_tasks,
        }

    # ------------------------------------------------------------
    # MAIN METHOD
    # ------------------------------------------------------------
    @api.model
    def get_management_overview(self, period_key="this_month"):
        sales = self._get_sales_data(period_key)
        purchase = self._get_purchase_data(period_key)
        inventory = self._get_inventory_data(period_key)
        invoicing = self._get_invoicing_data(period_key)
        project = self._get_project_data(period_key)

        date_from, date_to = self._get_date_range(period_key)
        return {
            "period": {
                "key": period_key,
                "date_from": str(date_from),
                "date_to": str(date_to),
            },
            "sales": sales,
            "purchase": purchase,
            "inventory": inventory,
            "invoicing": invoicing,
            "project": project,
        }