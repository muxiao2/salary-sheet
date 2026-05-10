import csv
from decimal import Decimal
from pathlib import Path
from typing import Iterable, List

from salary_sheet_app.calculator import calculate_salary, parse_decimal, tax_table_text
from salary_sheet_app.models import EmployeeSalaryInput, SalaryCalculationResult

CSV_READ_ENCODINGS = ("utf-8-sig", "utf-8", "gbk", "gb18030")

CSV_HEADERS = [
    "员工编号",
    "员工姓名",
    "部门",
    "工资月份",
    "基本年薪",
    "月补贴",
    "月奖金",
    "其他收入",
    "考勤扣款",
    "其他扣款",
    "养老缴费基数",
    "医疗缴费基数",
    "失业缴费基数",
    "公积金缴费基数",
    "当月专项附加扣除",
    "本月前累计收入",
    "本月前累计扣除",
    "本月前累计已缴个税",
]

EXPORT_HEADERS = CSV_HEADERS + [
    "月基本工资",
    "应发合计",
    "五险个人缴纳合计",
    "住房公积金",
    "当月扣款合计",
    "当月应纳税所得额",
    "累计应纳税所得额",
    "本月个人所得税",
    "实发合计",
]


def format_money(value: Decimal) -> str:
    return f"{value:.2f}"


def row_to_input(row: dict) -> EmployeeSalaryInput:
    return EmployeeSalaryInput(
        employee_id=str(row.get("员工编号", "")).strip(),
        employee_name=str(row.get("员工姓名", "")).strip(),
        department=str(row.get("部门", "")).strip(),
        salary_month=str(row.get("工资月份", "")).strip(),
        annual_base_salary=parse_decimal(row.get("基本年薪")),
        monthly_allowance=parse_decimal(row.get("月补贴")),
        monthly_bonus=parse_decimal(row.get("月奖金")),
        other_income=parse_decimal(row.get("其他收入")),
        attendance_deduction=parse_decimal(row.get("考勤扣款")),
        other_deduction=parse_decimal(row.get("其他扣款")),
        pension_base=parse_decimal(row.get("养老缴费基数")),
        medical_base=parse_decimal(row.get("医疗缴费基数")),
        unemployment_base=parse_decimal(row.get("失业缴费基数")),
        housing_fund_base=parse_decimal(row.get("公积金缴费基数")),
        special_additional_deduction=parse_decimal(row.get("当月专项附加扣除")),
        accumulated_income_before_month=parse_decimal(row.get("本月前累计收入")),
        accumulated_deduction_before_month=parse_decimal(row.get("本月前累计扣除")),
        accumulated_tax_paid_before_month=parse_decimal(row.get("本月前累计已缴个税")),
    )


def input_to_row(data: EmployeeSalaryInput) -> dict:
    return {
        "员工编号": data.employee_id,
        "员工姓名": data.employee_name,
        "部门": data.department,
        "工资月份": data.salary_month,
        "基本年薪": format_money(data.annual_base_salary),
        "月补贴": format_money(data.monthly_allowance),
        "月奖金": format_money(data.monthly_bonus),
        "其他收入": format_money(data.other_income),
        "考勤扣款": format_money(data.attendance_deduction),
        "其他扣款": format_money(data.other_deduction),
        "养老缴费基数": format_money(data.pension_base),
        "医疗缴费基数": format_money(data.medical_base),
        "失业缴费基数": format_money(data.unemployment_base),
        "公积金缴费基数": format_money(data.housing_fund_base),
        "当月专项附加扣除": format_money(data.special_additional_deduction),
        "本月前累计收入": format_money(data.accumulated_income_before_month),
        "本月前累计扣除": format_money(data.accumulated_deduction_before_month),
        "本月前累计已缴个税": format_money(data.accumulated_tax_paid_before_month),
    }


def read_salary_csv(path: str) -> List[EmployeeSalaryInput]:
    """读取工资数据 CSV 并转换为工资输入对象列表。"""

    file_path = Path(path)
    last_error = None
    for encoding in CSV_READ_ENCODINGS:
        try:
            with file_path.open("r", encoding=encoding, newline="") as file:
                reader = csv.DictReader(file)
                rows = [row_to_input(row) for row in reader]
                if reader.fieldnames and "员工编号" in reader.fieldnames:
                    return rows
        except UnicodeDecodeError as exc:
            last_error = exc
            continue
    if last_error:
        raise UnicodeDecodeError(
            last_error.encoding,
            last_error.object,
            last_error.start,
            last_error.end,
            "CSV 文件编码无法识别，请另存为 UTF-8 或 ANSI/GBK 编码后重试。",
        )
    raise ValueError("CSV 表头不正确，请使用软件生成的 CSV 模板。")


def write_template_csv(path: str) -> None:
    sample = EmployeeSalaryInput(
        employee_id="EMP001",
        employee_name="示例员工",
        department="示例部门",
        salary_month="2026-01",
        annual_base_salary=Decimal("120000"),
        monthly_allowance=Decimal("0"),
        monthly_bonus=Decimal("0"),
        other_income=Decimal("0"),
        attendance_deduction=Decimal("0"),
        other_deduction=Decimal("0"),
        pension_base=Decimal("0"),
        medical_base=Decimal("0"),
        unemployment_base=Decimal("0"),
        housing_fund_base=Decimal("0"),
        special_additional_deduction=Decimal("0"),
        accumulated_income_before_month=Decimal("0"),
        accumulated_deduction_before_month=Decimal("0"),
        accumulated_tax_paid_before_month=Decimal("0"),
    )
    with Path(path).open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_HEADERS)
        writer.writeheader()
        writer.writerow(input_to_row(sample))


def write_result_csv(path: str, results: Iterable[SalaryCalculationResult]) -> None:
    """将工资计算结果导出为 CSV 文件。"""

    with Path(path).open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=EXPORT_HEADERS)
        writer.writeheader()
        for result in results:
            row = input_to_row(result.source)
            row.update({
                "月基本工资": format_money(result.monthly_base_salary),
                "应发合计": format_money(result.gross_income),
                "五险个人缴纳合计": format_money(result.social_security_total),
                "住房公积金": format_money(result.housing_fund),
                "当月扣款合计": format_money(result.total_deduction),
                "当月应纳税所得额": format_money(result.taxable_income_current),
                "累计应纳税所得额": format_money(result.accumulated_taxable_income),
                "本月个人所得税": format_money(result.current_month_tax),
                "实发合计": format_money(result.net_salary),
            })
            writer.writerow(row)


def build_payslip_text(result: SalaryCalculationResult) -> str:
    """生成适合保存和复制的格式化工资条文本。"""

    source = result.source
    rows = [
        "=" * 46,
        "格式化工资条",
        "=" * 46,
        f"员工编号：{source.employee_id}",
        f"员工姓名：{source.employee_name}",
        f"所属部门：{source.department}",
        f"工资月份：{source.salary_month}",
        "-" * 46,
        f"月基本工资：{format_money(result.monthly_base_salary)} 元",
        f"月补贴：{format_money(source.monthly_allowance)} 元",
        f"月奖金：{format_money(source.monthly_bonus)} 元",
        f"其他收入：{format_money(source.other_income)} 元",
        f"应发合计：{format_money(result.gross_income)} 元",
        "-" * 46,
        f"五险个人缴纳合计：{format_money(result.social_security_total)} 元",
        f"住房公积金：{format_money(result.housing_fund)} 元",
        f"考勤扣款：{format_money(source.attendance_deduction)} 元",
        f"其他扣款：{format_money(source.other_deduction)} 元",
        f"本月个人所得税：{format_money(result.current_month_tax)} 元",
        f"实发合计：{format_money(result.net_salary)} 元",
        "-" * 46,
        "项目占比：",
    ]
    for name, percentage in result.item_percentages.items():
        rows.append(f"{name}：{format_money(percentage)}%")
    rows.extend([
        "-" * 46,
        "计算过程：",
    ])
    for line in result.lines:
        rows.append(f"{line.name}：{format_money(line.amount)} 元")
        rows.append(f"公式：{line.formula}")
        rows.append(f"说明：{line.explanation}")
    rows.extend([
        "-" * 46,
        tax_table_text(),
    ])
    return "\n".join(rows)


def calculate_from_csv(path: str) -> List[SalaryCalculationResult]:
    return [calculate_salary(item) for item in read_salary_csv(path)]
