/* Kreatao Lead Forms: renders a published Lead Form on any website.
 * No dependencies. Live forms are drawn in a Shadow DOM so host page CSS and JS are not affected.
 */
(function () {
	"use strict";

	const script = document.currentScript;

	if (!window.KreataoLeadForm) install();

	// <script data-form-id="..." [data-target="#selector"]>
	const api = window.KreataoLeadForm;
	const formId = script && script.dataset.formId;
	if (formId) {
		const start = () => {
			let host = document.querySelector(script.dataset.target || "#kreatao-lead-form");
			if (!host || host.dataset.klfMounted) {
				host = document.createElement("div");
				(script.parentNode || document.body).insertBefore(host, script.nextSibling);
			}
			api.mount(host, formId, api.baseOf(script));
		};
		if (document.readyState === "loading")
			document.addEventListener("DOMContentLoaded", start);
		else start();
	}

	function install() {
		const FONTS = {
			System: "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif",
			"Sans Serif": "Helvetica, Arial, sans-serif",
			Serif: "Georgia, 'Times New Roman', serif",
			Monospace: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
			Inherit: "inherit",
		};
		const SPANS = { 25: 3, 33: 4, 50: 6, 66: 8, 75: 9, 100: 12 };
		const INPUT_TYPES = {
			Text: "text",
			Email: "email",
			Phone: "tel",
			Number: "number",
			Date: "date",
			URL: "url",
		};
		const AUTOCOMPLETE = {
			full_name: "name",
			email: "email",
			mobile_number: "tel",
			company: "organization",
		};
		let uid = 0;

		const CSS = `
.klf{container-type:inline-size;box-sizing:border-box;width:100%;max-width:var(--klf-width);margin:0 auto;padding:24px;
  background:var(--klf-bg);color:var(--klf-text);font-family:var(--klf-font);font-size:var(--klf-size);line-height:1.45;
  border-radius:var(--klf-radius);text-align:start}
.klf *{box-sizing:border-box}
.klf-title{margin:0 0 4px;font-size:1.45em;font-weight:700;line-height:1.25;color:inherit}
.klf-desc{margin:0 0 var(--klf-gap);opacity:.75;white-space:pre-line}
.klf-grid{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:var(--klf-gap)}
.klf-field{grid-column:span var(--klf-span,12);min-width:0;margin:0;padding:0;border:0}
@container (max-width:520px){.klf-field{grid-column:span 12}}
.klf-label{display:block;margin:0 0 6px;padding:0;font-weight:600;font-size:.92em}
.klf-req{color:#c62828}
.klf-input{width:100%;margin:0;padding:10px 12px;font:inherit;color:inherit;background:transparent;
  border:1px solid rgba(127,127,127,.45);border-radius:var(--klf-radius);outline:none;min-height:2.9em}
textarea.klf-input{min-height:7em;resize:vertical}
select.klf-input option{color:#222;background:#fff}
.klf-filled .klf-input{background:rgba(127,127,127,.12);border-color:transparent}
.klf-underlined .klf-input{border-width:0 0 2px;border-radius:0;padding-inline:2px}
.klf-input:focus-visible,.klf-choice input:focus-visible,.klf-button:focus-visible{outline:2px solid var(--klf-primary);outline-offset:2px}
.klf-input:focus{border-color:var(--klf-primary)}
.klf-choice{display:flex;gap:8px;align-items:flex-start;margin:4px 0;cursor:pointer}
.klf-choice input{margin:.25em 0 0;accent-color:var(--klf-primary)}
.klf-help{margin:5px 0 0;font-size:.83em;opacity:.7}
.klf-error{margin:5px 0 0;font-size:.83em;color:#c62828}
.klf-invalid .klf-input{border-color:#c62828}
.klf-hp{position:absolute!important;left:-9999px!important;width:1px;height:1px;overflow:hidden}
.klf-button{display:inline-block;margin-top:var(--klf-gap);padding:12px 26px;font:inherit;font-weight:700;cursor:pointer;
  color:var(--klf-button-text);background:var(--klf-button);border:0;border-radius:var(--klf-radius);text-decoration:none}
.klf-button[disabled]{opacity:.6;cursor:progress}
.klf-status{margin-top:12px}
.klf-status.klf-bad{color:#c62828}
.klf-done{padding:18px 0;font-weight:600;white-space:pre-line}
.klf-hidden-note{padding:8px 12px;border:1px dashed rgba(127,127,127,.6);border-radius:var(--klf-radius);font-size:.85em;opacity:.7}`;

		function el(tag, attrs, ...children) {
			const node = document.createElement(tag);
			for (const [key, value] of Object.entries(attrs || {})) {
				if (value === null || value === undefined || value === false) continue;
				if (key === "class") node.className = value;
				else node.setAttribute(key, value === true ? "" : value);
			}
			// Strings become text nodes, so configured labels can never inject markup.
			node.append(...children.filter((c) => c !== null && c !== undefined && c !== ""));
			return node;
		}

		function textColorOn(hex) {
			let h = String(hex || "").replace("#", "");
			if (h.length === 3) h = [...h].map((c) => c + c).join("");
			const n = parseInt(h, 16);
			if (Number.isNaN(n)) return "#fff";
			const luma = 0.299 * (n >> 16) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255);
			return luma > 160 ? "#111" : "#fff";
		}

		function applyDesign(root, design) {
			const d = design || {};
			const px = (v, fallback) =>
				(v === null || v === undefined || v === "" ? fallback : Number(v)) + "px";
			const vars = {
				"--klf-primary": d.primary_color || "#FF671F",
				"--klf-button": d.button_color || "#242019",
				"--klf-button-text": textColorOn(d.button_color || "#242019"),
				"--klf-bg": d.background_color || "#FFFFFF",
				"--klf-text": d.text_color || "#242019",
				"--klf-radius": px(d.border_radius, 8),
				"--klf-width": px(Number(d.form_width) || 640),
				"--klf-gap": px(d.field_spacing, 16),
				"--klf-size": px(Number(d.font_size) || 15),
				"--klf-font": FONTS[d.font_family] || FONTS.System,
			};
			for (const [key, value] of Object.entries(vars)) root.style.setProperty(key, value);
			root.classList.add("klf-" + String(d.input_style || "Outlined").toLowerCase());
		}

		function control(field, id, design) {
			const common = {
				name: field.fieldname,
				id,
				required: !!field.reqd,
				"aria-describedby": id + "-error",
			};
			const value = field.default_value || "";
			if (field.fieldtype === "Textarea") {
				const area = el("textarea", {
					...common,
					class: "klf-input",
					placeholder: field.placeholder,
					maxlength: field.max_length || 5000,
				});
				area.value = value;
				return area;
			}
			if (field.fieldtype === "Select") {
				const select = el(
					"select",
					{ ...common, class: "klf-input" },
					el("option", { value: "" }, field.placeholder || "Select...")
				);
				(field.options || []).forEach((o) => select.append(el("option", { value: o }, o)));
				select.value = value;
				return select;
			}
			if (field.fieldtype === "Radio") {
				return el(
					"div",
					{ role: "radiogroup" },
					...(field.options || []).map((o) =>
						el(
							"label",
							{ class: "klf-choice" },
							el("input", {
								type: "radio",
								name: field.fieldname,
								value: o,
								checked: o === value,
							}),
							el("span", {}, o)
						)
					)
				);
			}
			return el("input", {
				...common,
				class: "klf-input",
				type: INPUT_TYPES[field.fieldtype] || "text",
				step: field.fieldtype === "Number" ? "any" : null,
				placeholder: field.placeholder,
				value,
				maxlength: field.max_length || 140,
				autocomplete: AUTOCOMPLETE[field.fieldname],
			});
		}

		function fieldNode(field, config, mode) {
			const id = "klf" + ++uid + "-" + field.fieldname;
			const wrap = el("div", { class: "klf-field", "data-fieldname": field.fieldname });
			wrap.style.setProperty("--klf-span", SPANS[field.width] || 12);
			if (field.fieldtype === "Hidden") {
				if (mode === "design")
					wrap.append(
						el(
							"div",
							{ class: "klf-hidden-note" },
							"Hidden field: " + (field.label || field.fieldname)
						)
					);
				else wrap.hidden = true;
				return wrap;
			}
			const star = field.reqd
				? el("span", { class: "klf-req", "aria-hidden": "true" }, " *")
				: null;
			if (field.fieldtype === "Checkbox") {
				const box = el("input", {
					type: "checkbox",
					id,
					name: field.fieldname,
					required: !!field.reqd,
					checked: ["1", "true", "yes"].includes(
						String(field.default_value || "").toLowerCase()
					),
				});
				wrap.append(
					el(
						"label",
						{ class: "klf-choice", for: id },
						box,
						el("span", {}, field.label || "", star)
					)
				);
			} else {
				wrap.append(
					el(
						field.fieldtype === "Radio" ? "div" : "label",
						{ class: "klf-label", for: id },
						field.label || "",
						star
					),
					control(field, id, config.design)
				);
			}
			if (field.help_text) wrap.append(el("p", { class: "klf-help" }, field.help_text));
			wrap.append(el("p", { class: "klf-error", id: id + "-error", hidden: true }));
			return wrap;
		}

		/** Draw a form into `target`. mode: "live", "preview" or "design". Returns the elements. */
		function render(target, config, mode = "live") {
			const design = config.design || {};
			const root = el("div", { class: "klf", dir: "auto" });
			applyDesign(root, design);
			const show =
				design.show_title === undefined ||
				design.show_title === null ||
				Number(design.show_title);
			if (show && config.title) root.append(el("h2", { class: "klf-title" }, config.title));
			if (config.description)
				root.append(el("p", { class: "klf-desc" }, config.description));

			const grid = el("div", { class: "klf-grid" });
			for (const field of config.fields || []) {
				if (mode === "design" || field.visible || field.fieldtype === "Hidden")
					grid.append(fieldNode(field, config, mode));
			}
			const trap = el("input", {
				type: "text",
				name: "website_confirm",
				tabindex: "-1",
				autocomplete: "off",
			});
			const button = el(
				"button",
				{ type: "submit", class: "klf-button" },
				config.submit_label || "Submit"
			);
			const status = el("div", {
				class: "klf-status",
				role: "status",
				"aria-live": "polite",
			});
			const form = el(
				"form",
				{ novalidate: true },
				grid,
				el("div", { class: "klf-hp", "aria-hidden": "true" }, trap),
				button
			);
			root.append(form, status);
			target.replaceChildren(root);
			if (mode !== "live") form.addEventListener("submit", (e) => e.preventDefault());
			return { root, grid, form, button, status, trap };
		}

		function readValues(form, fields) {
			const query = new URLSearchParams(window.location.search);
			const values = {};
			for (const field of fields) {
				if (field.fieldtype === "Hidden") {
					values[field.fieldname] =
						field.default_value || query.get(field.fieldname) || "";
				} else if (field.visible) {
					const input = form.elements[field.fieldname];
					if (!input) continue;
					values[field.fieldname] =
						field.fieldtype === "Checkbox" ? (input.checked ? "1" : "") : input.value;
				}
			}
			return values;
		}

		function showErrors(view, errors) {
			let first = null;
			view.grid.querySelectorAll(".klf-field").forEach((wrap) => {
				const message = errors[wrap.dataset.fieldname];
				const slot = wrap.querySelector(".klf-error");
				wrap.classList.toggle("klf-invalid", !!message);
				wrap.querySelectorAll("input,select,textarea").forEach((i) =>
					i.setAttribute("aria-invalid", message ? "true" : "false")
				);
				if (slot) {
					slot.textContent = message || "";
					slot.hidden = !message;
				}
				if (message && !first) first = wrap.querySelector("input,select,textarea");
			});
			if (first) first.focus();
		}

		function clientErrors(view, fields, values) {
			const errors = {};
			for (const field of fields) {
				if (!field.visible || field.fieldtype === "Hidden") continue;
				const value = String(values[field.fieldname] || "").trim();
				if (field.reqd && !value)
					errors[field.fieldname] = (field.label || field.fieldname) + " is required";
				else if (
					value &&
					field.fieldtype === "Email" &&
					!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)
				)
					errors[field.fieldname] = "Enter a valid email address";
			}
			return errors;
		}

		const serverMessage = (status) =>
			status === 429
				? "Too many requests. Please try again later."
				: "Something went wrong. Please try again.";

		async function call(base, method, params, post) {
			const sameOrigin =
				new URL(base, window.location.href).origin === window.location.origin;
			const csrf = sameOrigin && window.frappe && window.frappe.csrf_token;
			// Cross-site requests are sent without cookies, and as a "simple" request so no preflight is needed.
			const options = {
				method: post ? "POST" : "GET",
				credentials: csrf ? "same-origin" : "omit",
				headers: {},
			};
			let url = base + "/api/method/kreatao_web.api.lead_forms." + method;
			if (post) {
				options.body = new URLSearchParams(params);
				if (csrf) options.headers["X-Frappe-CSRF-Token"] = window.frappe.csrf_token;
			} else url += "?" + new URLSearchParams(params);
			const response = await fetch(url, options);
			const data = await response.json().catch(() => ({}));
			return data.message && typeof data.message === "object"
				? data.message
				: { ok: false, message: serverMessage(response.status) };
		}

		async function mount(host, formId, base) {
			if (host.dataset.klfMounted) return;
			host.dataset.klfMounted = "1";
			const shadow = host.shadowRoot || host.attachShadow({ mode: "open" });
			const body = el("div", {}, "Loading form...");
			shadow.replaceChildren(
				el("style", {}, ":host{all:initial;display:block;font-family:inherit}" + CSS),
				body
			);

			let config;
			try {
				config = await call(base, "get_form", { form_id: formId });
			} catch (e) {
				config = { ok: false, message: "The form could not be loaded." };
			}
			if (!config.ok) {
				body.textContent = config.message;
				delete host.dataset.klfMounted;
				return;
			}

			const view = render(body, config, "live");
			let token = config.token;
			let busy = false;

			view.form.addEventListener("submit", async (event) => {
				event.preventDefault();
				if (busy) return;
				const values = readValues(view.form, config.fields);
				const local = clientErrors(view, config.fields, values);
				showErrors(view, local);
				view.status.textContent = "";
				view.status.classList.remove("klf-bad");
				if (Object.keys(local).length) return;

				busy = true;
				view.button.disabled = true;
				const query = new URLSearchParams(window.location.search);
				const params = {
					form_id: formId,
					token,
					values: JSON.stringify(values),
					website_confirm: view.trap.value,
					source_url: window.location.href.slice(0, 1000),
				};
				for (const key of ["source", "utm_source", "utm_medium", "utm_campaign"]) {
					if (query.get(key)) params[key] = query.get(key);
				}
				let result;
				try {
					result = await call(base, "submit", params, true);
					if (result.code === "expired_token") {
						const fresh = await call(base, "get_form", { form_id: formId });
						if (fresh.ok) token = fresh.token;
					}
				} catch (e) {
					result = {
						ok: false,
						message: "Network error. Please check your connection and try again.",
					};
				}
				busy = false;
				view.button.disabled = false;

				if (!result.ok) {
					showErrors(view, result.errors || {});
					view.status.textContent = result.message;
					view.status.classList.add("klf-bad");
					return;
				}
				host.dispatchEvent(
					new CustomEvent("kreatao:submitted", { bubbles: true, detail: { formId } })
				);
				const done = el(
					"div",
					{ class: "klf-done", role: "status", tabindex: "-1" },
					result.message
				);
				view.root.replaceChildren(done);
				if (result.whatsapp_url) {
					view.root.append(
						el(
							"a",
							{
								class: "klf-button",
								href: result.whatsapp_url,
								target: "_blank",
								rel: "noopener",
							},
							"Continue on WhatsApp"
						)
					);
				}
				done.focus();
				if (result.redirect_url) {
					const next = new URL(result.redirect_url, base);
					if (next.protocol === "https:" || next.protocol === "http:") {
						setTimeout(
							() => window.location.assign(next.href),
							result.whatsapp_url ? 6000 : 1500
						);
					}
				}
			});
		}

		const baseOf = (tag) =>
			tag && tag.src
				? new URL(tag.src, window.location.href).origin
				: window.location.origin;
		const defaultBase = baseOf(script);

		function scan(root) {
			(root || document)
				.querySelectorAll("[data-kreatao-form]")
				.forEach((host) =>
					mount(host, host.dataset.kreataoForm, host.dataset.kreataoBase || defaultBase)
				);
		}

		window.KreataoLeadForm = { CSS, render, mount, scan, baseOf };
		if (document.readyState === "loading")
			document.addEventListener("DOMContentLoaded", () => scan());
		else scan();
	}
})();
