from odoo import api, models


class StockMove(models.Model):
    _inherit = 'stock.move'

    def action_explode(self):
        by_channel = {}
        for move in self:
            channel_id = False
            if not move.bom_line_id:
                pos_orders = move.picking_id.pos_order_id or move.reference_ids.pos_order_ids
                if pos_orders:
                    floors = pos_orders.table_id.floor_id
                    channel_id = floors.id if len(floors) == 1 else False
                elif move.sale_line_id:
                    channel_id = move.sale_line_id.order_id.sales_channel_id.id
            by_channel.setdefault(channel_id, self.env['stock.move'])
            by_channel[channel_id] |= move

        result = self.env['stock.move']
        for channel_id, moves in by_channel.items():
            # Delegate explosion, returns, and component move quantities to standard MRP.
            moves = moves.with_context(recipe_sales_channel_id=channel_id)
            result |= super(StockMove, moves).action_explode()
        return result

    @api.depends(
        'bom_line_id', 'picking_id.pos_order_id.account_move',
        'reference_ids.pos_order_ids.account_move',
        'picking_id.pos_order_id.account_move.line_ids.cogs_origin_id',
        'reference_ids.pos_order_ids.account_move.line_ids.cogs_origin_id',
    )
    def _compute_cogs_aml_ids(self):
        super()._compute_cogs_aml_ids()
        recipe_moves = self.filtered(lambda move: move.bom_line_id.bom_id.is_master_recipe_bom)
        orders = recipe_moves.picking_id.pos_order_id | recipe_moves.reference_ids.pos_order_ids
        invoice_lines = orders.account_move.invoice_line_ids
        if not invoice_lines:
            return
        cogs_lines = self.env['account.move.line'].search([
            ('cogs_origin_id', 'in', invoice_lines.ids), ('display_type', '=', 'cogs'),
        ])
        for move in recipe_moves:
            move_orders = move.picking_id.pos_order_id or move.reference_ids.pos_order_ids
            origins = move_orders.account_move.invoice_line_ids.filtered(
                lambda line: line.product_id.product_tmpl_id == move.bom_line_id.bom_id.product_tmpl_id
            )
            move.cogs_aml_ids |= cogs_lines.filtered(lambda line: line.cogs_origin_id in origins)

    def _get_moves_by_invoice(self):
        moves_by_invoice = super()._get_moves_by_invoice()
        for move in self.filtered(lambda move: move.bom_line_id.bom_id.is_master_recipe_bom):
            orders = move.picking_id.pos_order_id or move.reference_ids.pos_order_ids
            for invoice in orders.account_move.filtered(lambda invoice: invoice.state == 'posted'):
                moves_by_invoice.setdefault(invoice, self.env['stock.move'])
                moves_by_invoice[invoice] |= move
        return moves_by_invoice
