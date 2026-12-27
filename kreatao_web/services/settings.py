import frappe
from frappe.utils import cint

DEFAULT_WHATSAPP_TEMPLATE = (
	"Hello {{ full_name }}, thank you for your enquiry{% if subject %} about {{ subject }}{% endif %}. "
	"Reference: {{ name }}."
)
DEFAULT_SUCCESS_MESSAGE = "Thank you. We have received your enquiry and will contact you shortly."

DEFAULTS = {
	"auto_create_lead": 1,
	"notify_sales": 1,
	"send_acknowledgement": 0,
	"enable_spam_protection": 1,
	"min_fill_seconds": 3,
	"max_links": 3,
	"rate_limit_count": 10,
	"rate_limit_window": 3600,
	"duplicate_window_minutes": 10,
	"default_country_code": "968",
	"default_lead_source": "Website",
	"whatsapp_template": DEFAULT_WHATSAPP_TEMPLATE,
	"success_message": DEFAULT_SUCCESS_MESSAGE,
}


def get_settings():
	"""Lead Management Settings, with defaults applied for values never saved."""
	doc = frappe.get_cached_doc("Lead Management Settings")
	values = frappe._dict(doc.as_dict())
	saved = frappe.db.get_singles_dict("Lead Management Settings")
	for key, default in DEFAULTS.items():
		# A cleared message template falls back to the built-in one.
		if key not in saved or (key in ("whatsapp_template", "success_message") and not values.get(key)):
			values[key] = default
		elif isinstance(default, int):
			values[key] = cint(values.get(key))
	return values
