"""Permission-aware aggregation over Contact Enquiry."""

import frappe
from frappe import _
from frappe.query_builder.functions import Count, Date
from frappe.utils import flt, getdate

from kreatao_web.services.forms import website_of

STATUSES = ("New", "Contacted", "Qualified", "Converted", "Closed", "Spam")
GROUPABLE = ("status", "source", "form_id", "website", "assigned_to", "date")


def build_filters(filters, ignore_status=False):
	filters = frappe._dict(filters or {})
	out = []
	if filters.from_date:
		out.append(["creation", ">=", f"{getdate(filters.from_date)} 00:00:00"])
	if filters.to_date:
		out.append(["creation", "<=", f"{getdate(filters.to_date)} 23:59:59.999999"])
	for key in ("status", "source", "form_id", "assigned_to"):
		if filters.get(key) and not (ignore_status and key == "status"):
			out.append([key, "=", str(filters[key])])
	if filters.website:
		# Accept a pasted address as well as a bare domain.
		out.append(["website", "=", website_of(filters.website) or str(filters.website)])
	return out


def conversion_rate(converted, total, spam):
	genuine = total - spam
	return flt(converted * 100 / genuine, 1) if genuine else 0


def _count_by_day(filters):
	"""get_list has no DATE function, so build on the permission-checked query."""
	table = frappe.qb.DocType("Contact Enquiry")
	query = frappe.qb.get_query(
		"Contact Enquiry", fields=["status"], filters=filters, order_by=None, ignore_permissions=False
	)
	day = Date(table.creation)
	query = query.select(
		Count(table.name).as_("count"), Count(table.lead).as_("leads"), day.as_("date")
	).groupby(table.status, day)
	return query.run(as_dict=True)


def summarise(filters, group_by, ignore_status=False):
	"""One row per group with a count for each status, leads created and conversion rate."""
	if group_by not in GROUPABLE:
		frappe.throw(_("Cannot group by {0}").format(group_by))
	query_filters = build_filters(filters, ignore_status)
	if group_by == "date":
		records = _count_by_day(query_filters)
	else:
		columns = ["status"] if group_by == "status" else ["status", group_by]
		records = frappe.get_list(
			"Contact Enquiry",
			filters=query_filters,
			fields=[*columns, {"COUNT": "name", "as": "count"}, {"COUNT": "lead", "as": "leads"}],
			group_by=", ".join(columns),
			order_by=None,
			limit_page_length=0,
		)
	rows = {}
	for record in records:
		key = str(record.get(group_by) or "")
		row = rows.setdefault(
			key,
			{
				"group": key or _("Not set"),
				"key": key,
				"total": 0,
				"leads": 0,
				**{s.lower(): 0 for s in STATUSES},
			},
		)
		row["total"] += record.count
		row["leads"] += record.leads
		if record.status in STATUSES:
			row[record.status.lower()] += record.count
	for row in rows.values():
		row["conversion_rate"] = conversion_rate(row["converted"], row["total"], row["spam"])
	if group_by == "date":
		return sorted(rows.values(), key=lambda r: r["key"])
	return sorted(rows.values(), key=lambda r: -r["total"])
