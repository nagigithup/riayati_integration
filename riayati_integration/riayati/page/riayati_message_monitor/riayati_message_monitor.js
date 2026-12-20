frappe.pages["riayati-message-monitor"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Riayati Message Monitor"),
		single_column: true,
	});
	const root = $("<div>", { class: "ryt-sim" }).appendTo(page.main);
	const add = (parent, tag, text, cls = "") =>
		$(document.createElement(tag)).addClass(cls).text(text).appendTo(parent);
	const button = (parent, label, handler, cls = "btn-default") =>
		add(parent, "button", label, "btn btn-sm " + cls)
			.attr("type", "button")
			.on("click", handler);
	const call = (method, args = {}) => frappe.xcall("riayati_integration.hl7." + method, args);
	const operations = {
		create: __("Create draft"),
		validate: __("Validate"),
		queue: __("Queue"),
		simulate: __("Simulate once"),
		retry: __("Requeue retry"),
		cancel: __("Cancel"),
	};
	const events = [
		{ value: "A04", label: __("A04 · Outpatient registration") },
		{ value: "A08", label: __("A08 · Current visit update") },
	];
	const number = new Intl.NumberFormat(frappe.boot.lang === "ar" ? "ar-AE" : "en");
	const local = (value) => frappe.datetime.str_to_user(value);
	const banner = add(root, "section", "", "rs-banner");
	const info = add(banner, "div", "");
	add(info, "strong", __("OFFLINE SIMULATION MODE"));
	add(
		info,
		"div",
		__("Synthetic messages only. No external delivery or official acknowledgement."),
		"text-muted"
	);
	const tools = add(banner, "div", "", "rs-actions");
	const output = add(root, "div", "").attr("aria-live", "polite");
	let options,
		ready = false,
		busy = false,
		demoOnly = true,
		offset = 0,
		generation = 0,
		selection = 0,
		dialog;
	const field = (fieldname, label, fieldtype, initial, values) =>
		page.add_field({
			fieldname,
			label,
			fieldtype,
			default: initial,
			options: values,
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
	const event = field("event", __("Message type"), "Select", "", [
		{ value: "", label: __("All message types") },
		...events,
		{ value: "R01", label: __("R01 · Vital results") },
	]);
	const status = field("status", __("Message status"), "Select", "", []);
	const state = (value) => options.states.find((x) => x.value === value)?.label || value;
	const current = () => facility.get_value();
	const unavailable = () => __("Check simulation settings, facility access and filters.");
	function clear() {
		generation++;
		selection++;
		tools.find(".rs-demo-tools").remove();
		output.empty();
		dialog?.hide();
		dialog = null;
	}
	async function mutate(method, args, name) {
		if (busy) return;
		const id = generation;
		busy = true;
		try {
			const result = await call("service." + method, args);
			if (generation !== id) return;
			if (method === "draft" && !result.created) frappe.show_alert(__("Existing message opened."));
			if (method !== "change") demoOnly = method === "reset_demo";
			if (method === "demonstration" || method === "reset_demo") {
				frappe.show_alert(__("New demonstration messages: {0}", [result]));
				ready = false;
				if (demoOnly) {
					await from.set_value(frappe.datetime.get_today());
					await to.set_value(frappe.datetime.get_today());
				}
				await status.set_value("");
				await event.set_value("");
				ready = true;
			}
			await refresh(method === "draft" ? result.name : name, method === "change" ? offset : 0);
		} catch {
			if (generation === id) await refresh();
		} finally {
			busy = false;
		}
	}
	function compose(demo) {
		const key = current();
		if (!key) return;
		const fields = [
			{
				fieldname: "series",
				fieldtype: "Int",
				label: __("Synthetic series"),
				reqd: 1,
				default: 1,
				description: __(
					"Reuse a series to reopen the same case. Choose a new number for a new run."
				),
			},
		];
		if (!demo)
			fields.push(
				{
					fieldname: "event",
					fieldtype: "Select",
					label: __("ADT event"),
					options: events,
					default: event.get_value() === "A08" ? "A08" : "A04",
					reqd: 1,
				},
				{
					fieldname: "case",
					fieldtype: "Select",
					label: __("Synthetic case"),
					options: options.cases,
					default: "standard",
					reqd: 1,
				},
				{
					fieldname: "scenario",
					fieldtype: "Select",
					label: __("ACK scenario"),
					options: options.scenarios,
					default: "success",
					reqd: 1,
				}
			);
		dialog = new frappe.ui.Dialog({
			title: __("OFFLINE SIMULATION MODE"),
			fields,
			primary_action_label: demo ? __("Run demonstration") : operations.create,
			primary_action(values) {
				dialog.hide();
				if (key === current())
					mutate(demo ? "demonstration" : "draft", { ...values, facility: key });
			},
		});
		dialog.show();
	}
	function badge(parent, value) {
		const tone =
			value === "Simulated Accepted"
				? "green"
				: ["Failed", "Validation Failed", "Simulated Rejected"].includes(value)
				? "red"
				: value === "Retry Pending"
				? "orange"
				: "blue";
		add(parent, "span", state(value), "indicator-pill " + tone);
	}
	async function detail(panel, name) {
		const ticket = ++selection;
		const args = { facility: current(), message: name };
		panel.empty();
		add(panel, "p", __("Loading timeline…"), "text-muted");
		try {
			const data = await call("monitor.timeline", args);
			if (ticket !== selection) return;
			panel.empty();
			add(panel, "h4", __("Message timeline"));
			add(panel, "code", data.control_id).attr("dir", "ltr");
			add(
				panel,
				"p",
				__("Simulated scenario: {0} · Retry limit: {1}", [data.scenario, data.limit]),
				"text-muted"
			);
			const actions = add(panel, "div", "", "rs-actions");
			const preview = add(panel, "div", "");
			for (const operation of data.actions) {
				button(
					actions,
					operations[operation],
					() => {
						const perform = () => {
							if (ticket === selection)
								mutate("change", { ...args, operation, step: data.step }, name);
						};
						if (operation === "cancel")
							frappe.confirm(__("Cancel this simulated message?"), perform);
						else perform();
					},
					operation === "cancel" ? "btn-default" : "btn-primary"
				);
			}
			if (data.preview)
				button(actions, __("Preview HL7"), async function () {
					const btn = $(this).prop("disabled", true);
					preview.empty();
					try {
						const result = await call("service.preview", args);
						if (ticket !== selection || !result.simulation) return;
						add(preview, "pre", result.wire.replaceAll("\r", "\n")).attr("dir", "ltr");
						button(preview, __("Hide preview"), () => preview.empty());
					} catch {
						if (ticket === selection) preview.text(unavailable());
					} finally {
						btn.prop("disabled", false);
					}
				});
			const list = add(panel, "ol", "", "rs-history");
			for (const step of [...data.steps].reverse()) {
				const row = add(list, "li", "");
				const head = add(row, "div", "", "rs-head");
				add(head, "strong", operations[step.transition]);
				badge(head, step.status);
				add(row, "small", local(step.creation) + " · " + step.owner, "text-muted");
				if (step.outcome)
					add(row, "p", [step.ack_code, step.outcome].filter(Boolean).join(" · "));
				if (step.next_retry)
					add(row, "p", __("Retry available at {0}", [local(step.next_retry)]));
				for (const finding of step.findings) {
					const line = add(row, "div", "", "rs-error");
					add(line, "code", finding.ref).attr("dir", "ltr");
					add(line, "span", finding.hint);
				}
			}
			if (window.matchMedia("(max-width: 850px)").matches)
				panel[0].scrollIntoView({ block: "start" });
		} catch {
			if (ticket === selection) panel.text(unavailable());
		}
	}
	async function clinical(key, run) {
		const view = new frappe.ui.Dialog({
			title: __("Clinical results"),
			size: "large",
			fields: [
				{ fieldname: "series", fieldtype: "Int", label: __("Synthetic series"), default: run ? 19999 - run : 1, read_only: Boolean(run) },
				{ fieldname: "body", fieldtype: "HTML" },
			],
		});
		dialog = view;
		const body = view.fields_dict.body.$wrapper.addClass("ryt-sim");
		let request = 0;
		const load = async (version = 0) => {
			const ticket = ++request;
			const series = view.get_value("series");
			if (!series) return body.text(__("Choose a series from 1 to 9999."));
			const args = { facility: key, series };
			body.empty();
			try {
				const data = await frappe.xcall("riayati_integration.clinical.api.review", {
					...args, version,
				});
				if (ticket !== request || dialog !== view) return;
				add(body, "strong", __("LOCAL DEMONSTRATION — SYNTHETIC DATA"));
				add(body, "p", __("Only the heart rate uses ORU R01. Other sections are internal examples."), "text-muted");
				const bar = add(body, "div", "", "rs-actions");
				for (const revision of data.versions)
					button(bar, revision.version + " · " + revision.status, () => load(revision.version));
				add(body, "h5", data.selected ? __("Document version {0}", [data.selected]) : __("Preliminary preview"));
				if (data.selected) {
					const message = data.versions[data.selected - 1].message;
					button(bar, __("Preview HL7"), async () => {
						try {
							const result = await call("service.preview", { facility: key, message });
							if (ticket === request && dialog === view)
								wire.empty().text(result.wire.replaceAll("\r", "\n")).show();
						} catch {
							wire.hide().empty();
						}
					});
				}
				const wire = add(body, "pre", "").attr("dir", "ltr").hide();
				if (data.next_status)
					button(bar, __("Generate and simulate · {0}", [data.next_status]), async function () {
						$(this).prop("disabled", true);
						try {
							const item = await frappe.xcall("riayati_integration.clinical.api.generate", {
								...args, version: data.versions.length + 1,
							});
							if (ticket !== request || dialog !== view) return;
							frappe.show_alert(state(item.status));
							await load();
						} catch {
							if (ticket === request) body.text(unavailable());
						}
					}, "btn-primary");
				for (const row of data.rows) {
					const line = add(body, "div", "", "rs-clinical");
					add(line, "strong", row.label);
					const values = add(line, "span", "");
					for (const item of [row.value, row.status, row.order].filter(Boolean)) {
						if (values.children().length) values.append(" · ");
						add(values, "bdi", item);
					}
					add(line, "small", row.projection, "text-muted");
					if (row.mapping)
						add(line, "code", [row.mapping.system, row.mapping.edition, row.mapping.code, row.mapping.version].join(" · "));
				}
			} catch {
				if (ticket === request) body.text(unavailable());
			}
		};
		await view.set_value("series", run ? 19999 - run : 1);
		view.fields_dict.series.df.onchange = () => load();
		view.onhide = () => {
			request++;
			body.empty();
			if (dialog === view) {
				dialog = null;
				refresh();
			}
		};
		view.show();
		await load();
	}
	function render(data, selected) {
		output.empty();
		if (data.clinical && (!data.reset_allowed || data.active_run))
			button(tools, __("Clinical results"), () => clinical(current(), data.active_run), "rs-demo-tools btn-default");
		if (data.reset_allowed) {
			const key = current();
			const id = generation;
			const controls = add(tools, "div", "", "rs-actions rs-demo-tools");
			if (data.active_run && event.get_value() !== "R01")
				button(controls, demoOnly ? __("Include current practice messages") : __("Current demo"), () => {
					demoOnly = !demoOnly;
					refresh();
				});
			button(controls, __("Reset Demo"), () => {
				frappe.confirm(
					__("Start a new six-message run? Previous runs remain in history."),
					() => {
						if (id === generation && key === current())
							mutate("reset_demo", { facility: key, previous: data.active_run });
					}
				);
			});
		}
		const cards = add(output, "div", "", "rs-counts");
		for (const [label, value] of [
			[__("Total generated"), data.total],
			[__("Validation Failed"), data.counts["Validation Failed"]],
			[__("Queued"), data.counts.Queued],
			[__("Simulated Accepted"), data.counts["Simulated Accepted"]],
			[__("Simulated Rejected"), data.counts["Simulated Rejected"]],
			[__("Retries"), data.retries],
			[__("Retry Pending"), data.counts["Retry Pending"]],
			[__("Failed"), data.counts.Failed],
		]) {
			const card = add(cards, "div", "");
			add(card, "small", label, "text-muted");
			add(card, "strong", number.format(value || 0));
		}
		const layout = add(output, "div", "", "rs-grid");
		const messages = add(layout, "section", "", "rs-panel");
		const panel = add(layout, "section", "", "rs-panel");
		add(messages, "h4", __("Simulation queue"));
		add(panel, "p", __("Select a message to inspect its timeline."), "text-muted");
		if (!data.rows.length) add(messages, "p", __("No messages match these filters."), "text-muted");
		for (const row of data.rows) {
			const item = button(
				messages,
				"",
				() => {
					messages.find(".rs-message").attr("aria-pressed", "false");
					item.attr("aria-pressed", "true");
					detail(panel, row.name);
				},
				"rs-message"
			).attr("aria-pressed", String(selected === row.name));
			const line = add(item, "span", "", "rs-head");
			add(line, "strong", row.event_code + " · " + row.example);
			badge(line, row.status);
			add(item, "code", row.control_id).attr("dir", "ltr");
			add(
				item,
				"small",
				local(row.creation) + " · " + __("Series {0}", [row.series_no]),
				"text-muted"
			);
		}
		const nav = add(messages, "div", "", "rs-actions");
		if (offset) button(nav, __("Previous"), () => refresh(null, offset - data.page_size));
		if (offset + data.page_size < data.total)
			button(nav, __("Next"), () => refresh(null, offset + data.page_size));
		if (selected) detail(panel, selected);
	}
	async function refresh(selected = null, start = 0) {
		clear();
		const id = generation;
		offset = start;
		if (!current()) return output.text(__("Select a synthetic facility first."));
		output.text(__("Loading messages…"));
		try {
			const data = await call("monitor.overview", {
				facility: current(),
				from_date: from.get_value(),
				to_date: to.get_value(),
				event: event.get_value() || "",
				status: status.get_value() || "",
				start,
				demo_only: Number(demoOnly && event.get_value() !== "R01"),
			});
			if (generation === id) render(data, selected);
		} catch {
			if (generation === id) output.text(unavailable());
		}
	}
	wrapper.load_simulation = async () => {
		ready = false;
		clear();
		tools.empty();
		const id = generation;
		try {
			const config = await call("monitor.setup");
			if (id !== generation) return;
			options = config;
			const prior = current();
			facility.df.options = (config.facilities || []).map((x) => ({
				...x,
				label: frappe.utils.escape_html(x.label),
			}));
			facility.refresh();
			status.df.options = [{ value: "", label: __("All statuses") }, ...(config.states || [])];
			status.refresh();
			if (!config.enabled)
				return output.text(__("Simulation is disabled. Use an isolated test site."));
			if (!config.facilities.length)
				return output.text(__("Select a synthetic facility with a SIM- license."));
			await facility.set_value(
				config.facilities.some((f) => f.value === prior) ? prior : config.facilities[0].value
			);
			if (id !== generation) return;
			ready = true;
			if (!config.presentation) {
				button(tools, operations.create, () => compose(false), "btn-primary");
				if (config.demo) button(tools, __("Run demonstration"), () => compose(true));
			}
			await refresh();
		} catch {
			if (id === generation) output.text(unavailable());
		}
	};
	$(wrapper).on("hide", clear);
	page.set_primary_action(__("Refresh"), () => wrapper.load_simulation(), "refresh");
};
frappe.pages["riayati-message-monitor"].on_page_show = (wrapper) => wrapper.load_simulation();
