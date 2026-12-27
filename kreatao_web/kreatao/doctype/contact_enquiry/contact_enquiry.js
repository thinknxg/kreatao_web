frappe.ui.form.on("Contact Enquiry", {
	refresh(frm) {
		const esc = (v) => frappe.utils.escape_html(String(v ?? ""));
		["answers_html", "lead_html", "email_log_html"].forEach((f) =>
			frm.fields_dict[f].$wrapper.empty()
		);
		if (frm.is_new()) return;

		const colors = {
			New: "orange",
			Contacted: "blue",
			Qualified: "purple",
			Converted: "green",
			Closed: "gray",
			Spam: "red",
		};
		frm.dashboard.add_indicator(__(frm.doc.status), colors[frm.doc.status] || "gray");

		// Unsaved edits would be ignored by the server, which reads the saved record.
		const run = (method, args, freeze_message) => {
			const ready = frm.is_dirty() ? frm.save() : Promise.resolve();
			return ready.then(() =>
				frm.call({ method, doc: frm.doc, args, freeze: true, freeze_message })
			);
		};

		const send = (method, already_sent, question, done) => {
			const go = (force) =>
				run(method, { force }, __("Queuing email...")).then(() => {
					frappe.show_alert({ message: done, indicator: "green" });
					frm.reload_doc();
				});
			if (already_sent) frappe.confirm(question, () => go(1));
			else go(0);
		};

		frm.add_custom_button(__("Send Email"), () =>
			send(
				"send_email",
				frm.doc.email_sent,
				__("This enquiry was already emailed to sales. Send it again?"),
				__("Sales email queued")
			)
		);

		if (frm.doc.email) {
			frm.add_custom_button(__("Send Acknowledgement"), () =>
				send(
					"send_customer_acknowledgement",
					frm.doc.acknowledgement_sent,
					__("An acknowledgement was already sent. Send another?"),
					__("Acknowledgement queued")
				)
			);
		}

		if (frm.doc.mobile_number) {
			frm.add_custom_button(__("Open WhatsApp"), () => {
				// Open the tab during the click, or the browser blocks it as a pop-up.
				const tab = window.open("", "_blank");
				if (tab) tab.opener = null;
				run("open_whatsapp")
					.then((r) => {
						if (tab) tab.location = r.message;
						else
							frappe.msgprint(
								`<a href="${esc(r.message)}" target="_blank" rel="noopener">${__(
									"Open WhatsApp"
								)}</a>`
							);
						frm.reload_doc();
					})
					.catch(() => tab && tab.close());
			});
		}

		if (frm.doc.lead) {
			frm.add_custom_button(__("View Lead"), () =>
				frappe.set_route("Form", "Lead", frm.doc.lead)
			);
		} else if (frm.doc.status !== "Spam" && frappe.model.can_create("Lead")) {
			const button = frm.add_custom_button(__("Create Lead"), () => {
				button.prop("disabled", true);
				run("create_lead", {}, __("Creating Lead..."))
					.then((r) => {
						const { lead, created } = r.message;
						const link = frappe.utils.get_form_link("Lead", lead, true);
						frappe.msgprint({
							title: created ? __("Lead created") : __("Linked to existing Lead"),
							message: link,
							indicator: "green",
						});
						frm.reload_doc();
					})
					.finally(() => button.prop("disabled", false));
			});
		}

		frm.call({ method: "get_activity", doc: frm.doc }).then((r) => {
			const data = r.message || {};
			if (data.answers?.length) {
				frm.fields_dict.answers_html.$wrapper.html(
					`<table class="table table-bordered">${data.answers
						.map(
							(a) =>
								`<tr><th style="width:30%">${esc(a.label)}</th><td>${esc(
									a.value
								)}</td></tr>`
						)
						.join("")}</table>`
				);
			}
			if (data.lead) {
				const rows = [
					[
						__("Lead"),
						frappe.utils.get_form_link(
							"Lead",
							data.lead.name,
							true,
							esc(data.lead.lead_name || data.lead.name)
						),
					],
					[__("Lead Status"), esc(__(data.lead.status))],
					[__("Lead Owner"), esc(data.lead.lead_owner)],
					[__("Organization"), esc(data.lead.company_name)],
					[__("Email"), esc(data.lead.email_id)],
					[__("Mobile"), esc(data.lead.mobile_no)],
				];
				frm.fields_dict.lead_html.$wrapper.html(
					`<table class="table table-bordered">${rows
						.filter((row) => row[1])
						.map(([k, v]) => `<tr><th style="width:30%">${k}</th><td>${v}</td></tr>`)
						.join("")}</table>`
				);
			}
			frm.fields_dict.email_log_html.$wrapper.html(
				data.emails?.length
					? `<table class="table table-bordered"><tr><th>${__("Queued")}</th><th>${__(
							"Status"
					  )}</th></tr>${data.emails
							.map(
								(e) =>
									`<tr><td>${esc(
										frappe.datetime.str_to_user(e.creation)
									)}</td><td>${esc(__(e.status))}</td></tr>`
							)
							.join("")}</table>`
					: `<p class="text-muted">${__(
							"No emails have been queued for this enquiry."
					  )}</p>`
			);
		});
	},
});
