import hashlib
import hmac
import re
import secrets
import time

import frappe
from frappe import _
from frappe.utils import add_to_date, cint, now_datetime
from frappe.utils.password import get_encryption_key

TOKEN_MAX_AGE = 24 * 60 * 60
LINK_PATTERN = re.compile(r"(https?://|www\.)", re.IGNORECASE)


def check_rate_limit(bucket, config):
	"""Per-IP limit on public submissions. Outside a web request there is nothing to limit."""
	limit = cint(config.rate_limit_count)
	ip = getattr(frappe.local, "request_ip", None)
	if not limit or not ip:
		return
	window = cint(config.rate_limit_window) or 3600
	key = frappe.cache.make_key(f"kreatao_rl:{bucket}:{ip}:{window}")
	frappe.cache.set(key, 0, ex=window, nx=True)
	if frappe.cache.incrby(key, 1) > limit:
		frappe.throw(_("Too many requests. Please try again later."), frappe.RateLimitExceededError)


def _sign(payload):
	return hmac.new(get_encryption_key().encode(), payload.encode(), hashlib.sha256).hexdigest()


def make_token(form_id, issued_at=None):
	payload = f"{form_id}|{int(issued_at or time.time())}|{secrets.token_hex(8)}"
	return f"{payload}|{_sign(payload)}"


def read_token(token, form_id):
	"""Return (age_in_seconds, nonce) for a valid token of this form, else None."""
	try:
		token_form, issued, nonce, signature = str(token).split("|")
		age = time.time() - int(issued)
	except ValueError:
		return None
	if token_form != form_id or not hmac.compare_digest(signature, _sign(f"{token_form}|{issued}|{nonce}")):
		return None
	if age > TOKEN_MAX_AGE:
		return None
	return age, nonce


def has_too_many_links(values, config):
	if not config.enable_spam_protection or not cint(config.max_links):
		return False
	text = " ".join(str(v) for k, v in values.items() if k != "source_url" and v)
	return len(LINK_PATTERN.findall(text)) > cint(config.max_links)


def fingerprint(form_id, values):
	parts = [form_id or ""]
	for key in ("email", "mobile_number", "subject", "message", "form_data"):
		parts.append(str(values.get(key) or "").strip().lower())
	return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def is_duplicate(form_id, values, config):
	minutes = cint(config.duplicate_window_minutes)
	if not minutes:
		return False
	return bool(
		frappe.db.exists(
			"Contact Enquiry",
			{
				"fingerprint": fingerprint(form_id, values),
				"creation": (">=", add_to_date(now_datetime(), minutes=-minutes)),
			},
		)
	)
