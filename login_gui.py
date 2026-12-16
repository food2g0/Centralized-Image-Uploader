import tkinter as tk
from tkinter import messagebox
import os

try:
    from auth import login_user
    from dashboard import open_dashboard
    from firebase_config import db  # Firestore instance
    from firebase_admin.firestore import FieldFilter
    from password_utils import verify_password
    from version_gate import check_minimum_version
except Exception as import_err:
    print(f"[login_gui.py] Import error: {import_err}")

CREDENTIALS_FILE = "saved_credentials.txt"

def save_credentials(username, password):
    try:
        with open(CREDENTIALS_FILE, "w") as f:
            f.write(f"{username}\n{password}")
    except Exception as e:
        print(f"[login_gui.py] Failed to save credentials: {e}")

def load_credentials():
    if os.path.exists(CREDENTIALS_FILE):
        try:
            with open(CREDENTIALS_FILE, "r") as f:
                lines = f.readlines()
                if len(lines) >= 2:
                    return lines[0].strip(), lines[1].strip()
        except Exception as e:
            print(f"[login_gui.py] Failed to load credentials: {e}")
    return "", ""

def _check_login(collection_name, username, password):
    """Shared by all three account types below: match by username only
    (password can't be an exact-match query filter once some records are
    hashed and some still hold legacy plaintext), then verify in Python -
    accepts either. Does NOT rewrite a legacy-plaintext match to a hash:
    this app is frozen (no more builds), so any account whose password got
    hashed would become unreadable here forever. New accounts created via
    the web (see admins.py/branch_accounts.py there) are hashed from
    creation and are web-only by design."""
    docs = db.collection(collection_name) \
        .where(filter=FieldFilter("username", "==", username)).stream()
    for doc in docs:
        data = doc.to_dict()
        stored = data.get("password", "")
        if not verify_password(stored, password):
            continue
        return data
    return None

def check_admin_login(username, password):
    try:
        return _check_login("Admin", username, password)
    except Exception as e:
        print(f"[login_gui.py] Error checking admin login: {e}")
        return None

def check_user_login(username, password):
    try:
        return _check_login("Users_db", username, password)
    except Exception as e:
        print(f"[login_gui.py] Error checking user login: {e}")
        return None

def check_head_office_login(username, password):
    """Check if user exists in Head_Office_USR collection"""
    try:
        return _check_login("Head_Office_USR", username, password)
    except Exception as e:
        print(f"[login_gui.py] Error checking head office login: {e}")
        return None

def show_group_selection_for_supervisor(supervisor_data):
    """Show group selection dialog for supervisor accounts (full access to all groups)"""
    selection_root = tk.Tk()
    selection_root.title("Select Group - Supervisor")
    selection_root.geometry("600x650")
    selection_root.resizable(False, False)

    bg_color = "#f8fafc"
    header_color = "#0f172a"
    button_color = "#2563eb"
    button_hover = "#1d4ed8"
    selection_root.configure(bg=bg_color)

    selected_group = [None]

    header_frame = tk.Frame(selection_root, bg=header_color, height=140)
    header_frame.pack(fill="x", padx=0, pady=0)
    header_frame.pack_propagate(False)

    tk.Label(
        header_frame,
        text="Select a Group to Access",
        font=("Arial", 24, "bold"),
        bg=header_color,
        fg="white",
        wraplength=550
    ).pack(pady=(15, 10))

    tk.Label(
        header_frame,
        text=f"Welcome, {supervisor_data.get('username', 'Supervisor')}!",
        font=("Arial", 12),
        bg=header_color,
        fg="#cbd5e1",
        wraplength=550
    ).pack(pady=(5, 15))

    content_frame = tk.Frame(selection_root, bg=bg_color)
    content_frame.pack(fill="both", expand=True, padx=40, pady=40)

    def select_group(group_name):
        selected_group[0] = group_name
        selection_root.destroy()

    groups = [
        ("Group 1", "group 1", "📊"),
        ("Group 2", "group 2", "📈"),
        ("Group 3", "group 3", "📉"),
        ("Global Reliance", "global reliance", "🌐")
    ]

    for display_name, group_value, icon in groups:
        btn_frame = tk.Frame(content_frame, bg="white", relief="solid", bd=1)
        btn_frame.pack(fill="x", pady=10)

        btn = tk.Button(
            btn_frame,
            text=f"{icon}  {display_name}",
            font=("Arial", 14, "bold"),
            bg=button_color,
            fg="white",
            width=30,
            height=3,
            relief="flat",
            cursor="hand2",
            command=lambda g=group_value: select_group(g),
            activebackground=button_hover,
            activeforeground="white"
        )
        btn.pack(fill="both", expand=True, padx=0, pady=0)

        def on_enter(event, b=btn):
            b.config(bg=button_hover)

        def on_leave(event, b=btn):
            b.config(bg=button_color)

        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)

    selection_root.mainloop()

    if selected_group[0]:
        try:
            if selected_group[0] == 'group 1':
                from admin_dashboard_group1 import open_admin_dashboard_group1
                open_admin_dashboard_group1(supervisor_data, switch_group_callback=lambda: show_group_selection_for_supervisor(supervisor_data))
            elif selected_group[0] == 'group 2':
                from admin_dashboard_group2 import open_admin_dashboard_group2
                open_admin_dashboard_group2(supervisor_data, switch_group_callback=lambda: show_group_selection_for_supervisor(supervisor_data))
            elif selected_group[0] == 'group 3':
                from admin_dashboard import open_admin_dashboard_group3
                open_admin_dashboard_group3(supervisor_data, switch_group_callback=lambda: show_group_selection_for_supervisor(supervisor_data))
            elif selected_group[0] == 'global reliance':
                from admin_dashboard_global_reliance import open_admin_dashboard_global_reliance
                open_admin_dashboard_global_reliance(supervisor_data, switch_group_callback=lambda: show_group_selection_for_supervisor(supervisor_data))
        except Exception as e:
            print(f"[login_gui.py] Error opening dashboard: {e}")
            messagebox.showerror("Dashboard Error", f"Could not open dashboard: {e}")


def main():
    global root
    root = tk.Tk()
    root.title("Record Management System")
    root.geometry("500x400")
    root.resizable(False, False)

    tk.Label(root, text="Record Management System", font=("Arial", 14, "bold")).pack(pady=20)

    form_frame = tk.Frame(root)
    form_frame.pack(pady=10)

    tk.Label(form_frame, text="Username:", font=("Arial", 10)).grid(row=0, column=0, padx=10, pady=10, sticky="e")
    entry_username = tk.Entry(form_frame, width=25, font=("Arial", 10))
    entry_username.grid(row=0, column=1, padx=10, pady=10)

    tk.Label(form_frame, text="Password:", font=("Arial", 10)).grid(row=1, column=0, padx=10, pady=10, sticky="e")
    entry_password = tk.Entry(form_frame, show="*", width=25, font=("Arial", 10))
    entry_password.grid(row=1, column=1, padx=10, pady=10)

    remember_var = tk.BooleanVar()
    remember_check = tk.Checkbutton(root, text="Remember Me", variable=remember_var, font=("Arial", 9))
    remember_check.pack()

    # Load saved credentials
    saved_user, saved_pass = load_credentials()
    entry_username.insert(0, saved_user)
    entry_password.insert(0, saved_pass)
    if saved_user and saved_pass:
        remember_var.set(True)

    def on_login():
        global next_screen, next_user_data
        username = entry_username.get().strip()
        password = entry_password.get().strip()

        if not username or not password:
            messagebox.showwarning("Missing Info", "Please enter both username and password.")
            return

        # Server-side floor, independent of main.py's GitHub-release
        # updater (which fails open on network errors and can't catch an
        # install old enough to predate that check entirely) - see
        # version_gate.py. Blocks before any credential check even runs.
        try:
            blocked, local_ver, min_ver, message = check_minimum_version()
        except Exception as e:
            print(f"[login_gui.py] version_gate check errored, failing open: {e}")
            blocked, message = False, None
        if blocked:
            messagebox.showerror("Update Required", message)
            return

        if remember_var.get():
            save_credentials(username, password)
        else:
            if os.path.exists(CREDENTIALS_FILE):
                os.remove(CREDENTIALS_FILE)

        # 1. Try Admin login
        admin_data = check_admin_login(username, password)
        if admin_data:
            group = admin_data.get('group', 'Unknown Group')
            messagebox.showinfo("Login Success", f"Welcome Admin of {group}!")
            root.destroy()
            next_screen = 'admin'
            next_user_data = admin_data
            return

        # 2. Try Head Office login
        head_office_data = check_head_office_login(username, password)
        if head_office_data:
            # Check if user has role "nda"
            user_role = head_office_data.get('role', '').lower()
            if user_role == 'super_admin':
                messagebox.showinfo("Login Success", "Welcome Super Admin!")
                root.destroy()
                next_screen = 'super_admin'
                next_user_data = head_office_data
                return
            elif user_role == 'nda':
                messagebox.showinfo("Login Success", f"Welcome Cash Management A/R!")
                root.destroy()
                next_screen = 'nda_cash_management'
                next_user_data = head_office_data
                return
            else:
                messagebox.showinfo("Login Success", f"Welcome Head Office User!")
                root.destroy()
                next_screen = 'head_office'
                next_user_data = head_office_data
                return

        # 3. Try Branch user login
        user_data = check_user_login(username, password)
        if user_data:
            messagebox.showinfo("Login Success", f"Welcome {user_data.get('branch', 'User')}!")
            root.destroy()
            next_screen = 'dashboard'
            next_user_data = user_data
            return

        # 4. If no match
        messagebox.showerror("Login Failed", "Invalid credentials.")

    tk.Button(root, text="Login", font=("Arial", 10, "bold"), width=20, command=on_login).pack(pady=20)

    print("[login_gui.py] Login window should now be visible.")
    global next_screen, next_user_data
    next_screen = None
    next_user_data = None
    root.mainloop()

    # Route based on user type
    if next_screen == 'admin':
        try:
            group = next_user_data.get('group', '').lower()
            role = next_user_data.get('role', '').lower()

            if role == 'supervisor':
                show_group_selection_for_supervisor(next_user_data)
            elif group == 'group 1':
                from admin_dashboard_group1 import open_admin_dashboard_group1
                open_admin_dashboard_group1(next_user_data)
            elif group == 'group 2':
                from admin_dashboard_group2 import open_admin_dashboard_group2
                open_admin_dashboard_group2(next_user_data)
            elif group == 'group 3':
                from admin_dashboard import open_admin_dashboard_group3
                open_admin_dashboard_group3(next_user_data)
            elif group == 'global reliance' or group == 'global reliance management and holdings corp':
                from admin_dashboard_global_reliance import open_admin_dashboard_global_reliance
                open_admin_dashboard_global_reliance(next_user_data)
            else:
                from admin_dashboard import open_admin_dashboard_group3
                open_admin_dashboard_group3(next_user_data)
        except Exception as admin_err:
            print(f"[login_gui.py] Error opening admin dashboard: {admin_err}")
            messagebox.showerror("Admin Dashboard Error", f"Could not open admin dashboard: {admin_err}")

    elif next_screen == 'super_admin':
        try:
            print(f"[login_gui.py] Attempting to open super admin dashboard with user data: {next_user_data}")
            from super_admin_dashboard import open_super_admin_dashboard
            open_super_admin_dashboard(next_user_data)
        except ImportError as import_err:
            print(f"[login_gui.py] Import error for super admin dashboard: {import_err}")
            messagebox.showerror("Import Error", "Could not import super_admin_dashboard module. Please ensure the file exists.")
        except Exception as super_admin_err:
            print(f"[login_gui.py] Error opening super admin dashboard: {super_admin_err}")
            messagebox.showerror("Super Admin Dashboard Error", f"Could not open super admin dashboard: {super_admin_err}")

    elif next_screen == 'nda_cash_management':
        try:
            print(f"[login_gui.py] Attempting to open cash management for NDA user with data: {next_user_data}")
            # Import and open cash management module
            from cashmanagement import open_cash_management
            open_cash_management(next_user_data)
        except ImportError as import_err:
            print(f"[login_gui.py] Import error for cash management: {import_err}")
            messagebox.showerror("Import Error", "Could not import cashmanagement module. Please ensure the file exists.")
        except Exception as cash_mgmt_err:
            print(f"[login_gui.py] Error opening cash management: {cash_mgmt_err}")
            print(f"[login_gui.py] User data type: {type(next_user_data)}")
            messagebox.showerror("Cash Management Error", f"Could not open cash management: {cash_mgmt_err}")

    elif next_screen == 'head_office':
        try:
            print(f"[login_gui.py] Attempting to open head office dashboard with user data: {next_user_data}")
            # Import the main dashboard function that accepts user_data
            from head_office_dashboard import open_head_office_dashboard
            open_head_office_dashboard(next_user_data)
        except ImportError as import_err:
            print(f"[login_gui.py] Import error for head office dashboard: {import_err}")
            messagebox.showerror("Import Error", "Could not import head_office_dashboard module. Please ensure the file exists.")
        except Exception as head_office_err:
            print(f"[login_gui.py] Error opening head office dashboard: {head_office_err}")
            print(f"[login_gui.py] User data type: {type(next_user_data)}")
            messagebox.showerror("Head Office Dashboard Error", f"Could not open head office dashboard: {head_office_err}")

    elif next_screen == 'dashboard' and next_user_data:
        open_dashboard(next_user_data)

if __name__ == "__main__":
    try:
        main()
    except Exception as main_err:
        print(f"[login_gui.py] Error in main(): {main_err}")
