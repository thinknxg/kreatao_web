# Copyright (c) 2026, thinknxg and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, escape_html, now_datetime, validate_email_address, validate_phone_number

from kreatao_web.services import emails, leads, settings, spam, whatsapp
from kreatao_web.services.context import answers
from kreatao_web.services.forms import clean_url, website_of


class ContactEnquiry(Document):
	def validate(self):
		self.full_name = (self.full_name or "").strip()
		self.email = (self.email or "").strip()
		self.mobile_number = (self.mobile_number or "").strip()

		if not self.full_name:
			frappe.throw(_("Full Name is required"), frappe.MandatoryError)
		# Only new records: older enquiries and the original website endpoint have no mobile number.
		if self.is_new() and not self.mobile_number and not self.flags.from_legacy_api:
			frappe.throw(_("Mobile Number is required"), frappe.MandatoryError)
		if self.email and validate_email_address(self.email) != self.email:
			frappe.throw(_("Enter a valid email address"), frappe.InvalidEmailAddressError)
		if self.mobile_number and not validate_phone_number(self.mobile_number):
			frappe.throw(_("Enter a valid mobile number"), frappe.InvalidPhoneNumberError)
		if self.source_url:
			self.source_url = clean_url(self.source_url)
		self.website = website_of(self.source_url)

	def before_insert(self):
		self.submitted_on = self.submitted_on or now_datetime()
		self.fingerprint = spam.fingerprint(self.form_id, self)

	def after_insert(self):
		if self.status == "Spam":
			return
		if self.assigned_to:
			self.create_assignment()
		config = settings.get_settings()
		form = emails.get_form(self)

		if cint(form.auto_create_lead if form else config.auto_create_lead):
			self._auto_create_lead(config)

		# Emails only for website submissions, not for records typed into the desk.
		if not (self.flags.from_public_form or self.flags.from_legacy_api):
			return
		notify = cint(form.send_email_notification) if form else config.notify_sales
		if notify and emails.sales_recipients(self, config):
			emails.attempt(self, _("Sales email"), emails.send_sales_notification, config)
		acknowledge = cint(form.send_acknowledgement) if form else config.send_acknowledgement
		if acknowledge and self.email:
			emails.attempt(self, _("Acknowledgement"), emails.send_acknowledgement, config)

	def on_update(self):
		# New records are assigned in after_insert: db_set calls made there hide the change from here.
		if not self.flags.in_insert and self.assigned_to and self.has_value_changed("assigned_to"):
			self.create_assignment()

	def create_assignment(self):
		from frappe.desk.form.assign_to import _add

		try:
			_add(
				{
					"assign_to": [self.assigned_to],
					"doctype": self.doctype,
					"name": self.name,
					"description": _("Follow up enquiry {0} from {1}").format(
						self.name, escape_html(self.full_name)
					),
				},
				ignore_permissions=True,
			)
			# Assigning writes to this row; keep the timestamp current so the next save is accepted.
			self.modified = frappe.db.get_value(self.doctype, self.name, "modified")
		except Exception:
			frappe.log_error(f"Could not assign {self.name}", frappe.get_traceback())

	def _auto_create_lead(self, config):
		"""A Lead failure (custom mandatory fields, CRM rules) must not lose the enquiry."""
		save_point = "kreatao_lead"
		messages = len(frappe.local.message_log)
		frappe.db.savepoint(save_point)
		try:
			leads.create_lead(self, config)
		except Exception:
			frappe.db.rollback(save_point=save_point)
			del frappe.local.message_log[messages:]
			self.lead = None
			frappe.log_error(f"Automatic Lead creation failed for {self.name}", frappe.get_traceback())
			self.add_comment("Info", _("Lead could not be created automatically. See the Error Log."))

	@frappe.whitelist()
	def create_lead(self):
		self.check_permission("write")
		frappe.has_permission("Lead", "create", throw=True)
		if self.status == "Spam":
			frappe.throw(_("Change the status before creating a Lead from a spam enquiry."))
		name, created = leads.create_lead(self, settings.get_settings())
		return {"lead": name, "created": created}

	@frappe.whitelist()
	def send_email(self, force: int = 0):
		self.check_permission("email")
		return emails.send_sales_notification(self, settings.get_settings(), force=cint(force))

	@frappe.whitelist()
	def send_customer_acknowledgement(self, force: int = 0):
		self.check_permission("email")
		emails.send_acknowledgement(self, settings.get_settings(), force=cint(force))

	@frappe.whitelist()
	def open_whatsapp(self):
		"""Return the click-to-chat link and record that it was opened."""
		self.check_permission("write")
		url = whatsapp.enquiry_url(self, settings.get_settings())
		self.db_set({"whatsapp_contacted": 1, "whatsapp_opened_on": now_datetime()})
		self.add_comment("Info", _("WhatsApp chat opened by {0}").format(frappe.session.user))
		return url

	@frappe.whitelist()
	def get_activity(self):
		self.check_permission("read")
		lead = None
		if self.lead and frappe.has_permission("Lead", "read", self.lead):
			lead = frappe.db.get_value(
				"Lead",
				self.lead,
				["name", "lead_name", "status", "lead_owner", "company_name", "email_id", "mobile_no"],
				as_dict=True,
			)
		return {"lead": lead, "emails": emails.delivery_log(self), "answers": answers(self)}
