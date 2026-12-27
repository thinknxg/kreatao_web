"""Public endpoints used by embedded Lead Forms. These are the only guest-facing operations."""

import json
from urllib.parse import urlsplit

import frappe
from frappe import _
from frappe.utils import cint

from kreatao_web.services import forms, settings, spam, whatsapp


def _allow_origin(form):
	"""Permit the calling website, subject to the form's Allowed Domains. Returns False if refused."""
	origin = frappe.get_request_header("Origin") if getattr(frappe.local, "request", None) else None
	if not origin:
		return True
	host = (urlsplit(origin).hostname or "").lower()
	own = (frappe.local.request.host or "").split(":")[0].lower()
	allowed = [
		(urlsplit(d).hostname if "//" in d else d.split("/")[0].split(":")[0]).lower()
		for d in (line.strip() for line in (form.allowed_domains or "").split("\n"))
		if d
	]
	if host != own and allowed and host not in allowed:
		return False
	frappe.local.allow_cors = [origin]
	return True


def _fail(status, message, **extra):
	frappe.local.response.http_status_code = status
	return {"ok": False, "message": message, **extra}


def _published_form(form_id):
	"""Return (form, None) or (None, error response)."""
	form_id = str(form_id or "")[:140]
	if not form_id or not frappe.db.exists("Lead Form", {"name": form_id, "active": 1}):
		return None, _fail(404, _("This form is not available."))
	form = frappe.get_cached_doc("Lead Form", form_id)
	if not _allow_origin(form):
		return None, _fail(403, _("This form cannot be used on this website."))
	if frappe.session.user == "Guest" and not form.allow_guest_submission:
		return None, _fail(403, _("Please sign in to use this form."))
	return form, None


@frappe.whitelist(allow_guest=True, methods=["GET"])
def get_form(form_id=None):
	"""Public configuration of a published form, with a one-time submission token."""
	form, error = _published_form(form_id)
	if error:
		return error
	return {"ok": True, **forms.public_config(form), "token": spam.make_token(form.name)}


@frappe.whitelist(allow_guest=True, methods=["POST"])
def submit(
	form_id=None,
	values=None,
	token=None,
	website_confirm=None,
	source_url=None,
	source=None,
	utm_source=None,
	utm_medium=None,
	utm_campaign=None,
):
	"""Validate a submission against the saved form and store it as a Contact Enquiry."""
	form, error = _published_form(form_id)
	if error:
		return error

	config = settings.get_settings()
	try:
		spam.check_rate_limit(f"lead_form:{form.name}", config)
	except frappe.RateLimitExceededError as exc:
		frappe.clear_last_message()
		return _fail(429, str(exc))

	try:
		data = frappe.parse_json(values) if isinstance(values, str) else (values or {})
	except ValueError:
		data = None
	if not isinstance(data, dict) or any(isinstance(v, dict | list) for v in data.values()):
		return _fail(400, _("The submission could not be read."))

	success = {
		"ok": True,
		"message": form.success_message or config.success_message,
		"redirect_url": form.redirect_url or None,
		"whatsapp_url": None,
	}

	protected = cint(form.spam_protection) and config.enable_spam_protection
	# Honeypot: people never see this input. Say nothing that helps a bot.
	if protected and website_confirm:
		return success

	checked = spam.read_token(token, form.name) if token else None
	if protected and not checked:
		return _fail(417, _("This form has expired. Please send it again."), code="expired_token")
	nonce = checked[1] if checked else None

	core, extra, errors = forms.validate_submission(form, data)
	if errors:
		return _fail(417, _("Please correct the highlighted fields."), errors=errors)

	source = forms.clean_text(utm_source or source or form.source_label or "Website")
	enquiry = frappe.get_doc(
		{
			"doctype": "Contact Enquiry",
			**core,
			"form_data": json.dumps(extra, ensure_ascii=False) if extra else None,
			"form_id": form.name,
			"source": source,
			"medium": forms.clean_text(utm_medium),
			"campaign": forms.clean_text(utm_campaign),
			"source_url": forms.clean_url(source_url),
			"assigned_to": form.assigned_to,
			"submission_key": nonce,
		}
	)
	enquiry.flags.from_public_form = True

	if (nonce and frappe.db.exists("Contact Enquiry", {"submission_key": nonce})) or spam.is_duplicate(
		form.name, enquiry, config
	):
		return success

	if protected and checked[0] < cint(config.min_fill_seconds):
		enquiry.status = "Spam"
	elif cint(form.spam_protection) and spam.has_too_many_links({**core, "extra": str(extra)}, config):
		enquiry.status = "Spam"

	if config.capture_ip_address:
		enquiry.ip_address = getattr(frappe.local, "request_ip", None)
	if config.capture_user_agent and getattr(frappe.local, "request", None):
		enquiry.user_agent = forms.clean_text(frappe.get_request_header("User-Agent"), 500)

	frappe.db.savepoint("kreatao_submit")
	try:
		enquiry.insert(ignore_permissions=True)
	except frappe.UniqueValidationError:
		# The same token arrived twice at once; the first request stored it.
		frappe.db.rollback(save_point="kreatao_submit")
		frappe.clear_last_message()
		return success
	except frappe.ValidationError as exc:
		frappe.db.rollback(save_point="kreatao_submit")
		frappe.clear_last_message()
		return _fail(417, frappe.utils.strip_html(str(exc)))

	if enquiry.status != "Spam" and form.enable_whatsapp:
		success["whatsapp_url"] = whatsapp.visitor_url(form, enquiry, config)
	return success
