import frappe
from frappe.utils import escape_html
from markupsafe import Markup

SCRIPT = "/assets/kreatao_web/js/lead-form-embed.js"


def lead_form(form_id):
	"""Jinja helper for Web Pages and templates: {{ lead_form("contact-us") }}"""
	if not frappe.db.exists("Lead Form", {"name": form_id, "active": 1}):
		return Markup("")
	return Markup(f'<div data-kreatao-form="{escape_html(form_id)}"></div><script src="{SCRIPT}"></script>')
