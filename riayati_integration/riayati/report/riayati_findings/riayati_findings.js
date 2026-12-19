frappe.query_reports["Riayati Findings"] = {
	filters: [
		{
			fieldname: "facility",
			label: __("Facility"),
			fieldtype: "Link",
			options: "Riayati Facility Mapping",
		},
		{ fieldname: "from_date", label: __("From date"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("To date"), fieldtype: "Date" },
		{
			fieldname: "severity",
			label: __("Severity"),
			fieldtype: "Select",
			options: ["", "Blocking", "Warning", "Informational", "Unverified", "Unassessed"],
		},
		{
			fieldname: "area",
			label: __("Check"),
			fieldtype: "Select",
			options: [
				{ value: "", label: __("All checks") },
				{ value: "demographics", label: __("Patient demographics") },
				{ value: "credentials", label: __("Practitioner credentials") },
				{ value: "facility", label: __("Facility identification") },
				{ value: "encounter", label: __("Encounter information") },
				{ value: "diagnosis", label: __("Diagnosis") },
				{ value: "vitals", label: __("Vital signs") },
				{ value: "allergies", label: __("Allergies") },
				{ value: "medications", label: __("Medications") },
				{ value: "procedures", label: __("Procedures") },
				{ value: "notes", label: __("Clinical notes") },
				{ value: "consent", label: __("Consent") },
				{ value: "dental", label: __("Dental procedures") },
				{ value: "manual", label: __("Manual issues") },
			],
		},
	],
};
