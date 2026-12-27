frappe.pages["contact-enquiries"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Contact Enquiries"),
		single_column: true,
	});

	const STATUS_COLOR = {
		New: "#FF671F",
		Contacted: "#3B82C4",
		Qualified: "#8A63C9",
		Converted: "#4C9A6A",
		Closed: "#8A8178",
		Spam: "#C0453D",
	};
	const esc = (v) => frappe.utils.escape_html(String(v ?? ""));
	const state = {
		status: "",
		from_date: "",
		to_date: "",
		source: "",
		website: "",
		form_id: "",
		assigned_to: "",
		sort: "desc",
		start: 0,
	};
	let request = 0;

	const $wrap = $(`
		<div class="ce-wrap">
			<div class="ce-filters">
				<div class="ce-chips" role="group" aria-label="${__("Status")}">
					${["", ...Object.keys(STATUS_COLOR)]
						.map(
							(s) =>
								`<button class="ce-chip" data-status="${s}">${__(
									s || "All"
								)}</button>`
						)
						.join("")}
				</div>
				<div class="ce-inputs">
					<label>${__("From")} <input type="date" class="form-control input-xs ce-from"></label>
					<label>${__("To")} <input type="date" class="form-control input-xs ce-to"></label>
					<label>${__("Source")} <input type="text" class="form-control input-xs ce-source"></label>
					<label>${__(
						"Website"
					)} <input type="text" class="form-control input-xs ce-website" placeholder="example.com"></label>
					<label>${__("Lead Form")} <div class="ce-form"></div></label>
					<label>${__("Assigned To")} <div class="ce-assignee"></div></label>
					<label>${__("Order")} <select class="form-control input-xs ce-sort">
						<option value="desc">${__("Newest first")}</option><option value="asc">${__(
		"Oldest first"
	)}</option>
					</select></label>
					<button class="btn btn-xs btn-default ce-clear">${__("Clear")}</button>
				</div>
			</div>
			<div class="ce-tiles"></div>
			<div class="ce-charts">
				<section class="ce-box ce-wide"><h6>${__(
					"Enquiries by date"
				)}</h6><div data-chart="by_date"></div></section>
				<section class="ce-box"><h6>${__("By status")}</h6><div data-chart="by_status"></div></section>
				<section class="ce-box"><h6>${__("By source")}</h6><div data-chart="by_source"></div></section>
				<section class="ce-box"><h6>${__("By website")}</h6><div data-chart="by_website"></div></section>
				<section class="ce-box"><h6>${__("By form")}</h6><div data-chart="by_form"></div></section>
				<section class="ce-box"><h6>${__(
					"Sales representatives"
				)}</h6><div class="ce-reps"></div></section>
			</div>
			<div class="ce-list-head"><h5>${__(
				"Recent enquiries"
			)}</h5><span class="ce-count text-muted"></span></div>
			<div class="ce-list"></div>
			<div class="ce-pager">
				<button class="btn btn-sm btn-default ce-prev">${__("Previous")}</button>
				<button class="btn btn-sm btn-default ce-next">${__("Next")}</button>
			</div>
		</div>`).appendTo(page.body);

	const link = (selector, doctype, key, label) => {
		const control = frappe.ui.form.make_control({
			parent: $wrap.find(selector),
			df: {
				fieldtype: "Link",
				options: doctype,
				fieldname: key,
				placeholder: __("All"),
				change: () => {
					const value = control.get_value() || "";
					if (value === state[key]) return;
					state[key] = value;
					reload();
				},
			},
			render_input: true,
			only_input: true,
		});
		return control;
	};
	const controls = [
		link(".ce-form", "Lead Form", "form_id", "Lead Form"),
		link(".ce-assignee", "User", "assigned_to", "Assigned To"),
	];

	$wrap.on("click", ".ce-chip", function () {
		state.status = this.dataset.status;
		reload();
	});
	$wrap.find(".ce-from").on("change", function () {
		state.from_date = this.value;
		reload();
	});
	$wrap.find(".ce-to").on("change", function () {
		state.to_date = this.value;
		reload();
	});
	$wrap.find(".ce-source").on("change", function () {
		state.source = this.value.trim();
		reload();
	});
	$wrap.find(".ce-website").on("change", function () {
		state.website = this.value.trim();
		reload();
	});
	$wrap.find(".ce-sort").on("change", function () {
		state.sort = this.value;
		reload();
	});
	$wrap.find(".ce-clear").on("click", () => {
		Object.assign(state, {
			status: "",
			from_date: "",
			to_date: "",
			source: "",
			website: "",
			form_id: "",
			assigned_to: "",
		});
		$wrap.find(".ce-from, .ce-to, .ce-source, .ce-website").val("");
		controls.forEach((c) => c.set_value(""));
		reload();
	});
	$wrap.find(".ce-prev").on("click", () => {
		state.start = Math.max(state.start - 20, 0);
		load_list(request);
	});
	$wrap.find(".ce-next").on("click", () => {
		state.start += 20;
		load_list(request);
	});

	const filters = () => ({ ...state, sort: undefined, start: undefined });

	function tiles(totals) {
		const items = [
			[__("Total Enquiries"), totals.total, ""],
			[__("New"), totals.New, "New"],
			[__("Contacted"), totals.Contacted, "Contacted"],
			[__("Qualified"), totals.Qualified, "Qualified"],
			[__("Converted"), totals.Converted, "Converted"],
			[__("Closed"), totals.Closed, "Closed"],
			[__("Leads Created"), totals.leads, null],
			[__("Conversion Rate"), `${totals.conversion_rate}%`, null],
		];
		$wrap.find(".ce-tiles").html(
			items
				.map(
					([label, value, status]) => `<button class="ce-tile ${
						status === null ? "" : "ce-chip-tile"
					}" ${status === null ? "disabled" : `data-status="${status}"`}>
					<span>${label}</span><strong>${value}</strong></button>`
				)
				.join("")
		);
		$wrap.find(".ce-chip-tile").on("click", function () {
			state.status = this.dataset.status;
			reload();
		});
	}

	function chart(key, rows, type, color) {
		const element = $wrap.find(`[data-chart="${key}"]`).empty()[0];
		if (!rows.length) {
			element.innerHTML = `<p class="text-muted ce-none">${__(
				"No data for these filters"
			)}</p>`;
			return;
		}
		new frappe.Chart(element, {
			data: {
				labels: rows.map((r) => r.group),
				datasets: [{ name: __("Enquiries"), values: rows.map((r) => r.total) }],
			},
			type,
			height: 200,
			colors: [color],
			axisOptions: { xAxisMode: "tick", xIsSeries: key === "by_date" },
		});
	}

	function reps(rows) {
		$wrap.find(".ce-reps").html(
			rows.length
				? `<table class="table table-sm"><thead><tr><th>${__("Assigned To")}</th><th>${__(
						"Enquiries"
				  )}</th><th>${__("Converted")}</th><th>${__("Rate")}</th></tr></thead>
					<tbody>${rows
						.map(
							(r) =>
								`<tr><td>${esc(
									r.key ? frappe.user.full_name(r.key) : __("Unassigned")
								)}</td><td>${r.total}</td><td>${r.converted}</td><td>${
									r.conversion_rate
								}%</td></tr>`
						)
						.join("")}</tbody></table>`
				: `<p class="text-muted ce-none">${__("No data for these filters")}</p>`
		);
	}

	function card(d) {
		const color = STATUS_COLOR[d.status] || "#8a8178";
		const contact = [d.email, d.mobile_number, d.company].filter(Boolean).map(esc).join(" · ");
		const tags = [d.subject || d.topic, d.website, d.source, d.form_id, d.lead]
			.filter(Boolean)
			.map(esc)
			.join(" · ");
		return $(`
			<a class="ce-card" href="${frappe.utils.get_form_link(
				"Contact Enquiry",
				d.name
			)}" style="border-left-color:${color}">
				<div class="ce-card-top">
					<div><strong>${esc(d.full_name)}</strong><div class="ce-sub">${contact}</div></div>
					<div class="ce-right">
						<span class="ce-badge" style="background:${color}">${__(d.status)}</span>
						<div class="ce-sub">${frappe.datetime.comment_when(d.creation)}</div>
					</div>
				</div>
				<div class="ce-tags">${tags}</div>
				<div class="ce-message">${esc(d.message || "").replace(/\n/g, "<br>")}</div>
			</a>`);
	}

	function load_list(ticket) {
		return frappe
			.call("kreatao_web.api.dashboard.get_enquiries", {
				filters: filters(),
				start: state.start,
				sort: state.sort,
			})
			.then(({ message }) => {
				if (ticket !== request) return;
				const $list = $wrap.find(".ce-list").empty();
				$wrap.find(".ce-count").text(__("{0} enquiries", [message.count]));
				if (!message.rows.length) {
					$list.html(`<div class="ce-box ce-none"><p>${__(
						"No enquiries match these filters."
					)}</p>
						<p class="text-muted">${__("Publish a Lead Form to start collecting enquiries.")}</p></div>`);
				}
				message.rows.forEach((d) => $list.append(card(d)));
				$wrap.find(".ce-prev").prop("disabled", state.start === 0);
				$wrap
					.find(".ce-next")
					.prop("disabled", state.start + message.page_length >= message.count);
			});
	}

	function reload() {
		state.start = 0;
		const ticket = ++request;
		$wrap.find(".ce-chip").each((_, b) => {
			const active = b.dataset.status === state.status;
			$(b).toggleClass("active", active).attr("aria-pressed", active);
		});
		$wrap.addClass("ce-loading");
		return Promise.all([
			frappe
				.call("kreatao_web.api.dashboard.get_dashboard", { filters: filters() })
				.then(({ message }) => {
					if (ticket !== request) return;
					tiles(message.totals);
					// A line needs two points to draw anything.
					chart(
						"by_date",
						message.by_date,
						message.by_date.length > 1 ? "line" : "bar",
						"#FF671F"
					);
					chart("by_status", message.by_status, "bar", "#3B82C4");
					chart("by_source", message.by_source, "bar", "#4C9A6A");
					chart("by_website", message.by_website, "bar", "#C08A2D");
					chart("by_form", message.by_form, "bar", "#8A63C9");
					reps(message.by_assignee);
				}),
			load_list(ticket),
		]).finally(() => ticket === request && $wrap.removeClass("ce-loading"));
	}

	page.set_primary_action(__("Refresh"), reload, "refresh");
	page.add_inner_button(__("Form Designer"), () => frappe.set_route("lead-form-designer"));
	page.add_inner_button(__("Conversion Report"), () =>
		frappe.set_route("query-report", "Contact Enquiry Analysis")
	);
	wrapper.reload = reload;
	reload();
};

frappe.pages["contact-enquiries"].on_page_show = function (wrapper) {
	if (wrapper.shown) wrapper.reload?.();
	wrapper.shown = true;
};
