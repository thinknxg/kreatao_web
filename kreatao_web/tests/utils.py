import frappe
from frappe.tests import IntegrationTestCase

SETTINGS = {
	"sales_email": "sales@example.com",
	"notify_sales": 1,
	"send_acknowledgement": 0,
	"auto_create_lead": 1,
	"enable_spam_protection": 1,
	"min_fill_seconds": 0,
	"max_links": 3,
	"rate_limit_count": 0,
	"duplicate_window_minutes": 10,
	"default_country_code": "968",
	"capture_ip_address": 0,
}


class LeadTestCase(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		self.configure(**SETTINGS)
		if not frappe.db.exists("Email Account", {"default_outgoing": 1, "enable_outgoing": 1}):
			frappe.get_doc(
				{
					"doctype": "Email Account",
					"email_account_name": "Kreatao Test",
					"email_id": "noreply@example.com",
					"enable_outgoing": 1,
					"default_outgoing": 1,
					"smtp_server": "localhost",
					"no_smtp_authentication": 1,
				}
			).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def configure(self, **values):
		for key, value in values.items():
			frappe.db.set_single_value("Lead Management Settings", key, value)

	def make_form(self, **kwargs):
		values = {"doctype": "Lead Form", "form_name": f"Form {frappe.generate_hash(length=8)}", "active": 1}
		return frappe.get_doc({**values, **kwargs}).insert()

	def make_enquiry(self, **kwargs):
		key = frappe.generate_hash(length=8).lower()
		values = {
			"doctype": "Contact Enquiry",
			"full_name": "Aisha Al Balushi",
			"email": f"{key}@example.com",
			"mobile_number": "+96891234567",
		}
		return frappe.get_doc({**values, **kwargs}).insert()

	def queued(self, enquiry):
		return frappe.db.count(
			"Email Queue", {"reference_doctype": "Contact Enquiry", "reference_name": enquiry}
		)
