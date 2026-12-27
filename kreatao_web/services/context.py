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
	"website",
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
	form_name = enquiry.form_id and frappe.db.get_value("Lead Form", enquiry.form_id, "form_name")
	context["form_name"] = clean(form_name or enquiry.form_id)
	context["doctype"] = enquiry.doctype
	context["answers"] = [
		{"label": clean(a.get("label")), "value": clean(a.get("value"))} for a in answers(enquiry)
	]
	return context
