from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List


@dataclass
class EmployeeSalaryInput:
    """员工工资原始输入数据。"""

    employee_id: str = ""
    employee_name: str = ""
    department: str = ""
    salary_month: str = ""
    annual_base_salary: Decimal = Decimal("0")
    monthly_allowance: Decimal = Decimal("0")
    monthly_bonus: Decimal = Decimal("0")
    other_income: Decimal = Decimal("0")
    attendance_deduction: Decimal = Decimal("0")
    other_deduction: Decimal = Decimal("0")
    pension_base: Decimal = Decimal("0")
    medical_base: Decimal = Decimal("0")
    unemployment_base: Decimal = Decimal("0")
    housing_fund_base: Decimal = Decimal("0")
    special_additional_deduction: Decimal = Decimal("0")
    accumulated_income_before_month: Decimal = Decimal("0")
    accumulated_deduction_before_month: Decimal = Decimal("0")
    accumulated_tax_paid_before_month: Decimal = Decimal("0")


@dataclass
class CalculationLine:
    """单项计算明细，用于展示金额、公式和解释。"""

    name: str
    amount: Decimal
    formula: str
    explanation: str


@dataclass
class SalaryCalculationResult:
    """工资条完整计算结果。"""

    source: EmployeeSalaryInput
    monthly_base_salary: Decimal
    gross_income: Decimal
    social_security_total: Decimal
    housing_fund: Decimal
    total_deduction: Decimal
    taxable_income_current: Decimal
    accumulated_taxable_income: Decimal
    accumulated_tax_should_pay: Decimal
    current_month_tax: Decimal
    net_salary: Decimal
    item_percentages: Dict[str, Decimal] = field(default_factory=dict)
    lines: List[CalculationLine] = field(default_factory=list)
