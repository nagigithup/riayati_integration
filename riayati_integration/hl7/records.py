"""Only the simulation service can persist ledger steps."""

import re
from contextvars import ContextVar

import frappe
from frappe import _

from .. import access as acl
from ..base import Scoped, fixed, require
from . import adt
from ..clinical import model

PROFILES = {**dict.fromkeys(adt.EVENTS, adt.VERSION), "R01": model.VERSION}

_writing = ContextVar("riayati_simulation_write", default=None)


def isolated():
    return (
        frappe.local.site.endswith(".localhost")
        and not frappe.conf.get("production_site")
        and not frappe.conf.get("is_production")
        and frappe.conf.get("allow_tests") == 1
        and frappe.conf.get("riayati_isolated_simulation") == 1
    )


def policy(doc):
    require(
        isinstance(doc.retry_limit, int)
        and 0 <= doc.retry_limit <= 5
        and isinstance(doc.backoff_seconds, int)
        and 1 <= doc.backoff_seconds <= 3600,
        _("Choose zero to five retries and a delay of 1 to 3600 seconds."),
    )


def synthetic_facility(doc):
    return bool(re.fullmatch(r"SIM-[A-Z0-9-]{1,11}", doc.license_no or "") and doc.authority)


class Settings(Scoped):
    def validate(self):
        if self.simulation_enabled:
            require(isolated(), _("Simulation requires an explicitly isolated local test site."))
            policy(self)
        else:
            self.demo_enabled = 0
        if not self.demo_enabled:
            self.viewer_enabled = 0
        if self.viewer_enabled:
            from ..viewer.api import enabled

            require(enabled(self), _("Review local viewer settings and optional dependencies."))


class Profile(Scoped):
    def validate(self):
        if self.is_new():
            self.specification = PROFILES.get(self.event_code)
        fixed(self, "event_code", "specification")
        require(
            self.event_code in PROFILES and self.specification == PROFILES[self.event_code],
            _("Unsupported message profile."),
        )
        if self.enabled:
            require(isolated(), _("Simulation requires an explicitly isolated local test site."))
            facility = acl.linked(acl.FACILITY, self.facility, lock=True)
            require(synthetic_facility(facility), _("Select a synthetic facility with a SIM- license."))


class Ledger(Scoped):
    def before_validate(self):
        if _writing.get() is not self or (self.doctype == acl.ATTEMPT and not self.is_new()):
            acl.deny(self.doctype, "Write")
        super().before_validate()


def persist(doc):
    # The service has already authorized and locked the requested facility.
    # A request-supplied document flag cannot grant this capability.
    token = _writing.set(doc)
    try:
        doc.save(ignore_permissions=True)
    finally:
        _writing.reset(token)
