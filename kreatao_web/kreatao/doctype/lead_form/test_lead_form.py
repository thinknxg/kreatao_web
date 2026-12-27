# Copyright (c) 2026, thinknxg and Contributors
# See license.txt

import frappe

from kreatao_web.tests.utils import LeadTestCase

# The tests create what they need; ERPNext's linked test records pull in unrelated apps.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Lead", "User", "Email Template", "Lead Form"]


class TestLeadForm(LeadTestCase):
	def test_new_form_gets_default_fields_and_slug(self):
		form = self.make_form(form_name="Contact Us! " + frappe.generate_hash(length=5))
		self.assertRegex(form.name, r"^contact-us-[a-z0-9]+$")
		self.assertEqual(
			[f.fieldname for f in form.form_fields], ["full_name", "email", "mobile_number", "message"]
		)

	def test_forms_are_independent(self):
		first, second = self.make_form(), self.make_form()
		first.append("form_fields", {"label": "Budget", "fieldtype": "Number", "visible": 1})
		first.save()
		self.assertEqual(len(first.form_fields), 5)
		self.assertEqual(len(frappe.get_doc("Lead Form", second.name).form_fields), 4)

	def test_published_form_requires_name_and_mobile(self):
		form = self.make_form()
		form.form_fields = [f for f in form.form_fields if f.fieldname != "mobile_number"]
		with self.assertRaises(frappe.ValidationError):
			form.save()
		form.reload()
		form.form_fields = [f for f in form.form_fields if f.fieldname != "mobile_number"]
		form.active = 0
		form.save()

	def test_invalid_configuration_is_rejected(self):
		cases = [
			{"redirect_url": "javascript:alert(1)"},
			{"redirect_url": "//evil.example"},
			{"primary_color": "red;}body{"},
			{"sales_email": "nope"},
		]
		for values in cases:
			with self.subTest(values), self.assertRaises(frappe.ValidationError):
				self.make_form(**values)

	def test_bad_fields_are_rejected(self):
		for field in (
			{"label": "Pick", "fieldtype": "Select"},
			{"label": "Token", "fieldname": "token", "fieldtype": "Text"},
			{"label": "Email", "fieldname": "email", "fieldtype": "Text"},
		):
			form = self.make_form()
			form.form_fields = [f for f in form.form_fields if f.fieldname != field.get("fieldname")]
			form.append("form_fields", {"visible": 1, **field})
			with self.subTest(field), self.assertRaises(frappe.ValidationError):
				form.save()
