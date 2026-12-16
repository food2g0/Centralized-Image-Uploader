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
    unhide_all_transaction_types,
    get_head_office_custom_transactions,
    add_head_office_custom_transaction,
    delete_head_office_custom_transaction,
    get_all_branches_with_status, set_branch_hidden,
    set_branch_hidden_groups, unhide_all_branches,
    get_all_departments_with_status, set_department_hidden,
    get_system_setting, set_system_setting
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
        font=("Poppins", get_font_size(20), "bold"),
        bg='#7c3aed',
        fg="white"
    ).pack(anchor="w")
    
    tk.Label(
        header_left,
        text="System Configuration & Management",
        font=("Poppins", get_font_size(11)),
        bg='#7c3aed',
        fg="#e9d5ff"
    ).pack(anchor="w", pady=(2, 0))
    
    header_right = tk.Frame(header, bg='#7c3aed')
    header_right.pack(side="right", padx=30, pady=15)
    
    tk.Label(
        header_right,
        text=f"👤 {username}",
        font=("Poppins", get_font_size(12), "bold"),
        bg='#7c3aed',
        fg="white"
    ).pack(anchor="e")
    
    tk.Label(
        header_right,
        text="Super Administrator",
        font=("Poppins", get_font_size(10)),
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
        font=("Poppins", get_font_size(14), "bold"),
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
        group_labels = {"group1": "G1", "group2": "G2", "group3": "G3", "global_reliance": "GR"}
        for i, trans in enumerate(transaction_types_data):
            status = "✅ Active" if trans.get("active", True) else "❌ Inactive"
            lotes = "Yes" if trans.get("lotes_required", True) else "No"
            hidden_groups = trans.get("hidden_groups") or []
            hidden_from = ", ".join(group_labels.get(g, g) for g in hidden_groups) or "—"
            tree.insert("", "end", iid=i, values=(
                trans.get("order", i+1),
                trans.get("name", ""),
                lotes,
                status,
                hidden_from,
                "✏️ Edit | 🚫 Deactivate"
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
            font=("Poppins", get_font_size(16), "bold"),
            bg="#f1f5f9",
            fg=COLORS['text']
        ).pack(side="left", padx=20, pady=15)
        
        # Add button
        add_btn = tk.Button(
            header_frame,
            text="➕ Add New Type",
            font=("Poppins", get_font_size(10), "bold"),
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
            font=("Poppins", get_font_size(10), "bold"),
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

        def unhide_all_types():
            if not messagebox.askyesno(
                "Confirm Unhide All",
                "Make every transaction type visible to every group again? "
                "This clears all per-group hiding (Active/Inactive status is untouched)."
            ):
                return
            success, msg = unhide_all_transaction_types()
            if success:
                messagebox.showinfo("Done", msg)
                refresh_transaction_list()
            else:
                messagebox.showerror("Error", msg)

        unhide_all_btn = tk.Button(
            header_frame,
            text="👁 Unhide All",
            font=("Poppins", get_font_size(10), "bold"),
            bg=COLORS['success'],
            fg="white",
            bd=0,
            relief="flat",
            cursor="hand2",
            padx=15,
            pady=8,
            command=unhide_all_types
        )
        unhide_all_btn.pack(side="right", padx=(0, 10), pady=10)
        
        # Info bar
        info_frame = tk.Frame(content_frame, bg=COLORS['surface'])
        info_frame.pack(fill="x", padx=20, pady=(15, 10))
        
        tk.Label(
            info_frame,
            text="💡 Transaction types are automatically synced to all branches without app updates.",
            font=("Poppins", get_font_size(10)),
            bg=COLORS['surface'],
            fg=COLORS['muted']
        ).pack(side="left")
        
        nonlocal count_label
        count_label = tk.Label(
            info_frame,
            text="Loading...",
            font=("Poppins", get_font_size(10), "bold"),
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
            font=("Poppins", get_font_size(10)),
            rowheight=35
        )
        style.configure(
            "Trans.Treeview.Heading",
            background="#e5e7eb",
            foreground=COLORS['text'],
            font=("Poppins", get_font_size(10), "bold")
        )
        style.map("Trans.Treeview", background=[("selected", COLORS['secondary'])])
        
        # Create treeview
        columns = ("Order", "Name", "Lotes Required", "Status", "Hidden From", "Actions")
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
        tree.heading("Hidden From", text="Hidden From")
        tree.heading("Actions", text="Actions")

        # Define column widths
        tree.column("Order", width=50, anchor="center")
        tree.column("Name", width=260, anchor="w")
        tree.column("Lotes Required", width=100, anchor="center")
        tree.column("Status", width=90, anchor="center")
        tree.column("Hidden From", width=160, anchor="center")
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
                command=lambda: confirm_deactivate(trans_data)
            )
        else:
            menu.add_command(
                label="✅ Activate",
                command=lambda: toggle_status(trans_data, True)
            )

        menu.tk_popup(event.x_root, event.y_root)

    def toggle_status(trans_data, active):
        """Toggle transaction type active status."""
        success, msg = update_transaction_type(trans_data["id"], active=active)
        if success:
            refresh_transaction_list()
        else:
            messagebox.showerror("Error", msg)

    def confirm_deactivate(trans_data):
        """Confirm and deactivate a transaction type (soft-delete - the record and any
        existing uploaded data using this type are kept, it just stops appearing
        in branch upload dropdowns)."""
        if messagebox.askyesno(
            "Confirm Deactivate",
            f"Deactivate '{trans_data['name']}'?\n\n"
            "It will no longer appear in branch upload dropdowns, but existing "
            "records using it are not affected, and it can be reactivated anytime."
        ):
            success, msg = delete_transaction_type(trans_data["id"])
            if success:
                messagebox.showinfo("Deactivated", msg)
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
            font=("Poppins", get_font_size(14), "bold"),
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
            font=("Poppins", get_font_size(11), "bold"),
            bg=COLORS['surface'],
            fg=COLORS['text']
        ).pack(anchor="w", pady=(10, 5))
        
        name_entry = tk.Entry(
            form,
            font=("Poppins", get_font_size(11)),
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
            font=("Poppins", get_font_size(10)),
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
            font=("Poppins", get_font_size(10), "bold"),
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
            font=("Poppins", get_font_size(10), "bold"),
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
        dialog.geometry("450x560")
        dialog.configure(bg=COLORS['background'])
        dialog.grab_set()
        dialog.resizable(False, False)

        # Center dialog
        dialog.geometry(f"+{dash.winfo_rootx() + 200}+{dash.winfo_rooty() + 100}")

        # Header
        header = tk.Frame(dialog, bg='#7c3aed', height=50)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header,
            text="✏️ Edit Transaction Type",
            font=("Poppins", get_font_size(14), "bold"),
            bg='#7c3aed',
            fg="white"
        ).pack(pady=12, padx=20, anchor="w")

        # Footer (buttons) packed BEFORE the form and pinned to the bottom, so
        # Save/Cancel stay visible no matter how tall the form content grows -
        # a fixed dialog height plus a tall form has clipped buttons off-screen
        # before (see the Upload Memo popup fix earlier in this project).
        footer = tk.Frame(dialog, bg=COLORS['surface'])
        footer.pack(side="bottom", fill="x", padx=20, pady=20)

        # Form
        form = tk.Frame(dialog, bg=COLORS['surface'])
        form.pack(fill="both", expand=True, padx=20, pady=(20, 0))
        
        # Name field
        tk.Label(
            form,
            text="Transaction Type Name:",
            font=("Poppins", get_font_size(11), "bold"),
            bg=COLORS['surface'],
            fg=COLORS['text']
        ).pack(anchor="w", pady=(10, 5))
        
        name_entry = tk.Entry(
            form,
            font=("Poppins", get_font_size(11)),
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
            font=("Poppins", get_font_size(10)),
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
            font=("Poppins", get_font_size(10)),
            bg=COLORS['surface'],
            fg=COLORS['text'],
            activebackground=COLORS['surface'],
            selectcolor="white"
        )
        active_check.pack(anchor="w", pady=(5, 0))

        # Per-group visibility - independent of the Active flag above. A type
        # can stay globally active but be hidden from specific groups' branch
        # upload dropdowns (and that group's admin filter options).
        tk.Label(
            form,
            text="Visible to groups:",
            font=("Poppins", get_font_size(10), "bold"),
            bg=COLORS['surface'],
            fg=COLORS['text']
        ).pack(anchor="w", pady=(15, 5))

        current_hidden = set(trans_data.get("hidden_groups") or [])
        group_vars = {}
        groups_row = tk.Frame(form, bg=COLORS['surface'])
        groups_row.pack(anchor="w", fill="x")

        for key, label in [("group1", "Group 1"), ("group2", "Group 2"),
                            ("group3", "Group 3"), ("global_reliance", "Global Reliance")]:
            var = tk.BooleanVar(value=(key not in current_hidden))
            group_vars[key] = var
            tk.Checkbutton(
                groups_row,
                text=label,
                variable=var,
                font=("Poppins", get_font_size(9)),
                bg=COLORS['surface'],
                fg=COLORS['text'],
                activebackground=COLORS['surface'],
                selectcolor="white"
            ).pack(anchor="w")

        # Buttons (packed into footer, defined above form so it's always visible)
        btn_frame = footer

        def save_edit():
            name = name_entry.get().strip()
            if not name:
                messagebox.showerror("Error", "Please enter a transaction type name.")
                return

            hidden_groups = [key for key, var in group_vars.items() if not var.get()]

            success, msg = update_transaction_type(
                trans_data["id"],
                name=name,
                lotes_required=lotes_var.get(),
                active=active_var.get(),
                hidden_groups=hidden_groups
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
            font=("Poppins", get_font_size(10), "bold"),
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
            font=("Poppins", get_font_size(10), "bold"),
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
            font=("Poppins", get_font_size(16), "bold"),
            bg="#f1f5f9",
            fg=COLORS['text']
        ).pack(side="left", padx=20, pady=15)

        # Department selector row
        dept_row = tk.Frame(content_frame, bg=COLORS['surface'])
        dept_row.pack(fill="x", padx=20, pady=(10, 0))

        tk.Label(dept_row, text="Department:",
                 font=("Poppins", get_font_size(11), "bold"),
                 bg=COLORS['surface'], fg=COLORS['text']).pack(side="left", padx=(0, 10))

        dept_var = tk.StringVar()
        departments = list(DEPARTMENT_CONFIG.keys())
        dept_combo = ttk.Combobox(dept_row, textvariable=dept_var,
                                  values=departments, state="readonly",
                                  font=("Poppins", get_font_size(10)), width=35)
        dept_combo.pack(side="left")
        if departments:
            dept_combo.current(0)

        # Info label
        tk.Label(content_frame,
                 text="💡 Built-in types (from corporations.py) are shown in grey and cannot be deleted. "
                      "Custom types added here appear in green.",
                 font=("Poppins", get_font_size(9)),
                 bg=COLORS['surface'], fg=COLORS['muted'],
                 wraplength=700, justify="left").pack(anchor="w", padx=20, pady=(8, 0))

        # Table frame
        ho_table_frame = tk.Frame(content_frame, bg=COLORS['surface'])
        ho_table_frame.pack(fill="both", expand=True, padx=20, pady=10)

        ho_style = ttk.Style()
        ho_style.configure("HO.Treeview",
                           fieldbackground="white", background="white",
                           foreground=COLORS['text'],
                           font=("Poppins", get_font_size(10)), rowheight=32)
        ho_style.configure("HO.Treeview.Heading",
                           background="#e5e7eb", foreground=COLORS['text'],
                           font=("Poppins", get_font_size(10), "bold"))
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
                                  font=("Poppins", get_font_size(10)),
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
                     font=("Poppins", get_font_size(13), "bold"),
                     bg='#7c3aed', fg="white").pack(pady=12, padx=20, anchor="w")

            frm = tk.Frame(dialog, bg=COLORS['surface'])
            frm.pack(fill="both", expand=True, padx=20, pady=15)

            tk.Label(frm, text="Transaction Type Name:",
                     font=("Poppins", get_font_size(11), "bold"),
                     bg=COLORS['surface'], fg=COLORS['text']).pack(anchor="w", pady=(0, 5))

            entry = tk.Entry(frm, font=("Poppins", get_font_size(11)),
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
                      font=("Poppins", get_font_size(10), "bold"),
                      bg=COLORS['muted'], fg="white", bd=0, relief="flat",
                      cursor="hand2", padx=20, pady=8,
                      command=dialog.destroy).pack(side="left")
            tk.Button(btn_row, text="✅ Save",
                      font=("Poppins", get_font_size(10), "bold"),
                      bg='#7c3aed', fg="white", bd=0, relief="flat",
                      cursor="hand2", padx=25, pady=8,
                      command=do_save).pack(side="right")
            dialog.bind("<Return>", lambda e: do_save())

        tk.Button(toolbar, text="➕ Add Transaction Type",
                  font=("Poppins", get_font_size(10), "bold"),
                  bg='#7c3aed', fg="white", bd=0, relief="flat",
                  cursor="hand2", padx=15, pady=8,
                  command=show_add_ho_dialog).pack(side="left")

        tk.Button(toolbar, text="🔄 Refresh",
                  font=("Poppins", get_font_size(10), "bold"),
                  bg=COLORS['secondary'], fg="white", bd=0, relief="flat",
                  cursor="hand2", padx=15, pady=8,
                  command=refresh_ho_table).pack(side="left", padx=(10, 0))

        # Initial load
        refresh_ho_table()

    # ===== Manage Branches Page =====
    def show_manage_branches_page():
        """Show/hide branches per group - hidden branches disappear from that
        group's admin dashboard (Group 1/2/3, Global Reliance) specifically."""
        for widget in content_frame.winfo_children():
            widget.destroy()

        page_header = tk.Frame(content_frame, bg="#f1f5f9")
        page_header.pack(fill="x")

        tk.Label(
            page_header,
            text="🏬 Manage Branches",
            font=("Poppins", get_font_size(16), "bold"),
            bg="#f1f5f9",
            fg=COLORS['text']
        ).pack(side="left", padx=20, pady=15)

        tk.Label(content_frame,
                 text="💡 Click a row's Action to edit visibility. Group 1 branches offer a Group 1 / "
                      "Global Reliance choice, since Global Reliance is just a separate admin view over "
                      "Group 1's branches - a branch can stay visible to Group 1 while being hidden from "
                      "Global Reliance, or vice versa. Group 2 and Group 3 branches don't overlap with "
                      "anything, so they only offer their own group. Existing uploaded records are not affected.",
                 font=("Poppins", get_font_size(9)),
                 bg=COLORS['surface'], fg=COLORS['muted'],
                 wraplength=700, justify="left").pack(anchor="w", padx=20, pady=(8, 0))

        # Search box
        search_row = tk.Frame(content_frame, bg=COLORS['surface'])
        search_row.pack(fill="x", padx=20, pady=(10, 0))
        tk.Label(search_row, text="Search:", font=("Poppins", get_font_size(10), "bold"),
                 bg=COLORS['surface'], fg=COLORS['text']).pack(side="left", padx=(0, 8))
        branch_search_var = tk.StringVar()
        tk.Entry(search_row, textvariable=branch_search_var, font=("Poppins", get_font_size(10)),
                 relief="solid", bd=1, width=30).pack(side="left")

        # Table
        br_table_frame = tk.Frame(content_frame, bg=COLORS['surface'])
        br_table_frame.pack(fill="both", expand=True, padx=20, pady=10)

        br_style = ttk.Style()
        br_style.configure("BR.Treeview",
                           fieldbackground="white", background="white",
                           foreground=COLORS['text'],
                           font=("Poppins", get_font_size(10)), rowheight=32)
        br_style.configure("BR.Treeview.Heading",
                           background="#e5e7eb", foreground=COLORS['text'],
                           font=("Poppins", get_font_size(10), "bold"))
        br_style.map("BR.Treeview", background=[("selected", '#7c3aed')])

        br_tree = ttk.Treeview(br_table_frame,
                               columns=("Branch", "Corporations", "Hidden From", "Action"),
                               show="headings", style="BR.Treeview", height=16)
        br_tree.heading("Branch", text="Branch Name")
        br_tree.heading("Corporations", text="Corporations")
        br_tree.heading("Hidden From", text="Hidden From")
        br_tree.heading("Action", text="Action")
        br_tree.column("Branch", width=200, anchor="w")
        br_tree.column("Corporations", width=260, anchor="w")
        br_tree.column("Hidden From", width=160, anchor="center")
        br_tree.column("Action", width=110, anchor="center")
        br_tree.tag_configure("visible", foreground=COLORS['text'])
        br_tree.tag_configure("hidden", foreground="#ef4444")

        br_scrollbar = ttk.Scrollbar(br_table_frame, orient="vertical", command=br_tree.yview)
        br_tree.configure(yscrollcommand=br_scrollbar.set)
        br_tree.pack(side="left", fill="both", expand=True)
        br_scrollbar.pack(side="right", fill="y")

        br_count_label = tk.Label(content_frame, text="",
                                  font=("Poppins", get_font_size(10)),
                                  bg=COLORS['surface'], fg=COLORS['muted'])
        br_count_label.pack(anchor="w", padx=20, pady=(0, 15))

        all_branches_data = []
        GROUP_KEYS = [("group1", "Group 1"), ("group2", "Group 2"),
                      ("group3", "Group 3"), ("global_reliance", "Global Reliance")]
        group_labels = dict(GROUP_KEYS)
        short_labels = {"group1": "G1", "group2": "G2", "group3": "G3", "global_reliance": "GR"}

        def branch_hidden_groups(b):
            """Effective hidden-groups set, folding in the legacy global 'hidden' flag."""
            if b.get("hidden"):
                return set(short_labels.keys())
            return set(b.get("hidden_groups") or [])

        def relevant_group_keys(branch_data):
            """Which group checkboxes actually make sense for this branch.
            Group 1 and Global Reliance share the same branch roster (Global
            Reliance is just a separate admin lens over Group 1's branches),
            so only a Group 1 branch ever offers the Global Reliance option.
            Group 2/Group 3 branches don't overlap with anything, so they
            only offer their own group."""
            from corporations import group1_corporations, group2_corporations, group3_corporations
            corps = {c.strip().upper() for c in branch_data.get("corporations", [])}
            g1 = {c.upper() for c in group1_corporations}
            g2 = {c.upper() for c in group2_corporations}
            g3 = {c.upper() for c in group3_corporations}

            relevant = []
            if corps & g1:
                relevant.extend([("group1", "Group 1"), ("global_reliance", "Global Reliance")])
            if corps & g2:
                relevant.append(("group2", "Group 2"))
            if corps & g3:
                relevant.append(("group3", "Group 3"))

            # Corporation not mapped to a known group - fall back to showing
            # every option so the branch is still manageable rather than stuck.
            return relevant or GROUP_KEYS

        def refresh_branches_table():
            nonlocal all_branches_data
            all_branches_data = get_all_branches_with_status()
            render_branches_table()

        def render_branches_table():
            for item in br_tree.get_children():
                br_tree.delete(item)

            query = branch_search_var.get().strip().lower()
            visible_count = 0
            hidden_count = 0

            for b in all_branches_data:
                if query and query not in b["branch"].lower():
                    continue
                hidden_groups = branch_hidden_groups(b)
                if hidden_groups:
                    hidden_count += 1
                else:
                    visible_count += 1
                hidden_from = ", ".join(short_labels.get(g, g) for g in sorted(hidden_groups)) or "—"
                corps = ", ".join(b.get("corporations", [])) or "—"
                br_tree.insert("", "end", iid=b["branch"], values=(
                    b["branch"], corps, hidden_from, "✏️ Edit"
                ), tags=("hidden" if hidden_groups else "visible",))

            br_count_label.config(
                text=f"Total: {len(all_branches_data)}  |  Fully/partly visible: {visible_count}  |  "
                     f"Hidden from at least one group: {hidden_count}"
            )

        def show_branch_visibility_dialog(branch_data):
            dialog = tk.Toplevel(dash)
            dialog.title("✏️ Branch Visibility")
            dialog.geometry("400x400")
            dialog.configure(bg=COLORS['background'])
            dialog.grab_set()
            dialog.resizable(False, False)
            dialog.geometry(f"+{dash.winfo_rootx() + 200}+{dash.winfo_rooty() + 150}")

            header = tk.Frame(dialog, bg='#7c3aed', height=50)
            header.pack(fill="x")
            header.pack_propagate(False)
            tk.Label(header, text=f"✏️ {branch_data['branch']}", font=("Poppins", get_font_size(13), "bold"),
                     bg='#7c3aed', fg="white").pack(pady=12, padx=20, anchor="w")

            footer = tk.Frame(dialog, bg=COLORS['surface'])
            footer.pack(side="bottom", fill="x", padx=20, pady=20)

            form = tk.Frame(dialog, bg=COLORS['surface'])
            form.pack(fill="both", expand=True, padx=20, pady=(20, 0))

            tk.Label(form, text="Visible to groups:", font=("Poppins", get_font_size(10), "bold"),
                     bg=COLORS['surface'], fg=COLORS['text']).pack(anchor="w", pady=(0, 5))

            current_hidden = branch_hidden_groups(branch_data)
            group_vars = {}
            for key, label in relevant_group_keys(branch_data):
                var = tk.BooleanVar(value=(key not in current_hidden))
                group_vars[key] = var
                tk.Checkbutton(
                    form, text=label, variable=var,
                    font=("Poppins", get_font_size(10)),
                    bg=COLORS['surface'], fg=COLORS['text'],
                    activebackground=COLORS['surface'], selectcolor="white"
                ).pack(anchor="w", pady=4)

            def do_save():
                hidden_groups = [key for key, var in group_vars.items() if not var.get()]
                success, msg = set_branch_hidden_groups(branch_data["branch"], hidden_groups)
                if success:
                    branch_data["hidden_groups"] = hidden_groups
                    branch_data["hidden"] = False
                    dialog.destroy()
                    render_branches_table()
                else:
                    messagebox.showerror("Error", msg)

            tk.Button(footer, text="Cancel", font=("Poppins", get_font_size(10), "bold"),
                      bg=COLORS['muted'], fg="white", bd=0, relief="flat", cursor="hand2",
                      padx=20, pady=8, command=dialog.destroy).pack(side="left")
            tk.Button(footer, text="✅ Save", font=("Poppins", get_font_size(10), "bold"),
                      bg='#7c3aed', fg="white", bd=0, relief="flat", cursor="hand2",
                      padx=25, pady=8, command=do_save).pack(side="right")

        def on_branch_click(event):
            item_id = br_tree.identify_row(event.y)
            col = br_tree.identify_column(event.x)
            if not item_id or col != "#4":
                return
            branch_data = next((b for b in all_branches_data if b["branch"] == item_id), None)
            if branch_data:
                show_branch_visibility_dialog(branch_data)

        br_tree.bind("<ButtonRelease-1>", on_branch_click)
        branch_search_var.trace_add("write", lambda *a: render_branches_table())

        def unhide_all():
            if not messagebox.askyesno(
                "Confirm Unhide All",
                "Make every branch visible to every group again? This clears all "
                "per-group and legacy hide settings."
            ):
                return
            success, msg = unhide_all_branches()
            if success:
                messagebox.showinfo("Done", msg)
                refresh_branches_table()
            else:
                messagebox.showerror("Error", msg)

        # Toolbar
        br_toolbar = tk.Frame(content_frame, bg=COLORS['surface'])
        br_toolbar.pack(fill="x", padx=20, pady=(0, 15))
        tk.Button(br_toolbar, text="🔄 Refresh",
                  font=("Poppins", get_font_size(10), "bold"),
                  bg=COLORS['secondary'], fg="white", bd=0, relief="flat",
                  cursor="hand2", padx=15, pady=8,
                  command=refresh_branches_table).pack(side="left")
        tk.Button(br_toolbar, text="👁 Unhide All",
                  font=("Poppins", get_font_size(10), "bold"),
                  bg=COLORS['success'], fg="white", bd=0, relief="flat",
                  cursor="hand2", padx=15, pady=8,
                  command=unhide_all).pack(side="left", padx=(10, 0))

        refresh_branches_table()

    # ===== Manage Departments Page =====
    def show_manage_departments_page():
        """Show/hide Head Office departments - hidden ones disappear from the
        department dropdown in the Head Office upload/document popups."""
        for widget in content_frame.winfo_children():
            widget.destroy()

        page_header = tk.Frame(content_frame, bg="#f1f5f9")
        page_header.pack(fill="x")
        tk.Label(
            page_header,
            text="🏛️ Manage Head Office Departments",
            font=("Poppins", get_font_size(16), "bold"),
            bg="#f1f5f9",
            fg=COLORS['text']
        ).pack(side="left", padx=20, pady=15)

        tk.Label(content_frame,
                 text="💡 Hidden departments disappear from the department picker in Head Office "
                      "upload/document popups. Existing uploaded records are not affected.",
                 font=("Poppins", get_font_size(9)),
                 bg=COLORS['surface'], fg=COLORS['muted'],
                 wraplength=700, justify="left").pack(anchor="w", padx=20, pady=(8, 0))

        dept_table_frame = tk.Frame(content_frame, bg=COLORS['surface'])
        dept_table_frame.pack(fill="both", expand=True, padx=20, pady=10)

        dept_style = ttk.Style()
        dept_style.configure("Dept.Treeview",
                             fieldbackground="white", background="white",
                             foreground=COLORS['text'],
                             font=("Poppins", get_font_size(10)), rowheight=32)
        dept_style.configure("Dept.Treeview.Heading",
                             background="#e5e7eb", foreground=COLORS['text'],
                             font=("Poppins", get_font_size(10), "bold"))
        dept_style.map("Dept.Treeview", background=[("selected", '#7c3aed')])

        dept_tree = ttk.Treeview(dept_table_frame,
                                 columns=("Department", "Status", "Action"),
                                 show="headings", style="Dept.Treeview", height=14)
        dept_tree.heading("Department", text="Department")
        dept_tree.heading("Status", text="Status")
        dept_tree.heading("Action", text="Action")
        dept_tree.column("Department", width=380, anchor="w")
        dept_tree.column("Status", width=120, anchor="center")
        dept_tree.column("Action", width=120, anchor="center")
        dept_tree.tag_configure("visible", foreground=COLORS['text'])
        dept_tree.tag_configure("hidden", foreground="#ef4444")

        dept_scrollbar = ttk.Scrollbar(dept_table_frame, orient="vertical", command=dept_tree.yview)
        dept_tree.configure(yscrollcommand=dept_scrollbar.set)
        dept_tree.pack(side="left", fill="both", expand=True)
        dept_scrollbar.pack(side="right", fill="y")

        dept_count_label = tk.Label(content_frame, text="",
                                    font=("Poppins", get_font_size(10)),
                                    bg=COLORS['surface'], fg=COLORS['muted'])
        dept_count_label.pack(anchor="w", padx=20, pady=(0, 15))

        all_departments_data = []

        def refresh_departments_table():
            nonlocal all_departments_data
            all_departments_data = get_all_departments_with_status()
            render_departments_table()

        def render_departments_table():
            for item in dept_tree.get_children():
                dept_tree.delete(item)

            visible_count = 0
            hidden_count = 0
            for d in all_departments_data:
                is_hidden = d.get("hidden", False)
                if is_hidden:
                    hidden_count += 1
                else:
                    visible_count += 1
                status_text = "🚫 Hidden" if is_hidden else "✅ Visible"
                action_text = "👁 Unhide" if is_hidden else "🙈 Hide"
                dept_tree.insert("", "end", iid=d["department"], values=(
                    d["department"], status_text, action_text
                ), tags=("hidden" if is_hidden else "visible",))

            dept_count_label.config(
                text=f"Total: {len(all_departments_data)}  |  Visible: {visible_count}  |  Hidden: {hidden_count}"
            )

        def on_department_click(event):
            item_id = dept_tree.identify_row(event.y)
            col = dept_tree.identify_column(event.x)
            if not item_id or col != "#3":
                return
            dept_name = item_id
            current = next((d for d in all_departments_data if d["department"] == dept_name), None)
            if not current:
                return
            new_hidden = not current.get("hidden", False)
            action_word = "hide" if new_hidden else "unhide"
            if messagebox.askyesno(
                f"Confirm {action_word.capitalize()}",
                f"{action_word.capitalize()} '{dept_name}' from the Head Office department picker?"
            ):
                success, msg = set_department_hidden(dept_name, new_hidden)
                if success:
                    current["hidden"] = new_hidden
                    render_departments_table()
                else:
                    messagebox.showerror("Error", msg)

        dept_tree.bind("<ButtonRelease-1>", on_department_click)

        dept_toolbar = tk.Frame(content_frame, bg=COLORS['surface'])
        dept_toolbar.pack(fill="x", padx=20, pady=(0, 15))
        tk.Button(dept_toolbar, text="🔄 Refresh",
                  font=("Poppins", get_font_size(10), "bold"),
                  bg=COLORS['secondary'], fg="white", bd=0, relief="flat",
                  cursor="hand2", padx=15, pady=8,
                  command=refresh_departments_table).pack(side="left")

        refresh_departments_table()

    # ===== System Settings Page =====
    def show_system_settings_page():
        """Feature toggles for the whole system, e.g. Memo Board on/off."""
        for widget in content_frame.winfo_children():
            widget.destroy()

        page_header = tk.Frame(content_frame, bg="#f1f5f9")
        page_header.pack(fill="x")
        tk.Label(
            page_header,
            text="⚙️ System Settings",
            font=("Poppins", get_font_size(16), "bold"),
            bg="#f1f5f9",
            fg=COLORS['text']
        ).pack(side="left", padx=20, pady=15)

        settings_body = tk.Frame(content_frame, bg=COLORS['surface'])
        settings_body.pack(fill="both", expand=True, padx=20, pady=20)

        def make_toggle_row(title, description, setting_key, default=True):
            """One feature-flag row: title/description on the left, a live
            Enabled/Disabled label + checkbox on the right. Backed by the
            single System_Config/settings document (get/set_system_setting)."""
            row = tk.Frame(settings_body, bg="white", relief="solid", bd=1)
            row.pack(fill="x", pady=6)

            info = tk.Frame(row, bg="white")
            info.pack(side="left", fill="both", expand=True, padx=15, pady=12)
            tk.Label(info, text=title, font=("Poppins", get_font_size(12), "bold"),
                     bg="white", fg=COLORS['text'], anchor="w").pack(fill="x")
            tk.Label(info, text=description, font=("Poppins", get_font_size(9)),
                     bg="white", fg=COLORS['muted'], anchor="w", justify="left",
                     wraplength=520).pack(fill="x", pady=(2, 0))

            enabled_var = tk.BooleanVar(value=get_system_setting(setting_key, default))

            toggle_frame = tk.Frame(row, bg="white")
            toggle_frame.pack(side="right", padx=15, pady=12)

            status_label = tk.Label(toggle_frame, text="", font=("Poppins", get_font_size(9), "bold"),
                                    bg="white", fg=COLORS['muted'])
            status_label.pack(side="left", padx=(0, 8))

            def update_status_label():
                status_label.config(
                    text="Enabled" if enabled_var.get() else "Disabled",
                    fg=COLORS['success'] if enabled_var.get() else COLORS['danger']
                )

            def on_toggle():
                success, msg = set_system_setting(setting_key, enabled_var.get())
                if not success:
                    messagebox.showerror("Error", msg)
                    enabled_var.set(not enabled_var.get())
                else:
                    update_status_label()

            tk.Checkbutton(toggle_frame, variable=enabled_var, font=("Poppins", get_font_size(12)),
                           bg="white", activebackground="white", selectcolor="white",
                           command=on_toggle).pack(side="left")

            update_status_label()

        make_toggle_row(
            "📋 Memo Board",
            "When off, the Upload Memo / View Memos buttons (admin) and Memo Board "
            "(branch sidebar) disappear system-wide.",
            'memo_board_enabled'
        )

        make_toggle_row(
            "🏢 Head Office",
            "When off, the Head Office button disappears from every admin dashboard's sidebar.",
            'head_office_button_enabled'
        )

    # ===== Sidebar Menu Buttons =====
    def create_menu_button(parent, text, command, is_selected=False):
        bg = '#7c3aed' if is_selected else COLORS['surface']
        fg = "white" if is_selected else COLORS['text']
        
        btn = tk.Button(
            parent,
            text=text,
            font=("Poppins", get_font_size(11)),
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
    menu_buttons = []

    def set_active_menu(active_btn):
        for btn in menu_buttons:
            selected = (btn is active_btn)
            btn.config(bg='#7c3aed' if selected else COLORS['surface'],
                       fg="white" if selected else COLORS['text'])

    def go_transaction_types():
        show_transaction_types_page()
        set_active_menu(trans_btn)

    def go_head_office_transactions():
        show_head_office_transactions_page()
        set_active_menu(ho_trans_btn)

    def go_manage_branches():
        show_manage_branches_page()
        set_active_menu(branches_btn)

    def go_manage_departments():
        show_manage_departments_page()
        set_active_menu(departments_btn)

    def go_system_settings():
        show_system_settings_page()
        set_active_menu(settings_btn)

    trans_btn = create_menu_button(sidebar, "📑 Transaction Types", go_transaction_types, True)
    ho_trans_btn = create_menu_button(sidebar, "🏢 Head Office Transactions", go_head_office_transactions)
    branches_btn = create_menu_button(sidebar, "🏬 Manage Branches", go_manage_branches)
    departments_btn = create_menu_button(sidebar, "🏛️ Manage Departments", go_manage_departments)
    settings_btn = create_menu_button(sidebar, "⚙️ System Settings", go_system_settings)
    menu_buttons.extend([trans_btn, ho_trans_btn, branches_btn, departments_btn, settings_btn])
    
    # Separator
    tk.Frame(sidebar, bg=COLORS['border'], height=1).pack(fill="x", padx=15, pady=15)
    
    # Info section
    tk.Label(
        sidebar,
        text="System Info",
        font=("Poppins", get_font_size(10), "bold"),
        bg=COLORS['surface'],
        fg=COLORS['muted']
    ).pack(padx=15, anchor="w")
    
    tk.Label(
        sidebar,
        text="Version: 1.0.0",
        font=("Poppins", get_font_size(9)),
        bg=COLORS['surface'],
        fg=COLORS['muted']
    ).pack(padx=15, pady=(5, 0), anchor="w")
    
    # Logout button at bottom
    logout_frame = tk.Frame(sidebar, bg=COLORS['surface'])
    logout_frame.pack(side="bottom", fill="x", padx=10, pady=20)
    
    def logout():
        if messagebox.askyesno("Logout", "Are you sure you want to logout?"):
            dash.destroy()
            import login_gui
            login_gui.main()
    
    tk.Button(
        logout_frame,
        text="🚪 Logout",
        font=("Poppins", get_font_size(10), "bold"),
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
