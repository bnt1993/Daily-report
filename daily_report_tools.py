"""V3 reporting and presentation helpers."""
from datetime import datetime, timedelta
import calendar
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog


class ReportTools:
    def toggle_theme(self):
        self.settings["dark_mode"] = not self.settings.get("dark_mode", False)
        self.apply_theme()
        self.save_data()

    def apply_theme(self):
        dark = self.settings.get("dark_mode", False)
        bg, fg, panel = ("#172033", "#e2e8f0", "#243248") if dark else ("#eff3f8", "#23344b", "#ffffff")
        style = ttk.Style(self.root)
        self.root.configure(bg=bg)
        for name in (".", "TFrame", "TLabel", "TLabelframe", "TLabelframe.Label", "Header.TLabel"):
            style.configure(name, background=bg, foreground=fg)
        for name in ("Card.TFrame", "Card.TLabel"):
            style.configure(name, background=panel, foreground=fg)
        for i, color in enumerate(("#60a5fa", "#cbd5e1", "#fbbf24", "#4ade80", "#c4b5fd") if dark else
                                  ("#2563eb", "#64748b", "#b45309", "#15803d", "#7c3aed")):
            style.configure(f"KPI{i}.TLabel", background=panel, foreground=color)
        style.configure("TButton", background=panel, foreground=fg)
        style.configure("TEntry", fieldbackground=panel, foreground=fg, insertcolor=fg)
        style.configure("TCombobox", fieldbackground=panel, foreground=fg, background=panel)
        style.map("TCombobox", fieldbackground=[("readonly", panel)], foreground=[("readonly", fg)])
        style.configure("Treeview", background=panel, fieldbackground=panel, foreground=fg)
        style.configure("Treeview.Heading", background=panel, foreground=fg)
        colors = ("#243248", "#493b20", "#183e32", "#35334b") if dark else ("#ffffff", "#fff8e1", "#e8f5e9", "#eceff1")
        for status, color in zip(("Chưa làm", "Đang làm", "Hoàn thành", "Tạm hoãn"), colors):
            self.tree.tag_configure(status, background=color, foreground=fg)

    def edit_task_metadata(self):
        task = self._get_selected_task()
        if not task:
            return
        group = simpledialog.askstring("Nhóm công việc", "Tên nhóm (ví dụ: Kho, SAP, Báo cáo):",
                                       initialvalue=task.get("group", ""), parent=self.root)
        if group is None:
            return
        due = simpledialog.askstring("Hạn công việc", "YYYY-MM-DD HH:MM (để trống nếu không có hạn):",
                                     initialvalue=task.get("due", ""), parent=self.root)
        if due is None:
            return
        try:
            due = datetime.strptime(due.strip(), "%Y-%m-%d %H:%M").strftime("%Y-%m-%d %H:%M") if due.strip() else ""
        except ValueError:
            messagebox.showwarning("Hạn không hợp lệ", "Nhập theo mẫu YYYY-MM-DD HH:MM.", parent=self.root)
            return
        task.update(group=group.strip(), due=due)
        self.save_data()
        self.refresh_list()

    def reminder_tick(self):
        if not hasattr(self, "_reminded"):
            self._reminded = set()
        now = datetime.now()
        due_tasks = []
        for day, tasks in self.raw_data.items():
            if day.startswith("_"):
                continue
            for task in tasks:
                if task["status"] == "Hoàn thành" or not task.get("due"):
                    continue
                try:
                    due = datetime.strptime(task["due"], "%Y-%m-%d %H:%M")
                except (ValueError, TypeError):
                    continue
                key = (day, task["id"], task["due"])
                if due <= now and key not in self._reminded:
                    self._reminded.add(key)
                    due_tasks.append(task["title"])
        if due_tasks:
            messagebox.showinfo("Công việc đến hạn", "\n".join(due_tasks[:15]) +
                                (f"\n... và {len(due_tasks)-15} việc khác" if len(due_tasks)>15 else ""), parent=self.root)
        self.root.after(60000, self.reminder_tick)

    def period_rows(self, mode):
        start = self.current_date
        if mode == "Tuần":
            start -= timedelta(days=start.weekday())
            count = 7
        elif mode == "Tháng":
            start = start.replace(day=1)
            count = calendar.monthrange(start.year, start.month)[1]
        else:
            count = 1
        return [(start + timedelta(days=i), self.raw_data.get(self.date_key(start + timedelta(days=i)), []))
                for i in range(count)]

    def open_report(self):
        win = tk.Toplevel(self.root)
        win.title("Lịch và hiệu suất công việc")
        win.geometry("900x650")
        win.minsize(700, 500)
        frame = ttk.Frame(win, padding=14)
        frame.pack(fill="both", expand=True)
        mode = tk.StringVar(value="Tuần")
        top = ttk.Frame(frame)
        top.pack(fill="x")
        ttk.Label(top, text="Phạm vi:").pack(side="left")
        combo = ttk.Combobox(top, values=["Ngày", "Tuần", "Tháng"], textvariable=mode, state="readonly", width=10)
        combo.pack(side="left", padx=8)
        ttk.Button(top, text="CSV ngày", command=self.export_report).pack(side="right")
        ttk.Button(top, text="Excel", command=lambda: self.export_xlsx(mode.get(), win)).pack(side="right", padx=8)
        summary = ttk.Label(frame, style="Header.TLabel")
        summary.pack(fill="x", pady=10)
        chart = tk.Canvas(frame, height=160, bg="#ffffff", highlightthickness=0)
        chart.pack(fill="x")
        table = ttk.Treeview(frame, columns=("day", "total", "done", "pending"), show="headings", height=10)
        for col, title in zip(("day", "total", "done", "pending"), ("Ngày", "Tổng", "Hoàn thành", "Còn lại")):
            table.heading(col, text=title)
            table.column(col, width=110, anchor="center")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        table.pack(fill="both", expand=True, pady=8)

        def refresh(*_):
            rows = self.period_rows(mode.get())
            table.delete(*table.get_children())
            total = done = 0
            chart.delete("all")
            width = max(chart.winfo_width(), 300)
            step = (width - 24) / len(rows)
            for i, (day, tasks) in enumerate(rows):
                n = len(tasks)
                d = sum(t["status"] == "Hoàn thành" for t in tasks)
                total += n
                done += d
                table.insert("", "end", iid=day.isoformat(), values=(day.strftime("%d/%m/%Y"), n, d, n-d))
                x = 12 + i * step
                chart.create_rectangle(x, 15, x + step * .72, 130, fill="#e2e8f0", outline="")
                if n:
                    chart.create_rectangle(x, 130 - 115*d/n, x + step*.72, 130, fill="#16a34a", outline="")
                if len(rows) <= 7 or i % 5 == 0:
                    chart.create_text(x + step*.36, 145, text=day.strftime("%d/%m"), fill="#334155")
            summary.config(text=f"Tổng: {total}   |   Hoàn thành: {done}   |   Còn lại: {total-done}   |   {done*100//total if total else 0}%")

        def open_day(event):
            row = table.identify_row(event.y)
            if row:
                self.current_date = datetime.strptime(row, "%Y-%m-%d").date()
                self._auto_populate_if_new_day(self.current_date)
                self.refresh_list()
                win.destroy()

        def copy_summary():
            rows = self.period_rows(mode.get())
            lines = ["BÁO CÁO CÔNG VIỆC - " + mode.get()]
            for day, tasks in rows:
                lines.append(day.strftime("%d/%m/%Y"))
                lines.extend(f"- [{t['status']}] {t['title']}" for t in tasks)
            self.root.clipboard_clear()
            self.root.clipboard_append("\n".join(lines))

        ttk.Button(top, text="Sao chép báo cáo", command=copy_summary).pack(side="right")
        combo.bind("<<ComboboxSelected>>", refresh)
        chart.bind("<Configure>", refresh)
        table.bind("<Double-1>", open_day)
        refresh()

    def export_xlsx(self, mode, parent):
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, PatternFill, Alignment
        except ImportError:
            messagebox.showerror("Thiếu thư viện", "Cài openpyxl hoặc sử dụng bản EXE V3.", parent=parent)
            return
        path = filedialog.asksaveasfilename(parent=parent, defaultextension=".xlsx",
                                          filetypes=[("Excel", "*.xlsx")],
                                          initialfile=f"Daily-report-{self.date_key()}.xlsx")
        if not path:
            return
        from pathlib import Path
        if Path(path).resolve() in {Path(self.data_file).resolve(), Path(self.data_file + ".bak").resolve()}:
            messagebox.showerror("Đường dẫn không hợp lệ", "Không được ghi đè dữ liệu.", parent=parent)
            return
        wb = Workbook()
        ws = wb.active
        ws.title = "Công việc"
        ws.append(["Ngày", "Nội dung", "Trạng thái", "Ưu tiên", "Nhóm", "Hạn"])
        for day, tasks in self.period_rows(mode):
            for t in tasks:
                ws.append([day.isoformat(), self.csv_safe(t["title"]), t["status"],
                           self.csv_safe(t.get("priority", "")), self.csv_safe(t.get("group", "")),
                           self.csv_safe(t.get("due", ""))])
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="172B4D")
        for col, width in zip("ABCDEF", (14, 60, 18, 15, 24, 23)):
            ws.column_dimensions[col].width = width
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        try:
            wb.save(path)
            messagebox.showinfo("Excel", "Đã xuất báo cáo.", parent=parent)
        except OSError as exc:
            messagebox.showerror("Lỗi xuất Excel", str(exc), parent=parent)
