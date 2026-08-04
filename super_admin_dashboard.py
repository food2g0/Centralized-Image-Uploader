"""
Super Admin Dashboard
=====================
Manage transaction types, system settings, and admin functions.
Only accessible by users with role='super_admin'.
"""

import tkinter as tk
from tkinter import messagebox, ttk
from firebase_config import (
    db, get_transaction_types, add_transaction_type,
    update_transaction_type, delete_transaction_type,
    get_head_office_custom_transactions,
    add_head_office_custom_transaction,
    delete_head_office_custom_transaction
)
from Colors import COLORS
from corporations import DEPARTMENT_CONFIG


def open_super_admin_dashboard(admin_data):
    """Open the Super Admin dashboard for system management."""
    
    username = admin_data.get("username", "Super Admin")
    
    # Main window
    dash = tk.Tk()
    dash.title("🔐 Super Admin Dashboard - System Management")
    
    # Responsive sizing
    screen_width = dash.winfo_screenwidth()
    screen_height = dash.winfo_screenheight()
    
    window_width = max(1000, min(int(screen_width * 0.8), 1400))
    window_height = max(700, min(int(screen_height * 0.85), 900))
    
    x_position = (screen_width - window_width) // 2
    y_position = (screen_height - window_height) // 2
    
    dash.geometry(f"{window_width}x{window_height}+{x_position}+{y_position}")
    dash.configure(bg=COLORS['background'])
    dash.resizable(True, True)
    dash.minsize(900, 600)
    
    # Font scaling
    base_scale = min(screen_width / 1920, screen_height / 1080)
    font_scale = max(0.8, min(1.2, base_scale))
    
    def get_font_size(base_size):
        return max(8, int(base_size * font_scale))
    
    # ===== Header =====
    header = tk.Frame(dash, bg='#7c3aed', height=80)  # Purple for super admin
    header.pack(fill="x")
    header.pack_propagate(False)
    
    header_left = tk.Frame(header, bg='#7c3aed')
    header_left.pack(side="left", fill="both", expand=True, padx=30, pady=15)
    
    tk.Label(
        header_left,
        text="🔐 Super Admin Dashboard",
        font=("Segoe UI", get_font_size(20), "bold"),
        bg='#7c3aed',
        fg="white"
    ).pack(anchor="w")
    
    tk.Label(
        header_left,
        text="System Configuration & Management",
        font=("Segoe UI", get_font_size(11)),
        bg='#7c3aed',
        fg="#e9d5ff"
    ).pack(anchor="w", pady=(2, 0))
    
    header_right = tk.Frame(header, bg='#7c3aed')
    header_right.pack(side="right", padx=30, pady=15)
    
    tk.Label(
        header_right,
        text=f"👤 {username}",
        font=("Segoe UI", get_font_size(12), "bold"),
        bg='#7c3aed',
        fg="white"
    ).pack(anchor="e")
    
    tk.Label(
        header_right,
        text="Super Administrator",
        font=("Segoe UI", get_font_size(10)),
        bg='#7c3aed',
        fg="#e9d5ff"
    ).pack(anchor="e")
    
    # ===== Main Content =====
    main_frame = tk.Frame(dash, bg=COLORS['background'])
    main_frame.pack(fill="both", expand=True, padx=30, pady=20)
    
    # Left sidebar - Navigation
    sidebar = tk.Frame(main_frame, bg=COLORS['surface'], width=200, relief="flat", bd=1)
    sidebar.pack(side="left", fill="y", padx=(0, 20))
    sidebar.pack_propagate(False)
    
    tk.Label(
        sidebar,
        text="📋 Menu",
        font=("Segoe UI", get_font_size(14), "bold"),
        bg=COLORS['surface'],
        fg=COLORS['text']
    ).pack(pady=(20, 15), padx=15, anchor="w")
    
    # Content area
    content_frame = tk.Frame(main_frame, bg=COLORS['surface'], relief="flat", bd=1)
    content_frame.pack(side="right", fill="both", expand=True)
    
    # ===== Transaction Types Data =====
    transaction_types_data = []
    
    def load_transaction_types():
        """Load transaction types from Firebase."""
        nonlocal transaction_types_data
        transaction_types_data = get_transaction_types()
        return transaction_types_data
    
    def refresh_transaction_list():
        """Refresh the transaction types list in the UI."""
        load_transaction_types()
        
        # Clear existing items
        for item in tree.get_children():
            tree.delete(item)
        
        # Populate tree
        for i, trans in enumerate(transaction_types_data):
            status = "✅ Active" if trans.get("active", True) else "❌ Inactive"
            lotes = "Yes" if trans.get("lotes_required", True) else "No"
            tree.insert("", "end", iid=i, values=(
                trans.get("order", i+1),
                trans.get("name", ""),
                lotes,
                status,
                "✏️ Edit | 🗑️ Delete"
            ), tags=("active" if trans.get("active", True) else "inactive",))
        
        # Update count label
        active_count = sum(1 for t in transaction_types_data if t.get("active", True))
        count_label.config(text=f"Total: {len(transaction_types_data)} | Active: {active_count}")
    
    def show_transaction_types_page():
        """Show the transaction types management page."""
        # Clear content
        for widget in content_frame.winfo_children():
            widget.destroy()
        
        # Header
        header_frame = tk.Frame(content_frame, bg="#f1f5f9")
        header_frame.pack(fill="x")
        
        tk.Label(
            header_frame,
            text="📑 Transaction Types Management",
            font=("Segoe UI", get_font_size(16), "bold"),
            bg="#f1f5f9",
            fg=COLORS['text']
        ).pack(side="left", padx=20, pady=15)
        
        # Add button
        add_btn = tk.Button(
            header_frame,
            text="➕ Add New Type",
            font=("Segoe UI", get_font_size(10), "bold"),
            bg='#7c3aed',
            fg="white",
            bd=0,
            relief="flat",
            cursor="hand2",
            padx=15,
            pady=8,
            command=show_add_dialog
        )
        add_btn.pack(side="right", padx=20, pady=10)
        
        refresh_btn = tk.Button(
            header_frame,
            text="🔄 Refresh",
            font=("Segoe UI", get_font_size(10), "bold"),
            bg=COLORS['secondary'],
            fg="white",
            bd=0,
            relief="flat",
            cursor="hand2",
            padx=15,
            pady=8,
            command=refresh_transaction_list
        )
        refresh_btn.pack(side="right", pady=10)
        
        # Info bar
        info_frame = tk.Frame(content_frame, bg=COLORS['surface'])
        info_frame.pack(fill="x", padx=20, pady=(15, 10))
        
        tk.Label(
            info_frame,
            text="💡 Transaction types are automatically synced to all branches without app updates.",
            font=("Segoe UI", get_font_size(10)),
            bg=COLORS['surface'],
            fg=COLORS['muted']
        ).pack(side="left")
        
        nonlocal count_label
        count_label = tk.Label(
            info_frame,
            text="Loading...",
            font=("Segoe UI", get_font_size(10), "bold"),
            bg=COLORS['surface'],
            fg=COLORS['text']
        )
        count_label.pack(side="right")
        
        # Table
        table_frame = tk.Frame(content_frame, bg=COLORS['surface'])
        table_frame.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        
        # Configure treeview style
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Trans.Treeview",
            fieldbackground="white",
            background="white",
            foreground=COLORS['text'],
            font=("Segoe UI", get_font_size(10)),
            rowheight=35
        )
        style.configure(
            "Trans.Treeview.Heading",
            background="#e5e7eb",
            foreground=COLORS['text'],
            font=("Segoe UI", get_font_size(10), "bold")
        )
        style.map("Trans.Treeview", background=[("selected", COLORS['secondary'])])
        
        # Create treeview
        columns = ("Order", "Name", "Lotes Required", "Status", "Actions")
        nonlocal tree
        tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            style="Trans.Treeview",
            height=15
        )
        
        # Define headings
        tree.heading("Order", text="#")
        tree.heading("Name", text="Transaction Type Name")
        tree.heading("Lotes Required", text="Lotes Required")
        tree.heading("Status", text="Status")
        tree.heading("Actions", text="Actions")
        
        # Define column widths
        tree.column("Order", width=50, anchor="center")
        tree.column("Name", width=300, anchor="w")
        tree.column("Lotes Required", width=120, anchor="center")
        tree.column("Status", width=100, anchor="center")
        tree.column("Actions", width=150, anchor="center")
        
        # Tags for styling
        tree.tag_configure("active", foreground=COLORS['text'])
        tree.tag_configure("inactive", foreground=COLORS['muted'])
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Bind click events
        def on_tree_click(event):
            item_id = tree.identify_row(event.y)
            col = tree.identify_column(event.x)
            
            if item_id and col == "#5":  # Actions column
                index = int(item_id)
                if index < len(transaction_types_data):
                    trans = transaction_types_data[index]
                    show_action_menu(event, trans, index)
        
        tree.bind("<ButtonRelease-1>", on_tree_click)
        tree.bind("<Double-Button-1>", lambda e: on_double_click(e))
        
        # Load data
        refresh_transaction_list()
    
    def on_double_click(event):
        """Handle double-click to edit."""
        item_id = tree.identify_row(event.y)
        if item_id:
            index = int(item_id)
            if index < len(transaction_types_data):
                show_edit_dialog(transaction_types_data[index])
    
    def show_action_menu(event, trans_data, index):
        """Show context menu for actions."""
        menu = tk.Menu(dash, tearoff=0)
        menu.add_command(
            label="✏️ Edit",
            command=lambda: show_edit_dialog(trans_data)
        )
        
        if trans_data.get("active", True):
            menu.add_command(
                label="🚫 Deactivate",
                command=lambda: toggle_status(trans_data, False)
            )
        else:
            menu.add_command(
                label="✅ Activate",
                command=lambda: toggle_status(trans_data, True)
            )
        
        menu.add_separator()
        menu.add_command(
            label="🗑️ Delete",
            command=lambda: confirm_delete(trans_data)
        )
        
        menu.tk_popup(event.x_root, event.y_root)
    
    def toggle_status(trans_data, active):
        """Toggle transaction type active status."""
        success, msg = update_transaction_type(trans_data["id"], active=active)
        if success:
            refresh_transaction_list()
        else:
            messagebox.showerror("Error", msg)
    
    def confirm_delete(trans_data):
        """Confirm and delete a transaction type."""
        if messagebox.askyesno(
            "Confirm Delete",
            f"Are you sure you want to delete '{trans_data['name']}'?\n\n"
            "This will deactivate the transaction type. Existing records will not be affected."
        ):
            success, msg = delete_transaction_type(trans_data["id"])
            if success:
                messagebox.showinfo("Deleted", msg)
                refresh_transaction_list()
            else:
                messagebox.showerror("Error", msg)
    
    def show_add_dialog():
        """Show dialog to add new transaction type."""
        dialog = tk.Toplevel(dash)
        dialog.title("➕ Add Transaction Type")
        dialog.geometry("450x300")
        dialog.configure(bg=COLORS['background'])
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # Center dialog
        dialog.geometry(f"+{dash.winfo_rootx() + 200}+{dash.winfo_rooty() + 150}")
        
        # Header
        header = tk.Frame(dialog, bg='#7c3aed', height=50)
        header.pack(fill="x")
        header.pack_propagate(False)
        
        tk.Label(
            header,
            text="➕ Add New Transaction Type",
            font=("Segoe UI", get_font_size(14), "bold"),
            bg='#7c3aed',
            fg="white"
        ).pack(pady=12, padx=20, anchor="w")
        
        # Form
        form = tk.Frame(dialog, bg=COLORS['surface'])
        form.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Name field
        tk.Label(
            form,
            text="Transaction Type Name:",
            font=("Segoe UI", get_font_size(11), "bold"),
            bg=COLORS['surface'],
            fg=COLORS['text']
        ).pack(anchor="w", pady=(10, 5))
        
        name_entry = tk.Entry(
            form,
            font=("Segoe UI", get_font_size(11)),
            relief="solid",
            bd=1,
            bg="white"
        )
        name_entry.pack(fill="x", ipady=8)
        name_entry.focus()
        
        # Lotes checkbox
        lotes_var = tk.BooleanVar(value=True)
        lotes_check = tk.Checkbutton(
            form,
            text="Require Lotes field when uploading",
            variable=lotes_var,
            font=("Segoe UI", get_font_size(10)),
            bg=COLORS['surface'],
            fg=COLORS['text'],
            activebackground=COLORS['surface'],
            selectcolor="white"
        )
        lotes_check.pack(anchor="w", pady=(15, 0))
        
        # Buttons
        btn_frame = tk.Frame(form, bg=COLORS['surface'])
        btn_frame.pack(fill="x", pady=(30, 0))
        
        def save_new():
            name = name_entry.get().strip()
            if not name:
                messagebox.showerror("Error", "Please enter a transaction type name.")
                return
            
            success, msg = add_transaction_type(name, lotes_var.get(), username)
            if success:
                messagebox.showinfo("Success", msg)
                dialog.destroy()
                refresh_transaction_list()
            else:
                messagebox.showerror("Error", msg)
        
        tk.Button(
            btn_frame,
            text="Cancel",
            font=("Segoe UI", get_font_size(10), "bold"),
            bg=COLORS['muted'],
            fg="white",
            bd=0,
            relief="flat",
            cursor="hand2",
            padx=20,
            pady=8,
            command=dialog.destroy
        ).pack(side="left")
        
        tk.Button(
            btn_frame,
            text="✅ Save",
            font=("Segoe UI", get_font_size(10), "bold"),
            bg='#7c3aed',
            fg="white",
            bd=0,
            relief="flat",
            cursor="hand2",
            padx=25,
            pady=8,
            command=save_new
        ).pack(side="right")
        
        # Enter key to save
        dialog.bind("<Return>", lambda e: save_new())
    
    def show_edit_dialog(trans_data):
        """Show dialog to edit transaction type."""
        dialog = tk.Toplevel(dash)
        dialog.title("✏️ Edit Transaction Type")
        dialog.geometry("450x300")
        dialog.configure(bg=COLORS['background'])
        dialog.grab_set()
        dialog.resizable(False, False)
        
        # Center dialog
        dialog.geometry(f"+{dash.winfo_rootx() + 200}+{dash.winfo_rooty() + 150}")
        
        # Header
        header = tk.Frame(dialog, bg='#7c3aed', height=50)
        header.pack(fill="x")
        header.pack_propagate(False)
        
        tk.Label(
            header,
            text="✏️ Edit Transaction Type",
            font=("Segoe UI", get_font_size(14), "bold"),
            bg='#7c3aed',
            fg="white"
        ).pack(pady=12, padx=20, anchor="w")
        
        # Form
        form = tk.Frame(dialog, bg=COLORS['surface'])
        form.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Name field
        tk.Label(
            form,
            text="Transaction Type Name:",
            font=("Segoe UI", get_font_size(11), "bold"),
            bg=COLORS['surface'],
            fg=COLORS['text']
        ).pack(anchor="w", pady=(10, 5))
        
        name_entry = tk.Entry(
            form,
            font=("Segoe UI", get_font_size(11)),
            relief="solid",
            bd=1,
            bg="white"
        )
        name_entry.insert(0, trans_data.get("name", ""))
        name_entry.pack(fill="x", ipady=8)
        name_entry.focus()
        name_entry.select_range(0, tk.END)
        
        # Lotes checkbox
        lotes_var = tk.BooleanVar(value=trans_data.get("lotes_required", True))
        lotes_check = tk.Checkbutton(
            form,
            text="Require Lotes field when uploading",
            variable=lotes_var,
            font=("Segoe UI", get_font_size(10)),
            bg=COLORS['surface'],
            fg=COLORS['text'],
            activebackground=COLORS['surface'],
            selectcolor="white"
        )
        lotes_check.pack(anchor="w", pady=(15, 0))
        
        # Active checkbox
        active_var = tk.BooleanVar(value=trans_data.get("active", True))
        active_check = tk.Checkbutton(
            form,
            text="Active (appears in branch dropdowns)",
            variable=active_var,
            font=("Segoe UI", get_font_size(10)),
            bg=COLORS['surface'],
            fg=COLORS['text'],
            activebackground=COLORS['surface'],
            selectcolor="white"
        )
        active_check.pack(anchor="w", pady=(5, 0))
        
        # Buttons
        btn_frame = tk.Frame(form, bg=COLORS['surface'])
        btn_frame.pack(fill="x", pady=(30, 0))
        
        def save_edit():
            name = name_entry.get().strip()
            if not name:
                messagebox.showerror("Error", "Please enter a transaction type name.")
                return
            
            success, msg = update_transaction_type(
                trans_data["id"],
                name=name,
                lotes_required=lotes_var.get(),
                active=active_var.get()
            )
            
            if success:
                messagebox.showinfo("Success", "Transaction type updated successfully.")
                dialog.destroy()
                refresh_transaction_list()
            else:
                messagebox.showerror("Error", msg)
        
        tk.Button(
            btn_frame,
            text="Cancel",
            font=("Segoe UI", get_font_size(10), "bold"),
            bg=COLORS['muted'],
            fg="white",
            bd=0,
            relief="flat",
            cursor="hand2",
            padx=20,
            pady=8,
            command=dialog.destroy
        ).pack(side="left")
        
        tk.Button(
            btn_frame,
            text="✅ Save Changes",
            font=("Segoe UI", get_font_size(10), "bold"),
            bg='#7c3aed',
            fg="white",
            bd=0,
            relief="flat",
            cursor="hand2",
            padx=25,
            pady=8,
            command=save_edit
        ).pack(side="right")
        
        # Enter key to save
        dialog.bind("<Return>", lambda e: save_edit())
    
    # Initialize variables for callbacks
    tree = None
    count_label = None
    
    # ===== Head Office Transactions Page =====
    def show_head_office_transactions_page():
        """Show the page to manage head office department transaction types."""
        for widget in content_frame.winfo_children():
            widget.destroy()

        # Header
        page_header = tk.Frame(content_frame, bg="#f1f5f9")
        page_header.pack(fill="x")

        tk.Label(
            page_header,
            text="🏢 Head Office Transaction Types",
            font=("Segoe UI", get_font_size(16), "bold"),
            bg="#f1f5f9",
            fg=COLORS['text']
        ).pack(side="left", padx=20, pady=15)

        # Department selector row
        dept_row = tk.Frame(content_frame, bg=COLORS['surface'])
        dept_row.pack(fill="x", padx=20, pady=(10, 0))

        tk.Label(dept_row, text="Department:",
                 font=("Segoe UI", get_font_size(11), "bold"),
                 bg=COLORS['surface'], fg=COLORS['text']).pack(side="left", padx=(0, 10))

        dept_var = tk.StringVar()
        departments = list(DEPARTMENT_CONFIG.keys())
        dept_combo = ttk.Combobox(dept_row, textvariable=dept_var,
                                  values=departments, state="readonly",
                                  font=("Segoe UI", get_font_size(10)), width=35)
        dept_combo.pack(side="left")
        if departments:
            dept_combo.current(0)

        # Info label
        tk.Label(content_frame,
                 text="💡 Built-in types (from corporations.py) are shown in grey and cannot be deleted. "
                      "Custom types added here appear in green.",
                 font=("Segoe UI", get_font_size(9)),
                 bg=COLORS['surface'], fg=COLORS['muted'],
                 wraplength=700, justify="left").pack(anchor="w", padx=20, pady=(8, 0))

        # Table frame
        ho_table_frame = tk.Frame(content_frame, bg=COLORS['surface'])
        ho_table_frame.pack(fill="both", expand=True, padx=20, pady=10)

        ho_style = ttk.Style()
        ho_style.configure("HO.Treeview",
                           fieldbackground="white", background="white",
                           foreground=COLORS['text'],
                           font=("Segoe UI", get_font_size(10)), rowheight=32)
        ho_style.configure("HO.Treeview.Heading",
                           background="#e5e7eb", foreground=COLORS['text'],
                           font=("Segoe UI", get_font_size(10), "bold"))
        ho_style.map("HO.Treeview", background=[("selected", '#7c3aed')])

        ho_tree = ttk.Treeview(ho_table_frame,
                               columns=("Name", "Source", "Action"),
                               show="headings", style="HO.Treeview", height=14)
        ho_tree.heading("Name", text="Transaction Type Name")
        ho_tree.heading("Source", text="Source")
        ho_tree.heading("Action", text="Action")
        ho_tree.column("Name", width=380, anchor="w")
        ho_tree.column("Source", width=120, anchor="center")
        ho_tree.column("Action", width=120, anchor="center")
        ho_tree.tag_configure("builtin", foreground="#6b7280")
        ho_tree.tag_configure("custom", foreground="#059669")

        ho_scrollbar = ttk.Scrollbar(ho_table_frame, orient="vertical", command=ho_tree.yview)
        ho_tree.configure(yscrollcommand=ho_scrollbar.set)
        ho_tree.pack(side="left", fill="both", expand=True)
        ho_scrollbar.pack(side="right", fill="y")

        ho_count_label = tk.Label(content_frame, text="",
                                  font=("Segoe UI", get_font_size(10)),
                                  bg=COLORS['surface'], fg=COLORS['muted'])
        ho_count_label.pack(anchor="w", padx=20)

        # Track which rows are custom
        custom_names = []

        def refresh_ho_table():
            nonlocal custom_names
            for item in ho_tree.get_children():
                ho_tree.delete(item)

            dept = dept_var.get()
            if not dept:
                return

            built_in = DEPARTMENT_CONFIG.get(dept, {}).get("transactions", [])
            custom = get_head_office_custom_transactions(dept)
            custom_names = list(custom)

            for name in built_in:
                ho_tree.insert("", "end", values=(name, "Built-in", "—"), tags=("builtin",))
            for name in custom:
                ho_tree.insert("", "end", iid=f"custom_{name}",
                               values=(name, "Custom", "🗑 Delete"), tags=("custom",))

            total = len(built_in) + len(custom)
            ho_count_label.config(text=f"Total: {total}  |  Built-in: {len(built_in)}  |  Custom: {len(custom)}")

        def on_ho_click(event):
            item_id = ho_tree.identify_row(event.y)
            col = ho_tree.identify_column(event.x)
            if item_id and col == "#3" and item_id.startswith("custom_"):
                trans_name = ho_tree.item(item_id, "values")[0]
                dept = dept_var.get()
                if messagebox.askyesno("Delete Custom Transaction",
                                       f"Delete '{trans_name}' from {dept}?\n\n"
                                       "Existing uploaded records will not be affected."):
                    success, msg = delete_head_office_custom_transaction(dept, trans_name)
                    if success:
                        refresh_ho_table()
                    else:
                        messagebox.showerror("Error", msg)

        ho_tree.bind("<ButtonRelease-1>", on_ho_click)
        dept_combo.bind("<<ComboboxSelected>>", lambda e: refresh_ho_table())

        # Bottom toolbar: Add button
        toolbar = tk.Frame(content_frame, bg=COLORS['surface'])
        toolbar.pack(fill="x", padx=20, pady=(0, 15))

        def show_add_ho_dialog():
            dept = dept_var.get()
            if not dept:
                messagebox.showwarning("Select Department", "Please select a department first.")
                return

            dialog = tk.Toplevel(dash)
            dialog.title("➕ Add Transaction Type")
            dialog.geometry("420x220")
            dialog.configure(bg=COLORS['background'])
            dialog.grab_set()
            dialog.resizable(False, False)
            dialog.geometry(f"+{dash.winfo_rootx() + 200}+{dash.winfo_rooty() + 180}")

            hdr = tk.Frame(dialog, bg='#7c3aed', height=50)
            hdr.pack(fill="x")
            hdr.pack_propagate(False)
            tk.Label(hdr, text=f"➕ Add to {dept.replace(' Department', '')}",
                     font=("Segoe UI", get_font_size(13), "bold"),
                     bg='#7c3aed', fg="white").pack(pady=12, padx=20, anchor="w")

            frm = tk.Frame(dialog, bg=COLORS['surface'])
            frm.pack(fill="both", expand=True, padx=20, pady=15)

            tk.Label(frm, text="Transaction Type Name:",
                     font=("Segoe UI", get_font_size(11), "bold"),
                     bg=COLORS['surface'], fg=COLORS['text']).pack(anchor="w", pady=(0, 5))

            entry = tk.Entry(frm, font=("Segoe UI", get_font_size(11)),
                             relief="solid", bd=1, bg="white")
            entry.pack(fill="x", ipady=8)
            entry.focus()

            btn_row = tk.Frame(frm, bg=COLORS['surface'])
            btn_row.pack(fill="x", pady=(20, 0))

            def do_save():
                name = entry.get().strip()
                if not name:
                    messagebox.showerror("Error", "Please enter a transaction type name.", parent=dialog)
                    return
                success, msg = add_head_office_custom_transaction(dept, name, added_by=username)
                if success:
                    dialog.destroy()
                    refresh_ho_table()
                else:
                    messagebox.showerror("Error", msg, parent=dialog)

            tk.Button(btn_row, text="Cancel",
                      font=("Segoe UI", get_font_size(10), "bold"),
                      bg=COLORS['muted'], fg="white", bd=0, relief="flat",
                      cursor="hand2", padx=20, pady=8,
                      command=dialog.destroy).pack(side="left")
            tk.Button(btn_row, text="✅ Save",
                      font=("Segoe UI", get_font_size(10), "bold"),
                      bg='#7c3aed', fg="white", bd=0, relief="flat",
                      cursor="hand2", padx=25, pady=8,
                      command=do_save).pack(side="right")
            dialog.bind("<Return>", lambda e: do_save())

        tk.Button(toolbar, text="➕ Add Transaction Type",
                  font=("Segoe UI", get_font_size(10), "bold"),
                  bg='#7c3aed', fg="white", bd=0, relief="flat",
                  cursor="hand2", padx=15, pady=8,
                  command=show_add_ho_dialog).pack(side="left")

        tk.Button(toolbar, text="🔄 Refresh",
                  font=("Segoe UI", get_font_size(10), "bold"),
                  bg=COLORS['secondary'], fg="white", bd=0, relief="flat",
                  cursor="hand2", padx=15, pady=8,
                  command=refresh_ho_table).pack(side="left", padx=(10, 0))

        # Initial load
        refresh_ho_table()
    
    # ===== Sidebar Menu Buttons =====
    def create_menu_button(parent, text, command, is_selected=False):
        bg = '#7c3aed' if is_selected else COLORS['surface']
        fg = "white" if is_selected else COLORS['text']
        
        btn = tk.Button(
            parent,
            text=text,
            font=("Segoe UI", get_font_size(11)),
            bg=bg,
            fg=fg,
            bd=0,
            relief="flat",
            cursor="hand2",
            anchor="w",
            padx=15,
            pady=12,
            command=command
        )
        btn.pack(fill="x", padx=10, pady=2)
        
        def on_enter(e):
            if not is_selected:
                btn.config(bg="#e9d5ff")
        
        def on_leave(e):
            if not is_selected:
                btn.config(bg=COLORS['surface'])
        
        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        
        return btn
    
    # Menu buttons
    trans_btn = create_menu_button(sidebar, "📑 Transaction Types", show_transaction_types_page, True)
    ho_trans_btn = create_menu_button(sidebar, "🏢 Head Office Transactions", show_head_office_transactions_page)
    
    # Separator
    tk.Frame(sidebar, bg=COLORS['border'], height=1).pack(fill="x", padx=15, pady=15)
    
    # Info section
    tk.Label(
        sidebar,
        text="System Info",
        font=("Segoe UI", get_font_size(10), "bold"),
        bg=COLORS['surface'],
        fg=COLORS['muted']
    ).pack(padx=15, anchor="w")
    
    tk.Label(
        sidebar,
        text="Version: 1.0.0",
        font=("Segoe UI", get_font_size(9)),
        bg=COLORS['surface'],
        fg=COLORS['muted']
    ).pack(padx=15, pady=(5, 0), anchor="w")
    
    # Logout button at bottom
    logout_frame = tk.Frame(sidebar, bg=COLORS['surface'])
    logout_frame.pack(side="bottom", fill="x", padx=10, pady=20)
    
    def logout():
        if messagebox.askyesno("Logout", "Are you sure you want to logout?"):
            dash.destroy()
            # Import and show login
            from login_gui import open_login_window
            open_login_window()
    
    tk.Button(
        logout_frame,
        text="🚪 Logout",
        font=("Segoe UI", get_font_size(10), "bold"),
        bg=COLORS['danger'],
        fg="white",
        bd=0,
        relief="flat",
        cursor="hand2",
        padx=15,
        pady=10,
        command=logout
    ).pack(fill="x")
    
    # Show initial page
    show_transaction_types_page()
    
    dash.mainloop()


if __name__ == "__main__":
    # Test mode
    test_admin = {"username": "super_admin", "role": "super_admin"}
    open_super_admin_dashboard(test_admin)
