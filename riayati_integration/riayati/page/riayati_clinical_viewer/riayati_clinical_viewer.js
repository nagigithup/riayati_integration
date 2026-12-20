frappe.pages["riayati-clinical-viewer"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper, title: __("Clinical Viewer"), single_column: true,
	});
	const root = $("<div>", { class: "ri-viewer" }).appendTo(page.main);
	const add = (parent, tag, value, cls = "") =>
		$(document.createElement(tag)).addClass(cls).text(value).appendTo(parent);
	const button = (parent, label, action, style = "btn-default") =>
		add(parent, "button", label, "btn btn-sm " + style).attr("type", "button").on("click", action);
	const api = (method, args = {}) => frappe.xcall("riayati_integration.viewer.api." + method, { ...args, journey });
	const notice = add(root, "div", "", "rv-notice");
	add(notice, "strong", __("LOCAL DEMONSTRATION — SYNTHETIC DATA"));
	add(notice, "small", __("No external login or record lookup."));
	const content = add(root, "section", "").attr("aria-live", "polite");
	let epoch = 0, timer, facility, series = 1, journey = 0;
	function clear() {
		clearTimeout(timer);
		content.empty();
		return ++epoch;
	}
	const denied = () => {
		clear();
		add(content, "p", __("Viewer access is unavailable. Check the session, training settings and consent."));
	};
	async function display(version = 0) {
		const ticket = ++epoch;
		content.empty();
		try {
			const data = await api("read", { facility, series, version });
			if (ticket !== epoch) return;
			clearTimeout(timer);
			if (!data.remaining) return denied();
			timer = setTimeout(() => wrapper.load_viewer(), data.remaining * 1000);
			const summary = add(content, "header", "", "rv-block");
			const info = add(summary, "div", "");
			add(info, "h3", data.document.patient || __("Synthetic outpatient"));
			add(info, "p", [data.document.mrn, data.document.visit, data.day].join(" · ")).attr("dir", "ltr");
			add(info, "small", __("Simulated Record Indicator · other sources: {0}", [data.indicator.num_sources]));
			button(summary, __("Close viewer"), async () => {
				const key = facility;
				const n = clear();
				try {
					await api("close", { facility: key });
					if (epoch === n) wrapper.load_viewer();
				} catch { if (epoch === n) denied(); }
			});
			const history = add(content, "section", "", "rv-block");
			add(history, "h5", __("Clinical documents"));
			if (data.document.interactive) add(history, "p", __("Current training records · Local review only"));
			else if (!data.document.versions.length) add(history, "p", __("Preliminary preview"));
			for (const v of data.document.versions) {
				button(history, v.version + " · " + v.status, () => display(v.version),
					v.version === data.document.selected ? "btn-primary" : "btn-default");
			}
			const grid = add(content, "div", "", "rv-grid");
			const groups = [
				[__("Encounter history"), ["encounter", "notes", "referral", "follow_up"]],
				[__("Assessments and allergies"), ["diagnoses", "allergies"]],
				[__("Vital signs and laboratory"), ["vitals", "laboratory", "radiology"]],
				[__("Medication and treatment history"), ["medications", "procedures", "dental"]],
			];
			for (const [title, keys] of groups) {
				const section = add(grid, "section", "", "rv-block");
				add(section, "h5", title);
				for (const row of data.document.rows.filter((item) => keys.includes(item.section))) {
					const item = add(section, "div", "", "rv-item");
					add(item, "div", row.label);
					for (const value of [row.value, row.status, row.order].filter(Boolean))
						add(item, "bdi", value, "text-muted");
				}
			}
			add(content, "p", data.document.interactive ? __("Only this training journey is shown. Dental entries require source access.") : __("History is limited to this training visit. Dental content is an internal example."), "text-muted");
		} catch { if (ticket === epoch) denied(); }
	}
	wrapper.load_viewer = async (route = false) => {
		if (route) {
			journey = Number(frappe.route_options?.journey || 0);
			series = journey || Number(frappe.route_options?.series || 1);
		}
		frappe.route_options = null;
		const ticket = clear();
		try {
			const access = await api("available");
			if (ticket !== epoch) return;
			if (!access.available) return denied();
			facility = access.facility;
			const card = add(content, "section", "", "rv-block");
			add(card, "h4", __("Open the training encounter"));
			add(card, "p", __("Verify the assigned practitioner, consent and local SAML session."));
			button(card, __("Launch local viewer"), async function () {
				$(this).prop("disabled", true);
				try {
					await api("launch", { facility });
					if (ticket === epoch) await display();
				} catch { if (ticket === epoch) denied(); }
			}, "btn-primary");
		} catch { if (ticket === epoch) denied(); }
	};
	$(wrapper).on("hide", clear);
};
frappe.pages["riayati-clinical-viewer"].on_page_show = (wrapper) => wrapper.load_viewer(true);
