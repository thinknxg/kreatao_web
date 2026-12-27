import frappe
from frappe import _

from kreatao_web.services.context import answers


def _lock(key):
	"""Serialise Lead creation for one person until this transaction ends. Re-entrant."""
	held = frappe.flags.setdefault("kreatao_lead_locks", set())
	if key in held:
		return
	lock = frappe.cache.lock(frappe.cache.make_key(f"kreatao_lead:{key}"), timeout=60, blocking_timeout=15)
	if not lock.acquire():
		frappe.throw(_("A Lead for this contact is already being created. Please try again."))
	held.add(key)

	def release():
		if key in held:
			held.discard(key)
			lock.release()

	frappe.db.after_commit.add(release)
	frappe.db.after_rollback.add(release)


def find_existing_lead(enquiry):
	if enquiry.email:
		name = frappe.db.get_value("Lead", {"email_id": enquiry.email}, "name", for_update=True)
		if name:
			return name
	if not enquiry.mobile_number:
		return None
	filters = {"mobile_no": enquiry.mobile_number}
	if enquiry.email:
		# A shared switchboard number must not attach one person's enquiry to a colleague's Lead.
		filters["email_id"] = ("is", "not set")
	# Not locked: mobile_no is unindexed, so a locking read would block the whole Lead table.
	return frappe.db.get_value("Lead", filters, "name")


def _utm_source(enquiry, config):
	"""Only ever use a UTM Source that exists: public input must not create master data."""
	for candidate in (enquiry.source, config.default_lead_source, "Website"):
		if candidate and frappe.db.exists("UTM Source", candidate):
			return candidate
	return None


def _summary(enquiry):
	lines = [_("From enquiry {0}").format(enquiry.name)]
	for label, value in (
		(_("Subject"), enquiry.subject),
		(_("Topic"), enquiry.topic),
		(_("Message"), enquiry.message),
		(_("Source"), enquiry.source),
		(_("Source URL"), enquiry.source_url),
		(_("Campaign"), enquiry.campaign),
	):
		if value:
			lines.append(f"{label}: {value}")
	lines += [f"{a.get('label')}: {a.get('value')}" for a in answers(enquiry)]
	return "<br>".join(frappe.utils.escape_html(line).replace("\n", "<br>") for line in lines)


def create_lead(enquiry, config):
	"""Create (or reuse) the Lead for an enquiry. Safe to call repeatedly.

	Returns (lead name, created).
	"""
	_lock((enquiry.email or enquiry.mobile_number or enquiry.name).lower())
	current = frappe.db.get_value("Contact Enquiry", enquiry.name, "lead", for_update=True)
	if current:
		enquiry.lead = current
		return current, False

	lead_name, created = find_existing_lead(enquiry), False
	if not lead_name:
		first_name, _sep, last_name = (enquiry.full_name or "").strip().partition(" ")
		owner = enquiry.assigned_to or config.default_lead_owner
		lead = frappe.get_doc(
			{
				"doctype": "Lead",
				"first_name": first_name,
				"last_name": last_name,
				"email_id": enquiry.email,
				"mobile_no": enquiry.mobile_number,
				"company_name": enquiry.company,
				"utm_source": _utm_source(enquiry, config),
			}
		)
		if enquiry.campaign and frappe.db.exists("UTM Campaign", enquiry.campaign):
			lead.utm_campaign = enquiry.campaign
		if owner and owner != enquiry.email:
			lead.lead_owner = owner
		lead.insert(ignore_permissions=True)
		lead_name, created = lead.name, True

	frappe.get_doc("Lead", lead_name).add_comment("Comment", _summary(enquiry))
	enquiry.db_set("lead", lead_name)
	enquiry.add_comment(
		"Info",
		(_("Lead {0} created") if created else _("Linked to existing Lead {0}")).format(lead_name),
	)
	return lead_name, created


def mark_converted(customer, method=None):
	"""Customer created from a Lead: its enquiries have converted."""
	if not customer.get("lead_name"):
		return
	for name in frappe.get_all(
		"Contact Enquiry",
		filters={"lead": customer.lead_name, "status": ("not in", ("Converted", "Spam"))},
		pluck="name",
	):
		doc = frappe.get_doc("Contact Enquiry", name)
		doc.db_set("status", "Converted")
		doc.add_comment("Info", _("Converted: Customer {0} created").format(customer.name))
