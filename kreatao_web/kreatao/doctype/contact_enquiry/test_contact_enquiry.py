# Copyright (c) 2026, thinknxg and Contributors
# See license.txt

from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import frappe

from kreatao_web.services import whatsapp
from kreatao_web.tests.utils import LeadTestCase

# The tests create what they need; ERPNext's linked test records pull in unrelated apps.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Lead", "User", "Email Template", "Lead Form"]


class TestContactEnquiry(LeadTestCase):
	def test_creation_sets_series_status_and_timestamp(self):
		doc = self.make_enquiry()
		self.assertTrue(doc.name.startswith("CE-"))
		self.assertEqual(doc.status, "New")
		self.assertTrue(doc.submitted_on)

	def test_required_fields(self):
		for missing in ("full_name", "mobile_number"):
			with self.assertRaises(frappe.MandatoryError):
				self.make_enquiry(**{missing: ""})

	def test_email_and_phone_validation(self):
		with self.assertRaises(frappe.InvalidEmailAddressError):
			self.make_enquiry(email="not-an-email")
		with self.assertRaises(frappe.InvalidPhoneNumberError):
			self.make_enquiry(mobile_number="call me")

	def test_old_record_without_mobile_can_still_be_edited(self):
		doc = self.make_enquiry()
		doc.db_set("mobile_number", None)
		doc.reload()
		doc.status = "Contacted"
		doc.save()

	def test_record_from_before_the_upgrade_can_be_edited(self):
		doc = self.make_enquiry()
		frappe.db.set_value(
			"Contact Enquiry",
			doc.name,
			{"naming_series": None, "mobile_number": None, "submitted_on": None, "fingerprint": None},
		)
		doc.reload()
		doc.status = "Closed"
		doc.save()

	def test_lead_is_created_and_linked(self):
		doc = self.make_enquiry(company="Muscat Trading", subject="ERP", message="Call me")
		doc.reload()
		lead = frappe.get_doc("Lead", doc.lead)
		self.assertEqual(lead.email_id, doc.email)
		self.assertEqual(lead.mobile_no, doc.mobile_number)
		self.assertEqual(lead.company_name, "Muscat Trading")
		self.assertEqual(lead.first_name, "Aisha")
		self.assertEqual(lead.utm_source, "Website")

	def test_unknown_source_does_not_break_lead_creation(self):
		doc = self.make_enquiry(source="Some Campaign Nobody Configured")
		self.assertTrue(frappe.db.get_value("Contact Enquiry", doc.name, "lead"))
		self.assertFalse(frappe.db.exists("UTM Source", "Some Campaign Nobody Configured"))

	def test_no_duplicate_lead(self):
		first = self.make_enquiry()
		first.reload()
		self.assertEqual(first.create_lead(), {"lead": first.lead, "created": False})
		second = self.make_enquiry(email=first.email, message="again")
		second.reload()
		self.assertEqual(second.lead, first.lead)
		self.assertEqual(frappe.db.count("Lead", {"email_id": first.email}), 1)

	def test_manual_lead_creation_when_automation_is_off(self):
		self.configure(auto_create_lead=0)
		doc = self.make_enquiry()
		self.assertFalse(doc.lead)
		self.assertTrue(doc.create_lead()["created"])
		self.assertFalse(doc.create_lead()["created"])

	def test_lead_failure_keeps_the_enquiry(self):
		with patch("kreatao_web.services.leads._utm_source", side_effect=frappe.ValidationError("boom")):
			doc = self.make_enquiry()
		self.assertTrue(frappe.db.exists("Contact Enquiry", doc.name))
		self.assertFalse(frappe.db.get_value("Contact Enquiry", doc.name, "lead"))

	def test_send_email_and_block_repeat(self):
		doc = self.make_enquiry(message="Hello")
		self.assertEqual(doc.send_email(), ["sales@example.com"])
		self.assertEqual(self.queued(doc.name), 1)
		self.assertTrue(doc.email_sent)
		with self.assertRaises(frappe.ValidationError):
			doc.send_email()
		doc.send_email(force=1)
		self.assertEqual(self.queued(doc.name), 2)

	def test_email_template_cannot_be_injected(self):
		doc = self.make_enquiry(message="{{ frappe.session.user }}")
		doc.send_email()
		body = frappe.db.get_value("Email Queue", {"reference_name": doc.name}, "message")
		self.assertIn("frappe.session.user", body)

	def test_missing_recipient_is_reported(self):
		self.configure(sales_email="")
		with self.assertRaises(frappe.ValidationError):
			self.make_enquiry().send_email()

	def test_whatsapp_url(self):
		self.assertEqual(whatsapp.build_url("9123 4567", "", "968"), "https://wa.me/96891234567")
		self.assertEqual(whatsapp.build_url("+971 54 475 6101", "", "968"), "https://wa.me/971544756101")
		self.assertEqual(whatsapp.build_url("00968 91234567", "", "968"), "https://wa.me/96891234567")
		with self.assertRaises(frappe.ValidationError):
			whatsapp.build_url("12", "", "")

	def test_open_whatsapp_records_the_action(self):
		doc = self.make_enquiry(subject="Pricing & demo")
		url = doc.open_whatsapp()
		self.assertTrue(url.startswith("https://wa.me/96891234567?text="))
		self.assertIn("Pricing & demo", parse_qs(urlsplit(url).query)["text"][0])
		self.assertTrue(doc.whatsapp_contacted)
		self.assertTrue(doc.whatsapp_opened_on)

	def test_actions_require_permission(self):
		doc = self.make_enquiry()
		frappe.set_user("Guest")
		for action in (doc.create_lead, doc.send_email, doc.open_whatsapp, doc.get_activity):
			with self.assertRaises(frappe.PermissionError):
				action()

	def test_assignment_creates_todo(self):
		doc = self.make_enquiry(assigned_to="Administrator")
		self.assertTrue(
			frappe.db.exists("ToDo", {"reference_type": "Contact Enquiry", "reference_name": doc.name})
		)

	def test_reassignment_and_later_save(self):
		doc = self.make_enquiry()
		doc.assigned_to = "Administrator"
		doc.save()
		doc.status = "Contacted"
		doc.save()
		self.assertEqual(
			frappe.db.count("ToDo", {"reference_type": "Contact Enquiry", "reference_name": doc.name}), 1
		)

	def test_customer_marks_enquiry_converted(self):
		doc = self.make_enquiry()
		doc.reload()
		frappe.get_doc(
			{"doctype": "Customer", "customer_name": "Converted Co " + doc.name, "lead_name": doc.lead}
		).insert(ignore_permissions=True, ignore_mandatory=True)
		self.assertEqual(frappe.db.get_value("Contact Enquiry", doc.name, "status"), "Converted")
