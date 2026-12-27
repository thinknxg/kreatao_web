# Copyright (c) 2026, thinknxg and contributors
# For license information, please see license.txt

import re
from urllib.parse import urlsplit

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, split_emails, validate_email_address

from kreatao_web.services import settings

# Keys the public API uses itself.
RESERVED = {
	"form_id",
	"token",
	"values",
	"source",
	"source_url",
	"campaign",
	"medium",
	"cmd",
	"website_confirm",
}
FIXED_TYPES = {"email": "Email", "mobile_number": "Phone"}
REQUIRED_TO_PUBLISH = {"full_name": "Full Name", "mobile_number": "Mobile Number"}

DEFAULT_FIELDS = (
	{"label": "Full Name", "fieldname": "full_name", "fieldtype": "Text", "reqd": 1, "width": "100"},
	{"label": "Email", "fieldname": "email", "fieldtype": "Email", "reqd": 1, "width": "50"},
	{"label": "Mobile Number", "fieldname": "mobile_number", "fieldtype": "Phone", "reqd": 1, "width": "50"},
	{"label": "Message", "fieldname": "message", "fieldtype": "Textarea", "reqd": 0, "width": "100"},
)


class LeadForm(Document):
	def before_naming(self):
		# Naming happens before validation, so the slug has to exist by now.
		self.form_slug = slugify(self.form_slug or self.form_name)

	def before_validate(self):
		if self.is_new() and not self.form_fields:
			for field in DEFAULT_FIELDS:
				self.append("form_fields", {**field, "visible": 1})

	def validate(self):
		if not self.form_slug:
			frappe.throw(_("Form Slug must contain letters or numbers"))
		self.form_title = self.form_title or self.form_name
		self.create_contact_enquiry = 1
		self._validate_fields()
		self._validate_design()
		self._validate_delivery()

	def _validate_fields(self):
		seen = set()
		for index, field in enumerate(self.form_fields, 1):
			field.sort_order = index
			field.fieldname = scrub(field.fieldname or field.label)
			if not field.fieldname:
				frappe.throw(_("Row {0}: Field Name is required").format(index))
			if field.fieldname in RESERVED or field.fieldname.startswith("utm_"):
				frappe.throw(_("Row {0}: {1} is a reserved field name").format(index, field.fieldname))
			if field.fieldname in seen:
				frappe.throw(_("Row {0}: duplicate field name {1}").format(index, field.fieldname))
			seen.add(field.fieldname)

			expected = FIXED_TYPES.get(field.fieldname)
			if expected and field.fieldtype not in (expected, "Hidden"):
				frappe.throw(_("Row {0}: {1} must be of type {2}").format(index, field.fieldname, expected))
			if field.fieldtype in ("Select", "Radio") and not (field.options or "").strip():
				frappe.throw(_("Row {0}: add at least one option for {1}").format(index, field.label))
			if not field.visible and field.reqd and not field.default_value:
				frappe.throw(_("Row {0}: a hidden required field needs a default value").format(index))
			if field.max_length and cint(field.min_length) > cint(field.max_length):
				frappe.throw(_("Row {0}: minimum length is above maximum length").format(index))

		if not self.active:
			return
		for fieldname, label in REQUIRED_TO_PUBLISH.items():
			if not any(
				f.fieldname == fieldname and f.reqd and f.visible and f.fieldtype != "Hidden"
				for f in self.form_fields
			):
				frappe.throw(
					_("To publish, the form needs a visible, required {0} field (field name {1}).").format(
						label, fieldname
					)
				)

	def _validate_design(self):
		for key in ("primary_color", "button_color", "background_color", "text_color"):
			value = (self.get(key) or "").strip()
			if value and not re.fullmatch(r"#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?", value):
				frappe.throw(_("{0} must be a hex colour such as #FF671F").format(self.meta.get_label(key)))

	def _validate_delivery(self):
		url = (self.redirect_url or "").strip()
		if url:
			parts = urlsplit(url)
			relative = url.startswith("/") and not url.startswith("//") and "\\" not in url
			if not relative and not (parts.scheme in ("http", "https") and parts.netloc):
				frappe.throw(_("Redirect URL must be an http(s) address or a path starting with /"))
		for address in split_emails((self.sales_email or "").replace(";", ",")):
			if address and not validate_email_address(address):
				frappe.throw(_("{0} is not a valid email address").format(frappe.utils.escape_html(address)))


def scrub(value):
	return re.sub(r"[^a-z0-9]+", "_", str(value or "").lower()).strip("_")[:60]


def slugify(value):
	return re.sub(r"[^a-z0-9]+", "-", str(value or "").lower()).strip("-")[:80]
