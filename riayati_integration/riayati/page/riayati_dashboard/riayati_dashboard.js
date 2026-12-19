frappe.pages["riayati-dashboard"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Riayati Dashboard"),
		single_column: true,
	});
	const root = $("<div>", { class: "riayati-review" }).appendTo(page.main);
	const output = $("<div>", { "aria-live": "polite" }).appendTo(root);
	const number = new Intl.NumberFormat(frappe.boot.lang === "ar" ? "ar-AE" : "en");
	let enabled = false,
		generation = 0,
		ready = false;
	const field = (fieldname, label, fieldtype, initial, options) =>
		page.add_field({
			fieldname,
			label,
			fieldtype,
			options,
			default: initial,
			change: () => {
				if (ready) refresh();
			},
		});
	const facility = field("facility", __("Facility"), "Select", "", []);
	const from = field(
		"from_date",
		__("From date"),
		"Date",
		frappe.datetime.add_days(frappe.datetime.get_today(), -29)
	);
	const to = field("to_date", __("To date"), "Date", frappe.datetime.get_today());
	const element = (parent, tag, text, cls) =>
		$("<" + tag + ">")
			.addClass(cls || "")
			.text(text)
			.appendTo(parent);
	const count = (data, key) => Number(data[key] || 0);
	const states = {
		Pass: __("Passed"),
		Missing: __("Needs review"),
		Unverified: __("Unverified"),
		Unassessed: __("Unassessed"),
		"Not applicable": __("Not applicable"),
	};
	const levels = {
		Blocking: __("Blocking"),
		Warning: __("Warning"),
		Informational: __("Informational"),
		Unverified: __("Unverified"),
	};
	const consent = {
		Granted: __("Granted"),
		Declined: __("Declined"),
		Withdrawn: __("Withdrawn"),
		Expired: __("Expired"),
		Unknown: __("Unknown"),
	};

	function render(data, filters) {
		output.empty();
		if (data.message) return element(output, "p", data.message, "rv-empty");
		const intro = element(output, "section", "", "rv-intro");
		const caption = element(intro, "div", "");
		element(caption, "h3", __("{0} encounters", [number.format(data.encounters)]));
		element(
			caption,
			"p",
			__("Internal offline checks only. These results do not establish MOHAP compliance."),
			"text-muted"
		);
		element(intro, "button", __("Riayati Readiness"), "btn btn-default btn-sm").on("click", () =>
			frappe.set_route("query-report", "Riayati Readiness", filters)
		);
		const open = (extra) =>
			frappe.set_route("query-report", "Riayati Findings", {
				...filters,
				severity: "",
				area: "",
				dental_reason: "",
				...extra,
			});
		const metrics = element(output, "section", "", "rv-metrics");
		function metric(label, done, total, hint) {
			const panel = element(metrics, "article", "", "rv-panel");
			element(panel, "div", label, "rv-label");
			element(
				panel,
				"strong",
				total ? __("{0} of {1}", [number.format(done), number.format(total)]) : __("Unassessed"),
				"rv-number"
			);
			const track = element(panel, "div", "", "rv-track");
			element(track, "div", "", "rv-fill").css("width", total ? (100 * done) / total + "%" : "0");
			element(panel, "small", hint, "text-muted");
		}
		const m = data.measures;
		metric(__("Patient identity"), m.patients - m.missing, m.patients, __("Verified identities"));
		metric(
			__("Practitioners"),
			m.practitioners - m.inactive,
			m.practitioners,
			__("Active authorization today")
		);
		metric(
			__("Encounters"),
			count(data.areas.encounter, "Pass"),
			data.encounters,
			__("Submitted and consistently mapped")
		);
		function coverage(keys) {
			const total = keys.map((k) => data.areas[k]);
			return [
				total.reduce((n, r) => n + count(r, "Pass"), 0),
				total.reduce((n, r) => n + count(r, "Pass") + count(r, "Missing"), 0),
			];
		}
		metric(
			__("Clinical coding"),
			...coverage(["diagnosis", "medications", "procedures"]),
			__("Mapped checks among assessed checks")
		);
		const dental = data.dental;
		metric(
			__("Dental coding"),
			count(dental, "mapped"),
			count(dental, "expected"),
			__("Mapped findings and procedures in accessible charts")
		);
		metric(
			__("Consent"),
			count(data.areas.consent, "Pass"),
			data.encounters,
			__("Meets local decision policy")
		);
		const groups = element(output, "section", "", "rv-groups");
		function group(title, labels, values, drill) {
			const box = element(groups, "div", "", "rv-panel");
			element(box, "h4", title);
			for (const [key, label] of Object.entries(labels)) {
				const clickable = drill && data.drill;
				const line = element(box, clickable ? "button" : "div", "", "rv-line");
				element(line, "span", label, "rv-dot rv-" + key.toLowerCase());
				element(line, "b", number.format(count(values, key)));
				if (clickable) line.on("click", () => open({ severity: key }));
			}
		}
		group(__("Outstanding issues by severity"), levels, data.severity, true);
		group(__("Consent status by encounter"), consent, data.consent, false);
		const chart = element(output, "section", "", "rv-panel rv-dental");
		const bar = element(chart, "div", "", "rv-intro");
		element(bar, "h4", __("Dental readiness"));
		if (data.drill)
			element(bar, "button", __("Review dental findings"), "btn btn-default btn-sm").on("click", () =>
				open({ area: "dental", dental_reason: "", severity: "" })
			);
		const totals = element(chart, "div", "", "rv-dental-totals");
		for (const [key, label] of Object.entries({
			assessed: __("Assessed dental encounters"),
			unassessed: __("Unassessed dental encounters"),
			inapplicable: __("Not applicable"),
		})) {
			const item = element(totals, "div", "");
			element(item, "span", label, "text-muted");
			element(item, "strong", number.format(count(dental, key)), "rv-number");
		}
		const list = element(chart, "div", "", "rv-dental-reasons");
		for (const [key, label] of Object.entries(data.dental_labels)) {
			const total = count(dental, key);
			if (!total && ["disabled", "error", "status"].includes(key)) continue;
			const canOpen = data.drill && total > 0;
			const line = element(list, canOpen ? "button" : "div", "", "rv-line");
			element(line, "span", label, canOpen ? "rv-link" : "");
			element(line, "b", number.format(total));
			if (canOpen) line.on("click", () => open({ area: "dental", dental_reason: key, severity: "" }));
		}
		element(
			chart,
			"small",
			__(
				"Each reason counts affected encounters once. A visit can have several reasons. Numbering is reviewed separately from code coverage."
			),
			"text-muted"
		);
		const section = element(output, "section", "", "rv-panel");
		const heading = element(section, "div", "", "rv-intro");
		element(heading, "h4", __("Readiness by check"));
		if (data.drill)
			element(heading, "button", __("View findings"), "btn btn-default btn-sm").on("click", () =>
				open({})
			);
		element(
			section,
			"p",
			__(
				"Unverified includes unsettled rules or ambiguous evidence. Unassessed includes disabled checks and inaccessible sources."
			),
			"text-muted"
		);
		const table = element(element(section, "div", "", "rv-scroll"), "table", "", "table");
		const columns = element(element(table, "thead", ""), "tr", "");
		for (const label of [__("Check"), ...Object.values(states)]) element(columns, "th", label);
		const body = element(table, "tbody", "");
		for (const [key, label] of Object.entries(data.labels)) {
			const row = element(body, "tr", "");
			const cell = element(row, "th", "");
			if (data.drill) element(cell, "button", label, "rv-link").on("click", () => open({ area: key }));
			else cell.text(label);
			for (const state of Object.keys(states))
				element(row, "td", number.format(count(data.areas[key], state)));
		}
		element(
			section,
			"small",
			__("Duplicate identity groups: {0} · Visits without mapping: {1}", [
				number.format(m.duplicates),
				number.format(m.unmapped),
			]),
			"text-muted"
		);
	}

	async function refresh() {
		const id = ++generation;
		const filters = {
			facility: facility.get_value(),
			from_date: from.get_value(),
			to_date: to.get_value(),
		};
		output.empty();
		if (!enabled) return element(output, "p", __("Offline review is disabled."), "rv-empty");
		if (!filters.facility) return element(output, "p", __("Select a facility first."), "rv-empty");
		element(output, "p", __("Assessing local records…"), "rv-empty");
		try {
			const data = await frappe.xcall("riayati_integration.api.dashboard", filters);
			if (id === generation) render(data, filters);
		} catch {
			if (id === generation)
				output.empty().text(__("Review unavailable. Check your access and filters."));
		}
	}
	page.set_primary_action(__("Refresh"), () => wrapper.load_review(), "refresh");
	wrapper.load_review = async () => {
		ready = false;
		++generation;
		output.empty();
		try {
			const data = await frappe.xcall("riayati_integration.api.facilities");
			enabled = data.review_enabled;
			const current = facility.get_value();
			facility.df.options = data.facilities.map((item) => ({
				value: item.value,
				label: frappe.utils.escape_html(item.label),
			}));
			facility.refresh();
			await facility.set_value(
				data.facilities.some((item) => item.value === current)
					? current
					: data.default || data.facilities[0]?.value || ""
			);
			ready = true;
			await refresh();
		} catch {
			output.empty().text(__("Review unavailable. Check your access and filters."));
		}
	};
};
frappe.pages["riayati-dashboard"].on_page_show = (wrapper) => wrapper.load_review();
