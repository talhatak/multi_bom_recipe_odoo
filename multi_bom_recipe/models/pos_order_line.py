from odoo import models


class PosOrderLine(models.Model):
    _inherit = 'pos.order.line'

    def _prepare_procurement_values(self):
        values = super()._prepare_procurement_values()
        # Deferred POS delivery explodes kits during procurement, before a picking exists.
        values['recipe_sales_channel_id'] = self.order_id.table_id.floor_id.id
        return values
