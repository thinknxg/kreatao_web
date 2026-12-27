### Kreatao

Kreatao

### Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch version-16
bench install-app kreatao_web
```

## Lead management

Contact enquiries, a visual Lead Form designer, embeddable forms and ERPNext Lead creation.
Requires ERPNext 16.

### Install or upgrade

```bash
# new site
bench get-app https://github.com/thinknxg/kreatao_web --branch version-16
bench --site SITE install-app erpnext
bench --site SITE install-app kreatao_web

# existing site
bench --site SITE backup
bench --site SITE migrate
bench build --app kreatao_web
bench restart
```

### First-time setup

1. Configure a default outgoing **Email Account** and make sure the scheduler and workers are running.
2. Open **Lead Management Settings**: sales recipients, business WhatsApp number (with country code),
   default country code, default Lead source and owner, spam and rate limits, privacy options.
3. Open **Lead Form Designer** (`/desk/lead-form-designer`), create a form, then Publish.

Desk entry points are under the **Lead Management** workspace: dashboard, enquiries, forms,
designer, conversion report and settings.

### Lead Form Designer

Drag (or click) elements from the left panel onto the canvas and drag the handle to reorder. Fields can
be moved, duplicated and removed from their toolbar. The right panel edits the selected **Field**, the
**Form** (messages, recipients, automation, access) and the **Design** (colours, input style, width,
spacing, font). Preview uses the same renderer as the published form.

These field names are stored in the matching Contact Enquiry field: `full_name`, `email`,
`mobile_number`, `company`, `subject`, `message`. All other answers are listed under
"Additional Answers". A published form needs a visible, required `full_name` and `mobile_number`.

### Embedding

Any website:

```html
<div id="kreatao-lead-form"></div>
<script src="https://your-domain.com/assets/kreatao_web/js/lead-form-embed.js" data-form-id="contact-us"></script>
```

For several forms on one page, add `data-target="#selector"` to each script tag.

On this Frappe site:

| Where | Use |
| --- | --- |
| Web Page (HTML), Web Form introduction | `<div data-kreatao-form="contact-us"></div>` |
| Jinja template | `{{ lead_form("contact-us") }}` |
| Direct link | `/lead-form/contact-us` |

The form is drawn in a Shadow DOM, so host page styles do not leak in. Campaign parameters in the page
address (`utm_source`, `utm_medium`, `utm_campaign`, `source`) are recorded on the enquiry. A `kreatao:submitted`
DOM event fires after a successful submission. A host site with a Content Security Policy must allow this
site in `script-src` and `connect-src`, and allow inline styles.

Set **Allowed Domains** on a form to limit which websites' browsers may use it.

### Public API

`GET /api/method/kreatao_web.api.lead_forms.get_form?form_id=contact-us` returns the public
configuration and a one-time `token`.

`POST /api/method/kreatao_web.api.lead_forms.submit` with form-encoded fields:

| Field | Meaning |
| --- | --- |
| `form_id` | Lead Form ID |
| `token` | From `get_form`; valid 24 hours, one enquiry per token |
| `values` | JSON object of field name to value |
| `website_confirm` | Honeypot; leave empty |
| `source_url`, `source`, `utm_source`, `utm_medium`, `utm_campaign` | Optional |

The reply is in `message`: `{"ok": true, "message", "redirect_url", "whatsapp_url"}` or
`{"ok": false, "message", "errors"}` with status 400, 403, 404, 417 or 429. With spam protection on,
a submission made sooner than the minimum fill time after `get_form` is stored as Spam.

`POST /api/method/kreatao_web.api.submit_contact_form` (the original website endpoint) still works and
now also accepts `mobile_number` and `subject`. It accepts POST only.

### What happens on submission

1. The form, origin, rate limit, honeypot, token and every field are checked.
2. A Contact Enquiry is stored. Repeats (same token, or same content inside the duplicate window) are ignored.
3. A Lead is created, or an existing one reused (matched by email; by mobile only when no email is in play).
4. Sales notification and, if enabled, customer acknowledgement are added to the email queue.
5. The visitor sees the success message and, if enabled, a WhatsApp link.

A failure in step 3 or 4 is written to the Error Log and the enquiry timeline; the enquiry is kept.
When a Customer is created from the Lead, the enquiry status becomes **Converted**.
Conversion rate is converted enquiries divided by all enquiries excluding Spam.

### Where an enquiry came from

Each enquiry records the **Lead Form** and the **Source URL**. **Website** is the domain of that address
without `www.`, and can be filtered in the list, dashboard and conversion report. The default sales email
shows the form name and website. Enquiries from the original `submit_contact_form` endpoint have neither.
The address is reported by the visitor's browser, so treat it as information, not proof.

### Email and WhatsApp

Emails use Frappe's Email Queue. "Email Sent" means **queued**; the delivery status of each queued mail
is shown on the enquiry. Email Templates can use `full_name`, `email`, `mobile_number`, `subject`,
`message`, `company`, `source`, `source_url`, `website`, `form_name`, `enquiry_id` and `answers`. The built-in acknowledgement
does not repeat what the visitor typed, and is limited to three per address per hour; keep that in mind
when writing your own template, because anyone can type someone else's address into a public form.

WhatsApp uses click-to-chat (`https://wa.me/<number>?text=...`). It opens a chat from whichever account
is signed in on that device. It does not send anything by itself and delivery cannot be tracked.

### Roles

| Role | Access |
| --- | --- |
| System Manager | Everything |
| Sales Manager | Enquiries, forms, designer, settings |
| Sales User | Read, create and update enquiries; read forms |
| Website Manager | Forms and designer |

Creating a Lead by hand also needs ERPNext permission to create Leads.

### Known limitations

- No CAPTCHA, file upload fields, multi-step or conditional fields.
- Rate limits are per IP address. Behind a proxy, it must pass the real client address.
- The embed script's own messages (loading, network error, client-side validation) are in English.
- Link a form's text to your own privacy notice where consent is required.

### Tests

```bash
bench --site TEST_SITE set-config allow_tests true
bench --site TEST_SITE run-tests --app kreatao_web
```

### Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/kreatao_web
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade

### License

mit
