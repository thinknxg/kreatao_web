import frappe

from kreatao_web.api.dashboard import get_dashboard, get_enquiries
from kreatao_web.kreatao.report.contact_enquiry_analysis.contact_enquiry_analysis import execute
from kreatao_web.tests.utils import LeadTestCase


class TestDashboard(LeadTestCase):
	def test_totals_rates_and_report(self):
		source = "src-" + frappe.generate_hash(length=6)
		for status in ("New", "Converted", "Spam"):
			self.make_enquiry(source=source, status=status)
		data = get_dashboard({"source": source})
		self.assertEqual(data["totals"]["total"], 3)
		self.assertEqual(data["totals"]["Converted"], 1)
		self.assertEqual(data["totals"]["conversion_rate"], 50)
		self.assertEqual(data["totals"]["leads"], 2)
		self.assertEqual(data["by_source"][0]["total"], 3)
		self.assertEqual(sum(r["total"] for r in data["by_date"]), 3)
		self.assertEqual(get_enquiries({"source": source, "status": "New"})["count"], 1)

		for group in ("Status", "Source", "Lead Form", "Assigned To", "Date"):
			_columns, rows, *_ = execute({"source": source, "group_by": group})
			self.assertEqual(sum(r["total"] for r in rows), 3, group)

	def test_guest_has_no_access(self):
		frappe.set_user("Guest")
		with self.assertRaises(frappe.PermissionError):
			get_dashboard()
