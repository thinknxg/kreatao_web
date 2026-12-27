frappe.ui.form.on("Lead Form", {
	refresh(frm) {
		if (frm.is_new()) {
			frm.set_intro(
				__("Save the form, then open the designer to arrange fields and styling.")
			);
			return;
		}
		frm.add_custom_button(__("Open Designer"), () =>
			frappe.set_route("lead-form-designer", frm.doc.name)
		);
		frm.add_custom_button(__("View Enquiries"), () =>
			frappe.set_route("List", "Contact Enquiry", { form_id: frm.doc.name })
		);
		if (frm.doc.active) {
			frm.add_custom_button(__("Open Form Page"), () =>
				window.open(`/lead-form/${frm.doc.name}`, "_blank")
			);
		}
	},
});
