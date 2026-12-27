frappe.query_reports["Contact Enquiry Analysis"] = {
	filters: [
		{
			fieldname: "group_by",
			label: __("Group By"),
			fieldtype: "Select",
			options: ["Lead Form", "Website", "Source", "Assigned To", "Status", "Date"],
			default: "Lead Form",
		},
		{ fieldname: "from_date", label: __("From Date"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To Date"), fieldtype: "Date" },
		{
			fieldname: "status",
			label: __("Status"),
			fieldtype: "Select",
			options: ["", "New", "Contacted", "Qualified", "Converted", "Closed", "Spam"],
		},
		{ fieldname: "website", label: __("Website"), fieldtype: "Data" },
		{ fieldname: "source", label: __("Source"), fieldtype: "Data" },
		{ fieldname: "form_id", label: __("Lead Form"), fieldtype: "Link", options: "Lead Form" },
		{ fieldname: "assigned_to", label: __("Assigned To"), fieldtype: "Link", options: "User" },
	],
};
