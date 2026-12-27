import frappe

from kreatao_web.services.forms import website_of


def execute():
	"""Fill Website on enquiries received before the field existed."""
	rows = frappe.get_all(
		"Contact Enquiry", filters={"source_url": ["is", "set"]}, fields=["name", "source_url"]
	)
	for row in rows:
		frappe.db.set_value(
			"Contact Enquiry", row.name, "website", website_of(row.source_url), update_modified=False
		)
