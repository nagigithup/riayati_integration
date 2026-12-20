frappe.pages["riayati-interactive"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Interactive Demo"), single_column: true });
	const root = $("<div>", { class: "ri-journey" }).appendTo(page.main);
	const add = (parent, tag, text, cls = "") =>
		$(document.createElement(tag)).addClass(cls).text(text).appendTo(parent);
	const button = (parent, label, action, style = "") =>
		add(parent, "button", label, "btn btn-sm " + (style || "btn-default")).attr("type", "button").on("click", action);
	const call = (method, args = {}) => frappe.xcall("riayati_integration.interactive.api." + method, args);
	const ar = frappe.boot.lang === "ar";
	const num = (n) => new Intl.NumberFormat(ar ? "ar-AE" : "en").format(n);
	const presets = [["en", __("English training name")], ["ar", __("Arabic training name")]];
	const flow = {
		register: [__("Patient registration"), __("Choose a generated identity. No existing patient is selectable."), __("Register synthetic patient"), presets],
		identity: [__("Synthetic Emirates ID"), __("Attach a generated training number to this MRN. There is no identity lookup."), __("Record synthetic ID")],
		consent: [__("Patient consent"), __("Record a local caregiver viewing grant. Confirm consent separately for each visit."), __("Grant local consent")],
		appointment: [__("Appointment"), __("Reserve the next training slot. The patient can arrive early for the demonstration."), __("Book appointment")],
		visit: [__("GP encounter"), __("Link the consultation to this booking and confirm visit-specific consent."), __("Create GP visit and grant consent")],
		vitals: [__("Vital signs"), __("Submit the patient's pulse in beats per minute. This observation supplies the ORU."), __("Submit vital signs"), ["72", "78", "84"].map(n => [n, n + " bpm"])],
		diagnosis: [__("Diagnosis"), __("Record a local assessment. DG1-6 remains blocked."), __("Record diagnosis"), [["SIM-FATIGUE", __("Training fatigue")], ["SIM-REVIEW", __("Training review")]]],
		drug: [__("Prescription"), __("Add a fictional tablet to the encounter prescription. No dispensing or billing."), __("Add prescription")],
		procedure: [__("Clinical procedure"), __("Submit, start and complete the training procedure linked to this order."), __("Complete procedure")],
		lab: [__("Laboratory result"), __("Order a fictional analyte and submit a score. Laboratory HL7 mapping remains pending."), __("Submit result"), ["4", "6", "8"].map(n => [n, n + " / 10"])],
		dental: [__("Dental encounter"), __("Confirm a second visit grant, save a planned occlusal sealant and verify the FDI tooth through the chart adapter."), __("Create dental visit and grant consent"), [["16", __("FDI 16 · Permanent")], ["55", __("FDI 55 · Primary")]]],
		interactive_first: [__("Interactive registration"), __("Validate and preview A04 before queueing. The first response is a scripted rejection.")],
		correct: [__("Correct registration"), __("The rejected A04 remains terminal. Apply the training name correction on this patient."), __("Correct given name")],
		interactive_corrected: [__("Corrected registration"), __("Compare the corrected name and new control ID. The MRN and visit stay the same.")],
		update: [__("Preferred language update"), __("Switch the patient's print language between English and Arabic to demonstrate A08."), __("Change patient language")],
		interactive_update: [__("Demographic update"), __("Check the updated PID-15 language in A08 and simulate acceptance.")],
		interactive_result: [__("Interactive heart rate"), __("Check OBX-5 against the submitted pulse. Simulate a timeout, wait for backoff and retry once.")],
		done: [__("Journey complete"), __("Open the viewer for this patient and inspect every message attempt below.")],
	};
	const roles = {
		reception: [__("Receptionist"), __("Book appointment")],
		gp: [__("General Practitioner"), __("Complete and submit GP encounter")],
		dentist: [__("Dentist"), __("Save plan and submit dental encounter")],
	};
	flow.confirm_visits = [__("Submitted encounters"), __("Verify the completed visits and record consent for each before viewing or simulating messages."), __("Confirm visit consent")];
	const operations = {
		Draft: ["validate", __("Validate")], Ready: ["queue", __("Queue")],
		Queued: ["simulate", __("Simulate once")], "Retry Pending": ["retry", __("Requeue retry")],
		"Validation Failed": ["validate", __("Validate")],
	};
	const native = {
		patient: "Patient", identity: "Riayati Patient Identity", consent: "Riayati Patient Consent",
		appointment: "Patient Appointment", gp: "Patient Encounter", vitals: "Vital Signs",
		procedure: "Clinical Procedure", lab: "Lab Test", dental: "Patient Encounter",
	};
	let epoch = 0, busy = false;
	function unavailable() {
		root.empty();
		add(root, "p", __("Journey unavailable. Check the local session, assignment, source permissions and consent."));
		button(root, __("Refresh"), wrapper.load_journey);
	}
	async function request(method, args, success) {
		if (busy) return;
		const ticket = epoch;
		busy = true;
		root.find("button,select").prop("disabled", true);
		try {
			const data = await call(method, args);
			if (ticket === epoch) success(data);
		} catch {
			if (ticket === epoch) unavailable();
		} finally {
			busy = false;
			root.find("button,select").prop("disabled", false);
		}
	}
	function render(data) {
		root.empty();
		const { action, series, stage, total, items } = data;
		const top = add(root, "div", "", "ij-flex ij-banner");
		const title = add(top, "div", "");
		add(title, "strong", __("LOCAL DEMONSTRATION — SYNTHETIC DATA"));
		add(title, "div", [data.facility, __("Offline training · No external delivery or certification")].filter(Boolean).join(" · "), "text-muted");
		const tools = add(top, "div", "", "ij-flex");
		button(tools, ar ? __("English") : __("Arabic"), () =>
			request("language", { locale: ar ? "en" : "ar" }, () => location.reload()));
		if (data.staff) {
			const card = add(root, "section", "", "ij-card ij-task").attr("data-staff", data.staff);
			const [role, label] = roles[data.staff];
			add(card, "h3", role);
			if (data.completed) {
				add(card, "p", __("Task complete. Ask the manager to refresh the journey."), "text-success ij-confirmed");
				button(card, __("Refresh"), wrapper.load_journey);
				return;
			}
			add(card, "p", __("Enter the single-use handoff code from the manager for this presentation."));
			const input = add(card, "input", "", "form-control ij-ticket").attr({autocomplete:"off", maxlength:32, dir:"ltr", "aria-label":__("Handoff code")});
			const controls = add(card, "div", "", "ij-flex ij-controls");
			let select;
			if (data.staff !== "reception") {
				if (data.staff === "gp") add(card, "p", __("Record training review, tablet, examination and laboratory score 6. Select pulse before submitting."));
				const choices = data.staff === "gp" ? flow.vitals[3] : data.dental ? flow.dental[3] : [["skip", __("Continue without a chart")]];
				select = add(controls, "select", "", "form-control").attr("aria-label", role);
				for (const [value, text] of choices) add(select, "option", text).val(value);
			}
			button(controls, data.staff==="dentist" && !data.dental ? __("Continue without a chart") : label,
				() => request("handoff", {ticket:input.val().trim(), value:select?.val() || ""}, render), "btn-primary ij-hand");
			return;
		}
		if (data.coordinator) add(title, "strong", __("Riayati Manager"));
		if (series) button(tools, __("New patient"), () => frappe.confirm(
			__("Start a new training journey? Existing records and history are retained."),
			() => request("advance", { series, stage, action: "register", value: ar ? "ar" : "en" }, render)
		), "btn-default ij-new");
		const layout = add(root, "div", "", "ij-layout");
		const main = add(layout, "main", "");
		const panel = add(main, "section", "", "ij-card ij-task").attr("aria-live", "polite");
		panel.attr("data-action", action);
		const step = add(panel, "div", "", "ij-flex");
		add(step, "strong", __("Step {0} of {1}", [num(Math.min(stage + 1, total)), num(total)]));
		if (series) add(step, "small", __("Synthetic series") + " " + num(series), "text-muted");
		add(panel, "progress", "").attr({ max: total, value: stage });
		if (data.handoff) {
			add(panel, "h3", roles[action][0]);
			add(panel, "p", __("Share only with the assigned training user. The handoff expires after 30 minutes."));
			add(panel, "bdi", data.handoff, "ij-code").attr("dir","ltr");
			button(panel, __("Refresh"), wrapper.load_journey, "btn-primary ij-refresh");
			return;
		}
		let [heading, help, label, choices] = flow[action];
		if (action === "dental" && !data.dental) {
			help = __("Chart adapter unavailable. Dental information remains unassessed.");
			label = __("Continue without a chart");
			choices = null;
		}
		add(panel, "h3", heading);
		add(panel, "p", help);
		const controls = add(panel, "div", "", "ij-flex ij-controls");
		const current = items.find(item => item.key === action);
		const advance = value => request("advance", { series, stage, action, value, step: current?.step || 0 }, render);
		if (label) {
			let choice;
			if (choices) {
				choice = add(controls, "select", "", "form-control").attr("aria-label", heading);
				for (const [value, text] of choices) add(choice, "option", text).val(value);
				if (!series && ar) choice.val("ar");
			}
			button(controls, label, () => advance(choice ? choice.val() : action === "dental" ? "skip" : ""), "btn-primary ij-next");
		} else if (action !== "done") {
			const [op, text] = current ? operations[current.status] || [] : ["draft", __("Create draft")];
			if (current) {
				add(controls, "strong", current.caption);
				if (current.preview) preview(controls, current);
				if (current.status === "Retry Pending") add(panel, "p", __("Wait for the retry delay."), "text-muted");
			}
			if (op) button(controls, text, () => advance(op), "btn-primary ij-next");
		}
		if (data.viewer) button(controls, __("Clinical Viewer"), () => {
			frappe.route_options = { journey: series };
			frappe.set_route("riayati-clinical-viewer");
		}, "btn-default ij-viewer");
		if (data.can_submit) {
			const submit = add(main, "section", "", "ij-card");
			add(submit, "strong", __("Optional clinical finalization"));
			add(submit, "p", __("Submit completed encounters through Healthcare. Submitted charts become read-only."));
			button(submit, __("Submit encounters"), () => frappe.confirm(
				__("Submit the completed training encounters now?"),
				() => request("finalize", {series}, render)
			), "btn-primary ij-submit");
		}
		if (data.finalized && action !== "dentist") add(main, "strong", __("Clinical encounters submitted"), "text-success ij-submitted");
		const boundary = add(main, "section", "", "ij-card");
		add(boundary, "strong", __("Supported offline messages"));
		add(boundary, "p", __("A04 registration · A08 update · R01 heart rate only"));
		add(boundary, "strong", __("Local records only"));
		add(boundary, "div", __("Diagnosis, prescription, procedure, laboratory and dental mappings are pending. No FDI conversion."), "text-muted");
		const patient = add(layout, "aside", "", "ij-card");
		add(patient, "h4", __("Training record"));
		if (!series) add(patient, "p", __("Register to see the linked records here."), "text-muted");
		for (const row of data.document.rows) {
			const item = add(patient, "div", "", "ij-flex ij-row");
			add(item, "span", row.label);
			add(item, "bdi", row.value);
		}
		const links = add(patient, "div", "", "ij-flex ij-links");
		for (const [key, name] of Object.entries(data.links)) {
			button(links, key === "dental" ? __("Dental encounter") : __(native[key]),
				() => frappe.set_route("Form", native[key], name), "btn-default ij-" + key);
		}
		function preview(parent, item) {
			button(parent, __("Preview HL7"), () => request("preview", { series, key: item.key }, result => {
				const dialog = new frappe.ui.Dialog({ title: __("Preview HL7"), fields: [{fieldtype:"HTML",fieldname:"content"}], size:"large" });
				const body = dialog.fields_dict.content.$wrapper;
				add(body, "strong", __("LOCAL DEMONSTRATION — SYNTHETIC DATA"));
				add(body, "pre", result.wire.replaceAll("\r", "\n"), "ij-wire").attr("dir", "ltr").css({whiteSpace:"pre-wrap",overflowWrap:"anywhere"});
				dialog.show();
				dialog.$wrapper.on("hidden.bs.modal", () => body.empty());
				$(wrapper).one("hide", () => dialog.hide());
			}), "btn-default ij-preview");
		}
		if (items.length) add(main, "h4", __("Message activity history"));
		for (const item of items.slice().reverse()) {
			const card = add(main, "details", "", "ij-card ij-event").prop("open", item === items.at(-1));
			add(card, "summary", [item.event, item.label, item.caption, item.code].filter(Boolean).join(" · "));
			add(card, "bdi", item.control, "text-muted");
			if (item.preview) preview(card, item);
			for (const entry of item.steps) {
				const row = add(card, "div", "", "ij-flex ij-row");
				add(row, "small", frappe.datetime.str_to_user(entry.time), "text-muted");
				add(row, "bdi", [entry.status, entry.code, entry.outcome].filter(Boolean).join(" · "));
				for (const finding of entry.findings) add(card, "p", finding.ref + " · " + finding.hint);
			}
		}
	}
	wrapper.load_journey = () => request("overview", {}, render);
	$(wrapper).on("hide", () => { epoch++; root.empty(); });
};
frappe.pages["riayati-interactive"].on_page_show = wrapper => wrapper.load_journey();
