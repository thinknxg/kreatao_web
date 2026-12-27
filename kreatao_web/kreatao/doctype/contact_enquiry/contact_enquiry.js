frappe.ui.form.on('Contact Enquiry', {
	refresh(frm) {
		if (frm.doc.lead) {
			frm.add_custom_button('View Lead', function() {
				frappe.set_route('Form', 'Lead', frm.doc.lead);
			});
		}
	}
});
