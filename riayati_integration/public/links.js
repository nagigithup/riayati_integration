if (!frappe.riayati_link_handlers) {
	frappe.riayati_link_handlers = true;
	for (const kind of [
		"Patient Identity",
		"Practitioner Mapping",
		"Visit Mapping",
		"Readiness Issue",
		"Patient Consent",
		"Code Mapping",
	]) {
		frappe.ui.form.on("Riayati " + kind, {
			setup(frm) {
				for (const field of ["patient", "practitioner", "encounter"]) {
					if (frm.fields_dict[field]) {
						frm.set_query(field, () => ({
							query: "riayati_integration.api.source_links",
							filters: { facility: frm.doc.facility || "" },
						}));
					}
				}
				for (const field of ["identity", "provider", "merge_target", "mother_identity", "code_system"]) {
					if (frm.fields_dict[field]) {
						frm.set_query(field, () => ({ filters: { facility: frm.doc.facility || "" } }));
					}
				}
			},
			refresh(frm) {
				frm.set_df_property("facility", "read_only", frm.is_new() ? 0 : 1);
				if (frm.is_new() || frm.doctype !== "Riayati Patient Consent") return;
				frm.add_custom_button(__("Record new decision"), () => {
					const values = {};
					for (const key of ["facility", "identity", "patient", "encounter", "purpose", "scope"]) {
						values[key] = frm.doc[key];
					}
					frappe.new_doc(frm.doctype, values);
				});
				frm.add_custom_button(__("Consent history"), () =>
					frappe.set_route("List", frm.doctype, { facility: frm.doc.facility, patient: frm.doc.patient })
				);
			},
		});
	}
}
