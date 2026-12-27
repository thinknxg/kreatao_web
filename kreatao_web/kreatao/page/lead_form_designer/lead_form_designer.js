frappe.pages["lead-form-designer"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Lead Form Designer"),
		single_column: true,
	});
	frappe.require("/assets/kreatao_web/js/lead-form-embed.js", () => {
		wrapper.designer = new LeadFormDesigner(page);
		wrapper.designer.route();
	});
};

frappe.pages["lead-form-designer"].on_page_show = function (wrapper) {
	wrapper.designer?.route();
};

const PALETTE = [
	["Text", "Text Input"],
	["Email", "Email Input"],
	["Phone", "Phone Input"],
	["Number", "Number Input"],
	["Textarea", "Textarea"],
	["Select", "Dropdown"],
	["Radio", "Radio Buttons"],
	["Checkbox", "Checkbox"],
	["Date", "Date Picker"],
	["Hidden", "Hidden Field"],
	["URL", "Website URL"],
];

// These names are saved into the matching Contact Enquiry field.
const STANDARD = [
	["full_name", "Full Name", "Text", 100],
	["email", "Email", "Email", 50],
	["mobile_number", "Mobile Number", "Phone", 50],
	["company", "Company", "Text", 50],
	["subject", "Subject", "Text", 100],
	["message", "Message", "Textarea", 100],
];

const DESIGN_KEYS = [
	"primary_color",
	"button_color",
	"background_color",
	"text_color",
	"input_style",
	"border_radius",
	"form_width",
	"field_spacing",
	"font_family",
	"font_size",
	"show_title",
];

const FORM_SETTINGS = [
	["form_name", "Form Name", "text"],
	["form_title", "Form Title", "text"],
	["description", "Description", "textarea"],
	["submit_button_text", "Submit Button Text", "text"],
	["success_message", "Success Message", "textarea"],
	["redirect_url", "Redirect URL", "text"],
	["source_label", "Source", "text"],
	["auto_create_lead", "Automatically create Lead", "check"],
	["send_email_notification", "Email sales on submission", "check"],
	["sales_email", "Sales Email", "text"],
	["email_template", "Sales Email Template", "link", "Email Template"],
	["send_acknowledgement", "Acknowledge the customer", "check"],
	["acknowledgement_email_template", "Acknowledgement Template", "link", "Email Template"],
	["assigned_to", "Assigned To", "link", "User"],
	["enable_whatsapp", "Offer WhatsApp after submit", "check"],
	["whatsapp_number", "WhatsApp Number", "text"],
	["allow_guest_submission", "Allow guest submission", "check"],
	["spam_protection", "Spam protection", "check"],
	["allowed_domains", "Allowed Domains (one per line)", "textarea"],
];

const DESIGN_SETTINGS = [
	["show_title", "Show title", "check"],
	["primary_color", "Primary Color", "color"],
	["button_color", "Button Color", "color"],
	["background_color", "Background Color", "color"],
	["text_color", "Text Color", "color"],
	["input_style", "Input Style", "select", ["Outlined", "Filled", "Underlined"]],
	["border_radius", "Border Radius (px)", "int"],
	["form_width", "Form Width (px)", "int"],
	["field_spacing", "Field Spacing (px)", "int"],
	["font_family", "Font", "select", ["System", "Sans Serif", "Serif", "Monospace", "Inherit"]],
	["font_size", "Font Size (px)", "int"],
];

const scrub = (v) =>
	String(v || "")
		.toLowerCase()
		.replace(/[^a-z0-9]+/g, "_")
		.replace(/^_+|_+$/g, "")
		.slice(0, 60);
const esc = (v) => frappe.utils.escape_html(String(v ?? ""));

class LeadFormDesigner {
	constructor(page) {
		this.page = page;
		this.$body = $('<div class="lfd"></div>').appendTo(page.body);
		this.doc = null;
		this.selected = null;
		this.view = "design";
		this.tab = "form";
		this.device = "desktop";
		this.dirty = false;
		if (!document.getElementById("klf-style")) {
			$("<style id='klf-style'>").text(window.KreataoLeadForm.CSS).appendTo("head");
		}
		window.addEventListener("beforeunload", (e) => this.dirty && e.preventDefault());
	}

	async route() {
		const name = frappe.get_route()[1];
		if (!name) return this.show_picker();
		if (this.doc?.name === name) return;
		const load = async () => {
			const doc = await frappe.db.get_doc("Lead Form", name);
			this.open(doc);
		};
		if (this.dirty)
			frappe.confirm(__("Discard unsaved changes to {0}?", [esc(this.doc.form_name)]), load);
		else await load();
	}

	async show_picker() {
		if (this.dirty) return this.render(); // keep unsaved work
		this.doc = null;
		this.page.clear_actions_menu();
		this.page.clear_primary_action();
		this.page.clear_inner_toolbar();
		this.page.set_indicator("", "");
		this.page.set_primary_action(__("New Form"), () => this.new_form(), "add");
		const forms = await frappe.db.get_list("Lead Form", {
			fields: ["name", "form_name", "active"],
			order_by: "modified desc",
			limit: 100,
		});
		this.$body.html(
			forms.length
				? `<div class="lfd-picker">${forms
						.map(
							(f) => `<button class="lfd-card" data-name="${esc(f.name)}">
								<strong>${esc(f.form_name)}</strong>
								<span class="indicator-pill ${f.active ? "green" : "gray"}">${
								f.active ? __("Published") : __("Draft")
							}</span>
							</button>`
						)
						.join("")}</div>`
				: `<div class="lfd-empty"><h4>${__("No forms yet")}</h4>
					<p class="text-muted">${__(
						"Create your first lead form. It starts with name, email, mobile and message."
					)}</p>
					<button class="btn btn-primary btn-sm lfd-new">${__("New Form")}</button></div>`
		);
		this.$body.find(".lfd-new").on("click", () => this.new_form());
		this.$body
			.find(".lfd-card")
			.on("click", (e) =>
				frappe.set_route("lead-form-designer", e.currentTarget.dataset.name)
			);
	}

	new_form() {
		frappe.prompt(
			{ fieldname: "form_name", fieldtype: "Data", label: __("Form Name"), reqd: 1 },
			async ({ form_name }) => {
				const r = await frappe.call("frappe.client.insert", {
					doc: { doctype: "Lead Form", form_name },
				});
				frappe.set_route("lead-form-designer", r.message.name);
			},
			__("New Lead Form"),
			__("Create")
		);
	}

	open(doc) {
		this.doc = doc;
		this.selected = null;
		this.tab = "form";
		this.view = "design";
		this.set_dirty(false);
		this.render();
	}

	set_dirty(dirty) {
		this.dirty = dirty;
		if (!this.doc) return;
		if (dirty) this.page.set_indicator(__("Not Saved"), "orange");
		else
			this.page.set_indicator(
				this.doc.active ? __("Published") : __("Draft"),
				this.doc.active ? "green" : "gray"
			);
	}

	changed() {
		this.set_dirty(true);
		this.render_canvas();
	}

	toolbar() {
		const page = this.page;
		page.clear_primary_action();
		page.clear_actions_menu();
		page.clear_inner_toolbar();
		page.set_primary_action(__("Save"), () => this.save());
		page.add_inner_button(this.doc.active ? __("Unpublish") : __("Publish"), () =>
			this.publish(!this.doc.active)
		);
		page.add_inner_button(__("Embed"), () => this.embed());
		page.add_inner_button(__("All Forms"), () => {
			const leave = () => {
				this.set_dirty(false);
				this.doc = null;
				frappe.set_route("lead-form-designer");
			};
			if (this.dirty) frappe.confirm(__("Discard unsaved changes?"), leave);
			else leave();
		});
		page.add_menu_item(__("Open Form Settings"), () =>
			frappe.set_route("Form", "Lead Form", this.doc.name)
		);
	}

	async save() {
		const r = await frappe.call({
			method: "frappe.client.save",
			args: { doc: this.doc },
			freeze: true,
		});
		const index = this.doc.form_fields.indexOf(this.selected);
		this.doc = r.message;
		this.selected = this.doc.form_fields[index] || null;
		frappe.model.remove_from_locals("Lead Form", this.doc.name);
		this.set_dirty(false);
		this.render();
		frappe.show_alert({ message: __("Form saved"), indicator: "green" });
	}

	async publish(active) {
		const before = this.doc.active;
		this.doc.active = active ? 1 : 0;
		try {
			await this.save();
		} catch (e) {
			this.doc.active = before;
		}
	}

	embed() {
		if (this.dirty || !this.doc.active) {
			frappe.msgprint(__("Save and publish the form before embedding it."));
			return;
		}
		const origin = window.location.origin;
		const id = this.doc.name;
		const snippets = {
			script: `<div id="kreatao-lead-form"></div>\n\n<script\n  src="${origin}/assets/kreatao_web/js/lead-form-embed.js"\n  data-form-id="${id}">\n</script>`,
			page: `<div data-kreatao-form="${id}"></div>`,
			jinja: `{{ lead_form("${id}") }}`,
			link: `${origin}/lead-form/${id}`,
		};
		const titles = {
			script: __("Any website"),
			page: __("Web Page or Web Form on this site"),
			jinja: __("Jinja template on this site"),
			link: __("Direct link"),
		};
		const dialog = new frappe.ui.Dialog({
			title: __("Embed {0}", [esc(this.doc.form_name)]),
			size: "large",
		});
		dialog.$body.html(
			Object.entries(snippets)
				.map(
					([
						key,
						text,
					]) => `<div style="margin-bottom:14px"><div class="flex justify-between">
						<strong>${titles[key]}</strong><button class="btn btn-xs btn-default" data-key="${key}">${__(
						"Copy"
					)}</button></div>
						<pre style="margin-top:6px;white-space:pre-wrap">${esc(text)}</pre></div>`
				)
				.join("")
		);
		dialog.$body
			.find("button[data-key]")
			.on("click", (e) =>
				frappe.utils.copy_to_clipboard(snippets[e.currentTarget.dataset.key])
			);
		dialog.show();
	}

	config() {
		const design = {};
		DESIGN_KEYS.forEach((k) => (design[k] = this.doc[k]));
		return {
			title: this.doc.form_title || this.doc.form_name,
			description: this.doc.description,
			submit_label: this.doc.submit_button_text || __("Submit"),
			design,
			fields: this.doc.form_fields.map((f) => ({
				...f,
				width: cint(f.width) || 100,
				options: String(f.options || "")
					.split("\n")
					.map((o) => o.trim())
					.filter(Boolean),
			})),
		};
	}

	render() {
		if (!this.doc) return;
		this.toolbar();
		this.$body.html(`
			<div class="lfd-bar">
				<div class="btn-group" role="group" aria-label="${__("Mode")}">
					<button class="btn btn-sm btn-default" data-view="design">${__("Design")}</button>
					<button class="btn btn-sm btn-default" data-view="preview">${__("Preview")}</button>
				</div>
				<div class="btn-group" role="group" aria-label="${__("Screen size")}">
					<button class="btn btn-sm btn-default" data-device="desktop">${__("Desktop")}</button>
					<button class="btn btn-sm btn-default" data-device="tablet">${__("Tablet")}</button>
					<button class="btn btn-sm btn-default" data-device="mobile">${__("Mobile")}</button>
				</div>
			</div>
			<div class="lfd-grid">
				<aside class="lfd-panel lfd-left">
					<h6>${__("Field Elements")}</h6>
					<div class="lfd-palette">${PALETTE.map(
						([type, label]) =>
							`<button class="lfd-item" data-type="${type}">${__(label)}</button>`
					).join("")}</div>
					<h6>${__("Enquiry Fields")}</h6>
					<div class="lfd-standard">${STANDARD.map(
						([name, label]) =>
							`<button class="lfd-item" data-standard="${name}">${__(
								label
							)}</button>`
					).join("")}</div>
					<p class="text-muted small">${__("Drag onto the form, or click to add.")}</p>
				</aside>
				<main class="lfd-stage"><div class="lfd-canvas"></div></main>
				<aside class="lfd-panel lfd-right"></aside>
			</div>`);

		this.$body.find("[data-view]").on("click", (e) => {
			this.view = e.currentTarget.dataset.view;
			this.render_canvas();
		});
		this.$body.find("[data-device]").on("click", (e) => {
			this.device = e.currentTarget.dataset.device;
			this.render_canvas();
		});
		this.$body.find(".lfd-item").on("click", (e) => this.add_field(e.currentTarget.dataset));
		if (window.Sortable) {
			this.$body.find(".lfd-palette, .lfd-standard").each((_, list) =>
				window.Sortable.create(list, {
					group: { name: "lfd", pull: "clone", put: false },
					sort: false,
				})
			);
		}
		this.render_canvas();
		this.render_panel();
	}

	render_canvas() {
		const $canvas = this.$body.find(".lfd-canvas");
		$canvas.attr("data-device", this.device);
		this.$body
			.find("[data-view]")
			.each((_, b) => $(b).toggleClass("active", b.dataset.view === this.view));
		this.$body
			.find("[data-device]")
			.each((_, b) => $(b).toggleClass("active", b.dataset.device === this.device));
		this.$body.find(".lfd-grid").toggleClass("lfd-previewing", this.view === "preview");

		const config = this.config();
		const mount = $("<div>").appendTo($canvas.empty())[0];

		if (this.view === "preview") {
			// Same renderer and Shadow DOM isolation as the published form.
			const shadow = mount.attachShadow({ mode: "open" });
			const style = document.createElement("style");
			style.textContent =
				":host{all:initial;display:block;font-family:inherit}" +
				window.KreataoLeadForm.CSS;
			const body = document.createElement("div");
			shadow.append(style, body);
			window.KreataoLeadForm.render(body, config, "preview");
			return;
		}

		const view = window.KreataoLeadForm.render(mount, config, "design");
		if (!this.doc.form_fields.length) {
			view.grid.innerHTML = `<div class="lfd-drop">${__("Drag a field here")}</div>`;
		}
		[...view.grid.querySelectorAll(".klf-field")].forEach((node, index) => {
			const field = this.doc.form_fields[index];
			node.classList.add("lfd-field");
			node.classList.toggle("lfd-selected", field === this.selected);
			node.classList.toggle("lfd-invisible", !cint(field.visible));
			node.tabIndex = 0;
			node.dataset.index = index;
			const tools = $(`<div class="lfd-tools">
				<button type="button" class="lfd-handle" title="${__("Drag to reorder")}" aria-label="${__(
				"Drag to reorder"
			)}">⠿</button>
				<button type="button" data-act="up" title="${__("Move up")}" aria-label="${__(
				"Move up"
			)}">↑</button>
				<button type="button" data-act="down" title="${__("Move down")}" aria-label="${__(
				"Move down"
			)}">↓</button>
				<button type="button" data-act="duplicate" title="${__("Duplicate")}" aria-label="${__(
				"Duplicate"
			)}">⧉</button>
				<button type="button" data-act="remove" title="${__("Remove")}" aria-label="${__(
				"Remove"
			)}">✕</button>
			</div>`).appendTo(node);
			tools.on("click", "[data-act]", (e) => {
				e.stopPropagation();
				this.act(e.currentTarget.dataset.act, index);
			});
			$(node).on("click keydown", (e) => {
				if (e.type === "keydown" && (e.key !== "Enter" || e.target !== node)) return;
				e.preventDefault();
				this.select(field);
			});
		});

		if (window.Sortable) {
			window.Sortable.create(view.grid, {
				group: { name: "lfd", put: true },
				handle: ".lfd-handle",
				draggable: ".klf-field",
				animation: 120,
				onAdd: (e) => {
					const data = { ...e.item.dataset };
					e.item.remove();
					this.add_field(data, e.newIndex);
				},
				onUpdate: (e) => this.move(e.oldDraggableIndex, e.newDraggableIndex),
			});
		}
	}

	select(field) {
		this.selected = field;
		this.tab = "field";
		this.render_canvas();
		this.render_panel();
	}

	unique_name(base) {
		const used = new Set(this.doc.form_fields.map((f) => f.fieldname));
		let name = base;
		for (let i = 2; used.has(name); i++) name = `${base}_${i}`;
		return name;
	}

	add_field(data, at) {
		let field;
		if (data.standard) {
			const [name, label, type, width] = STANDARD.find((s) => s[0] === data.standard);
			if (this.doc.form_fields.some((f) => f.fieldname === name)) {
				frappe.show_alert({
					message: __("{0} is already on the form", [__(label)]),
					indicator: "orange",
				});
				return this.render_canvas();
			}
			field = {
				fieldname: name,
				label: __(label),
				fieldtype: type,
				width: String(width),
				reqd: ["full_name", "mobile_number"].includes(name) ? 1 : 0,
			};
		} else {
			const label = __(PALETTE.find((p) => p[0] === data.type)[1]);
			field = {
				fieldname: this.unique_name(scrub(label) || "field"),
				label,
				fieldtype: data.type,
				width: "100",
				reqd: 0,
			};
			if (["Select", "Radio"].includes(data.type)) field.options = "Option 1\nOption 2";
		}
		Object.assign(field, { doctype: "Lead Form Field", visible: 1 });
		this.doc.form_fields.splice(at ?? this.doc.form_fields.length, 0, field);
		this.reindex();
		this.set_dirty(true);
		this.select(field);
	}

	reindex() {
		this.doc.form_fields.forEach((f, i) => {
			f.idx = i + 1;
			f.sort_order = i + 1;
		});
	}

	move(from, to) {
		const fields = this.doc.form_fields;
		if (to < 0 || to >= fields.length) return;
		fields.splice(to, 0, ...fields.splice(from, 1));
		this.reindex();
		this.changed();
	}

	act(action, index) {
		const field = this.doc.form_fields[index];
		if (action === "up") return this.move(index, index - 1);
		if (action === "down") return this.move(index, index + 1);
		if (action === "duplicate") {
			const copy = {
				...field,
				fieldname: this.unique_name(field.fieldname),
				label: `${field.label} ${__("(copy)")}`,
			};
			// A copy is a new child row.
			[
				"name",
				"creation",
				"modified",
				"parent",
				"parentfield",
				"parenttype",
				"owner",
				"modified_by",
			].forEach((k) => delete copy[k]);
			this.doc.form_fields.splice(index + 1, 0, copy);
			this.reindex();
			this.set_dirty(true);
			return this.select(copy);
		}
		frappe.confirm(__("Remove the field {0}?", [esc(field.label)]), () => {
			this.doc.form_fields.splice(index, 1);
			if (this.selected === field) this.selected = null;
			this.reindex();
			this.changed();
			this.render_panel();
		});
	}

	render_panel() {
		const $panel = this.$body.find(".lfd-right").empty();
		const tabs = [
			["field", __("Field")],
			["form", __("Form")],
			["design", __("Design")],
		];
		const $tabs = $(`<div class="lfd-tabs" role="tablist"></div>`).appendTo($panel);
		tabs.forEach(([key, label]) =>
			$(`<button role="tab" aria-selected="${this.tab === key}">${label}</button>`)
				.toggleClass("active", this.tab === key)
				.on("click", () => {
					this.tab = key;
					this.render_panel();
				})
				.appendTo($tabs)
		);
		const $content = $('<div class="lfd-settings"></div>').appendTo($panel);
		if (this.tab === "form") return this.controls($content, this.doc, FORM_SETTINGS);
		if (this.tab === "design") return this.controls($content, this.doc, DESIGN_SETTINGS);

		const field = this.selected;
		if (!field) {
			$content.html(
				`<p class="text-muted">${__(
					"Select a field on the form to edit its settings."
				)}</p>`
			);
			return;
		}
		const settings = [
			["label", "Label", "text"],
			["fieldname", "Internal Field Name", "text"],
			["fieldtype", "Field Type", "select", PALETTE.map((p) => p[0])],
			["placeholder", "Placeholder", "text"],
			["reqd", "Required", "check"],
			["visible", "Visible", "check"],
			["help_text", "Help Text", "text"],
			["default_value", "Default Value", "text"],
			["width", "Width (%)", "select", ["25", "33", "50", "66", "75", "100"]],
		];
		if (["Select", "Radio"].includes(field.fieldtype))
			settings.push(["options", "Options (one per line)", "textarea"]);
		if (["Text", "Textarea", "Phone", "Email", "URL", "Number"].includes(field.fieldtype)) {
			settings.push(
				["min_length", "Minimum Length", "int"],
				["max_length", "Maximum Length", "int"]
			);
		}
		this.controls($content, field, settings);
	}

	controls($parent, target, definitions) {
		definitions.forEach(([key, label, type, options]) => {
			const id = `lfd-${key}`;
			const $row = $('<div class="lfd-control"></div>').appendTo($parent);
			const apply = (value) => {
				if (String(target[key] ?? "") === String(value ?? "")) return;
				target[key] = value;
				this.changed();
				if (key === "fieldtype") this.render_panel();
			};

			if (type === "link") {
				const control = frappe.ui.form.make_control({
					parent: $row,
					df: {
						fieldtype: "Link",
						options,
						fieldname: key,
						label: __(label),
						change: () => apply(control.get_value() || null),
					},
					render_input: true,
				});
				control.set_value(target[key] || "");
				return;
			}
			if (type === "check") {
				$row.html(
					`<label class="lfd-check"><input type="checkbox" id="${id}"> <span>${__(
						label
					)}</span></label>`
				);
				$row.find("input")
					.prop("checked", cint(target[key]) === 1)
					.on("change", (e) => apply(e.target.checked ? 1 : 0));
				return;
			}
			$row.append(`<label for="${id}">${__(label)}</label>`);
			let $input;
			if (type === "textarea") $input = $(`<textarea rows="3" class="form-control">`);
			else if (type === "select") {
				$input = $(`<select class="form-control">`);
				options.forEach((o) => $input.append($("<option>").val(o).text(o)));
			} else
				$input = $(
					`<input class="form-control" type="${
						{ int: "number", color: "color" }[type] || "text"
					}">`
				);
			if (type === "int") $input.attr("min", 0);
			$input
				.attr("id", id)
				.val(target[key] ?? "")
				.appendTo($row);
			$input.on(type === "select" ? "change" : "input", () => {
				const value = $input.val();
				apply(type === "int" ? cint(value) : value);
			});
			if (key === "fieldname")
				$input.on(
					"change",
					() => apply(scrub($input.val())) || $input.val(target.fieldname)
				);
		});
	}
}
