from decimal import Decimal

from salary_sheet_app.calculator import calculate_salary, get_tax_bracket, parse_decimal
from salary_sheet_app.mortgage_calculator import EQUAL_INSTALLMENT, EQUAL_PRINCIPAL, calculate_mortgage
from salary_sheet_app.models import EmployeeSalaryInput


def test_parse_decimal_empty_returns_zero():
    assert parse_decimal("") == Decimal("0")
    assert parse_decimal(None) == Decimal("0")


def test_tax_bracket_first_level():
    rate, quick_deduction = get_tax_bracket(Decimal("30000"))
    assert rate == Decimal("0.03")
    assert quick_deduction == Decimal("0")


def test_salary_calculation_sample():
    data = EmployeeSalaryInput(
        employee_id="EMP001",
        employee_name="示例员工",
        department="示例部门",
        salary_month="2026-01",
        annual_base_salary=Decimal("120000"),
    )
    result = calculate_salary(data)
    assert result.monthly_base_salary == Decimal("10000.00")
    assert result.gross_income == Decimal("10000.00")
    assert result.social_security_total == Decimal("0.00")
    assert result.housing_fund == Decimal("0.00")
    assert result.net_salary > Decimal("0")
    assert "实发占应发比例" in result.item_percentages


def test_mortgage_equal_installment():
    result = calculate_mortgage(Decimal("1000000"), Decimal("3.10"), 30, EQUAL_INSTALLMENT)
    assert len(result.schedule) == 360
    assert result.first_month_payment > Decimal("0")
    assert result.total_interest > Decimal("0")


def test_mortgage_equal_principal():
    result = calculate_mortgage(Decimal("1000000"), Decimal("3.10"), 30, EQUAL_PRINCIPAL)
    assert len(result.schedule) == 360
    assert result.first_month_payment > result.last_month_payment
    assert result.total_payment > Decimal("1000000")
