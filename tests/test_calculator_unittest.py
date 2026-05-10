import unittest
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from salary_sheet_app.calculator import calculate_salary, get_tax_bracket, parse_decimal
from salary_sheet_app.io_service import read_salary_csv
from salary_sheet_app.mortgage_calculator import EQUAL_INSTALLMENT, EQUAL_PRINCIPAL, calculate_mortgage
from salary_sheet_app.models import EmployeeSalaryInput
from salary_sheet_app.salary_detail_validator import SAMPLE_DETAIL_TEXT, parse_salary_detail_text, validate_salary_details


class CalculatorTestCase(unittest.TestCase):
    def test_parse_decimal_empty_returns_zero(self):
        self.assertEqual(parse_decimal(""), Decimal("0"))
        self.assertEqual(parse_decimal(None), Decimal("0"))

    def test_tax_bracket_first_level(self):
        rate, quick_deduction = get_tax_bracket(Decimal("30000"))
        self.assertEqual(rate, Decimal("0.03"))
        self.assertEqual(quick_deduction, Decimal("0"))

    def test_salary_calculation_sample(self):
        data = EmployeeSalaryInput(
            employee_id="EMP001",
            employee_name="示例员工",
            department="示例部门",
            salary_month="2026-01",
            annual_base_salary=Decimal("120000"),
        )
        result = calculate_salary(data)
        self.assertEqual(result.monthly_base_salary, Decimal("10000.00"))
        self.assertEqual(result.gross_income, Decimal("10000.00"))
        self.assertEqual(result.social_security_total, Decimal("0.00"))
        self.assertEqual(result.housing_fund, Decimal("0.00"))
        self.assertGreater(result.net_salary, Decimal("0"))
        self.assertIn("实发占应发比例", result.item_percentages)

    def test_read_gbk_csv(self):
        csv_content = (
            "员工编号,员工姓名,部门,工资月份,基本年薪,月补贴,月奖金,其他收入,考勤扣款,其他扣款,"
            "养老缴费基数,医疗缴费基数,失业缴费基数,公积金缴费基数,当月专项附加扣除,"
            "本月前累计收入,本月前累计扣除,本月前累计已缴个税\n"
            "EMP001,示例员工,示例部门,2026-01,120000,0,0,0,0,0,0,0,0,0,0,0,0,0\n"
        )
        with TemporaryDirectory() as temp_dir:
            csv_path = Path(temp_dir) / "工资数据_gbk.csv"
            csv_path.write_text(csv_content, encoding="gbk")
            rows = read_salary_csv(str(csv_path))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].employee_name, "示例员工")
        self.assertEqual(rows[0].annual_base_salary, Decimal("120000"))

    def test_parse_salary_detail_text(self):
        months = parse_salary_detail_text(SAMPLE_DETAIL_TEXT)
        self.assertEqual(len(months), 1)
        self.assertEqual(months[0].month_number, 1)
        self.assertEqual(months[0].fields["月工资应发合计"], Decimal("0.00"))

    def test_validate_salary_detail_report(self):
        report = validate_salary_details(SAMPLE_DETAIL_TEXT)
        self.assertEqual(len(report.results), 1)
        first_result = report.results[0]
        self.assertTrue(first_result.lines[0].passed)
        self.assertTrue(first_result.lines[1].passed)
        self.assertTrue(first_result.lines[2].passed)
        self.assertTrue(first_result.lines[3].passed)
        self.assertIn("字段是否参与计税说明", report.text)

    def test_mortgage_equal_installment(self):
        result = calculate_mortgage(Decimal("1000000"), Decimal("3.10"), 30, EQUAL_INSTALLMENT)
        self.assertEqual(len(result.schedule), 360)
        self.assertGreater(result.first_month_payment, Decimal("0"))
        self.assertGreater(result.total_interest, Decimal("0"))

    def test_mortgage_equal_principal(self):
        result = calculate_mortgage(Decimal("1000000"), Decimal("3.10"), 30, EQUAL_PRINCIPAL)
        self.assertEqual(len(result.schedule), 360)
        self.assertGreater(result.first_month_payment, result.last_month_payment)
        self.assertGreater(result.total_payment, Decimal("1000000"))


if __name__ == "__main__":
    unittest.main()
