import frappe

from kreatao_web.services.analytics import STATUSES, build_filters, conversion_rate, summarise

PAGE_LENGTH = 20


@frappe.whitelist()
def get_dashboard(filters: str | dict | None = None):
	frappe.has_permission("Contact Enquiry", "read", throw=True)
	filters = frappe.parse_json(filters or "{}")

	# Status tiles ignore the status filter so the breakdown stays visible.
	by_status = summarise(filters, "status", ignore_status=True)
	totals = {s: sum(r[s.lower()] for r in by_status) for s in STATUSES}
	total = sum(totals.values())

	return {
		"totals": {
			"total": total,
			**totals,
			"leads": sum(r["leads"] for r in by_status),
			"conversion_rate": conversion_rate(totals["Converted"], total, totals["Spam"]),
		},
		"by_date": summarise(filters, "date")[-90:],
		"by_status": summarise(filters, "status"),
		"by_source": summarise(filters, "source")[:10],
		"by_form": summarise(filters, "form_id")[:10],
		"by_website": summarise(filters, "website")[:10],
		"by_assignee": summarise(filters, "assigned_to")[:20],
	}


@frappe.whitelist()
def get_enquiries(filters: str | dict | None = None, start: int = 0, sort: str = "desc"):
	frappe.has_permission("Contact Enquiry", "read", throw=True)
	filters = build_filters(frappe.parse_json(filters or "{}"))
	rows = frappe.get_list(
		"Contact Enquiry",
		filters=filters,
		fields=[
			"name",
			"full_name",
			"email",
			"mobile_number",
			"company",
			"topic",
			"subject",
			"message",
			"status",
			"source",
			"form_id",
			"website",
			"assigned_to",
			"lead",
			"creation",
		],
		order_by=f"creation {'asc' if sort == 'asc' else 'desc'}",
		limit_start=max(int(start), 0),
		limit_page_length=PAGE_LENGTH,
	)
	count = frappe.get_list("Contact Enquiry", filters=filters, fields=[{"COUNT": "name", "as": "count"}])
	return {"rows": rows, "count": count[0].count if count else 0, "page_length": PAGE_LENGTH}
