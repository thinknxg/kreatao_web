import frappe
from frappe import _
from frappe.utils import cint, get_url_to_form, now_datetime, split_emails, validate_email_address

from kreatao_web.services.context import template_context

ACK_PER_HOUR = 3

SALES_BODY = """
<p>{{ _("A new enquiry has been received.") }}</p>
<table cellpadding="6">
{% for label, value in rows %}<tr><td valign="top"><b>{{ label }}</b></td><td>{{ value }}</td></tr>
{% endfor %}</table>
<p><a href="{{ link }}">{{ _("Open the enquiry") }}</a></p>
"""

# The acknowledgement goes to whatever address a visitor typed, so it must not repeat
# their free text: that would let anyone use the form to mail content to strangers.
ACK_BODY = """
<p>{{ _("Hello") }},</p>
<p>{{ _("Thank you for contacting us. We have received your enquiry and will be in touch.") }}</p>
<p>{{ _("Reference") }}: {{ enquiry_id }}</p>
"""


def get_form(enquiry):
	if enquiry.form_id and frappe.db.exists("Lead Form", enquiry.form_id):
		return frappe.get_cached_doc("Lead Form", enquiry.form_id)
	return None


def sales_recipients(enquiry, config):
	form = get_form(enquiry)
	raw = (form.sales_email if form else None) or config.sales_email or ""
	found = [validate_email_address(e) for e in split_emails(raw.replace(";", ","))]
	return [e for e in found if e]


def _render_template(name, context):
	template = frappe.get_cached_doc("Email Template", name)
	rendered = template.get_formatted_email(dict(context))
	return rendered["subject"], rendered["message"]


def _sales_content(enquiry, config):
	context = template_context(enquiry)
	form = get_form(enquiry)
	template = (form.email_template if form else None) or config.sales_email_template
	if template:
		return _render_template(template, context)

	labels = [
		(_("Enquiry ID"), "name"),
		(_("Name"), "full_name"),
		(_("Email"), "email"),
		(_("Mobile"), "mobile_number"),
		(_("Company"), "company"),
		(_("Subject"), "subject"),
		(_("Message"), "message"),
		(_("Lead Form"), "form_name"),
		(_("Website"), "website"),
		(_("Source"), "source"),
		(_("Source URL"), "source_url"),
	]
	rows = [(label, context[key]) for label, key in labels if context[key]]
	rows += [(a["label"], a["value"]) for a in context["answers"]]
	body = frappe.render_template(
		SALES_BODY, {"rows": rows, "link": get_url_to_form(enquiry.doctype, enquiry.name), "_": _}
	)
	return _("New enquiry {0} from {1}").format(enquiry.name, context["full_name"]), body


def _queue(enquiry, recipients, subject, message, reply_to=None):
	frappe.sendmail(
		recipients=recipients,
		subject=subject,
		message=message,
		reply_to=reply_to,
		reference_doctype=enquiry.doctype,
		reference_name=enquiry.name,
	)


def send_sales_notification(enquiry, config, force=False):
	"""Queue the sales email. Returns the recipients, or raises."""
	if cint(enquiry.email_sent) and not force:
		frappe.throw(_("This enquiry has already been emailed to sales."))
	recipients = sales_recipients(enquiry, config)
	if not recipients:
		frappe.throw(_("Set a Sales Email in Lead Management Settings or on the Lead Form."))
	subject, message = _sales_content(enquiry, config)
	_queue(enquiry, recipients, subject, message, reply_to=enquiry.email or None)
	enquiry.db_set({"email_sent": 1, "email_sent_on": now_datetime()})
	enquiry.add_comment("Info", _("Sales email queued for {0}").format(", ".join(recipients)))
	return recipients


def send_acknowledgement(enquiry, config, force=False):
	if not enquiry.email:
		frappe.throw(_("The enquiry has no email address."))
	if cint(enquiry.acknowledgement_sent) and not force:
		frappe.throw(_("The customer has already been sent an acknowledgement."))
	key = frappe.cache.make_key(f"kreatao_ack:{enquiry.email.lower()}")
	frappe.cache.set(key, 0, ex=3600, nx=True)
	if frappe.cache.incrby(key, 1) > ACK_PER_HOUR:
		frappe.throw(_("Too many acknowledgements have been sent to this address in the last hour."))

	context = template_context(enquiry)
	form = get_form(enquiry)
	template = (
		form.acknowledgement_email_template if form else None
	) or config.acknowledgement_email_template
	if template:
		subject, message = _render_template(template, context)
	else:
		subject = _("We received your enquiry ({0})").format(enquiry.name)
		message = frappe.render_template(ACK_BODY, {**context, "_": _})
	_queue(enquiry, [enquiry.email], subject, message)
	enquiry.db_set("acknowledgement_sent", 1)
	enquiry.add_comment("Info", _("Acknowledgement queued for {0}").format(enquiry.email))


def attempt(enquiry, label, func, *args):
	"""Run an automatic email step without ever losing the enquiry."""
	save_point = "kreatao_email"
	messages = len(frappe.local.message_log)
	frappe.db.savepoint(save_point)
	try:
		func(enquiry, *args)
	except Exception:
		frappe.db.rollback(save_point=save_point)
		del frappe.local.message_log[messages:]
		frappe.log_error(f"{label} failed for {enquiry.name}", frappe.get_traceback())
		enquiry.add_comment("Info", _("{0} could not be queued. See the Error Log.").format(label))


def delivery_log(enquiry):
	return frappe.get_all(
		"Email Queue",
		filters={"reference_doctype": enquiry.doctype, "reference_name": enquiry.name},
		fields=["name", "status", "creation", "error"],
		order_by="creation desc",
		limit=10,
	)
