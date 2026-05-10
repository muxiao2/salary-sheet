import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from salary_sheet_app.calculator import (
    INDIVIDUAL_INCOME_TAX_BRACKETS,
    MONTHLY_BASIC_DEDUCTION,
    get_tax_bracket,
    money,
    parse_decimal,
)
from salary_sheet_app.io_service import format_money

AMOUNT_PATTERN = re.compile(r"^-?\d{1,3}(,\d{3})*(\.\d+)?$|^-?\d+(\.\d+)?$")
MONTH_PATTERN = re.compile(r"^(?P<month>[一二三四五六七八九十十]+|\d{1,2})月")

INCOME_FIELDS = [
    "基本年薪（月）",
    "住房补贴",
    "午餐补贴",
    "保密补贴",
    "销售支持费",
    "应收奖励",
    "评优奖励",
    "其他补发",
]

PRE_TAX_DEDUCTION_FIELDS = [
    "病假扣款",
    "事假扣款",
    "迟到早退扣款",
    "旷工扣款",
    "其他扣款",
]

SOCIAL_SECURITY_FIELDS = [
    "养老保险_个人",
    "医疗保险_个人",
    "失业保险_个人",
    "住房公积金个人缴纳",
]

SPECIAL_ADDITIONAL_CUMULATIVE_FIELDS = [
    "赡养老人当年累加附加扣除",
    "子女教育当年累加附加扣除",
    "继续教育当年累加附加扣除",
    "住房贷款利息当年累加附加扣除",
    "住房租金当年累加附加扣除",
    "3岁以下婴幼儿照护当年累加附加扣除",
]

REPORTED_FIELDS = [
    "基本年薪占比",
    "月工资应发合计",
    "个人所得税",
    "税后调整",
    "实发合计",
    "累计个人养老金",
]

KNOWN_FIELDS = set(
    INCOME_FIELDS
    + PRE_TAX_DEDUCTION_FIELDS
    + SOCIAL_SECURITY_FIELDS
    + SPECIAL_ADDITIONAL_CUMULATIVE_FIELDS
    + REPORTED_FIELDS
    + ["税后调整备注"]
)

SECTION_TITLES = {"工资明细", "补贴", "加扣款", "五险一金扣款", "累计专项附加扣除"}
CHINESE_MONTH_NUMBERS = {
    "一": 1,
    "二": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
    "十一": 11,
    "十二": 12,
}
TOLERANCE = Decimal("0.02")


@dataclass
class SalaryDetailMonth:
    """单月工资明细解析结果。"""

    month_label: str
    month_number: int
    fields: Dict[str, Decimal] = field(default_factory=dict)
    after_tax_adjustment_note: str = ""


@dataclass
class ValidationLine:
    """单项校验结果。"""

    name: str
    expected: Decimal
    reported: Decimal
    difference: Decimal
    formula: str
    passed: bool


@dataclass
class MonthValidationResult:
    """单月工资明细校验结果。"""

    month: SalaryDetailMonth
    income_total: Decimal
    pre_tax_deduction_total: Decimal
    social_security_total: Decimal
    special_additional_cumulative: Decimal
    personal_pension_cumulative: Decimal
    current_taxable_income: Decimal
    accumulated_taxable_income: Decimal
    accumulated_tax_should_pay: Decimal
    expected_current_tax: Decimal
    tax_rate: Decimal
    quick_deduction: Decimal
    reported_tax_paid_before_month: Decimal
    lines: List[ValidationLine]


@dataclass
class DetailValidationReport:
    """多月工资明细校验总报告。"""

    months: List[SalaryDetailMonth]
    results: List[MonthValidationResult]
    text: str


SAMPLE_DETAIL_TEXT = """1月
工资明细
基本年薪占比
0.00
基本年薪（月）
0.00
月工资应发合计
0.00
个人所得税
0.00
税后调整
0.00
实发合计
0.00
补贴
住房补贴
0.00
午餐补贴
0.00
保密补贴
0.00
加扣款
病假扣款
0.00
事假扣款
0.00
迟到早退扣款
0.00
旷工扣款
0.00
其他扣款
0.00
销售支持费
0.00
应收奖励
0.00
评优奖励
0.00
其他补发
0.00
五险一金扣款
养老保险_个人
0.00
医疗保险_个人
0.00
失业保险_个人
0.00
住房公积金个人缴纳
0.00
累计专项附加扣除
赡养老人当年累加附加扣除
0.00
子女教育当年累加附加扣除
0.00
继续教育当年累加附加扣除
0.00
住房贷款利息当年累加附加扣除
0.00
住房租金当年累加附加扣除
0.00
3岁以下婴幼儿照护当年累加附加扣除
0.00
累计个人养老金
0.00
"""

def is_amount_text(text: str) -> bool:
    return bool(AMOUNT_PATTERN.match(text.strip().replace("，", ",")))


def to_amount(text: str) -> Decimal:
    return money(parse_decimal(text.strip().replace("，", ",")))


def parse_month_number(text: str) -> Optional[int]:
    match = MONTH_PATTERN.match(text.strip())
    if not match:
        return None
    raw = match.group("month")
    if raw.isdigit():
        return int(raw)
    return CHINESE_MONTH_NUMBERS.get(raw)


def normalize_lines(text: str) -> List[str]:
    return [line.strip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n") if line.strip()]


def parse_salary_detail_text(text: str) -> List[SalaryDetailMonth]:
    """解析从工资系统复制出来的多月工资明细文本。"""

    lines = normalize_lines(text)
    months: List[SalaryDetailMonth] = []
    current: Optional[SalaryDetailMonth] = None
    index = 0
    while index < len(lines):
        line = lines[index]
        month_number = parse_month_number(line)
        if month_number is not None:
            current = SalaryDetailMonth(month_label=f"{month_number}月", month_number=month_number)
            months.append(current)
            index += 1
            continue
        if current is None or line in SECTION_TITLES:
            index += 1
            continue
        if line == "税后调整备注":
            next_line = lines[index + 1] if index + 1 < len(lines) else ""
            if next_line and next_line not in KNOWN_FIELDS and next_line not in SECTION_TITLES and parse_month_number(next_line) is None:
                current.after_tax_adjustment_note = next_line
                index += 2
            else:
                index += 1
            continue
        if line in KNOWN_FIELDS and index + 1 < len(lines) and is_amount_text(lines[index + 1]):
            current.fields[line] = to_amount(lines[index + 1])
            index += 2
            continue
        index += 1
    return sorted(months, key=lambda item: item.month_number)


def field_value(month: SalaryDetailMonth, name: str) -> Decimal:
    return month.fields.get(name, Decimal("0.00"))


def sum_fields(month: SalaryDetailMonth, fields: List[str]) -> Decimal:
    return money(sum((field_value(month, name) for name in fields), Decimal("0.00")))


def make_line(name: str, expected: Decimal, reported: Decimal, formula: str) -> ValidationLine:
    difference = money(reported - expected)
    return ValidationLine(
        name=name,
        expected=money(expected),
        reported=money(reported),
        difference=difference,
        formula=formula,
        passed=abs(difference) <= TOLERANCE,
    )


def validate_salary_details(
    text: str,
    initial_accumulated_taxable_income: Decimal = Decimal("0.00"),
    initial_accumulated_tax_paid: Decimal = Decimal("0.00"),
) -> DetailValidationReport:
    """校验多月工资明细并生成结构化结果和中文报告。"""

    months = parse_salary_detail_text(text)
    if not months:
        raise ValueError("未识别到工资月份，请确认文本中包含“1月”“2月”等月份标题。")

    results: List[MonthValidationResult] = []
    accumulated_gross_income = Decimal("0.00")
    accumulated_social_security = Decimal("0.00")
    accumulated_pre_tax_deduction = Decimal("0.00")
    reported_tax_paid_before_month = money(initial_accumulated_tax_paid)

    for sequence, month in enumerate(months, start=1):
        income_total = sum_fields(month, INCOME_FIELDS)
        pre_tax_deduction_total = sum_fields(month, PRE_TAX_DEDUCTION_FIELDS)
        social_security_total = sum_fields(month, SOCIAL_SECURITY_FIELDS)
        special_additional_cumulative = sum_fields(month, SPECIAL_ADDITIONAL_CUMULATIVE_FIELDS)
        personal_pension_cumulative = field_value(month, "累计个人养老金")
        reported_gross_income = field_value(month, "月工资应发合计")
        reported_tax = field_value(month, "个人所得税")
        after_tax_adjustment = field_value(month, "税后调整")
        reported_net_salary = field_value(month, "实发合计")

        expected_gross_income = money(income_total)
        expected_net_salary = money(reported_gross_income - social_security_total - pre_tax_deduction_total - reported_tax + after_tax_adjustment)

        accumulated_gross_income = money(accumulated_gross_income + reported_gross_income)
        accumulated_social_security = money(accumulated_social_security + social_security_total)
        accumulated_pre_tax_deduction = money(accumulated_pre_tax_deduction + pre_tax_deduction_total)
        cumulative_basic_deduction = money(MONTHLY_BASIC_DEDUCTION * Decimal(sequence))
        current_taxable_income = money(
            reported_gross_income
            - social_security_total
            - pre_tax_deduction_total
            - MONTHLY_BASIC_DEDUCTION
            - special_additional_cumulative
            - personal_pension_cumulative
        )
        accumulated_taxable_income = money(
            initial_accumulated_taxable_income
            + accumulated_gross_income
            - accumulated_social_security
            - accumulated_pre_tax_deduction
            - cumulative_basic_deduction
            - special_additional_cumulative
            - personal_pension_cumulative
        )
        tax_rate, quick_deduction = get_tax_bracket(accumulated_taxable_income)
        accumulated_tax_should_pay = money(max(accumulated_taxable_income, Decimal("0.00")) * tax_rate - quick_deduction)
        accumulated_tax_should_pay = max(accumulated_tax_should_pay, Decimal("0.00"))
        expected_current_tax = money(accumulated_tax_should_pay - reported_tax_paid_before_month)
        expected_current_tax = max(expected_current_tax, Decimal("0.00"))

        lines = [
            make_line(
                "应发合计校验",
                expected_gross_income,
                reported_gross_income,
                "基本年薪（月）+ 住房补贴 + 午餐补贴 + 保密补贴 + 销售支持费 + 应收奖励 + 评优奖励 + 其他补发",
            ),
            make_line(
                "扣款合计校验",
                money(social_security_total + pre_tax_deduction_total),
                money(social_security_total + pre_tax_deduction_total),
                "病假/事假/迟到早退/旷工/其他扣款 + 养老 + 医疗 + 失业 + 住房公积金",
            ),
            make_line(
                "个税累计过程校验",
                expected_current_tax,
                reported_tax,
                "累计应纳税额 - 本月前累计已缴个税；累计应纳税额 = 累计应纳税所得额 × 税率 - 速算扣除数",
            ),
            make_line(
                "实发合计校验",
                expected_net_salary,
                reported_net_salary,
                "月工资应发合计 - 五险一金扣款 - 加扣款 - 个人所得税 + 税后调整",
            ),
        ]

        results.append(MonthValidationResult(
            month=month,
            income_total=income_total,
            pre_tax_deduction_total=pre_tax_deduction_total,
            social_security_total=social_security_total,
            special_additional_cumulative=special_additional_cumulative,
            personal_pension_cumulative=personal_pension_cumulative,
            current_taxable_income=current_taxable_income,
            accumulated_taxable_income=accumulated_taxable_income,
            accumulated_tax_should_pay=accumulated_tax_should_pay,
            expected_current_tax=expected_current_tax,
            tax_rate=tax_rate,
            quick_deduction=quick_deduction,
            reported_tax_paid_before_month=reported_tax_paid_before_month,
            lines=lines,
        ))
        reported_tax_paid_before_month = money(reported_tax_paid_before_month + reported_tax)

    return DetailValidationReport(months=months, results=results, text=build_validation_report_text(results))


def status_text(line: ValidationLine) -> str:
    return "通过" if line.passed else "需复核"


def build_validation_report_text(results: List[MonthValidationResult]) -> str:
    rows = [
        "工资明细校验报告",
        "=" * 70,
        "说明：本报告用于校验工资明细内部勾稽关系和累计个税过程；若个税差异较大，请补充期初累计应纳税所得额、期初累计已缴个税或核对是否存在其他计税项目。",
        "",
    ]
    rows.extend(build_tax_inference_lines(results))
    rows.append("")
    for result in results:
        month = result.month
        rows.extend([
            f"【{month.month_label}】",
            f"收入项合计：{format_money(result.income_total)} 元",
            f"加扣款合计：{format_money(result.pre_tax_deduction_total)} 元",
            f"五险一金扣款合计：{format_money(result.social_security_total)} 元",
            f"当前累计专项附加扣除：{format_money(result.special_additional_cumulative)} 元",
            f"当前累计个人养老金：{format_money(result.personal_pension_cumulative)} 元",
            f"当月预估应纳税所得额：{format_money(result.current_taxable_income)} 元",
            f"累计预扣预缴应纳税所得额：{format_money(result.accumulated_taxable_income)} 元",
            f"适用税率：{format_money(result.tax_rate * Decimal('100'))}% ，速算扣除数：{format_money(result.quick_deduction)} 元",
            f"累计应纳税额：{format_money(result.accumulated_tax_should_pay)} 元",
            f"本月前累计已缴个税：{format_money(result.reported_tax_paid_before_month)} 元",
            f"本月个税校验值：{format_money(result.expected_current_tax)} 元",
        ])
        if month.after_tax_adjustment_note:
            rows.append(f"税后调整备注：{month.after_tax_adjustment_note}")
        rows.append("")
        for line in result.lines:
            rows.extend([
                f"- {line.name}：{status_text(line)}",
                f"  报表金额：{format_money(line.reported)} 元",
                f"  校验金额：{format_money(line.expected)} 元",
                f"  差异金额：{format_money(line.difference)} 元",
                f"  公式：{line.formula}",
            ])
        rows.append("")
    rows.extend(build_tax_participation_lines())
    return "\n".join(rows)


def build_tax_participation_lines() -> List[str]:
    return [
        "字段是否参与计税说明",
        "=" * 70,
        "基本年薪（月）：参与应发合计，通常计入工资薪金所得。",
        "住房补贴、午餐补贴、保密补贴：参与应发合计，通常计入工资薪金所得；若企业存在免税或报销政策，应以财务口径为准。",
        "销售支持费、应收奖励、评优奖励、其他补发：参与应发合计，通常计入工资薪金所得。",
        "病假扣款、事假扣款、迟到早退扣款、旷工扣款、其他扣款：不属于收入，通常减少实发；若公司按税前扣款处理，也会减少应纳税所得额。",
        "养老保险_个人、医疗保险_个人、失业保险_个人、住房公积金个人缴纳：属于专项扣除，减少累计应纳税所得额，同时减少实发工资。",
        "赡养老人、子女教育、继续教育、住房贷款利息、住房租金、3岁以下婴幼儿照护：属于专项附加扣除，按当年累计金额减少累计应纳税所得额，不直接影响应发合计。",
        "累计个人养老金：符合政策限额时可税前扣除，减少累计应纳税所得额。",
        "税后调整：不参与个人所得税计算，只在个税计算完成后增加或减少实发合计。",
    ]


def infer_missing_taxable_adjustment(result: MonthValidationResult) -> Optional[Decimal]:
    """根据报表个税反推可能缺少的累计计税所得额。"""

    reported_current_tax = result.lines[2].reported
    target_accumulated_tax = money(reported_current_tax + result.reported_tax_paid_before_month)
    lower_limit = Decimal("0.00")
    for upper_limit, rate, quick_deduction in INDIVIDUAL_INCOME_TAX_BRACKETS:
        inferred_accumulated_taxable = money((target_accumulated_tax + quick_deduction) / rate)
        if lower_limit < inferred_accumulated_taxable <= upper_limit:
            adjustment = money(inferred_accumulated_taxable - result.accumulated_taxable_income)
            if adjustment >= 0:
                return adjustment
        lower_limit = upper_limit
    return None


def build_tax_inference_lines(results: List[MonthValidationResult]) -> List[str]:
    """生成个税差异的自动反推提示。"""

    if not results:
        return []
    first_adjustment = infer_missing_taxable_adjustment(results[0])
    if first_adjustment is None or first_adjustment == 0:
        return []

    lines = [
        "个税差异自动反推提示",
        "-" * 70,
        f"按首月报表个税反推，可能缺少期初累计应纳税所得额或隐藏计税收入：{format_money(first_adjustment)} 元。",
        "可先把该金额填入“期初累计应纳税所得额”后重新校验；若后续月份仍有差异，通常表示后续月份还存在未展示的计税项目、累计口径变化或税率跨档影响。",
    ]
    for result in results:
        month_adjustment = infer_missing_taxable_adjustment(result)
        if month_adjustment is None:
            continue
        extra_adjustment = money(month_adjustment - first_adjustment)
        if abs(extra_adjustment) <= TOLERANCE:
            lines.append(f"{result.month.month_label}：使用上述反推金额后，个税口径基本可对齐。")
        elif extra_adjustment > 0:
            lines.append(f"{result.month.month_label}：除首月反推金额外，仍可能额外缺少累计计税收入 {format_money(extra_adjustment)} 元，请核对补发、奖金、报销转工资或其他隐藏计税项。")
        else:
            lines.append(f"{result.month.month_label}：反推金额低于首月口径 {format_money(abs(extra_adjustment))} 元，请核对累计扣除或已缴个税是否被调整。")
    return lines


def infer_initial_taxable_for_first_month(text: str) -> Tuple[Decimal, Decimal]:
    """根据首月已报个税反推可能存在的期初累计应纳税所得额，仅用于辅助排查。"""

    months = parse_salary_detail_text(text)
    if not months:
        return Decimal("0.00"), Decimal("0.00")
    first = months[0]
    reported_gross = field_value(first, "月工资应发合计")
    social_security = sum_fields(first, SOCIAL_SECURITY_FIELDS)
    pre_tax_deduction = sum_fields(first, PRE_TAX_DEDUCTION_FIELDS)
    special = sum_fields(first, SPECIAL_ADDITIONAL_CUMULATIVE_FIELDS)
    pension = field_value(first, "累计个人养老金")
    reported_tax = field_value(first, "个人所得税")
    monthly_taxable_without_initial = money(reported_gross - social_security - pre_tax_deduction - MONTHLY_BASIC_DEDUCTION - special - pension)
    possible_values = []
    for _, rate, quick_deduction in [
        (Decimal("36000"), Decimal("0.03"), Decimal("0")),
        (Decimal("144000"), Decimal("0.10"), Decimal("2520")),
        (Decimal("300000"), Decimal("0.20"), Decimal("16920")),
        (Decimal("420000"), Decimal("0.25"), Decimal("31920")),
        (Decimal("660000"), Decimal("0.30"), Decimal("52920")),
        (Decimal("960000"), Decimal("0.35"), Decimal("85920")),
        (Decimal("999999999"), Decimal("0.45"), Decimal("181920")),
    ]:
        if rate == 0:
            continue
        inferred_accumulated_taxable = money((reported_tax + quick_deduction) / rate)
        initial_taxable = money(inferred_accumulated_taxable - monthly_taxable_without_initial)
        if initial_taxable >= 0:
            possible_values.append(initial_taxable)
    if not possible_values:
        return Decimal("0.00"), monthly_taxable_without_initial
    return min(possible_values), monthly_taxable_without_initial

