"""Values available to email and WhatsApp templates."""

import frappe
from frappe.utils import escape_html

FIELDS = (
	"name",
	"full_name",
	"email",
	"mobile_number",
	"subject",
	"message",
	"company",
	"source",
	"source_url",
)


def answers(enquiry):
	try:
		return frappe.parse_json(enquiry.form_data) if enquiry.form_data else []
	except ValueError:
		return []


def template_context(enquiry, escape=True):
	clean = (lambda v: escape_html(str(v or ""))) if escape else (lambda v: str(v or ""))
	context = {key: clean(enquiry.get(key)) for key in FIELDS}
	context["enquiry_id"] = context["name"]
	context["doctype"] = enquiry.doctype
	context["answers"] = [
		{"label": clean(a.get("label")), "value": clean(a.get("value"))} for a in answers(enquiry)
	]
	return context
