frappe.listview_settings["Contact Enquiry"] = {
	add_fields: ["status"],
	get_indicator(doc) {
		const colors = {
			New: "orange",
			Contacted: "blue",
			Qualified: "purple",
			Converted: "green",
			Closed: "gray",
			Spam: "red",
		};
		return [__(doc.status), colors[doc.status] || "gray", `status,=,${doc.status}`];
	},
};
