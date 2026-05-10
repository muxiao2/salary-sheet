import tkinter as tk
from decimal import InvalidOperation
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from salary_sheet_app.calculator import calculate_salary, parse_decimal, tax_table_text
from salary_sheet_app.io_service import (
    build_payslip_text,
    calculate_from_csv,
    format_money,
    input_to_row,
    write_result_csv,
    write_template_csv,
)
from salary_sheet_app.mortgage_calculator import (
    EQUAL_INSTALLMENT,
    EQUAL_PRINCIPAL,
    build_mortgage_report,
    calculate_mortgage,
    parse_mortgage_years,
)
from salary_sheet_app.models import EmployeeSalaryInput, SalaryCalculationResult
from salary_sheet_app.salary_detail_validator import SAMPLE_DETAIL_TEXT, validate_salary_details

FIELD_DEFINITIONS = [
    ("员工编号", "employee_id", "text"),
    ("员工姓名", "employee_name", "text"),
    ("部门", "department", "text"),
    ("工资月份", "salary_month", "text"),
    ("基本年薪", "annual_base_salary", "decimal"),
    ("月补贴", "monthly_allowance", "decimal"),
    ("月奖金", "monthly_bonus", "decimal"),
    ("其他收入", "other_income", "decimal"),
    ("考勤扣款", "attendance_deduction", "decimal"),
    ("其他扣款", "other_deduction", "decimal"),
    ("养老缴费基数", "pension_base", "decimal"),
    ("医疗缴费基数", "medical_base", "decimal"),
    ("失业缴费基数", "unemployment_base", "decimal"),
    ("公积金缴费基数", "housing_fund_base", "decimal"),
    ("当月专项附加扣除", "special_additional_deduction", "decimal"),
    ("本月前累计收入", "accumulated_income_before_month", "decimal"),
    ("本月前累计扣除", "accumulated_deduction_before_month", "decimal"),
    ("本月前累计已缴个税", "accumulated_tax_paid_before_month", "decimal"),
]

DEFAULT_VALUES = {
    "employee_id": "",
    "employee_name": "",
    "department": "",
    "salary_month": "",
    "annual_base_salary": "0",
    "monthly_allowance": "0",
    "monthly_bonus": "0",
    "other_income": "0",
    "attendance_deduction": "0",
    "other_deduction": "0",
    "pension_base": "0",
    "medical_base": "0",
    "unemployment_base": "0",
    "housing_fund_base": "0",
    "special_additional_deduction": "0",
    "accumulated_income_before_month": "0",
    "accumulated_deduction_before_month": "0",
    "accumulated_tax_paid_before_month": "0",
}


class SalarySheetApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("个人计算工具")
        self.geometry("1180x760")
        self.minsize(1060, 680)
        self.entries = {}
        self.result_selector = None
        self.current_results = []
        self.current_result = None
        self._configure_style()
        self._build_menu()
        self._build_layout()
        self._load_defaults()

    def _configure_style(self) -> None:
        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        style.configure("TButton", padding=6)
        style.configure("Title.TLabel", font=("Microsoft YaHei UI", 15, "bold"))
        style.configure("Section.TLabel", font=("Microsoft YaHei UI", 10, "bold"))
        style.configure("Result.TLabel", font=("Microsoft YaHei UI", 11, "bold"), foreground="#0f766e")

    def _build_menu(self) -> None:
        menu_bar = tk.Menu(self)
        file_menu = tk.Menu(menu_bar, tearoff=0)
        file_menu.add_command(label="导入工资 CSV", command=self.import_csv)
        file_menu.add_command(label="导出计算结果 CSV", command=self.export_csv)
        file_menu.add_command(label="导出当前工资条 TXT", command=self.export_current_payslip)
        file_menu.add_separator()
        file_menu.add_command(label="生成 CSV 模板", command=self.export_template)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.destroy)
        menu_bar.add_cascade(label="文件", menu=file_menu)

        tool_menu = tk.Menu(menu_bar, tearoff=0)
        tool_menu.add_command(label="房贷计算", command=self.open_mortgage_calculator_window)
        tool_menu.add_command(label="工资明细校验", command=self.open_detail_validator_window)
        menu_bar.add_cascade(label="工具", menu=tool_menu)

        help_menu = tk.Menu(menu_bar, tearoff=0)
        help_menu.add_command(label="税率与扣款规则", command=self.show_rules)
        help_menu.add_command(label="关于", command=self.show_about)
        menu_bar.add_cascade(label="帮助", menu=help_menu)
        self.config(menu=menu_bar)

    def _build_layout(self) -> None:
        root = ttk.Frame(self, padding=12)
        root.pack(fill=tk.BOTH, expand=True)

        header = ttk.Frame(root)
        header.pack(fill=tk.X, pady=(0, 10))
        ttk.Label(header, text="个人计算工具", style="Title.TLabel").pack(side=tk.LEFT)
        ttk.Label(header, text="工资计算 · 房贷计算 · 本地离线", foreground="#475569").pack(side=tk.LEFT, padx=18)

        main_pane = ttk.PanedWindow(root, orient=tk.HORIZONTAL)
        main_pane.pack(fill=tk.BOTH, expand=True)

        input_panel = ttk.Frame(main_pane, padding=8)
        output_panel = ttk.Frame(main_pane, padding=8)
        main_pane.add(input_panel, weight=1)
        main_pane.add(output_panel, weight=2)

        self._build_input_panel(input_panel)
        self._build_output_panel(output_panel)

    def _build_input_panel(self, parent: ttk.Frame) -> None:
        ttk.Label(parent, text="工资数据录入", style="Section.TLabel").pack(anchor=tk.W)
        form_canvas = tk.Canvas(parent, highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=form_canvas.yview)
        form_frame = ttk.Frame(form_canvas)
        form_frame.bind("<Configure>", lambda event: form_canvas.configure(scrollregion=form_canvas.bbox("all")))
        form_canvas.create_window((0, 0), window=form_frame, anchor="nw")
        form_canvas.configure(yscrollcommand=scrollbar.set)
        form_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, pady=8)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        for index, (label_text, attr_name, field_type) in enumerate(FIELD_DEFINITIONS):
            ttk.Label(form_frame, text=label_text).grid(row=index, column=0, sticky=tk.W, padx=(0, 8), pady=4)
            entry = ttk.Entry(form_frame, width=26)
            entry.grid(row=index, column=1, sticky=tk.EW, pady=4)
            self.entries[attr_name] = (entry, field_type)
        form_frame.columnconfigure(1, weight=1)

        button_frame = ttk.Frame(parent)
        button_frame.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(button_frame, text="计算工资条", command=self.calculate_single).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(button_frame, text="清空", command=self.clear_form).pack(side=tk.LEFT, padx=6)
        ttk.Button(button_frame, text="恢复空表", command=self._load_defaults).pack(side=tk.LEFT, padx=6)

    def _build_output_panel(self, parent: ttk.Frame) -> None:
        summary_frame = ttk.LabelFrame(parent, text="计算结果", padding=10)
        summary_frame.pack(fill=tk.X)
        selector_frame = ttk.Frame(summary_frame)
        selector_frame.grid(row=0, column=0, columnspan=5, sticky=tk.EW, pady=(0, 8))
        ttk.Label(selector_frame, text="当前工资条").pack(side=tk.LEFT)
        self.result_selector = ttk.Combobox(selector_frame, state="readonly", width=42)
        self.result_selector.pack(side=tk.LEFT, padx=8)
        self.result_selector.bind("<<ComboboxSelected>>", self.on_result_selected)
        self.summary_labels = {}
        summary_items = [
            ("应发合计", "gross_income"),
            ("五险个人缴纳", "social_security_total"),
            ("住房公积金", "housing_fund"),
            ("个税", "current_month_tax"),
            ("实发合计", "net_salary"),
        ]
        for column, (label_text, key) in enumerate(summary_items):
            item = ttk.Frame(summary_frame)
            item.grid(row=1, column=column, sticky=tk.EW, padx=8)
            ttk.Label(item, text=label_text).pack(anchor=tk.W)
            value_label = ttk.Label(item, text="0.00", style="Result.TLabel")
            value_label.pack(anchor=tk.W)
            self.summary_labels[key] = value_label
        for column in range(len(summary_items)):
            summary_frame.columnconfigure(column, weight=1)

        notebook = ttk.Notebook(parent)
        notebook.pack(fill=tk.BOTH, expand=True, pady=(10, 0))

        self.payslip_text = tk.Text(notebook, wrap=tk.WORD, font=("Consolas", 10), undo=False)
        self.detail_text = tk.Text(notebook, wrap=tk.WORD, font=("Microsoft YaHei UI", 10), undo=False)
        self.rule_text = tk.Text(notebook, wrap=tk.WORD, font=("Microsoft YaHei UI", 10), undo=False)
        notebook.add(self.payslip_text, text="格式化工资条")
        notebook.add(self.detail_text, text="计算明细与公式")
        notebook.add(self.rule_text, text="规则说明")
        self.rule_text.insert(tk.END, tax_table_text())
        self.rule_text.configure(state=tk.DISABLED)

    def _load_defaults(self) -> None:
        for attr_name, value in DEFAULT_VALUES.items():
            entry, _ = self.entries[attr_name]
            entry.delete(0, tk.END)
            entry.insert(0, value)
        self._set_status_text("已恢复空表，请录入数据后计算。")

    def clear_form(self) -> None:
        for entry, _ in self.entries.values():
            entry.delete(0, tk.END)
        self.current_result = None
        self.current_results = []
        self._clear_output()
        self._set_status_text("已清空录入内容。")

    def _collect_input(self) -> EmployeeSalaryInput:
        data = EmployeeSalaryInput()
        for label_text, attr_name, field_type in FIELD_DEFINITIONS:
            entry, _ = self.entries[attr_name]
            value = entry.get().strip()
            if field_type == "decimal":
                try:
                    setattr(data, attr_name, parse_decimal(value))
                except (InvalidOperation, ValueError) as exc:
                    raise ValueError(f"字段“{label_text}”金额格式不正确：{value}") from exc
            else:
                setattr(data, attr_name, value)
        return data

    def calculate_single(self) -> None:
        try:
            data = self._collect_input()
            result = calculate_salary(data)
        except Exception as exc:
            messagebox.showerror("计算失败", f"工资计算失败：{exc}")
            return
        self.current_result = result
        self.current_results = [result]
        self._refresh_result_selector()
        self._render_result(result)
        self._set_status_text("计算完成，可查看工资条、明细公式或导出结果。")

    def import_csv(self) -> None:
        path = filedialog.askopenfilename(
            title="选择工资数据 CSV 文件",
            filetypes=[("CSV 文件", "*.csv"), ("所有文件", "*.*")],
        )
        if not path:
            return
        try:
            self.current_results = calculate_from_csv(path)
        except Exception as exc:
            messagebox.showerror("导入失败", f"导入或计算 CSV 失败：{exc}")
            return
        if not self.current_results:
            messagebox.showwarning("导入完成", "CSV 中没有可计算的数据。")
            return
        self.current_result = self.current_results[0]
        self._refresh_result_selector()
        self._render_result(self.current_result)
        messagebox.showinfo("导入完成", f"已导入并计算 {len(self.current_results)} 条工资数据，当前显示第一条。")

    def on_result_selected(self, _event=None) -> None:
        if not self.result_selector or not self.current_results:
            return
        selected_index = self.result_selector.current()
        if selected_index < 0:
            return
        self.current_result = self.current_results[selected_index]
        self._render_result(self.current_result)
        self._fill_form_from_result(self.current_result)

    def export_csv(self) -> None:
        if not self.current_results:
            messagebox.showwarning("无法导出", "请先计算或导入工资数据。")
            return
        path = filedialog.asksaveasfilename(
            title="导出计算结果 CSV",
            defaultextension=".csv",
            filetypes=[("CSV 文件", "*.csv")],
            initialfile="工资条计算结果.csv",
        )
        if not path:
            return
        try:
            write_result_csv(path, self.current_results)
        except Exception as exc:
            messagebox.showerror("导出失败", f"导出计算结果失败：{exc}")
            return
        messagebox.showinfo("导出成功", f"计算结果已导出：{path}")

    def export_current_payslip(self) -> None:
        if not self.current_result:
            messagebox.showwarning("无法导出", "请先计算工资条。")
            return
        source = self.current_result.source
        default_name = f"{source.employee_name or '员工'}_{source.salary_month or '工资月份'}_工资条.txt"
        path = filedialog.asksaveasfilename(
            title="导出当前工资条 TXT",
            defaultextension=".txt",
            filetypes=[("文本文件", "*.txt")],
            initialfile=default_name,
        )
        if not path:
            return
        try:
            Path(path).write_text(build_payslip_text(self.current_result), encoding="utf-8")
        except Exception as exc:
            messagebox.showerror("导出失败", f"导出工资条失败：{exc}")
            return
        messagebox.showinfo("导出成功", f"当前工资条已导出：{path}")

    def export_template(self) -> None:
        path = filedialog.asksaveasfilename(
            title="生成工资数据 CSV 模板",
            defaultextension=".csv",
            filetypes=[("CSV 文件", "*.csv")],
            initialfile="工资数据导入模板.csv",
        )
        if not path:
            return
        try:
            write_template_csv(path)
        except Exception as exc:
            messagebox.showerror("生成失败", f"生成 CSV 模板失败：{exc}")
            return
        messagebox.showinfo("生成成功", f"CSV 模板已生成：{path}")

    def show_rules(self) -> None:
        messagebox.showinfo("税率与扣款规则", tax_table_text())

    def show_about(self) -> None:
        messagebox.showinfo(
            "关于",
            "个人计算工具 v1.1.0\n\n完全离线运行，支持工资计算、工资明细校验、房贷计算和 CSV 导入导出。",
        )

    def open_mortgage_calculator_window(self) -> None:
        window = tk.Toplevel(self)
        window.title("房贷计算")
        window.geometry("860x640")
        window.minsize(760, 560)
        container = ttk.Frame(window, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        ttk.Label(container, text="房贷计算", style="Title.TLabel").pack(anchor=tk.W)
        ttk.Label(container, text="支持等额本息、等额本金，展示月供、总利息、还款总额和前 24 期明细。", foreground="#475569").pack(anchor=tk.W, pady=(4, 10))

        form_frame = ttk.LabelFrame(container, text="贷款参数", padding=10)
        form_frame.pack(fill=tk.X)
        ttk.Label(form_frame, text="贷款金额（元）").grid(row=0, column=0, sticky=tk.W, padx=(0, 8), pady=4)
        loan_entry = ttk.Entry(form_frame, width=18)
        loan_entry.insert(0, "1000000")
        loan_entry.grid(row=0, column=1, sticky=tk.W, pady=4)
        ttk.Label(form_frame, text="年利率（%）").grid(row=0, column=2, sticky=tk.W, padx=(18, 8), pady=4)
        rate_entry = ttk.Entry(form_frame, width=18)
        rate_entry.insert(0, "3.10")
        rate_entry.grid(row=0, column=3, sticky=tk.W, pady=4)
        ttk.Label(form_frame, text="贷款年限").grid(row=1, column=0, sticky=tk.W, padx=(0, 8), pady=4)
        years_entry = ttk.Entry(form_frame, width=18)
        years_entry.insert(0, "30")
        years_entry.grid(row=1, column=1, sticky=tk.W, pady=4)
        ttk.Label(form_frame, text="还款方式").grid(row=1, column=2, sticky=tk.W, padx=(18, 8), pady=4)
        method_combo = ttk.Combobox(form_frame, state="readonly", values=[EQUAL_INSTALLMENT, EQUAL_PRINCIPAL], width=16)
        method_combo.set(EQUAL_INSTALLMENT)
        method_combo.grid(row=1, column=3, sticky=tk.W, pady=4)

        result_text = tk.Text(container, wrap=tk.WORD, font=("Microsoft YaHei UI", 10))
        result_scrollbar = ttk.Scrollbar(container, orient=tk.VERTICAL, command=result_text.yview)
        result_text.configure(yscrollcommand=result_scrollbar.set)
        result_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, pady=(10, 0))
        result_scrollbar.pack(side=tk.RIGHT, fill=tk.Y, pady=(10, 0))

        button_frame = ttk.Frame(container)
        button_frame.pack(fill=tk.X, pady=(8, 0), before=result_text)

        def run_calculation() -> None:
            try:
                result = calculate_mortgage(
                    parse_decimal(loan_entry.get()),
                    parse_decimal(rate_entry.get()),
                    parse_mortgage_years(years_entry.get()),
                    method_combo.get(),
                )
            except Exception as exc:
                messagebox.showerror("计算失败", f"房贷计算失败：{exc}", parent=window)
                return
            result_text.delete("1.0", tk.END)
            result_text.insert(tk.END, build_mortgage_report(result))

        def clear_result() -> None:
            result_text.delete("1.0", tk.END)

        ttk.Button(button_frame, text="开始计算", command=run_calculation).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(button_frame, text="清空结果", command=clear_result).pack(side=tk.LEFT, padx=6)
        ttk.Button(button_frame, text="关闭", command=window.destroy).pack(side=tk.RIGHT)
        run_calculation()

    def open_detail_validator_window(self) -> None:
        window = tk.Toplevel(self)
        window.title("工资明细校验")
        window.geometry("1180x760")
        window.minsize(980, 620)
        container = ttk.Frame(window, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        top_frame = ttk.Frame(container)
        top_frame.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(top_frame, text="工资明细校验版", style="Title.TLabel").pack(side=tk.LEFT)
        ttk.Label(top_frame, text="粘贴多月工资明细，自动校验应发、扣款、个税累计、实发和字段计税口径。", foreground="#475569").pack(side=tk.LEFT, padx=16)

        config_frame = ttk.LabelFrame(container, text="期初累计数据（可选）", padding=8)
        config_frame.pack(fill=tk.X, pady=(0, 8))
        ttk.Label(config_frame, text="期初累计应纳税所得额").grid(row=0, column=0, padx=(0, 8), sticky=tk.W)
        initial_taxable_entry = ttk.Entry(config_frame, width=18)
        initial_taxable_entry.insert(0, "0.00")
        initial_taxable_entry.grid(row=0, column=1, padx=(0, 18), sticky=tk.W)
        ttk.Label(config_frame, text="期初累计已缴个税").grid(row=0, column=2, padx=(0, 8), sticky=tk.W)
        initial_tax_paid_entry = ttk.Entry(config_frame, width=18)
        initial_tax_paid_entry.insert(0, "0.00")
        initial_tax_paid_entry.grid(row=0, column=3, sticky=tk.W)

        pane = ttk.PanedWindow(container, orient=tk.HORIZONTAL)
        pane.pack(fill=tk.BOTH, expand=True)
        input_frame = ttk.LabelFrame(pane, text="原始工资明细文本", padding=8)
        output_frame = ttk.LabelFrame(pane, text="校验报告", padding=8)
        pane.add(input_frame, weight=1)
        pane.add(output_frame, weight=1)

        input_text = tk.Text(input_frame, wrap=tk.WORD, font=("Microsoft YaHei UI", 10))
        output_text = tk.Text(output_frame, wrap=tk.WORD, font=("Microsoft YaHei UI", 10))
        input_scrollbar = ttk.Scrollbar(input_frame, orient=tk.VERTICAL, command=input_text.yview)
        output_scrollbar = ttk.Scrollbar(output_frame, orient=tk.VERTICAL, command=output_text.yview)
        input_text.configure(yscrollcommand=input_scrollbar.set)
        output_text.configure(yscrollcommand=output_scrollbar.set)
        input_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        input_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        output_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        output_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        button_frame = ttk.Frame(container)
        button_frame.pack(fill=tk.X, pady=(8, 0))

        def load_sample() -> None:
            input_text.delete("1.0", tk.END)
            input_text.insert(tk.END, SAMPLE_DETAIL_TEXT)

        def clear_all() -> None:
            input_text.delete("1.0", tk.END)
            output_text.delete("1.0", tk.END)

        def run_validation() -> None:
            try:
                initial_taxable = parse_decimal(initial_taxable_entry.get())
                initial_tax_paid = parse_decimal(initial_tax_paid_entry.get())
                report = validate_salary_details(
                    input_text.get("1.0", tk.END),
                    initial_accumulated_taxable_income=initial_taxable,
                    initial_accumulated_tax_paid=initial_tax_paid,
                )
            except Exception as exc:
                messagebox.showerror("校验失败", f"工资明细校验失败：{exc}", parent=window)
                return
            output_text.delete("1.0", tk.END)
            output_text.insert(tk.END, report.text)

        def export_report() -> None:
            content = output_text.get("1.0", tk.END).strip()
            if not content:
                messagebox.showwarning("无法导出", "请先生成校验报告。", parent=window)
                return
            path = filedialog.asksaveasfilename(
                title="导出工资明细校验报告",
                defaultextension=".txt",
                filetypes=[("文本文件", "*.txt")],
                initialfile="工资明细校验报告.txt",
                parent=window,
            )
            if not path:
                return
            try:
                Path(path).write_text(content, encoding="utf-8")
            except Exception as exc:
                messagebox.showerror("导出失败", f"导出校验报告失败：{exc}", parent=window)
                return
            messagebox.showinfo("导出成功", f"校验报告已导出：{path}", parent=window)

        ttk.Button(button_frame, text="加载空白模板", command=load_sample).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(button_frame, text="开始校验", command=run_validation).pack(side=tk.LEFT, padx=6)
        ttk.Button(button_frame, text="导出报告", command=export_report).pack(side=tk.LEFT, padx=6)
        ttk.Button(button_frame, text="清空", command=clear_all).pack(side=tk.LEFT, padx=6)
        ttk.Button(button_frame, text="关闭", command=window.destroy).pack(side=tk.RIGHT)
        input_text.insert(tk.END, "请在此粘贴工资明细文本，或点击“加载空白模板”查看字段格式。")

    def _render_result(self, result: SalaryCalculationResult) -> None:
        self.summary_labels["gross_income"].configure(text=f"{format_money(result.gross_income)} 元")
        self.summary_labels["social_security_total"].configure(text=f"{format_money(result.social_security_total)} 元")
        self.summary_labels["housing_fund"].configure(text=f"{format_money(result.housing_fund)} 元")
        self.summary_labels["current_month_tax"].configure(text=f"{format_money(result.current_month_tax)} 元")
        self.summary_labels["net_salary"].configure(text=f"{format_money(result.net_salary)} 元")

        self.payslip_text.configure(state=tk.NORMAL)
        self.payslip_text.delete("1.0", tk.END)
        self.payslip_text.insert(tk.END, build_payslip_text(result))
        self.payslip_text.configure(state=tk.DISABLED)

        detail_lines = []
        for line in result.lines:
            detail_lines.append(f"【{line.name}】{format_money(line.amount)} 元")
            detail_lines.append(f"计算公式：{line.formula}")
            detail_lines.append(f"解释说明：{line.explanation}")
            detail_lines.append("")
        detail_lines.append("【项目占比】")
        for name, percentage in result.item_percentages.items():
            detail_lines.append(f"{name}：{format_money(percentage)}%")
        self.detail_text.configure(state=tk.NORMAL)
        self.detail_text.delete("1.0", tk.END)
        self.detail_text.insert(tk.END, "\n".join(detail_lines))
        self.detail_text.configure(state=tk.DISABLED)

    def _refresh_result_selector(self) -> None:
        if not self.result_selector:
            return
        options = []
        for index, result in enumerate(self.current_results, start=1):
            source = result.source
            label = f"{index}. {source.employee_name or '未命名员工'} | {source.employee_id or '无编号'} | {source.salary_month or '无月份'} | 实发 {format_money(result.net_salary)} 元"
            options.append(label)
        self.result_selector.configure(values=options)
        if options:
            self.result_selector.current(0)
        else:
            self.result_selector.set("")

    def _fill_form_from_result(self, result: SalaryCalculationResult) -> None:
        row = input_to_row(result.source)
        for label_text, attr_name, _ in FIELD_DEFINITIONS:
            entry, _ = self.entries[attr_name]
            entry.delete(0, tk.END)
            entry.insert(0, row.get(label_text, ""))

    def _clear_output(self) -> None:
        for label in self.summary_labels.values():
            label.configure(text="0.00")
        self.payslip_text.configure(state=tk.NORMAL)
        self.detail_text.configure(state=tk.NORMAL)
        self.payslip_text.delete("1.0", tk.END)
        self.detail_text.delete("1.0", tk.END)
        self.payslip_text.configure(state=tk.DISABLED)
        self.detail_text.configure(state=tk.DISABLED)
        self._refresh_result_selector()

    def _set_status_text(self, text: str) -> None:
        self.title(f"个人计算工具 - {text}")


def main() -> None:
    app = SalarySheetApp()
    app.mainloop()
