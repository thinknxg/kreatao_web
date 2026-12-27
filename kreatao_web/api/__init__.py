import frappe
from frappe import _

from kreatao_web.services import forms, settings, spam


@frappe.whitelist(allow_guest=True, methods=["POST"])
def submit_contact_form(
	full_name,
	email,
	company=None,
	topic=None,
	message=None,
	source=None,
	mobile_number=None,
	subject=None,
):
	"""Original website contact endpoint. The signature stays backward compatible.

	New integrations should use `kreatao_web.api.lead_forms.submit`.
	"""
	config = settings.get_settings()
	spam.check_rate_limit("contact_form", config)

	values = forms.clean_values(
		{
			"full_name": full_name,
			"email": email,
			"company": company,
			"message": message,
			"mobile_number": mobile_number,
			"subject": subject,
			"source": source,
		}
	)
	if not values.get("full_name"):
		frappe.throw(_("Full Name is required"))
	if not values.get("email"):
		frappe.throw(_("Email is required"))

	topic = forms.clean_text(topic, 140) or None
	topics = (frappe.get_meta("Contact Enquiry").get_field("topic").options or "").split("\n")
	if topic and topic not in topics:
		topic = "Other"

	if spam.is_duplicate(None, values, config):
		return {"success": True}

	doc = frappe.get_doc({"doctype": "Contact Enquiry", "topic": topic, **values})
	doc.source = doc.source or "Website"
	doc.flags.from_legacy_api = True
	if spam.has_too_many_links(values, config):
		doc.status = "Spam"
	doc.insert(ignore_permissions=True)
	return {"success": True}
