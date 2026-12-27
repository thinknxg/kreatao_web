frappe.pages['contact-enquiries'].on_page_load = function(wrapper) {
	var page = frappe.ui.make_app_page({
		parent: wrapper,
		title: 'Contact Enquiries',
		single_column: true
	});

	const STATUS_COLOR = {
		'New': '#FF671F',
		'Contacted': '#3B82C4',
		'Closed': '#4C9A6A'
	};

	let state = { status: 'all', from: null, to: null, sort: 'desc' };

	let $wrap = $(`
		<div class="ce-wrap" style="padding:6px 2px 20px;">
			<div class="ce-filters" style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:18px;padding:14px 16px;background:var(--subtle-fg,#F7F5F3);border:1px solid var(--border-color);border-radius:8px;">
				<div class="ce-chips" style="display:flex;gap:6px;flex-wrap:wrap;">
					<button class="ce-chip" data-status="all">All</button>
					<button class="ce-chip" data-status="New">New</button>
					<button class="ce-chip" data-status="Contacted">Contacted</button>
					<button class="ce-chip" data-status="Closed">Closed</button>
				</div>
				<div style="width:1px;height:22px;background:var(--border-color);margin:0 4px;"></div>
				<label style="font-size:12px;color:var(--text-muted);">From
					<input type="date" class="ce-from" style="margin-left:6px;padding:5px 8px;border:1px solid var(--border-color);border-radius:5px;font-size:12.5px;">
				</label>
				<label style="font-size:12px;color:var(--text-muted);">To
					<input type="date" class="ce-to" style="margin-left:6px;padding:5px 8px;border:1px solid var(--border-color);border-radius:5px;font-size:12.5px;">
				</label>
				<div style="width:1px;height:22px;background:var(--border-color);margin:0 4px;"></div>
				<select class="ce-sort" style="padding:6px 10px;border:1px solid var(--border-color);border-radius:5px;font-size:12.5px;">
					<option value="desc">Newest first</option>
					<option value="asc">Oldest first</option>
				</select>
				<span class="ce-count" style="margin-left:auto;font-size:12px;color:var(--text-muted);"></span>
			</div>
			<div class="ce-list"></div>
		</div>
	`).appendTo(page.body);

	let $chips = $wrap.find('.ce-chip');
	let $list = $wrap.find('.ce-list');
	let $count = $wrap.find('.ce-count');

	function styleChips() {
		$chips.each(function(){
			let active = $(this).data('status') === state.status;
			$(this).css({
				padding: '7px 14px',
				'border-radius': '16px',
				border: active ? '1.5px solid #242019' : '1.5px solid var(--border-color)',
				background: active ? '#242019' : '#fff',
				color: active ? '#fff' : 'var(--text-muted)',
				'font-size': '12.5px',
				'font-weight': 600,
				cursor: 'pointer'
			});
		});
	}
	styleChips();

	$chips.on('click', function(){
		state.status = $(this).data('status');
		styleChips();
		load();
	});
	$wrap.find('.ce-from').on('change', function(){ state.from = this.value || null; load(); });
	$wrap.find('.ce-to').on('change', function(){ state.to = this.value || null; load(); });
	$wrap.find('.ce-sort').on('change', function(){ state.sort = this.value; load(); });

	function load() {
		$list.html('<p style="color:var(--text-muted);padding:20px 0;">Loading...</p>');

		let filters = [];
		if (state.status !== 'all') filters.push(['status', '=', state.status]);
		if (state.from) filters.push(['creation', '>=', state.from + ' 00:00:00']);
		if (state.to) filters.push(['creation', '<=', state.to + ' 23:59:59']);

		frappe.call({
			method: 'frappe.client.get_list',
			args: {
				doctype: 'Contact Enquiry',
				fields: ['name', 'full_name', 'email', 'company', 'topic', 'message', 'status', 'creation'],
				filters: filters,
				order_by: `creation ${state.sort}`,
				limit_page_length: 0
			},
			callback: function(r) {
				let rows = r.message || [];
				$count.text(rows.length + (rows.length === 1 ? ' enquiry' : ' enquiries'));
				$list.empty();
				if (!rows.length) {
					$list.append('<p style="color:var(--text-muted);padding:20px 0;">No enquiries match these filters.</p>');
					return;
				}
				rows.forEach(function(d) {
					let color = STATUS_COLOR[d.status] || '#8a8178';
					let card = $(`
						<div class="ce-card" style="border:1px solid var(--border-color);border-left:4px solid ${color};border-radius:6px;padding:14px 18px;margin-bottom:10px;cursor:pointer;background:#fff;transition:box-shadow .15s ease;">
							<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;">
								<div>
									<strong style="font-size:14.5px;">${frappe.utils.escape_html(d.full_name || '(no name)')}</strong>
									<div style="font-size:12px;color:var(--text-muted);margin-top:2px;">
										${frappe.utils.escape_html(d.email || '')}${d.company ? ' · ' + frappe.utils.escape_html(d.company) : ''}
									</div>
								</div>
								<div style="text-align:right;flex-shrink:0;">
									<span style="display:inline-block;padding:3px 10px;border-radius:12px;font-size:11px;font-weight:700;color:#fff;background:${color};">${d.status}</span>
									<div style="font-size:11.5px;color:var(--text-muted);margin-top:5px;">${frappe.datetime.comment_when(d.creation)}</div>
								</div>
							</div>
							<div style="font-size:12px;font-weight:700;color:#8a8178;text-transform:uppercase;letter-spacing:.04em;margin:10px 0 4px;">${frappe.utils.escape_html(d.topic || '')}</div>
							<div style="font-size:13px;color:#242019;line-height:1.5;">${frappe.utils.escape_html(d.message || '').replace(/\n/g,'<br>')}</div>
						</div>
					`);
					card.on('mouseenter', function(){ $(this).css('box-shadow', '0 4px 14px rgba(0,0,0,.08)'); });
					card.on('mouseleave', function(){ $(this).css('box-shadow', 'none'); });
					card.on('click', function(){ frappe.set_route('contact-enquiry', d.name); });
					$list.append(card);
				});
			}
		});
	}

	page.set_primary_action('Refresh', load, 'refresh');
	load();
};