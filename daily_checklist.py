import csv
import json
import shutil
import tempfile
import unicodedata
import os
import sys
import uuid
from datetime import datetime, timedelta
from daily_report_tools import ReportTools
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

STATUS_OPTIONS = ["Chưa làm", "Đang làm", "Hoàn thành", "Tạm hoãn"]
PRIORITY_OPTIONS = ["Cao", "Trung bình", "Thấp"]

STATUS_COLORS = {
    "Chưa làm": "#ffffff",
    "Đang làm": "#fff8e1",
    "Hoàn thành": "#e8f5e9",
    "Tạm hoãn": "#eceff1",
}

STATUS_ICONS = {
    "Chưa làm": "⬜ Chưa làm",
    "Đang làm": "🔄 Đang làm",
    "Hoàn thành": "✅ Hoàn thành",
    "Tạm hoãn": "⏸ Tạm hoãn",
}


def get_data_file_path() -> str:
    """Lưu file JSON cùng thư mục với file .py hoặc file .exe sau khi đóng gói."""
    if getattr(sys, "frozen", False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, "daily_checklist.json")


class TemplateManagerDialog(tk.Toplevel):
    """Cửa sổ quản lý danh sách công việc mẫu lặp lại hằng ngày."""

    def __init__(self, parent_app):
        super().__init__(parent_app.root)
        self.app = parent_app
        self.title("Quản lý Công Việc Mẫu Lặp Lại Hằng Ngày")
        self.geometry("760x500")
        self.minsize(700, 420)
        self.transient(parent_app.root)
        self.grab_set()

        self._build_ui()
        self.refresh_templates()

    def _build_ui(self):
        # Tùy chọn bật/tắt tự động nạp
        top_opt = ttk.Frame(self, padding=(12, 10, 12, 4))
        top_opt.pack(fill=tk.X)

        self.auto_load_var = tk.BooleanVar(value=self.app.settings.get("auto_load_templates", True))
        ttk.Checkbutton(
            top_opt,
            text="Tự động nạp các mẫu đang bật khi mở một ngày mới chưa có dữ liệu",
            variable=self.auto_load_var,
            command=self._toggle_auto_load,
        ).pack(side=tk.LEFT)

        # Khu vực thêm mẫu mới
        add_frame = ttk.LabelFrame(self, text=" Thêm công việc mẫu mới ", padding=10)
        add_frame.pack(fill=tk.X, padx=12, pady=6)

        ttk.Label(add_frame, text="Nội dung:").grid(row=0, column=0, sticky=tk.W, padx=(0, 6))
        self.title_entry = ttk.Entry(add_frame, font=("Segoe UI", 10))
        self.title_entry.grid(row=0, column=1, sticky=tk.EW, padx=(0, 10))
        self.title_entry.bind("<Return>", lambda _e: self.add_template())

        ttk.Label(add_frame, text="Ưu tiên:").grid(row=0, column=2, sticky=tk.W, padx=(0, 6))
        self.priority_var = tk.StringVar(value=PRIORITY_OPTIONS[1])
        ttk.Combobox(
            add_frame, textvariable=self.priority_var, values=PRIORITY_OPTIONS, state="readonly", width=11
        ).grid(row=0, column=3, padx=(0, 10))

        ttk.Button(add_frame, text="+ Thêm mẫu", style="Accent.TButton", command=self.add_template).grid(
            row=0, column=4
        )
        add_frame.columnconfigure(1, weight=1)

        # Bảng danh sách mẫu
        list_frame = ttk.Frame(self, padding=(12, 4))
        list_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("active", "priority", "title")
        self.tree = ttk.Treeview(list_frame, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("active", text="Trạng thái")
        self.tree.heading("priority", text="Ưu tiên")
        self.tree.heading("title", text="Nội dung công việc mẫu")

        self.tree.column("active", width=110, anchor=tk.CENTER, stretch=False)
        self.tree.column("priority", width=95, anchor=tk.CENTER, stretch=False)
        self.tree.column("title", width=360, anchor=tk.W, stretch=True)

        self.tree.tag_configure("active", foreground="#1b5e20", background="#ffffff")
        self.tree.tag_configure("inactive", foreground="#78909c", background="#f5f5f5")

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<Double-1>", lambda _e: self.toggle_selected_active())

        # Thanh nút thao tác
        bottom_frame = ttk.Frame(self, padding=(12, 8, 12, 12))
        bottom_frame.pack(fill=tk.X)

        ttk.Button(bottom_frame, text="Bật / Tắt mẫu", command=self.toggle_selected_active).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(bottom_frame, text="Sửa nội dung", command=self.edit_selected_template).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(bottom_frame, text="Xóa mẫu", command=self.delete_selected_template).pack(side=tk.LEFT)

        ttk.Button(bottom_frame, text="Đóng", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(
            bottom_frame,
            text="Nạp ngay vào ngày đang xem",
            style="Accent.TButton",
            command=self._apply_now,
        ).pack(side=tk.RIGHT)

    def _toggle_auto_load(self):
        self.app.settings["auto_load_templates"] = self.auto_load_var.get()
        self.app.save_data()

    def refresh_templates(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        for tpl in self.app.templates:
            is_active = tpl.get("active", True)
            status_txt = "✅ Đang bật" if is_active else "⏸ Tạm tắt"
            tag = "active" if is_active else "inactive"
            self.tree.insert(
                "",
                tk.END,
                iid=tpl["id"],
                values=(status_txt, tpl.get("priority", "Trung bình"), tpl["title"]),
                tags=(tag,),
            )

    def _get_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Chưa chọn mẫu", "Hãy chọn một công việc mẫu trong danh sách.", parent=self)
            return None
        for tpl in self.app.templates:
            if tpl["id"] == sel[0]:
                return tpl
        return None

    def add_template(self):
        title = self.title_entry.get().strip()
        if not title:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập nội dung công việc mẫu.", parent=self)
            self.title_entry.focus()
            return

        if any(t["title"].strip().lower() == title.lower() for t in self.app.templates):
            messagebox.showwarning("Trùng lặp", "Công việc mẫu này đã tồn tại trong danh sách.", parent=self)
            return

        self.app.templates.append(
            {
                "id": str(uuid.uuid4()),
                "title": title,
                "priority": self.priority_var.get(),
                "active": True,
            }
        )
        self.app.save_data()
        self.title_entry.delete(0, tk.END)
        self.refresh_templates()
        self.title_entry.focus()

    def toggle_selected_active(self):
        tpl = self._get_selected()
        if not tpl:
            return
        tpl["active"] = not tpl.get("active", True)
        self.app.save_data()
        self.refresh_templates()

    def edit_selected_template(self):
        tpl = self._get_selected()
        if not tpl:
            return

        edit_win = tk.Toplevel(self)
        edit_win.title("Sửa công việc mẫu")
        edit_win.geometry("460x220")
        edit_win.resizable(False, False)
        edit_win.transient(self)
        edit_win.grab_set()

        frm = ttk.Frame(edit_win, padding=14)
        frm.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frm, text="Nội dung mẫu:").grid(row=0, column=0, sticky=tk.W, pady=(0, 6))
        t_var = tk.StringVar(value=tpl["title"])
        ent = ttk.Entry(frm, textvariable=t_var, font=("Segoe UI", 10))
        ent.grid(row=1, column=0, columnspan=2, sticky=tk.EW, pady=(0, 10))
        ent.focus()

        ttk.Label(frm, text="Ưu tiên:").grid(row=2, column=0, sticky=tk.W)
        p_var = tk.StringVar(value=tpl.get("priority", "Trung bình"))
        ttk.Combobox(frm, textvariable=p_var, values=PRIORITY_OPTIONS, state="readonly").grid(
            row=2, column=1, sticky=tk.EW
        )

        def save_edit():
            new_title = t_var.get().strip()
            if not new_title:
                messagebox.showwarning("Thiếu thông tin", "Nội dung không được để trống.", parent=edit_win)
                return
            if any(t["id"] != tpl["id"] and t["title"].strip().casefold() == new_title.casefold()
                   for t in self.app.templates):
                messagebox.showwarning("Trùng lặp", "Công việc mẫu đã tồn tại.", parent=edit_win)
                return
            tpl["title"] = new_title
            tpl["priority"] = p_var.get()
            self.app.save_data()
            self.refresh_templates()
            edit_win.destroy()

        btns = ttk.Frame(frm)
        btns.grid(row=3, column=0, columnspan=2, sticky=tk.E, pady=(14, 0))
        ttk.Button(btns, text="Hủy", command=edit_win.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btns, text="Lưu", style="Accent.TButton", command=save_edit).pack(side=tk.RIGHT)

        frm.columnconfigure(1, weight=1)
        edit_win.bind("<Return>", lambda _e: save_edit())

    def delete_selected_template(self):
        tpl = self._get_selected()
        if not tpl:
            return
        if not messagebox.askyesno("Xác nhận xóa", f"Xóa công việc mẫu:\n\"{tpl['title']}\"?", parent=self):
            return
        self.app.templates[:] = [t for t in self.app.templates if t["id"] != tpl["id"]]
        self.app.save_data()
        self.refresh_templates()

    def _apply_now(self):
        added = self.app.apply_templates_to_date(self.app.current_date, silent=False)
        if added > 0:
            self.app.refresh_list()


class DailyChecklistApp(ReportTools):
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Daily Report 3.0 | Công việc hằng ngày")
        self.root.geometry("1180x740")
        self.root.minsize(980, 640)

        self.data_file = get_data_file_path()
        self.raw_data = self.load_data()
        self.templates = self.raw_data.setdefault("_templates", [])
        self.settings = self.raw_data.setdefault("_settings", {"auto_load_templates": True})
        self.current_date = datetime.now().date()

        self.dirty = False
        self.root.protocol("WM_DELETE_WINDOW", self.close_app)
        self.sort_column = None
        self.sort_desc = False
        self._setup_style()
        self._build_ui()
        self.root.bind("<Control-f>", lambda _e: self.search_entry.focus_set())
        self.root.bind("<Control-n>", lambda _e: self.task_entry.focus_set())
        self.tree.bind("<Delete>", lambda _e: self.delete_selected_task())
        self.tree.bind("<F2>", lambda _e: self.edit_selected_task())

        # Tự động nạp mẫu nếu mở ngày mới chưa khởi tạo dữ liệu
        self._auto_populate_if_new_day(self.current_date)
        self.refresh_list()
        self.apply_theme()
        self.reminder_tick()

    def _setup_style(self):
        style = ttk.Style()
        if "clam" in style.theme_names():
            style.theme_use("clam")

        self.root.configure(bg="#eff3f8")
        self.root.option_add("*Font", ("Segoe UI", 10))
        style.configure(".", font=("Segoe UI", 10), background="#eff3f8", foreground="#23344b")
        style.configure("TFrame", background="#eff3f8")
        style.configure("TLabel", background="#eff3f8", foreground="#23344b")
        style.configure("TLabelframe", background="#eff3f8", bordercolor="#cbd5e1")
        style.configure("TLabelframe.Label", font=("Segoe UI", 10, "bold"), foreground="#334155")
        style.configure("TButton", padding=(10, 6), background="#ffffff", bordercolor="#cbd5e1")
        style.map("TButton", background=[("active", "#dbeafe"), ("pressed", "#bfdbfe")])
        style.configure("Treeview", rowheight=36, font=("Segoe UI", 10), background="#ffffff",
                        fieldbackground="#ffffff", foreground="#23344b", bordercolor="#cbd5e1")
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                        background="#e2e8f0", padding=(8, 8))
        style.map("Treeview", background=[("selected", "#2563eb")], foreground=[("selected", "#ffffff")])
        style.configure("Header.TLabel", font=("Segoe UI", 14, "bold"))
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"), background="#2563eb", foreground="#ffffff")
        style.map("Accent.TButton", background=[("active", "#1d4ed8"), ("pressed", "#1e40af")])
        style.configure("Horizontal.TProgressbar", background="#16a34a", troughcolor="#dbe4ef")
        style.configure("Card.TFrame", background="#ffffff")
        style.configure("Card.TLabel", background="#ffffff", foreground="#64748b", font=("Segoe UI", 10))
        for i, color in enumerate(("#2563eb", "#64748b", "#b45309", "#15803d", "#7c3aed")):
            style.configure(f"KPI{i}.TLabel", background="#ffffff", foreground=color, font=("Segoe UI", 22, "bold"))

    def _build_ui(self):
        header = tk.Frame(self.root, bg="#172b4d", padx=18, pady=12)
        header.pack(fill=tk.X)
        tk.Label(header, text="DAILY REPORT", bg="#172b4d", fg="#ffffff",
                 font=("Segoe UI", 18, "bold")).pack(side=tk.LEFT)
        tk.Label(header, text="Quản lý công việc hằng ngày  |  V3.0", bg="#172b4d",
                 fg="#cbd5e1", font=("Segoe UI", 10)).pack(side=tk.LEFT, padx=16)
        ttk.Button(header, text="Báo cáo", command=self.open_report).pack(side=tk.RIGHT)
        ttk.Button(header, text="Sáng / Tối", command=self.toggle_theme).pack(side=tk.RIGHT, padx=6)
        ttk.Button(header, text="Lưu dữ liệu", command=self.save_data).pack(side=tk.RIGHT, padx=(0, 8))

        # --- Thanh điều hướng ngày ---
        top_frame = ttk.Frame(self.root, padding=(12, 10, 12, 6))
        top_frame.pack(fill=tk.X)

        ttk.Button(top_frame, text="◀ Hôm trước", width=12, command=lambda: self.change_date(-1)).pack(side=tk.LEFT)
        self.date_label = ttk.Label(top_frame, text="", style="Header.TLabel", anchor="center")
        self.date_label.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=10)
        ttk.Button(top_frame, text="Hôm nay", width=10, command=self.go_today).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(top_frame, text="Hôm sau ▶", width=12, command=lambda: self.change_date(1)).pack(side=tk.LEFT)
        ttk.Button(top_frame, text="Chọn ngày", command=self.jump_date).pack(side=tk.LEFT, padx=(8, 0))

        cards = ttk.Frame(self.root, padding=(12, 0, 12, 4))
        cards.pack(fill=tk.X)
        self.kpi_vars = []
        for i, title in enumerate(("Tổng công việc", "Chưa làm", "Đang làm", "Hoàn thành", "Tạm hoãn")):
            cards.columnconfigure(i, weight=1, uniform="kpi")
            card = ttk.Frame(cards, style="Card.TFrame", padding=(14, 8))
            card.grid(row=0, column=i, sticky="nsew", padx=(0, 6) if i < 4 else 0)
            ttk.Label(card, text=title, style="Card.TLabel").pack(anchor="w")
            var = tk.StringVar(value="0")
            self.kpi_vars.append(var)
            ttk.Label(card, textvariable=var, style=f"KPI{i}.TLabel").pack(anchor="w")

        # --- Khu vực thêm công việc mới ---
        input_frame = ttk.LabelFrame(self.root, text=" Thêm công việc mới ", padding=10)
        input_frame.pack(fill=tk.X, padx=12, pady=6)

        ttk.Label(input_frame, text="Nội dung:").grid(row=0, column=0, sticky=tk.W, padx=(0, 6))
        self.task_entry = ttk.Entry(input_frame, font=("Segoe UI", 10))
        self.task_entry.grid(row=0, column=1, sticky=tk.EW, padx=(0, 10))
        self.task_entry.bind("<Return>", lambda _e: self.add_task())

        ttk.Label(input_frame, text="Trạng thái:").grid(row=0, column=2, sticky=tk.W, padx=(0, 6))
        self.status_var = tk.StringVar(value=STATUS_OPTIONS[0])
        ttk.Combobox(
            input_frame, textvariable=self.status_var, values=STATUS_OPTIONS, state="readonly", width=13
        ).grid(row=0, column=3, padx=(0, 10))

        ttk.Label(input_frame, text="Ưu tiên:").grid(row=0, column=4, sticky=tk.W, padx=(0, 6))
        self.priority_var = tk.StringVar(value=PRIORITY_OPTIONS[1])
        ttk.Combobox(
            input_frame, textvariable=self.priority_var, values=PRIORITY_OPTIONS, state="readonly", width=11
        ).grid(row=0, column=5, padx=(0, 10))

        ttk.Button(input_frame, text="+ Thêm việc", style="Accent.TButton", command=self.add_task).grid(
            row=0, column=6
        )
        input_frame.columnconfigure(1, weight=1)

        # --- Thanh lọc, mẫu lặp lại & tiến độ ---
        filter_frame = ttk.Frame(self.root, padding=(12, 4))
        filter_frame.pack(fill=tk.X)

        ttk.Label(filter_frame, text="Lọc:").pack(side=tk.LEFT, padx=(0, 4))
        self.filter_var = tk.StringVar(value="Tất cả")
        filter_combo = ttk.Combobox(
            filter_frame,
            textvariable=self.filter_var,
            values=["Tất cả"] + STATUS_OPTIONS,
            state="readonly",
            width=13,
        )
        filter_combo.pack(side=tk.LEFT)
        filter_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh_list())

        ttk.Button(
            filter_frame,
            text="⚙ Mẫu lặp lại",
            command=self.open_template_manager,
        ).pack(side=tk.LEFT, padx=(10, 4))

        ttk.Button(
            filter_frame,
            text="📥 Nạp mẫu",
            command=self.manual_apply_templates,
        ).pack(side=tk.LEFT, padx=(0, 4))

        ttk.Button(
            filter_frame,
            text="↪ Kéo việc tồn hôm qua",
            command=self.carry_over_yesterday,
        ).pack(side=tk.LEFT)

        self.progress_label = ttk.Label(filter_frame, text="Hoàn thành: 0/0 (0%)")
        self.progress_label.pack(side=tk.RIGHT, padx=(8, 0))

        self.progress_bar = ttk.Progressbar(filter_frame, length=150, mode="determinate")
        self.progress_bar.pack(side=tk.RIGHT)

        search_frame = ttk.Frame(self.root, padding=(12, 4))
        search_frame.pack(fill=tk.X)
        ttk.Label(search_frame, text="Tìm việc:").pack(side=tk.LEFT, padx=(0, 6))
        self.search_var = tk.StringVar()
        self.search_entry = ttk.Entry(search_frame, textvariable=self.search_var)
        self.search_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.search_var.trace_add("write", lambda *_: self.refresh_list())
        ttk.Label(search_frame, text="Ưu tiên:").pack(side=tk.LEFT, padx=(12, 6))
        self.priority_filter_var = tk.StringVar(value="Tất cả")
        priority_filter = ttk.Combobox(search_frame, textvariable=self.priority_filter_var,
                                       values=["Tất cả"] + PRIORITY_OPTIONS, state="readonly", width=12)
        priority_filter.pack(side=tk.LEFT)
        priority_filter.bind("<<ComboboxSelected>>", lambda _e: self.refresh_list())
        ttk.Button(search_frame, text="Xóa lọc", command=self.clear_filters).pack(side=tk.LEFT, padx=8)
        self.result_label = ttk.Label(search_frame, text="")
        self.result_label.pack(side=tk.RIGHT)
        ttk.Button(search_frame, text="Nhóm / Hạn", command=self.edit_task_metadata).pack(side=tk.LEFT)

        # --- Bảng danh sách công việc ---
        table_frame = ttk.Frame(self.root, padding=(12, 4))
        table_frame.pack(fill=tk.BOTH, expand=True)

        columns = ("status", "priority", "title", "time", "group", "due")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("status", text="Trạng thái")
        self.tree.heading("priority", text="Ưu tiên")
        self.tree.heading("title", text="Nội dung công việc")
        self.tree.heading("time", text="Giờ tạo")
        self.heading_names = dict(zip(columns, ("Trạng thái", "Ưu tiên", "Nội dung công việc", "Giờ tạo", "Nhóm", "Hạn")))
        for column, title in self.heading_names.items():
            self.tree.heading(column, text=title, command=lambda c=column: self.sort_by(c))

        self.tree.column("status", width=130, anchor=tk.W, stretch=False)
        self.tree.column("priority", width=95, anchor=tk.CENTER, stretch=False)
        self.tree.column("title", width=350, anchor=tk.W, stretch=True)
        self.tree.column("group", width=110, anchor=tk.W, stretch=False)
        self.tree.column("due", width=125, anchor=tk.CENTER, stretch=False)
        self.tree.column("time", width=80, anchor=tk.CENTER, stretch=False)

        for status, color in STATUS_COLORS.items():
            if status == "Hoàn thành":
                self.tree.tag_configure(status, background=color, foreground="#2e7d32")
            elif status == "Tạm hoãn":
                self.tree.tag_configure(status, background=color, foreground="#546e7a")
            else:
                self.tree.tag_configure(status, background=color, foreground="#212121")

        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.tree.bind("<Double-1>", lambda e: self.edit_selected_task()
                       if self.tree.identify_row(e.y) and self.tree.identify_region(e.x, e.y) == "cell" else None)
        self.tree.bind("<Button-3>", self._show_context_menu)

        # Menu chuột phải đổi trạng thái nhanh
        self.context_menu = tk.Menu(self.root, tearoff=0)
        for st in STATUS_OPTIONS:
            self.context_menu.add_command(
                label=f"Đổi sang: {STATUS_ICONS[st]}",
                command=lambda s=st: self.set_selected_status(s),
            )
        self.context_menu.add_separator()
        self.context_menu.add_command(label="Lưu việc này làm mẫu lặp lại", command=self.save_selected_as_template)
        self.context_menu.add_command(label="Sửa công việc...", command=self.edit_selected_task)
        self.context_menu.add_command(label="Nhóm và hạn công việc", command=self.edit_task_metadata)
        self.context_menu.add_command(label="Sao chép nội dung", command=self.copy_selected_title)
        self.context_menu.add_command(label="Xóa công việc", command=self.delete_selected_task)

        # --- Thanh nút thao tác phía dưới ---
        bottom_frame = ttk.Frame(self.root, padding=(12, 8, 12, 12))
        bottom_frame.pack(fill=tk.X)

        ttk.Label(bottom_frame, text="Đổi nhanh:").pack(side=tk.LEFT, padx=(0, 6))
        for st in STATUS_OPTIONS:
            ttk.Button(
                bottom_frame,
                text=st,
                command=lambda s=st: self.set_selected_status(s),
            ).pack(side=tk.LEFT, padx=(0, 5))

        ttk.Button(bottom_frame, text="Xóa việc chọn", command=self.delete_selected_task).pack(
            side=tk.RIGHT, padx=(6, 0)
        )
        ttk.Button(bottom_frame, text="Sửa việc chọn", command=self.edit_selected_task).pack(side=tk.RIGHT)
        self.status_label = ttk.Label(self.root, text="Sẵn sàng  |  Ctrl+N: thêm việc  ·  Ctrl+F: tìm kiếm  ·  F2: sửa",
                                      padding=(12, 4))
        self.status_label.pack(fill=tk.X, side=tk.BOTTOM)

    # --- Quản lý dữ liệu ---
    def load_data(self) -> dict:
        if not os.path.exists(self.data_file):
            return {}
        try:
            with open(self.data_file, "r", encoding="utf-8") as f:
                content = json.load(f)
            if not isinstance(content, dict):
                raise ValueError("Dữ liệu JSON phải là một đối tượng.")
            if not isinstance(content.get("_templates", []), list) or not isinstance(content.get("_settings", {}), dict):
                raise ValueError("Cấu trúc mẫu hoặc cài đặt không hợp lệ.")
            for key, items in content.items():
                if key.startswith("_"):
                    continue
                if not isinstance(items, list) or any(not isinstance(t, dict) or
                    not isinstance(t.get("id"), str) or not isinstance(t.get("title"), str) or
                    t.get("status") not in STATUS_OPTIONS for t in items):
                    raise ValueError(f"Dữ liệu công việc không hợp lệ: {key}")
                if len({t["id"] for t in items}) != len(items):
                    raise ValueError(f"Trùng mã công việc: {key}")
            templates = content.get("_templates", [])
            if any(not isinstance(t, dict) or not isinstance(t.get("id"), str) or
                   not isinstance(t.get("title"), str) for t in templates):
                raise ValueError("Cấu trúc công việc mẫu không hợp lệ.")
            if len({t["id"] for t in templates}) != len(templates):
                raise ValueError("Trùng mã công việc mẫu.")
            return content
        except (ValueError, OSError) as exc:
            messagebox.showerror("Không thể mở dữ liệu",
                                 f"File gốc được giữ nguyên. Kiểm tra file JSON hoặc bản .bak.\n{exc}",
                                 parent=self.root)
            raise SystemExit(1) from exc

    def save_data(self):
        self.dirty = True
        temp_path = None
        try:
            directory = os.path.dirname(os.path.abspath(self.data_file))
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory,
                                             prefix=".daily-", suffix=".tmp", delete=False) as f:
                temp_path = f.name
                json.dump(self.raw_data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            if os.path.exists(self.data_file):
                shutil.copy2(self.data_file, self.data_file + ".bak")
            os.replace(temp_path, self.data_file)
            self.dirty = False
            if hasattr(self, "status_label"):
                self.status_label.config(text="Đã lưu dữ liệu lúc " + datetime.now().strftime("%H:%M:%S"))
            return True
        except OSError as exc:
            if hasattr(self, "status_label"):
                self.status_label.config(text="Lỗi lưu: dữ liệu hiện tại chưa được ghi xuống file")
            messagebox.showerror("Lỗi lưu dữ liệu", f"Không thể ghi file dữ liệu:\n{exc}", parent=self.root)
            return False
        finally:
            if temp_path and os.path.exists(temp_path):
                try:
                    os.unlink(temp_path)
                except OSError:
                    pass

    def close_app(self):
        if self.dirty:
            answer = messagebox.askyesnocancel("Dữ liệu chưa lưu",
                "Có thay đổi chưa lưu.\nCó: thử lưu lại; Không: thoát bỏ thay đổi; Hủy: quay lại.",
                parent=self.root)
            if answer is None or (answer and not self.save_data()):
                return
        self.root.destroy()

    def date_key(self, target_date=None) -> str:
        d = target_date or self.current_date
        return d.strftime("%Y-%m-%d")

    def get_current_tasks(self) -> list:
        return self.raw_data.setdefault(self.date_key(), [])

    # --- Nghiệp vụ Công Việc Mẫu Lặp Lại ---
    def _auto_populate_if_new_day(self, target_date):
        """Chỉ tự động nạp khi khóa ngày chưa tồn tại trong JSON và tính năng tự động đang bật."""
        key = self.date_key(target_date)
        if key not in self.raw_data and self.settings.get("auto_load_templates", True):
            active_templates = [t for t in self.templates if t.get("active", True)]
            if active_templates:
                self.raw_data[key] = []
                self.apply_templates_to_date(target_date, silent=True)

    def apply_templates_to_date(self, target_date, silent: bool = True) -> int:
        active_templates = [t for t in self.templates if t.get("active", True)]
        if not active_templates:
            if not silent:
                messagebox.showinfo(
                    "Chưa có mẫu",
                    "Bạn chưa thiết lập công việc mẫu nào đang bật.\nHãy nhấn '⚙ Mẫu lặp lại' để tạo danh sách mẫu.",
                )
            return 0

        key = self.date_key(target_date)
        day_tasks = self.raw_data.setdefault(key, [])
        existing_titles = {t["title"].strip().lower() for t in day_tasks}
        now_str = datetime.now().strftime("%H:%M")
        added_count = 0

        for tpl in active_templates:
            if tpl["title"].strip().lower() not in existing_titles:
                day_tasks.append(
                    {
                        "id": str(uuid.uuid4()),
                        "title": tpl["title"],
                        "status": "Chưa làm",
                        "priority": tpl.get("priority", "Trung bình"),
                        "created_at": now_str,
                        "from_template": True,
                    }
                )
                existing_titles.add(tpl["title"].strip().lower())
                added_count += 1

        if added_count > 0:
            saved = self.save_data()
            if not silent and saved:
                messagebox.showinfo("Hoàn tất", f"Đã nạp {added_count} công việc mẫu vào ngày này.")
        elif not silent:
            messagebox.showinfo("Thông báo", "Tất cả công việc mẫu đang bật đã có sẵn trong ngày này.")

        return added_count

    def manual_apply_templates(self):
        added = self.apply_templates_to_date(self.current_date, silent=False)
        if added > 0:
            self.refresh_list()

    def open_template_manager(self):
        TemplateManagerDialog(self)

    def save_selected_as_template(self):
        task = self._get_selected_task()
        if not task:
            return
        if any(t["title"].strip().lower() == task["title"].strip().lower() for t in self.templates):
            messagebox.showinfo("Đã tồn tại", "Công việc này đã có sẵn trong danh sách mẫu lặp lại.")
            return
        self.templates.append(
            {
                "id": str(uuid.uuid4()),
                "title": task["title"],
                "priority": task.get("priority", "Trung bình"),
                "active": True,
            }
        )
        if self.save_data():
            messagebox.showinfo("Đã lưu mẫu", f"Đã thêm \"{task['title']}\" vào danh sách công việc mẫu hằng ngày.")

    # --- Điều hướng ngày ---
    def change_date(self, delta_days: int):
        self.current_date += timedelta(days=delta_days)
        self._auto_populate_if_new_day(self.current_date)
        self.refresh_list()

    def go_today(self):
        self.current_date = datetime.now().date()
        self._auto_populate_if_new_day(self.current_date)
        self.refresh_list()

    # --- Nghiệp vụ công việc ---
    def add_task(self):
        title = self.task_entry.get().strip()
        if not title:
            messagebox.showwarning("Thiếu thông tin", "Vui lòng nhập nội dung công việc.")
            self.task_entry.focus()
            return

        new_status = self.status_var.get()
        task = {
            "id": str(uuid.uuid4()),
            "title": title,
            "status": new_status,
            "priority": self.priority_var.get(),
            "created_at": datetime.now().strftime("%H:%M"),
        }

        self.get_current_tasks().append(task)
        self.save_data()
        self.task_entry.delete(0, tk.END)

        if self.filter_var.get() not in ("Tất cả", new_status):
            self.filter_var.set("Tất cả")

        self.clear_filters()
        self.task_entry.focus()

    def _get_selected_task(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showinfo("Chưa chọn việc", "Hãy chọn một công việc trong danh sách trước.")
            return None
        task_id = selected[0]
        for task in self.get_current_tasks():
            if task["id"] == task_id:
                return task
        return None

    def set_selected_status(self, new_status: str):
        task = self._get_selected_task()
        if not task:
            return
        task["status"] = new_status
        self.save_data()
        self.refresh_list()

    def delete_selected_task(self):
        task = self._get_selected_task()
        if not task:
            return
        if not messagebox.askyesno("Xác nhận xóa", f"Xóa công việc:\n\"{task['title']}\"?"):
            return
        tasks = self.get_current_tasks()
        self.raw_data[self.date_key()] = [t for t in tasks if t["id"] != task["id"]]
        self.save_data()
        self.refresh_list()

    def edit_selected_task(self):
        task = self._get_selected_task()
        if not task:
            return

        dialog = tk.Toplevel(self.root)
        dialog.title("Chỉnh sửa công việc")
        dialog.geometry("520x270")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()

        frame = ttk.Frame(dialog, padding=14)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(frame, text="Nội dung công việc:").grid(row=0, column=0, sticky=tk.W, pady=(0, 6))
        title_var = tk.StringVar(value=task["title"])
        title_entry = ttk.Entry(frame, textvariable=title_var, font=("Segoe UI", 10))
        title_entry.grid(row=1, column=0, columnspan=2, sticky=tk.EW, pady=(0, 10))
        title_entry.focus()

        ttk.Label(frame, text="Trạng thái:").grid(row=2, column=0, sticky=tk.W, pady=4)
        status_var = tk.StringVar(value=task["status"])
        ttk.Combobox(frame, textvariable=status_var, values=STATUS_OPTIONS, state="readonly").grid(
            row=2, column=1, sticky=tk.EW, pady=4
        )

        ttk.Label(frame, text="Ưu tiên:").grid(row=3, column=0, sticky=tk.W, pady=4)
        priority_var = tk.StringVar(value=task.get("priority", "Trung bình"))
        ttk.Combobox(frame, textvariable=priority_var, values=PRIORITY_OPTIONS, state="readonly").grid(
            row=3, column=1, sticky=tk.EW, pady=4
        )

        def save_changes():
            new_title = title_var.get().strip()
            if not new_title:
                messagebox.showwarning("Thiếu thông tin", "Nội dung không được để trống.", parent=dialog)
                return
            task["title"] = new_title
            task["status"] = status_var.get()
            task["priority"] = priority_var.get()
            self.save_data()
            self.refresh_list()
            dialog.destroy()

        btn_frame = ttk.Frame(frame)
        btn_frame.grid(row=4, column=0, columnspan=2, sticky=tk.E, pady=(14, 0))
        ttk.Button(btn_frame, text="Hủy", command=dialog.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btn_frame, text="Lưu thay đổi", style="Accent.TButton", command=save_changes).pack(side=tk.RIGHT)

        frame.columnconfigure(1, weight=1)
        dialog.bind("<Return>", lambda _e: save_changes())

    def carry_over_yesterday(self):
        yesterday = self.current_date - timedelta(days=1)
        yesterday_tasks = self.raw_data.get(self.date_key(yesterday), [])
        unfinished = [t for t in yesterday_tasks if t["status"] != "Hoàn thành"]

        if not unfinished:
            messagebox.showinfo("Thông báo", "Không có công việc tồn đọng từ ngày hôm trước.")
            return

        current_tasks = self.get_current_tasks()
        existing_titles = {t["title"].strip().lower() for t in current_tasks}
        added_count = 0

        for t in unfinished:
            if t["title"].strip().lower() not in existing_titles:
                current_tasks.append(
                    {
                        "id": str(uuid.uuid4()),
                        "title": t["title"],
                        "status": "Chưa làm",
                        "priority": t.get("priority", "Trung bình"),
                        "created_at": datetime.now().strftime("%H:%M"),
                    }
                )
                existing_titles.add(t["title"].strip().lower())
                added_count += 1

        if added_count:
            saved = self.save_data()
            self.refresh_list()
            if saved:
                messagebox.showinfo("Hoàn tất", f"Đã chuyển {added_count} việc chưa xong sang ngày hiện tại.")
        else:
            messagebox.showinfo("Thông báo", "Các công việc tồn đọng đã có sẵn trong ngày này.")

    def _show_context_menu(self, event):
        row_id = self.tree.identify_row(event.y)
        if row_id:
            self.tree.selection_set(row_id)
            try:
                self.context_menu.tk_popup(event.x_root, event.y_root)
            finally:
                self.context_menu.grab_release()

    def clear_filters(self):
        self.filter_var.set("Tất cả")
        self.priority_filter_var.set("Tất cả")
        self.search_var.set("")
        self.refresh_list()

    @staticmethod
    def normalize_search(value):
        text = unicodedata.normalize("NFD", str(value).casefold().replace("đ", "d"))
        return "".join(c for c in text if not unicodedata.combining(c))

    def visible_tasks(self, tasks):
        query = self.normalize_search(self.search_var.get().strip())
        result = [t for t in tasks
                  if (self.filter_var.get() == "Tất cả" or t["status"] == self.filter_var.get())
                  and (self.priority_filter_var.get() == "Tất cả" or
                       t.get("priority", "Trung bình") == self.priority_filter_var.get())
                  and query in self.normalize_search(t["title"] + " " + t.get("group", ""))]
        if self.sort_column:
            def key(t):
                if self.sort_column == "status":
                    return STATUS_OPTIONS.index(t["status"])
                if self.sort_column == "priority":
                    priority = t.get("priority", "Trung bình")
                    return PRIORITY_OPTIONS.index(priority) if priority in PRIORITY_OPTIONS else 99
                if self.sort_column == "title":
                    return self.normalize_search(t["title"])
                if self.sort_column == "group":
                    return self.normalize_search(t.get("group", ""))
                if self.sort_column == "due":
                    return t.get("due", "")
                return t.get("created_at", "")
            result.sort(key=key, reverse=self.sort_desc)
        return result

    def sort_by(self, column):
        self.sort_desc = not self.sort_desc if self.sort_column == column else False
        self.sort_column = column
        for key, title in self.heading_names.items():
            suffix = (" ▼" if self.sort_desc else " ▲") if key == column else ""
            self.tree.heading(key, text=title + suffix)
        self.refresh_list()

    def copy_selected_title(self):
        task = self._get_selected_task()
        if task:
            self.root.clipboard_clear()
            self.root.clipboard_append(task["title"])

    def jump_date(self):
        from tkinter import simpledialog
        value = simpledialog.askstring("Chọn ngày", "Nhập ngày (dd/mm/yyyy):",
                                      initialvalue=self.current_date.strftime("%d/%m/%Y"), parent=self.root)
        if value is None:
            return
        try:
            target = datetime.strptime(value.strip(), "%d/%m/%Y").date()
        except ValueError:
            messagebox.showwarning("Ngày không hợp lệ", "Hãy nhập theo định dạng dd/mm/yyyy.", parent=self.root)
            return
        self.current_date = target
        self._auto_populate_if_new_day(target)
        self.refresh_list()

    @staticmethod
    def csv_safe(value):
        value = str(value)
        return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n")) else value

    def export_report(self):
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".csv",
            initialfile=f"Daily-report-{self.date_key()}.csv", filetypes=[("CSV Excel", "*.csv")])
        if not path:
            return
        if os.path.normcase(os.path.abspath(path)) in {
            os.path.normcase(os.path.abspath(self.data_file)),
            os.path.normcase(os.path.abspath(self.data_file + ".bak")),
        }:
            messagebox.showwarning("Đường dẫn không hợp lệ", "Không thể ghi đè dữ liệu ứng dụng.", parent=self.root)
            return
        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["Ngày", "Nội dung", "Trạng thái", "Ưu tiên", "Giờ tạo"])
                for task in self.get_current_tasks():
                    writer.writerow([self.date_key(), self.csv_safe(task["title"]), task["status"],
                                     self.csv_safe(task.get("priority", "Trung bình")),
                                     self.csv_safe(task.get("created_at", ""))])
            messagebox.showinfo("Xuất báo cáo", f"Đã xuất toàn bộ công việc ngày đang xem:\n{path}", parent=self.root)
        except OSError as exc:
            messagebox.showerror("Lỗi xuất báo cáo", str(exc), parent=self.root)

    # --- Cập nhật giao diện ---
    def refresh_list(self):
        weekday_names = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]
        wd = weekday_names[self.current_date.weekday()]
        today_tag = " (Hôm nay)" if self.current_date == datetime.now().date() else ""
        self.date_label.config(text=f"{wd}, {self.current_date.strftime('%d/%m/%Y')}{today_tag}")

        selection = self.tree.selection()
        for item in self.tree.get_children():
            self.tree.delete(item)

        tasks = self.get_current_tasks()
        visible = self.visible_tasks(tasks)

        for task in visible:
            status_display = STATUS_ICONS.get(task["status"], task["status"])
            title_display = f"🔁 {task['title']}" if task.get("from_template") else task["title"]
            self.tree.insert(
                "",
                tk.END,
                iid=task["id"],
                values=(
                    status_display,
                    task.get("priority", "Trung bình"),
                    title_display,
                    task.get("created_at", ""),
                    task.get("group", ""),
                    task.get("due", ""),
                ),
                tags=(task["status"],),
            )

        for item in selection:
            if self.tree.exists(item):
                self.tree.selection_set(item)
                self.tree.focus(item)
                self.tree.see(item)
        total = len(tasks)
        counts = [sum(1 for t in tasks if t["status"] == status) for status in STATUS_OPTIONS]
        for var, count in zip(self.kpi_vars, [total] + counts):
            var.set(str(count))
        self.result_label.config(text=f"Hiển thị {len(visible)}/{total} việc")
        done = counts[2]
        percent = int((done / total) * 100) if total else 0
        self.progress_bar["value"] = percent
        self.progress_label.config(text=f"Hoàn thành: {done}/{total} ({percent}%)")


if __name__ == "__main__":
    root = tk.Tk()
    app = DailyChecklistApp(root)
    root.mainloop()
