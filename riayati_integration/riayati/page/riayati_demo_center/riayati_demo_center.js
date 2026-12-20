frappe.pages["riayati-demo-center"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Demo Center"), single_column: true });
	const root = $("<div>", { class: "ri-demo" }).appendTo(page.main);
	const add = (parent, tag, value, cls = "") =>
		$(document.createElement(tag)).addClass(cls).text(value).appendTo(parent);
	const button = (parent, label, action, cls = "btn-default") =>
		add(parent, "button", label, "btn btn-sm " + cls).attr("type", "button").on("click", action);
	const call = (method, args = {}) => frappe.xcall("riayati_integration." + method, args);
	const stages = [
		[__("Overview"), __("Review six simulated messages. The guided registration and clinical revisions use a separate series.")],
		[__("Patient registration"), __("Inspect the synthetic patient created during setup. No patient search is used.")],
		[__("Emirates ID"), __("The training identity was verified locally. No external identity lookup is performed.")],
		[__("Patient consent"), __("A current grant for this visit is required. Withdrawal stops access to the exercise.")],
		[__("GP encounter"), __("The preloaded consultation belongs to the assigned practitioner and facility.")],
		[__("Clinical assessment"), __("Review the internal assessments and the linked heart rate. DG1-6 remains blocked.")],
		[__("Dental treatment"), __("The planned FDI example belongs to the internal model. No numbering conversion is performed.")],
		[__("Laboratory results"), __("Generate result revisions in order. The laboratory example stays internal. Only heart rate goes into the simulated ORU.")],
		[__("Generate HL7"), __("Create an A04 draft for the training visit. No message leaves this site.")],
		[__("Validate contents"), __("Validate the draft, then inspect the T processing mode, MRN and visit identifier.")],
		[__("Simulate acceptance"), __("Queue the validated message and run one local acknowledgement.")],
		[__("Rejection and correction"), __("AR is terminal. Compare the failed identity check with the complete guided registration. The separate A08 corrects a name.")],
		[__("Timeout and retry"), __("After the delay, requeue the passport example and simulate once. Both attempts remain visible.")],
		[__("Clinical Viewer"), __("Open the local viewer and launch the short-lived training session. Use Back to return here.")],
		[__("Activity history"), __("Review the authorized message steps for this run. Full access logs remain restricted to administrators.")],
	];
	let step = 0, epoch = 0, data, busy = false;
	const numbers = new Intl.NumberFormat(frappe.boot.lang === "ar" ? "ar-AE" : "en");
	const num = (value) => numbers.format(value);
	const actions = {
		create: __("Create draft"), validate: __("Validate"), queue: __("Queue"),
		simulate: __("Simulate once"), retry: __("Requeue retry"), cancel: __("Cancel"),
	};
	const failed = () => root.empty().text(__("The isolated demonstration is unavailable. Check your session and grant."));
	function go(index) {
		if (busy) return;
		step = Math.max(0, Math.min(stages.length - 1, index));
		render();
		root[0].scrollIntoView({ block: "start" });
	}
	async function submit(method, args, reset = false) {
		if (busy) return;
		busy = true;
		const ticket = epoch;
		try {
			await call(method, args);
			if (ticket !== epoch) return;
			if (method === "demo.language") {
				window.location.reload();
				return;
			}
			if (reset) step = 0;
			await wrapper.refresh_demo();
		} catch {
			if (ticket === epoch) await wrapper.refresh_demo();
		} finally { busy = false; }
	}
	function row(parent, label, value, tone = "") {
		const item = add(parent, "div", "", "rd-row");
		add(item, "span", label);
		add(item, "bdi", value, tone);
	}
	function badge(parent, message) {
		const tone = {
			"Simulated Accepted": "green", "Simulated Rejected": "red",
			"Validation Failed": "red", "Retry Pending": "orange", Failed: "red",
		}[message.status] || "blue";
		row(parent, message.label ? message.event_code + " · " + message.label : __("Guided check-in"),
			[message.caption, message.ack_code].filter(Boolean).join(" · "), "indicator-pill " + tone);
	}
	function render() {
		const ticket = ++epoch;
		root.empty();
		const { facility, run, series, cases, review, practice } = data;
		const top = add(root, "div", "", "rd-top");
		const heading = add(top, "div", "");
		add(heading, "strong", __("LOCAL DEMONSTRATION — SYNTHETIC DATA"));
		add(heading, "div", __("Offline training · No external delivery or certification"), "text-muted");
		const tools = add(top, "div", "", "rd-actions");
		const ar = frappe.boot.lang === "ar";
		if (data.interactive && location.hostname === "riayati-demo.localhost") {
			button(tools, __("Interactive Demo"), () => window.open(
				"http://riayati-journey.localhost:18991/desk/riayati/riayati-interactive",
				"_blank", "noopener,noreferrer"
			), "btn-primary");
		}
		button(tools, ar ? __("English") : __("Arabic"), () => submit("demo.language", { locale: ar ? "en" : "ar" }));
		button(tools, __("Reset Demo"), () =>
			frappe.confirm(__("Start a new six-message run? Previous runs remain in history."), () => {
				if (ticket === epoch) submit("hl7.service.reset_demo", { facility, previous: run }, true);
			}));
		const layout = add(root, "div", "", "rd-layout");
		const rail = add(layout, "nav", "", "rd-rail").attr("aria-label", __("Walkthrough"));
		const select = add(rail, "select", "", "form-control").attr("aria-label", __("Walkthrough"));
		stages.forEach(([label], i) => {
			add(select, "option", num(i + 1) + " · " + label).val(i);
			const item = button(rail, "", () => go(i), "rd-step");
			item.attr("aria-current", step === i ? "step" : "false");
			add(item, "span", num(i + 1));
			add(item, "div", label);
		});
		select.val(step).on("change", () => go(Number(select.val())));
		const main = add(layout, "section", "", "rd-main");
		const progress = add(main, "div", "", "rd-progress");
		add(progress, "strong", __("Step {0} of {1}", [num(step + 1), num(stages.length)]));
		add(progress, "span", __("Guided series {0}", [num(series)]), "text-muted");
		add(main, "progress", "").attr({ max: stages.length, value: step + 1 });
		add(main, "h3", stages[step][0]);
		add(main, "p", stages[step][1], "text-muted");
		const body = add(main, "div", "", "rd-body");
		const controls = add(main, "div", "", "rd-actions");
		const action = (label, handler) => button(controls, label, handler, "btn-primary");
		const primary = (label, method, args) => action(label, () => submit(method, { facility, ...args }));
		const transition = (item, operation) => primary(actions[operation], "hl7.service.change", {
			message: item.name, step: item.step_no, operation,
		});
		const sections = (...keys) => {
			for (const r of review.rows.filter((v) => keys.includes(v.section)))
				row(body, r.label, [r.value, r.order, r.status].filter(Boolean).join(" · ") || r.projection);
		};
		const versions = () => {
			sections("laboratory", "vitals");
			row(body, __("Clinical documents"), review.versions.map((r) => r.status).join(" · ") || __("Preliminary preview"));
			if (review.next_status)
				primary(__("Generate and simulate · {0}", [review.next_status]), "clinical.api.generate", { series, version: review.versions.length + 1 });
		};
		if (step === 0) {
			const stats = add(body, "div", "", "rd-stats");
			for (const [label, status] of [
				[__("Total generated"), ""], [__("Simulated Accepted"), "Simulated Accepted"],
				[__("Validation Failed"), "Validation Failed"], [__("Retry Pending"), "Retry Pending"],
			]) {
				const tile = add(stats, "div", "");
				add(tile, "small", label, "text-muted");
				add(tile, "strong", num(cases.filter((m) => !status || m.status === status).length));
			}
			cases.forEach((m) => badge(body, m));
		} else if (step === 1) {
			row(body, __("Patient"), __("Synthetic outpatient"));
			row(body, __("Local medical record number"), review.mrn);
		} else if (step === 2) {
			row(body, __("Emirates ID"), data.identity.replace(/(...)(....)(.......)(.)/, "$1-$2-$3-$4"));
			row(body, __("Verification"), __("Local training only"));
		} else if (step === 3) {
			row(body, __("Consent"), __("Granted"), "indicator-pill green");
			row(body, __("Purpose"), __("Caregiver viewing"));
			row(body, __("Visit"), review.visit);
		} else if (step === 4) {
			sections("encounter");
			row(body, __("Visit"), review.visit);
			row(body, __("Encounter date"), data.day);
			row(body, __("Practitioner"), data.provider);
		} else if (step === 5) {
			sections("diagnoses", "vitals", "notes");
		} else if (step === 6) {
			row(body, __("Dental adapter"), data.dental ? __("Configured · review separately") : __("Unavailable"));
			sections("dental");
		} else if (step === 7) versions();
		else if (step >= 8 && step <= 10) {
			if (!practice)
				primary(actions.create, "hl7.service.draft", { series, event: "A04", case: "guided", scenario: "success" });
			else {
				badge(body, practice);
				if (["Draft", "Validation Failed"].includes(practice.status)) transition(practice, "validate");
				if (step === 10 && practice.status === "Ready") transition(practice, "queue");
				if (step === 10 && practice.status === "Queued") transition(practice, "simulate");
				if (["Ready", "Queued", "Simulated Accepted"].includes(practice.status))
					button(controls, __("Preview HL7"), async function () {
						$(this).prop("disabled", true);
						try {
							const result = await call("hl7.service.preview", { facility, message: practice.name });
							if (epoch === ticket) add(body, "pre", result.wire.replaceAll("\r", "\n")).attr("dir", "ltr");
						} catch { if (ticket === epoch) failed(); }
					});
			}
		} else if (step === 11) {
			cases.filter((m) => m.event_code === "A08" || ["outpatient", "missing_identity"].includes(m.case_key)).forEach((m) => badge(body, m));
			if (practice) badge(body, practice);
		} else if (step === 12) {
			const recovery = cases.find((m) => m.sim_scenario === "recover");
			if (recovery) {
				badge(body, recovery);
				row(body, __("Retries"), num(recovery.retry_count));
				if (recovery.status === "Retry Pending") transition(recovery, "retry");
				if (recovery.status === "Queued") transition(recovery, "simulate");
			}
		} else if (step === 13) {
			if (data.viewer) action(__("Clinical Viewer"), () => {
				frappe.route_options = { series };
				frappe.set_route("riayati-clinical-viewer");
			});
			else add(body, "p", __("Unavailable"));
		} else {
			for (const r of data.history)
				row(body, frappe.datetime.str_to_user(r.creation) + " · " + actions[r.transition],
					[r.caption, r.ack_code].filter(Boolean).join(" · "));
		}
		const nav = add(main, "footer", "", "rd-footer");
		button(nav, __("Previous"), () => go(step - 1)).prop("disabled", !step);
		button(nav, __("Riayati Message Monitor"), () => frappe.set_route("riayati-message-monitor"));
		button(nav, step === stages.length - 1 ? __("Overview") : __("Next"), () => go((step + 1) % stages.length), "btn-primary");
	}
	wrapper.refresh_demo = async () => {
		const ticket = ++epoch;
		try {
			const result = await call("demo.overview");
			if (ticket !== epoch) return;
			data = result;
			render();
		} catch { if (ticket === epoch) failed(); }
	};
	$(wrapper).on("hide", () => {
		epoch++;
		data = null;
		root.empty();
	});
};
frappe.pages["riayati-demo-center"].on_page_show = (wrapper) => wrapper.refresh_demo();
