import frappe

no_cache = 1


def get_context(context):
	slug = frappe.form_dict.get("slug")
	form = slug and frappe.db.get_value(
		"Lead Form", {"name": slug, "active": 1}, ["name", "form_title"], as_dict=True
	)
	if not form:
		raise frappe.DoesNotExistError
	context.form_id = form.name
	context.title = form.form_title
	context.no_breadcrumbs = 1
