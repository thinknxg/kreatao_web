"""Lead Form configuration and server-side validation of submitted values."""

import re
from urllib.parse import urlsplit

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate, strip_html, validate_email_address, validate_phone_number

from kreatao_web.services import settings

# Field names that are stored in a Contact Enquiry column. Everything else goes to form_data.
CORE_FIELDS = ("full_name", "email", "mobile_number", "subject", "message", "company")
MAX_LENGTH = {"message": 5000, "source_url": 1000}
CHOICE_TYPES = ("Select", "Radio")
DESIGN_FIELDS = (
	"primary_color",
	"button_color",
	"background_color",
	"text_color",
	"border_radius",
	"input_style",
	"form_width",
	"field_spacing",
	"font_family",
	"font_size",
	"show_title",
)


def clean_text(value, max_length=140, multiline=False):
	"""Plain text only: no markup, no control characters, bounded length."""
	if value is None:
		return ""
	value = strip_html(str(value)).replace("\r\n", "\n")
	value = re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", value)
	if not multiline:
		value = " ".join(value.split())
	return value.strip()[:max_length]


def clean_url(value):
	value = str(value or "").strip()[:1000]
	try:
		parts = urlsplit(value)
	except ValueError:
		return ""
	if parts.scheme in ("http", "https") and parts.netloc and not re.search(r"[\s<>\"']", value):
		return value
	return ""


def website_of(value):
	"""Domain of a page address or typed domain: lower case, without "www." or port."""
	value = str(value or "").strip()
	if value and "://" not in value:
		value = f"https://{value}"
	try:
		host = urlsplit(value).hostname or ""
	except ValueError:
		return ""
	return host.removeprefix("www.")[:140]


def clean_values(values):
	out = {}
	for key, value in values.items():
		if key == "source_url":
			out[key] = clean_url(value)
		else:
			out[key] = clean_text(value, MAX_LENGTH.get(key, 140), multiline=key == "message")
	return out


def options_of(field):
	return [o.strip() for o in (field.options or "").split("\n") if o.strip()]


def public_config(form):
	"""Only what a visitor needs to draw the form. Never add recipients or owners here."""
	config = settings.get_settings()
	fields = sorted(form.form_fields, key=lambda f: (cint(f.sort_order), cint(f.idx)))
	return {
		"form_id": form.name,
		"title": form.form_title,
		"description": form.description,
		"submit_label": form.submit_button_text or _("Submit"),
		"design": {key: form.get(key) for key in DESIGN_FIELDS},
		"fields": [
			{
				"label": f.label,
				"fieldname": f.fieldname,
				"fieldtype": f.fieldtype,
				"placeholder": f.placeholder,
				"reqd": cint(f.reqd),
				"options": options_of(f),
				"help_text": f.help_text,
				"width": cint(f.width) or 100,
				"default_value": f.default_value,
				"visible": cint(f.visible),
				"min_length": cint(f.min_length),
				"max_length": cint(f.max_length),
			}
			for f in fields
			if cint(f.visible) or f.fieldtype == "Hidden"
		],
		"success_message": form.success_message or config.success_message,
	}


def _check_value(field, value):
	"""Return (cleaned value, error message or None)."""
	label = _(field.label)
	kind = field.fieldtype

	if kind == "Checkbox":
		checked = str(value).strip().lower() in ("1", "true", "yes", "on")
		if field.reqd and not checked:
			return "", _("{0} is required").format(label)
		return ("Yes" if checked else "No"), None

	limit = MAX_LENGTH.get(field.fieldname, 2000 if kind == "Textarea" else 140)
	raw = strip_html(str(value or "")).strip()
	if len(raw) > (cint(field.max_length) or limit):
		return "", _("{0} is too long").format(label)
	value = clean_text(raw, limit, multiline=kind == "Textarea")

	if not value:
		return "", _("{0} is required").format(label) if field.reqd else None
	if cint(field.min_length) and len(value) < cint(field.min_length):
		return value, _("{0} is too short").format(label)

	if kind == "Email" and validate_email_address(value) != value:
		return value, _("Enter a valid email address")
	if kind == "Phone" and (not validate_phone_number(value) or len(re.sub(r"\D", "", value)) < 6):
		return value, _("Enter a valid phone number")
	if kind == "Number" and not re.fullmatch(r"-?\d+(\.\d+)?", value):
		return value, _("{0} must be a number").format(label)
	if kind == "URL" and not clean_url(value):
		return value, _("{0} must be a web address starting with http:// or https://").format(label)
	if kind == "Date":
		try:
			if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
				raise ValueError
			getdate(value)
		except Exception:
			return value, _("{0} must be a valid date").format(label)
	if kind in CHOICE_TYPES and value not in options_of(field):
		return value, _("Choose a valid option for {0}").format(label)
	return value, None


def validate_submission(form, data):
	"""Validate `data` against the saved form. Unknown keys are ignored.

	Returns (core_values, extra_answers, errors).
	"""
	core, extra, errors = {}, [], {}
	for field in sorted(form.form_fields, key=lambda f: (cint(f.sort_order), cint(f.idx))):
		submitted = data.get(field.fieldname)
		if field.fieldtype == "Hidden":
			# A configured value always wins over whatever the browser sent.
			value = clean_text(field.default_value or submitted, MAX_LENGTH.get(field.fieldname, 140))
			error = _("{0} is required").format(field.label) if field.reqd and not value else None
		elif not field.visible:
			value, error = clean_text(field.default_value), None
		else:
			value, error = _check_value(field, submitted)

		if error:
			errors[field.fieldname] = error
		if field.fieldname in CORE_FIELDS:
			core[field.fieldname] = value
		elif value:
			extra.append({"label": field.label, "fieldname": field.fieldname, "value": value})
	return core, extra, errors
