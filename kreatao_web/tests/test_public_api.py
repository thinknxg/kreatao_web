import json
from unittest.mock import patch

import frappe

from kreatao_web.api import submit_contact_form
from kreatao_web.api.lead_forms import get_form, submit
from kreatao_web.services import spam
from kreatao_web.tests.utils import LeadTestCase


class TestPublicLeadForms(LeadTestCase):
	def setUp(self):
		super().setUp()
		self.form = self.make_form(enable_whatsapp=1, whatsapp_number="+968 9535 1035")
		self.email = f"{frappe.generate_hash(length=8).lower()}@example.com"
		frappe.set_user("Guest")

	def send(self, form=None, values=None, **kwargs):
		form = form or self.form
		data = {"full_name": "Salim Said", "email": self.email, "mobile_number": "91234567", "message": "Hi"}
		data.update(values or {})
		kwargs.setdefault("token", spam.make_token(form.name))
		frappe.local.response = frappe._dict()
		return submit(form_id=form.name, values=json.dumps(data), **kwargs)

	def enquiries(self, **filters):
		return frappe.get_all("Contact Enquiry", filters={"form_id": self.form.name, **filters}, fields=["*"])

	def test_end_to_end_enquiry_to_lead(self):
		result = self.send(source_url="https://www.example.com/contact", utm_campaign="launch")
		self.assertTrue(result["ok"], result)
		self.assertTrue(result["whatsapp_url"].startswith("https://wa.me/96895351035?text="))
		(enquiry,) = self.enquiries()
		self.assertEqual(enquiry.source, "Website")
		self.assertEqual(enquiry.campaign, "launch")
		self.assertEqual(enquiry.source_url, "https://www.example.com/contact")
		self.assertTrue(enquiry.lead)
		self.assertEqual(frappe.db.get_value("Lead", enquiry.lead, "email_id"), self.email)
		self.assertEqual(self.queued(enquiry.name), 1)
		self.assertTrue(enquiry.email_sent)
		self.assertFalse(enquiry.ip_address)

	def test_guest_submission_with_assignee_and_template(self):
		frappe.set_user("Administrator")
		template = frappe.get_doc(
			{
				"doctype": "Email Template",
				"name": "Kreatao " + frappe.generate_hash(length=6),
				"subject": "Lead {{ enquiry_id }}",
				"response": "<p>From {{ full_name }}</p>",
			}
		).insert()
		self.form.db_set({"assigned_to": "Administrator", "email_template": template.name})
		frappe.set_user("Guest")
		self.assertTrue(self.send()["ok"])
		(enquiry,) = self.enquiries()
		self.assertEqual(enquiry.assigned_to, "Administrator")
		self.assertTrue(frappe.db.exists("ToDo", {"reference_name": enquiry.name}))
		self.assertEqual(frappe.db.get_value("Lead", enquiry.lead, "lead_owner"), "Administrator")
		self.assertEqual(self.queued(enquiry.name), 1)

	def test_shared_mobile_does_not_merge_different_people(self):
		self.send()
		self.send(values={"email": "colleague-" + self.email})
		self.assertEqual(len({r.lead for r in self.enquiries()}), 2)

	def test_public_config_hides_internal_settings(self):
		frappe.set_user("Administrator")
		self.form.db_set({"sales_email": "private@example.com", "assigned_to": "Administrator"})
		frappe.set_user("Guest")
		config = get_form(self.form.name)
		self.assertTrue(config["token"])
		dumped = json.dumps(config, default=str)
		for secret in ("private@example.com", "Administrator", "sales_email", "assigned_to"):
			self.assertNotIn(secret, dumped)

	def test_guest_cannot_read_enquiries(self):
		self.assertFalse(frappe.has_permission("Contact Enquiry", "read"))
		self.assertFalse(frappe.has_permission("Lead Form", "read"))

	def test_form_automation_switches(self):
		frappe.set_user("Administrator")
		self.form.db_set({"auto_create_lead": 0, "send_email_notification": 0, "send_acknowledgement": 1})
		frappe.set_user("Guest")
		self.send()
		(enquiry,) = self.enquiries()
		self.assertFalse(enquiry.lead)
		self.assertFalse(enquiry.email_sent)
		self.assertTrue(enquiry.acknowledgement_sent)

	def test_dynamic_validation(self):
		frappe.set_user("Administrator")
		self.form.append(
			"form_fields",
			{"label": "Plan", "fieldtype": "Select", "options": "Basic\nPro", "reqd": 1, "visible": 1},
		)
		self.form.append("form_fields", {"label": "Seats", "fieldtype": "Number", "visible": 1})
		self.form.append("form_fields", {"label": "Ref", "fieldtype": "Hidden", "default_value": "fixed"})
		self.form.save()
		frappe.set_user("Guest")

		result = self.send(values={"full_name": "", "email": "bad", "plan": "Gold", "seats": "many"})
		self.assertFalse(result["ok"])
		self.assertEqual(set(result["errors"]), {"full_name", "email", "plan", "seats"})
		self.assertEqual(frappe.local.response.http_status_code, 417)
		self.assertFalse(self.enquiries())

		result = self.send(values={"plan": "Pro", "seats": "5", "ref": "tampered", "status": "Closed"})
		self.assertTrue(result["ok"], result)
		(enquiry,) = self.enquiries()
		answers = {a["fieldname"]: a["value"] for a in json.loads(enquiry.form_data)}
		self.assertEqual(answers, {"plan": "Pro", "seats": "5", "ref": "fixed"})
		self.assertEqual(enquiry.status, "New")

	def test_markup_is_stripped(self):
		self.send(values={"message": "<img src=x onerror=alert(1)><b>Hello</b>"})
		self.assertEqual(self.enquiries()[0].message, "Hello")

	def test_inactive_and_unknown_forms_are_rejected(self):
		frappe.set_user("Administrator")
		self.form.db_set("active", 0)
		frappe.set_user("Guest")
		self.assertFalse(self.send()["ok"])
		self.assertEqual(frappe.local.response.http_status_code, 404)
		self.assertFalse(get_form("no-such-form")["ok"])
		self.assertFalse(self.enquiries())

	def test_guest_submission_can_be_disabled(self):
		frappe.set_user("Administrator")
		self.form.db_set("allow_guest_submission", 0)
		frappe.set_user("Guest")
		self.assertFalse(self.send()["ok"])
		self.assertEqual(frappe.local.response.http_status_code, 403)

	def test_repeat_submissions_are_stored_once(self):
		token = spam.make_token(self.form.name)
		self.assertTrue(self.send(token=token)["ok"])
		self.assertTrue(self.send(token=token, values={"message": "changed"})["ok"])
		self.assertTrue(self.send()["ok"])  # same content, new token
		self.assertEqual(len(self.enquiries()), 1)
		self.assertEqual(frappe.db.count("Lead", {"email_id": self.email}), 1)

	def test_honeypot_stores_nothing(self):
		self.assertTrue(self.send(website_confirm="http://spam.example")["ok"])
		self.assertFalse(self.enquiries())

	def test_missing_or_forged_token(self):
		for token in (None, "x", f"{self.form.name}|1|abc|deadbeef", spam.make_token("other-form")):
			result = self.send(token=token)
			self.assertFalse(result["ok"])
			self.assertEqual(result["code"], "expired_token")
		self.assertFalse(self.enquiries())

	def test_fast_or_link_stuffed_submissions_are_spam(self):
		self.configure(min_fill_seconds=30)
		self.send()
		self.configure(min_fill_seconds=0)
		self.send(values={"message": "http://a.co http://b.co http://c.co http://d.co"})
		rows = self.enquiries()
		self.assertEqual([r.status for r in rows], ["Spam", "Spam"])
		self.assertFalse(any(r.lead for r in rows))
		self.assertFalse(any(self.queued(r.name) for r in rows))

	def test_rate_limit(self):
		self.configure(rate_limit_count=2)
		previous = getattr(frappe.local, "request_ip", None)
		frappe.local.request_ip = f"test-{frappe.generate_hash(length=8)}"
		try:
			results = [self.send(values={"message": str(i)}) for i in range(3)]
		finally:
			frappe.local.request_ip = previous
		self.assertEqual([r["ok"] for r in results], [True, True, False])
		self.assertEqual(frappe.local.response.http_status_code, 429)

	def test_bad_payloads(self):
		for payload in ("not json", "[1]", '{"full_name": {"a": 1}}'):
			frappe.local.response = frappe._dict()
			result = submit(form_id=self.form.name, values=payload, token=spam.make_token(self.form.name))
			self.assertFalse(result["ok"])
			self.assertEqual(frappe.local.response.http_status_code, 400)

	def test_email_failure_does_not_lose_the_enquiry(self):
		with patch("frappe.sendmail", side_effect=frappe.OutgoingEmailError("no account")):
			self.assertTrue(self.send()["ok"])
		(enquiry,) = self.enquiries()
		self.assertFalse(enquiry.email_sent)
		self.assertTrue(enquiry.lead)

	def test_legacy_endpoint_still_works(self):
		result = submit_contact_form(
			"Old Caller", self.email, topic="ERP", message="From the old form", source="Kreatao.com Website"
		)
		self.assertEqual(result, {"success": True})
		enquiry = frappe.get_all("Contact Enquiry", filters={"email": self.email}, fields=["*"])[0]
		self.assertEqual(enquiry.topic, "ERP")
		self.assertTrue(enquiry.lead)
