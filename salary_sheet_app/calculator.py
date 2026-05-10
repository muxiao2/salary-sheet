from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Tuple

from salary_sheet_app.models import CalculationLine, EmployeeSalaryInput, SalaryCalculationResult

MONEY_QUANT = Decimal("0.01")
MONTHLY_BASIC_DEDUCTION = Decimal("5000")

INDIVIDUAL_INCOME_TAX_BRACKETS: List[Tuple[Decimal, Decimal, Decimal]] = [
    (Decimal("36000"), Decimal("0.03"), Decimal("0")),
    (Decimal("144000"), Decimal("0.10"), Decimal("2520")),
    (Decimal("300000"), Decimal("0.20"), Decimal("16920")),
    (Decimal("420000"), Decimal("0.25"), Decimal("31920")),
    (Decimal("660000"), Decimal("0.30"), Decimal("52920")),
    (Decimal("960000"), Decimal("0.35"), Decimal("85920")),
    (Decimal("999999999"), Decimal("0.45"), Decimal("181920")),
]

SOCIAL_SECURITY_RULES: Dict[str, Decimal] = {
    "养老保险个人缴纳": Decimal("0.08"),
    "医疗保险个人缴纳": Decimal("0.02"),
    "失业保险个人缴纳": Decimal("0.005"),
}

HOUSING_FUND_RATE = Decimal("0.12")


def money(value: Decimal) -> Decimal:
    """将金额统一保留两位小数。"""

    return value.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def parse_decimal(value: object) -> Decimal:
    """将界面或 CSV 中的金额文本转换为 Decimal。"""

    text = str(value or "").strip().replace(",", "")
    if not text:
        return Decimal("0")
    return Decimal(text)


def safe_percentage(part: Decimal, total: Decimal) -> Decimal:
    if total == 0:
        return Decimal("0.00")
    return money(part / total * Decimal("100"))


def get_tax_bracket(accumulated_taxable_income: Decimal) -> Tuple[Decimal, Decimal]:
    taxable = max(accumulated_taxable_income, Decimal("0"))
    for upper_limit, rate, quick_deduction in INDIVIDUAL_INCOME_TAX_BRACKETS:
        if taxable <= upper_limit:
            return rate, quick_deduction
    return Decimal("0.45"), Decimal("181920")


def calculate_salary(data: EmployeeSalaryInput) -> SalaryCalculationResult:
    """根据员工工资输入数据生成完整工资条计算结果。"""

    lines: List[CalculationLine] = []

    monthly_base_salary = money(data.annual_base_salary / Decimal("12"))
    lines.append(CalculationLine(
        "月基本工资",
        monthly_base_salary,
        "基本年薪 ÷ 12",
        "将员工基本年薪按 12 个月平均分摊，作为当月基本工资。",
    ))

    gross_income = money(monthly_base_salary + data.monthly_allowance + data.monthly_bonus + data.other_income)
    lines.append(CalculationLine(
        "应发合计",
        gross_income,
        "月基本工资 + 补贴 + 奖金 + 其他收入",
        "汇总当月所有税前收入项目。",
    ))

    pension = money(data.pension_base * SOCIAL_SECURITY_RULES["养老保险个人缴纳"])
    medical = money(data.medical_base * SOCIAL_SECURITY_RULES["医疗保险个人缴纳"])
    unemployment = money(data.unemployment_base * SOCIAL_SECURITY_RULES["失业保险个人缴纳"])
    social_security_total = money(pension + medical + unemployment)
    lines.append(CalculationLine(
        "养老保险个人缴纳",
        pension,
        "养老保险缴费基数 × 8%",
        "个人养老保险通常按缴费基数的 8% 计算，实际上下限以当地政策为准。",
    ))
    lines.append(CalculationLine(
        "医疗保险个人缴纳",
        medical,
        "医疗保险缴费基数 × 2%",
        "个人医疗保险通常按缴费基数的 2% 计算，实际规则以当地政策为准。",
    ))
    lines.append(CalculationLine(
        "失业保险个人缴纳",
        unemployment,
        "失业保险缴费基数 × 0.5%",
        "个人失业保险按示例规则 0.5% 计算，可按地区政策调整。",
    ))

    housing_fund = money(data.housing_fund_base * HOUSING_FUND_RATE)
    lines.append(CalculationLine(
        "住房公积金个人缴纳",
        housing_fund,
        "住房公积金缴费基数 × 12%",
        "住房公积金个人缴纳比例按示例规则 12% 计算，可按公司或地区政策调整。",
    ))

    total_deduction = money(
        social_security_total
        + housing_fund
        + data.attendance_deduction
        + data.other_deduction
    )
    lines.append(CalculationLine(
        "当月扣款合计",
        total_deduction,
        "五险个人缴纳 + 住房公积金 + 考勤扣款 + 其他扣款",
        "汇总工资发放前需要从应发工资中扣除的项目。",
    ))

    taxable_income_current = money(
        gross_income
        - social_security_total
        - housing_fund
        - MONTHLY_BASIC_DEDUCTION
        - data.special_additional_deduction
    )
    lines.append(CalculationLine(
        "当月预扣预缴应纳税所得额",
        taxable_income_current,
        "应发合计 - 五险个人缴纳 - 住房公积金 - 5000 元基本减除费用 - 当月专项附加扣除",
        "专项附加扣除按当月录入金额参与累计预扣预缴计算。",
    ))

    accumulated_taxable_income = money(
        data.accumulated_income_before_month
        + gross_income
        - data.accumulated_deduction_before_month
        - MONTHLY_BASIC_DEDUCTION
        - social_security_total
        - housing_fund
        - data.special_additional_deduction
    )
    lines.append(CalculationLine(
        "累计预扣预缴应纳税所得额",
        accumulated_taxable_income,
        "本月前累计收入 + 当月应发合计 - 本月前累计扣除 - 当月基本减除费用 - 当月五险一金 - 当月专项附加扣除",
        "适用于居民个人工资薪金所得累计预扣法。若按全年连续月份计算，可在导入数据中维护本月前累计收入、扣除和已缴税额。",
    ))

    rate, quick_deduction = get_tax_bracket(accumulated_taxable_income)
    accumulated_tax_should_pay = money(max(accumulated_taxable_income, Decimal("0")) * rate - quick_deduction)
    accumulated_tax_should_pay = max(accumulated_tax_should_pay, Decimal("0.00"))
    current_month_tax = money(accumulated_tax_should_pay - data.accumulated_tax_paid_before_month)
    current_month_tax = max(current_month_tax, Decimal("0.00"))
    lines.append(CalculationLine(
        "本月个人所得税",
        current_month_tax,
        f"累计应纳税所得额 × {rate * Decimal('100')}% - 速算扣除数 {quick_deduction} - 本月前累计已缴税额",
        "根据国家个人所得税累计预扣预缴税率表计算，负数按 0 处理。",
    ))

    net_salary = money(gross_income - total_deduction - current_month_tax)
    lines.append(CalculationLine(
        "实发合计",
        net_salary,
        "应发合计 - 当月扣款合计 - 本月个人所得税",
        "员工本月最终实际发放金额。",
    ))

    item_percentages = {
        "月基本工资占应发比例": safe_percentage(monthly_base_salary, gross_income),
        "补贴占应发比例": safe_percentage(data.monthly_allowance, gross_income),
        "奖金占应发比例": safe_percentage(data.monthly_bonus, gross_income),
        "五险个人缴纳占应发比例": safe_percentage(social_security_total, gross_income),
        "公积金占应发比例": safe_percentage(housing_fund, gross_income),
        "个税占应发比例": safe_percentage(current_month_tax, gross_income),
        "实发占应发比例": safe_percentage(net_salary, gross_income),
    }

    return SalaryCalculationResult(
        source=data,
        monthly_base_salary=monthly_base_salary,
        gross_income=gross_income,
        social_security_total=social_security_total,
        housing_fund=housing_fund,
        total_deduction=total_deduction,
        taxable_income_current=taxable_income_current,
        accumulated_taxable_income=accumulated_taxable_income,
        accumulated_tax_should_pay=accumulated_tax_should_pay,
        current_month_tax=current_month_tax,
        net_salary=net_salary,
        item_percentages=item_percentages,
        lines=lines,
    )


def tax_table_text() -> str:
    rows = [
        "国家个人所得税累计预扣预缴税率表（工资薪金所得）",
        "级数 | 累计预扣预缴应纳税所得额 | 预扣率 | 速算扣除数",
        "1 | 不超过 36,000 元 | 3% | 0",
        "2 | 超过 36,000 元至 144,000 元 | 10% | 2,520",
        "3 | 超过 144,000 元至 300,000 元 | 20% | 16,920",
        "4 | 超过 300,000 元至 420,000 元 | 25% | 31,920",
        "5 | 超过 420,000 元至 660,000 元 | 30% | 52,920",
        "6 | 超过 660,000 元至 960,000 元 | 35% | 85,920",
        "7 | 超过 960,000 元 | 45% | 181,920",
        "",
        "五险一金个人缴纳示例规则：养老保险 8%，医疗保险 2%，失业保险 0.5%，住房公积金 12%。",
        "专项附加扣除逻辑：当月专项附加扣除从当月预扣预缴应纳税所得额中扣减；累计计算时，本工具使用导入的本月前累计扣除加当月扣除参与计算。",
    ]
    return "\n".join(rows)
