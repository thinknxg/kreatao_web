import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import split_emails, validate_email_address

from kreatao_web.services.context import FIELDS


class LeadManagementSettings(Document):
	def validate(self):
		for address in split_emails((self.sales_email or "").replace(";", ",")):
			if address and not validate_email_address(address):
				frappe.throw(_("{0} is not a valid email address").format(frappe.utils.escape_html(address)))
		self.default_country_code = re.sub(r"\D", "", self.default_country_code or "")
		if self.whatsapp_template:
			# Fail on save, not when someone clicks Open WhatsApp.
			frappe.render_template(self.whatsapp_template, {key: "" for key in FIELDS})
