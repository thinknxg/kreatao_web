import frappe

@frappe.whitelist(allow_guest=True)
def submit_contact_form(full_name, email, company=None, topic=None, message=None, source=None):
    doc = frappe.get_doc({
        "doctype": "Contact Enquiry",
        "full_name": full_name,
        "email": email,
        "company": company,
        "topic": topic,
        "message": message,
        "source": source
    })
    doc.insert(ignore_permissions=True)
    frappe.db.commit()
    return {"success": True}

def auto_convert_to_lead(doc, method=None):
    if doc.get("lead"):
        return
    lead = None
    if doc.email:
        existing = frappe.db.get_value("Lead", {"email_id": doc.email}, "name")
        if existing:
            lead = frappe.get_doc("Lead", existing)
    if not lead:
        name_parts = (doc.full_name or "").strip().split(" ", 1)
        first_name = name_parts[0] if name_parts else doc.full_name
        last_name = name_parts[1] if len(name_parts) > 1 else ""
        lead = frappe.get_doc({
            "doctype": "Lead",
            "first_name": first_name,
            "last_name": last_name,
            "email_id": doc.email,
            "company_name": doc.company,
            "utm_source": doc.source or "Kreatao.com Website"
        })
        lead.insert(ignore_permissions=True)
    if doc.message:
        lead.add_comment("Comment", f"From website enquiry ({doc.topic}): {doc.message}")
    doc.db_set("lead", lead.name)
    frappe.db.commit()
