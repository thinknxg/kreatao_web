import frappe

from kreatao_web.services.settings import DEFAULTS


def ensure_lead_source():
	"""Also runs before install: Frappe saves new Single DocTypes, with their link defaults,
	before after_install is called."""
	if not frappe.db.exists("UTM Source", "Website"):
		frappe.get_doc({"doctype": "UTM Source", "name": "Website"}).insert(
			ignore_permissions=True, set_name="Website"
		)


def ensure_defaults():
	"""Runs after install and once from a patch. Fills only settings that have no value."""
	ensure_lead_source()
	saved = frappe.db.get_singles_dict("Lead Management Settings")
	for key, value in DEFAULTS.items():
		if saved.get(key) in (None, ""):
			frappe.db.set_single_value("Lead Management Settings", key, value)
