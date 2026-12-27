import frappe
from frappe import _

from kreatao_web.services.analytics import STATUSES, summarise

GROUPS = {
	"Status": "status",
	"Source": "source",
	"Lead Form": "form_id",
	"Website": "website",
	"Assigned To": "assigned_to",
	"Date": "date",
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	frappe.has_permission("Contact Enquiry", "read", throw=True)
	group_by = filters.get("group_by") or "Lead Form"
	rows = summarise(filters, GROUPS.get(group_by, "form_id"))

	columns = [{"label": _(group_by), "fieldname": "group", "fieldtype": "Data", "width": 220}]
	columns.append({"label": _("Total"), "fieldname": "total", "fieldtype": "Int", "width": 90})
	columns += [{"label": _(s), "fieldname": s.lower(), "fieldtype": "Int", "width": 100} for s in STATUSES]
	columns.append({"label": _("Leads Created"), "fieldname": "leads", "fieldtype": "Int", "width": 120})
	columns.append(
		{"label": _("Conversion Rate"), "fieldname": "conversion_rate", "fieldtype": "Percent", "width": 130}
	)

	chart = {
		"data": {
			"labels": [r["group"] for r in rows],
			"datasets": [{"name": _("Enquiries"), "values": [r["total"] for r in rows]}],
		},
		"type": "bar",
	}
	return columns, rows, None, chart if rows else None
