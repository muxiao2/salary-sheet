from dataclasses import dataclass, field
from decimal import Decimal
from typing import List

from salary_sheet_app.calculator import money, parse_decimal


@dataclass
class MortgageMonthLine:
    """单月房贷还款明细。"""

    month_index: int
    payment: Decimal
    principal: Decimal
    interest: Decimal
    remaining_principal: Decimal


@dataclass
class MortgageCalculationResult:
    """房贷计算结果。"""

    loan_amount: Decimal
    annual_rate: Decimal
    years: int
    repayment_method: str
    first_month_payment: Decimal
    last_month_payment: Decimal
    total_payment: Decimal
    total_interest: Decimal
    schedule: List[MortgageMonthLine] = field(default_factory=list)


EQUAL_INSTALLMENT = "等额本息"
EQUAL_PRINCIPAL = "等额本金"


def monthly_rate_from_annual(annual_rate_percent: Decimal) -> Decimal:
    """将年利率百分比转换为月利率。"""

    return annual_rate_percent / Decimal("100") / Decimal("12")


def calculate_mortgage(loan_amount: Decimal, annual_rate_percent: Decimal, years: int, repayment_method: str) -> MortgageCalculationResult:
    """计算房贷还款结果，支持等额本息和等额本金。"""

    if loan_amount <= 0:
        raise ValueError("贷款金额必须大于 0。")
    if annual_rate_percent < 0:
        raise ValueError("年利率不能小于 0。")
    if years <= 0:
        raise ValueError("贷款年限必须大于 0。")
    months = years * 12
    monthly_rate = monthly_rate_from_annual(annual_rate_percent)
    schedule: List[MortgageMonthLine] = []
    remaining = money(loan_amount)

    if repayment_method == EQUAL_INSTALLMENT:
        if monthly_rate == 0:
            fixed_payment = money(loan_amount / Decimal(months))
        else:
            factor = (Decimal("1") + monthly_rate) ** months
            fixed_payment = money(loan_amount * monthly_rate * factor / (factor - Decimal("1")))
        for month_index in range(1, months + 1):
            interest = money(remaining * monthly_rate)
            principal = money(fixed_payment - interest)
            if month_index == months:
                principal = remaining
                payment = money(principal + interest)
            else:
                payment = fixed_payment
            remaining = money(remaining - principal)
            schedule.append(MortgageMonthLine(month_index, payment, principal, interest, remaining))
    elif repayment_method == EQUAL_PRINCIPAL:
        monthly_principal = money(loan_amount / Decimal(months))
        for month_index in range(1, months + 1):
            interest = money(remaining * monthly_rate)
            principal = remaining if month_index == months else monthly_principal
            payment = money(principal + interest)
            remaining = money(remaining - principal)
            schedule.append(MortgageMonthLine(month_index, payment, principal, interest, remaining))
    else:
        raise ValueError("还款方式必须为等额本息或等额本金。")

    total_payment = money(sum((line.payment for line in schedule), Decimal("0.00")))
    total_interest = money(sum((line.interest for line in schedule), Decimal("0.00")))
    return MortgageCalculationResult(
        loan_amount=money(loan_amount),
        annual_rate=annual_rate_percent,
        years=years,
        repayment_method=repayment_method,
        first_month_payment=schedule[0].payment,
        last_month_payment=schedule[-1].payment,
        total_payment=total_payment,
        total_interest=total_interest,
        schedule=schedule,
    )


def build_mortgage_report(result: MortgageCalculationResult, max_months: int = 24) -> str:
    """生成房贷中文计算报告。"""

    lines = [
        "房贷计算报告",
        "=" * 60,
        f"贷款金额：{result.loan_amount:.2f} 元",
        f"贷款年限：{result.years} 年（共 {result.years * 12} 期）",
        f"年利率：{result.annual_rate:.4f}%",
        f"还款方式：{result.repayment_method}",
        f"首月月供：{result.first_month_payment:.2f} 元",
        f"末月月供：{result.last_month_payment:.2f} 元",
        f"还款总额：{result.total_payment:.2f} 元",
        f"利息总额：{result.total_interest:.2f} 元",
        "",
        f"前 {min(max_months, len(result.schedule))} 期还款明细",
        "期数 | 月供 | 本金 | 利息 | 剩余本金",
        "-" * 60,
    ]
    for line in result.schedule[:max_months]:
        lines.append(
            f"{line.month_index} | {line.payment:.2f} | {line.principal:.2f} | {line.interest:.2f} | {line.remaining_principal:.2f}"
        )
    if len(result.schedule) > max_months:
        lines.append("后续期数已省略，可按相同规则继续计算。")
    return "\n".join(lines)


def parse_mortgage_years(value: object) -> int:
    """解析贷款年限。"""

    years = int(parse_decimal(value))
    if years <= 0:
        raise ValueError("贷款年限必须大于 0。")
    return years
