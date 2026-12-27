import re
from urllib.parse import quote

import frappe
from frappe import _

from kreatao_web.services.context import template_context


def normalise_number(number, country_code=""):
	"""Digits only, in international format, as wa.me requires."""
	raw = str(number or "").strip()
	digits = re.sub(r"\D", "", raw)
	if raw.startswith("+"):
		return digits
	if digits.startswith("00"):
		return digits[2:]
	country_code = re.sub(r"\D", "", str(country_code or ""))
	if digits.startswith("0"):
		digits = digits.lstrip("0")
		return country_code + digits if digits else ""
	# Short numbers are local ones without a country code.
	if digits and len(digits) <= 9 and country_code and not digits.startswith(country_code):
		return country_code + digits
	return digits


def build_url(number, message, country_code=""):
	"""Official click-to-chat format: https://wa.me/<number>?text=<message>"""
	digits = normalise_number(number, country_code)
	if not 7 <= len(digits) <= 15:
		frappe.throw(_("{0} is not a usable WhatsApp number").format(number or _("(empty)")))
	url = f"https://wa.me/{digits}"
	return f"{url}?text={quote(message)}" if message else url


def render_message(enquiry, config):
	context = template_context(enquiry, escape=False)
	context["business_whatsapp"] = config.whatsapp_number or ""
	return frappe.render_template(config.whatsapp_template or "", context).strip()


def enquiry_url(enquiry, config):
	return build_url(enquiry.mobile_number, render_message(enquiry, config), config.default_country_code)


def visitor_url(form, enquiry, config):
	"""Link shown to a visitor so they can message the business."""
	number = (form.whatsapp_number if form else None) or config.whatsapp_number
	if not number:
		return None
	text = _("Hello, I have just sent an enquiry. Reference: {0}").format(enquiry.name)
	try:
		return build_url(number, text, config.default_country_code)
	except frappe.ValidationError:
		frappe.clear_last_message()
		frappe.log_error("Invalid business WhatsApp number", "Kreatao Lead Forms")
		return None
