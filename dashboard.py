import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkcalendar import DateEntry
import os
import time
import datetime
import io
import json
import requests
import webbrowser
from firebase_config import storage, db, update_branch_index, get_transaction_type_names, is_lotes_required
from firebase_admin import firestore
from PIL import Image, ImageTk  # For viewing image


# --- Memo Board "read" tracking (local, per-branch on this machine) ---
MEMO_READ_STATE_FILE = "memo_read_state.json"


def _load_memo_read_state():
    try:
        if os.path.exists(MEMO_READ_STATE_FILE):
            with open(MEMO_READ_STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        print(f"[dashboard.py] Could not load memo read state: {e}")
    return {}


def _save_memo_read_state(state):
    try:
        with open(MEMO_READ_STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f)
    except Exception as e:
        print(f"[dashboard.py] Could not save memo read state: {e}")


def get_last_read_memo_time(branch_key):
    return _load_memo_read_state().get(branch_key)


def set_last_read_memo_time(branch_key, iso_timestamp):
    state = _load_memo_read_state()
    state[branch_key] = iso_timestamp
    _save_memo_read_state(state)


def count_unread_memos(memos, branch_key):
    """New memo = posted after this branch's last 'Mark as Read' click.
    Never marked as read yet -> every memo currently on the board counts."""
    last_read_str = get_last_read_memo_time(branch_key)
    if not last_read_str:
        return len(memos)

    try:
        last_read = datetime.datetime.fromisoformat(last_read_str)
    except Exception:
        return len(memos)

    count = 0
    for memo in memos:
        uploaded_at = memo.get('uploaded_at')
        if not uploaded_at:
            continue
        try:
            if uploaded_at > last_read:
                count += 1
        except TypeError:
            # tz-naive/aware mismatch - treat as unread rather than hide it
            count += 1
    return count



def open_dashboard(user_data):
    branch = user_data["branch"]
    corporation = user_data.get("corporations", "Unknown Corporation")

    def upload_images():
        files = filedialog.askopenfilenames(filetypes=[("Image Files",
                                                        "*.bmp;*.dib;*.jpeg;*.jpg;*.jpe;*.jfif;*.png;*.webp;*.pbm;*.pgm;*.ppm;*.pnm;*.tiff;*.tif;*.ras;*.sgi;*.tga;*.docx")])
        if not files:
            return

        max_size_bytes = 50 * 1024 * 1024
        oversized_files = []
        valid_files = []

        for file_path in files:
            if os.path.getsize(file_path) <= max_size_bytes:
                valid_files.append(file_path)
            else:
                oversized_files.append(os.path.basename(file_path))

        if not valid_files:
            messagebox.showwarning("All Files Too Large", "All selected files exceed the 50MB size limit.")
            return

        if oversized_files:
            messagebox.showwarning("Some Files Skipped",
                                   f"The following files were skipped for exceeding 50MB:\n\n" + "\n".join(
                                       oversized_files))

        def confirm_upload():
            confirmed_transaction = transaction_var.get()
            confirmed_date = date_var.get()
            uploaded = 0
            confirm_win.destroy()

            # ✅ FIXED: Safely get Palawan reference number
            palawan_ref = ""
            try:
                if hasattr(palawan_field_frame, 'palawan_entry') and palawan_field_frame.palawan_entry.winfo_exists():
                    palawan_ref = palawan_field_frame.palawan_entry.get().strip()
            except:
                palawan_ref = ""

            # Show progress bar and initialize
            progress_bar.pack(pady=(0, 10))
            progress_bar['maximum'] = len(valid_files)
            progress_bar['value'] = 0
            progress_label.config(text=f"Uploading 0/{len(valid_files)} images...")
            canvas.update_idletasks()

            uploaded_by = name_var.get().strip()
            if not uploaded_by:
                messagebox.showerror("Missing Name", "Please enter your name before uploading.")
                progress_bar.pack_forget()
                return

            for idx, file_path in enumerate(valid_files, 1):
                try:
                    filename = os.path.basename(file_path)
                    timestamp = str(int(time.time()))
                    branch_folder = branch if branch else "Unknown_Branch"
                    storage_path = f"{branch_folder}/{confirmed_date}_{timestamp}_{filename}"

                    # ✅ NEW: Try Admin SDK upload method first
                    from firebase_config import upload_file_with_admin_sdk, get_download_url_with_fallback, \
                        test_url_accessibility, fix_content_type_after_pyrebase_upload

                    try:
                        print(f"🔄 Trying Admin SDK upload for {filename}")
                        url = upload_file_with_admin_sdk(file_path, storage_path)
                        print(f"✅ Admin SDK upload successful for {filename}")
                    except Exception as admin_error:
                        print(f"⚠️ Admin SDK upload failed: {admin_error}")
                        print(f"🔄 Falling back to Pyrebase upload for {filename}")
                        # Fallback to Pyrebase method
                        upload_result = storage.child(storage_path).put(file_path)
                        print(f"✅ Pyrebase upload completed for {filename}")
                        fix_content_type_after_pyrebase_upload(storage_path, filename)
                        print(f"🔄 Generating download URL for {filename}")
                        url = get_download_url_with_fallback(storage_path)

                    # Test if the URL actually works
                    if test_url_accessibility(url):
                        print(f"✅ Upload successful - URL verified: {filename}")
                    else:
                        print(f"⚠️ Upload successful but URL may not be accessible: {filename}")

                    # ✅ Build doc_data - works for ALL transaction types
                    doc_data = {
                        "branch": branch,
                        "transaction_type": confirmed_transaction,
                        "date": confirmed_date,
                        "uploaded_by": uploaded_by,
                        "image_url": url,
                        "storage_path": storage_path,
                        "filename": filename,
                        "timestamp": datetime.datetime.now(),
                        "corporations": corporation,
                    }

                    # Only add palawan_reference if it's not empty (for any transaction type)
                    if palawan_ref:
                        doc_data["palawan_reference"] = palawan_ref

                    db.collection("Uploaded_Images").add(doc_data)
                    
                    # Update Branches_Index for fast admin dashboard loading
                    update_branch_index(branch, corporation)
                    
                    uploaded += 1
                    progress_label.config(text=f"Uploading {uploaded}/{len(valid_files)} images...")
                    canvas.update_idletasks()
                    print(f"✅ Database record created for {filename}")
                    print(f"✅ Final working URL: {url}")

                except Exception as e:
                    print(f"🔥 Upload error for {filename}: {e}")
                    messagebox.showerror("Upload Failed", f"Error uploading {filename}: {str(e)}")

            progress_label.config(text="Upload complete!")
            messagebox.showinfo("Upload Complete", "Images uploaded successfully!")

        def view_image(path):
            img_win = tk.Toplevel(confirm_win)
            img_win.title("Image Preview")
            
            # Responsive image preview sizing
            preview_width = max(600, min(int(dash.winfo_width() * 0.6), 900))
            preview_height = max(500, min(int(dash.winfo_height() * 0.7), 750))
            
            # Center preview window
            x_offset = dash.winfo_rootx() + (dash.winfo_width() - preview_width) // 2
            y_offset = dash.winfo_rooty() + (dash.winfo_height() - preview_height) // 2
            
            img_win.geometry(f"{preview_width}x{preview_height}+{x_offset}+{y_offset}")
            img_win.configure(bg="#f8f9fa")
            img_win.grab_set()
            img_win.minsize(400, 350)

            # Header
            header_frame = tk.Frame(img_win, bg="#1e293b", height=50)
            header_frame.pack(fill="x")
            header_frame.pack_propagate(False)
            tk.Label(header_frame, text="Image Preview", font=("Poppins", 14, "bold"),
                     bg="#1e293b", fg="white").pack(side="left", padx=20, pady=10)

            # Image container
            img_container = tk.Frame(img_win, bg="white", relief="solid", bd=1)
            img_container.pack(expand=True, fill="both", padx=20, pady=20)

            try:
                img = Image.open(path)
                # Scale image based on available container size
                max_img_width = preview_width - 100
                max_img_height = preview_height - 200
                img.thumbnail((max_img_width, max_img_height))
                img_tk = ImageTk.PhotoImage(img)
                label = tk.Label(img_container, image=img_tk, bg="white")
                label.image = img_tk
                label.pack(expand=True, pady=20)
            except Exception as e:
                tk.Label(img_container, text=f"Cannot display image: {e}",
                         font=("Poppins", 11), fg="#ef4444", bg="white").pack(expand=True)

            # Close button
            btn_frame = tk.Frame(img_win, bg="#f8f9fa")
            btn_frame.pack(fill="x", padx=20, pady=(0, 20))
            close_btn = tk.Button(btn_frame, text="Close", font=("Poppins", 10, "bold"),
                                  bg="#6b7280", fg="white", activebackground="#4b5563",
                                  relief="flat", padx=30, pady=8, cursor="hand2",
                                  command=img_win.destroy)
            close_btn.pack(side="right")

        confirm_win = tk.Toplevel(dash)
        confirm_win.title("Upload Confirmation")
        
        # Responsive popup sizing
        popup_width = max(600, min(int(dash.winfo_width() * 0.7), 800))
        popup_height = max(500, min(int(dash.winfo_height() * 0.75), 700))
        
        # Center popup relative to main window
        x_offset = dash.winfo_rootx() + (dash.winfo_width() - popup_width) // 2
        y_offset = dash.winfo_rooty() + (dash.winfo_height() - popup_height) // 2
        
        confirm_win.geometry(f"{popup_width}x{popup_height}+{x_offset}+{y_offset}")
        confirm_win.configure(bg="#f8f9fa")
        confirm_win.grab_set()
        confirm_win.minsize(500, 400)

        # Header
        header_frame = tk.Frame(confirm_win, bg="#1e293b", height=60)
        header_frame.pack(fill="x")
        header_frame.pack_propagate(False)
        tk.Label(header_frame, text="Upload Confirmation", font=("Poppins", 16, "bold"),
                 bg="#1e293b", fg="white").pack(side="left", padx=30, pady=15)

        # Info section
        info_section = tk.Frame(confirm_win, bg="white", relief="solid", bd=1)
        info_section.pack(fill="x", padx=20, pady=(20, 10))

        info_inner = tk.Frame(info_section, bg="white")
        info_inner.pack(fill="x", padx=20, pady=15)

        tk.Label(info_inner, text="Upload Details", font=("Poppins", 12, "bold"),
                 bg="white", fg="#1f2937").pack(anchor="w")

        details_frame = tk.Frame(info_inner, bg="white")
        details_frame.pack(fill="x", pady=(8, 0))

        tk.Label(details_frame, text=f"Transaction Type: {transaction_var.get()}",
                 font=("Poppins", 10), bg="white", fg="#4b5563").pack(anchor="w")
        tk.Label(details_frame, text=f"Date: {date_var.get()}",
                 font=("Poppins", 10), bg="white", fg="#4b5563").pack(anchor="w")

        # Files section
        files_section = tk.Frame(confirm_win, bg="white", relief="solid", bd=1)
        files_section.pack(expand=True, fill="both", padx=20, pady=(0, 10))

        files_header = tk.Frame(files_section, bg="#f1f5f9")
        files_header.pack(fill="x")
        tk.Label(files_header, text="Selected Files", font=("Poppins", 12, "bold"),
                 bg="#f1f5f9", fg="#1f2937").pack(side="left", padx=20, pady=10)

        table_frame = tk.Frame(files_section, bg="white")
        table_frame.pack(expand=True, fill="both", padx=20, pady=(0, 20))

        # Configure treeview style
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview",
                        fieldbackground="white",
                        background="white",
                        foreground="#374151",
                        font=("Poppins", 10))
        style.configure("Treeview.Heading",
                        background="#e5e7eb",
                        foreground="#111827",
                        font=("Poppins", 10, "bold"))

        tree = ttk.Treeview(table_frame, columns=("Filename", "View"), show="headings", height=8)
        tree.heading("Filename", text="Filename")
        tree.heading("View", text="Action")
        tree.column("Filename", anchor="w", width=400)
        tree.column("View", anchor="center", width=80)
        tree.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
        scrollbar.pack(side="right", fill="y")
        tree.configure(yscrollcommand=scrollbar.set)

        # Populate rows
        for i, path in enumerate(valid_files):
            filename = os.path.basename(path)
            tree.insert("", "end", iid=i, values=(filename, "👁 View"))

        def on_tree_click(event):
            item_id = tree.identify_row(event.y)
            col = tree.identify_column(event.x)
            if item_id and col == "#2":
                index = int(item_id)
                view_image(valid_files[index])

        tree.bind("<ButtonRelease-1>", on_tree_click)

        # Buttons
        btn_frame = tk.Frame(confirm_win, bg="#f8f9fa")
        btn_frame.pack(fill="x", padx=20, pady=(0, 20))

        cancel_btn = tk.Button(btn_frame, text="Cancel", font=("Poppins", 11, "bold"),
                               bg="#ef4444", fg="white", activebackground="#dc2626",
                               relief="flat", padx=25, pady=10, cursor="hand2",
                               command=confirm_win.destroy)
        cancel_btn.pack(side="left")

        upload_btn = tk.Button(btn_frame, text="Confirm Upload", font=("Poppins", 11, "bold"),
                               bg="#10b981", fg="white", activebackground="#059669",
                               relief="flat", padx=25, pady=10, cursor="hand2",
                               command=confirm_upload)
        upload_btn.pack(side="right")

    def capture_and_upload():
        try:
            import cv2
        except ImportError:
            messagebox.showerror("OpenCV Not Installed", "Please install OpenCV with `pip install opencv-python`.")
            return

        cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            messagebox.showerror("Camera Error", "Could not access the camera.")
            return

        messagebox.showinfo("Camera Instructions", "Press SPACE to capture the image. Press ESC to cancel.")

        while True:
            ret, frame = cap.read()
            if not ret:
                messagebox.showerror("Camera Error", "Failed to capture image.")
                break

            cv2.imshow("Capture Image - Press SPACE to Save", frame)
            key = cv2.waitKey(1)

            if key % 256 == 27:
                break
            elif key % 256 == 32:
                timestamp = int(time.time())
                default_name = f"captured_{timestamp}.jpg"
                temp_path = os.path.join(os.path.expanduser("~"), "Documents", default_name)
                cv2.imwrite(temp_path, frame)
                cap.release()
                cv2.destroyAllWindows()

                def confirm_filename():
                    custom_name = name_entry.get().strip()
                    if not custom_name:
                        messagebox.showerror("Filename Error", "Filename cannot be empty.")
                        return

                    if not custom_name.lower().endswith(".jpg"):
                        custom_name += ".jpg"

                    new_temp_path = os.path.join(os.getcwd(), custom_name)

                    try:
                        os.rename(temp_path, new_temp_path)
                    except Exception as e:
                        messagebox.showerror("Rename Error", f"Could not rename file: {e}")
                        return

                    prompt.destroy()
                    upload_camera_image(new_temp_path)

                prompt = tk.Toplevel(dash)
                prompt.title("Edit Filename")
                
                # Responsive filename prompt
                prompt_width = max(350, min(int(dash.winfo_width() * 0.4), 500))
                prompt_height = 200
                
                x_offset = dash.winfo_rootx() + (dash.winfo_width() - prompt_width) // 2
                y_offset = dash.winfo_rooty() + (dash.winfo_height() - prompt_height) // 2
                
                prompt.geometry(f"{prompt_width}x{prompt_height}+{x_offset}+{y_offset}")
                prompt.configure(bg="#f8f9fa")
                prompt.grab_set()
                prompt.minsize(300, 180)

                # Header
                header_frame = tk.Frame(prompt, bg="#1e293b", height=50)
                header_frame.pack(fill="x")
                header_frame.pack_propagate(False)
                tk.Label(header_frame, text="Edit Filename", font=("Poppins", 12, "bold"),
                         bg="#1e293b", fg="white").pack(side="left", padx=20, pady=12)

                # Content
                content_frame = tk.Frame(prompt, bg="white", relief="solid", bd=1)
                content_frame.pack(expand=True, fill="both", padx=20, pady=20)

                tk.Label(content_frame, text="Enter image filename:", font=("Poppins", 11),
                         bg="white", fg="#374151").pack(pady=(20, 5))

                name_entry = tk.Entry(content_frame, font=("Poppins", 11), relief="solid", bd=1,
                                      bg="#f9fafb")
                name_entry.insert(0, default_name)
                name_entry.pack(pady=5, padx=30, fill="x")

                btn_frame = tk.Frame(content_frame, bg="white")
                btn_frame.pack(fill="x", padx=30, pady=20)

                tk.Button(btn_frame, text="Confirm & Upload", font=("Poppins", 10, "bold"),
                          bg="#10b981", fg="white", activebackground="#059669",
                          relief="flat", padx=20, pady=8, cursor="hand2",
                          command=confirm_filename).pack()
                return

        cap.release()
        cv2.destroyAllWindows()

    
    def upload_camera_image(temp_path):
        confirmed_transaction = transaction_var.get()
        confirmed_date = date_var.get()

        # ✅ FIXED: Safely get Palawan reference number
        palawan_ref = ""
        try:
            if hasattr(palawan_field_frame, 'palawan_entry') and palawan_field_frame.palawan_entry.winfo_exists():
                palawan_ref = palawan_field_frame.palawan_entry.get().strip()
        except:
            palawan_ref = ""

        uploaded_by = name_var.get().strip()
        if not uploaded_by:
            messagebox.showerror("Missing Name", "Please enter your name before uploading.")
            os.remove(temp_path)
            return

        try:
            filename = os.path.basename(temp_path)
            timestamp = str(int(time.time()))
            branch_folder = branch if branch else "Unknown_Branch"
            storage_path = f"{branch_folder}/{confirmed_date}_{timestamp}_{filename}"

            # ✅ NEW: Try Admin SDK upload method first
            from firebase_config import upload_file_with_admin_sdk, get_download_url_with_fallback, \
                test_url_accessibility, fix_content_type_after_pyrebase_upload

            try:
                print(f"🔄 Trying Admin SDK upload for camera image {filename}")
                url = upload_file_with_admin_sdk(temp_path, storage_path)
                print(f"✅ Admin SDK camera upload successful")
            except Exception as admin_error:
                print(f"⚠️ Admin SDK camera upload failed: {admin_error}")
                print(f"🔄 Falling back to Pyrebase upload for camera image {filename}")
                # Fallback to Pyrebase method
                upload_result = storage.child(storage_path).put(temp_path)
                print(f"✅ Pyrebase camera upload completed for {filename}")
                # Fix content type after Pyrebase upload
                fix_content_type_after_pyrebase_upload(storage_path, filename)
                print(f"🔄 Generating download URL for camera image {filename}")
                url = get_download_url_with_fallback(storage_path)

            # Test if the URL actually works
            if test_url_accessibility(url):
                print(f"✅ Camera upload successful - URL verified")
            else:
                print(f"⚠️ Camera upload successful but URL may not be accessible")

            # ✅ Build doc_data - works for ALL transaction types
            doc_data = {
                "branch": branch,
                "transaction_type": confirmed_transaction,
                "date": confirmed_date,
                "uploaded_by": uploaded_by,
                "image_url": url,
                "filename": filename,
                "timestamp": datetime.datetime.now(),
                "storage_path": storage_path,
                "corporations": corporation,
            }

         
            if palawan_ref:
                doc_data["palawan_reference"] = palawan_ref

            db.collection("Uploaded_Images").add(doc_data)
            progress_label.config(text="Camera image uploaded successfully!")
            messagebox.showinfo("Success", "Captured image uploaded successfully.")
            print(f"✅ Camera image database record created")
            print(f"✅ Final working URL: {url}")

        except Exception as e:
            print(f"🔥 Camera upload error: {e}")
            messagebox.showerror("Upload Failed", f"Error uploading captured image: {str(e)}")
        finally:
            if os.path.exists(temp_path):
                os.remove(temp_path)
                
    
    def view_my_uploads():
        """Display all images uploaded by the current branch with pagination"""
        try:
            # Pagination settings
            page_size = 50  # Number of items per page
            current_page = [1]  # Use list to allow modification in nested functions
            last_doc = [None]  # Track last document for pagination
            first_docs = [None]  # Track first documents of each page
            
            # Get total count (optimized query)
            total_count_query = db.collection("Uploaded_Images").where("branch", "==", branch)
            total_count = len(list(total_count_query.stream()))
            
            if total_count == 0:
                messagebox.showinfo("No Uploads", "You haven't uploaded any images yet.")
                return
            
            total_pages = (total_count + page_size - 1) // page_size
            
            # Get unique transaction types and dates for filters (lightweight query)
            transaction_types_in_data = set()
            dates_in_data = set()

            # Fetch only necessary fields for filters
            filter_query = db.collection("Uploaded_Images").where("branch", "==", branch).select(["transaction_type", "date"])
            for doc in filter_query.stream():
                data = doc.to_dict()
                if "transaction_type" in data:
                    trans_type = data["transaction_type"]
                    transaction_types_in_data.add(trans_type)
                if "date" in data:
                    dates_in_data.add(data["date"])

            # A type Super Admin has hidden for this branch's group shouldn't be
            # offered as a filter option either - matches the upload dropdown's
            # behavior. "All" still shows every record regardless, so past
            # uploads of a now-hidden type remain visible, just not filterable
            # to specifically.
            try:
                visible_types = set(get_transaction_type_names(group=get_branch_group()))
                transaction_types_in_data = transaction_types_in_data & visible_types
            except Exception as e:
                print(f"⚠️ Could not apply per-group transaction visibility to filter: {e}")
            
            # Create popup window
            uploads_win = tk.Toplevel(dash)
            uploads_win.title(f"My Uploads - {branch}")
            
            # Responsive popup sizing
            popup_width = max(900, min(int(dash.winfo_width() * 0.9), 1200))
            popup_height = max(600, min(int(dash.winfo_height() * 0.9), 800))
            
            # Center popup
            x_offset = dash.winfo_rootx() + (dash.winfo_width() - popup_width) // 2
            y_offset = dash.winfo_rooty() + (dash.winfo_height() - popup_height) // 2
            
            uploads_win.geometry(f"{popup_width}x{popup_height}+{x_offset}+{y_offset}")
            uploads_win.configure(bg="#f8f9fa")
            uploads_win.grab_set()
            uploads_win.minsize(800, 500)
            
            # Header
            header_frame = tk.Frame(uploads_win, bg="#1e293b", height=60)
            header_frame.pack(fill="x")
            header_frame.pack_propagate(False)
            
            tk.Label(header_frame, text=f"My Uploads - {branch}",
                     font=("Poppins", 16, "bold"),
                     bg="#1e293b", fg="white").pack(side="left", padx=30, pady=15)
            
            total_label = tk.Label(header_frame, text=f"Total: {total_count} images",
                                   font=("Poppins", 12),
                                   bg="#1e293b", fg="#94a3b8")
            total_label.pack(side="right", padx=30)
            
            # Search/Filter section
            filter_frame = tk.Frame(uploads_win, bg="white", relief="solid", bd=1)
            filter_frame.pack(fill="x", padx=20, pady=(20, 10))
            
            filter_inner = tk.Frame(filter_frame, bg="white")
            filter_inner.pack(fill="x", padx=20, pady=15)
            
            tk.Label(filter_inner, text="Filter by:", font=("Poppins", 11, "bold"),
                     bg="white", fg="#374151").pack(side="left", padx=(0, 10))
            
            # Transaction type filter
            tk.Label(filter_inner, text="Transaction Type:",
                     font=("Poppins", 10), bg="white", fg="#6b7280").pack(side="left", padx=(0, 5))
            
            filter_var = tk.StringVar(value="All")
            transaction_filter = ttk.Combobox(filter_inner, textvariable=filter_var,
                                            width=20, state="readonly",
                                            font=("Poppins", 10))
            
            transaction_filter['values'] = ["All"] + sorted(list(transaction_types_in_data))
            transaction_filter.pack(side="left", padx=(0, 20))
            
            # Date filter
            tk.Label(filter_inner, text="Date:",
                     font=("Poppins", 10), bg="white", fg="#6b7280").pack(side="left", padx=(0, 5))
            
            sorted_dates = sorted(list(dates_in_data), reverse=True)
            default_date = sorted_dates[0] if sorted_dates else "All"
            date_filter_var = tk.StringVar(value=default_date)
            date_filter = ttk.Combobox(filter_inner, textvariable=date_filter_var,
                                      width=15, state="readonly",
                                      font=("Poppins", 10))
            
            date_filter['values'] = ["All"] + sorted_dates
            date_filter.pack(side="left", padx=(0, 20))
            
            # Table section (create first to have tree variable available)
            table_frame = tk.Frame(uploads_win, bg="white", relief="solid", bd=1)
            table_frame.pack(expand=True, fill="both", padx=20, pady=(0, 20))
            
            # Configure treeview style (use unique style name to avoid conflicts)
            uploads_style = ttk.Style()
            
            # Create treeview without custom style to avoid "Layout not found" error
            tree = ttk.Treeview(table_frame,
                               columns=("Date", "Transaction", "Filename", "Uploaded By", "View"),
                               show="headings")
            
            tree.heading("Date", text="Date")
            tree.heading("Transaction", text="Transaction Type")
            tree.heading("Filename", text="Filename")
            tree.heading("Uploaded By", text="Uploaded By")
            tree.heading("View", text="Actions")
            
            tree.column("Date", anchor="w", width=100)
            tree.column("Transaction", anchor="w", width=200)
            tree.column("Filename", anchor="w", width=250)
            tree.column("Uploaded By", anchor="w", width=150)
            tree.column("View", anchor="center", width=100)
            
            tree.pack(side="left", fill="both", expand=True)
            
            # Scrollbar
            scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=tree.yview)
            scrollbar.pack(side="right", fill="y")
            tree.configure(yscrollcommand=scrollbar.set)
            
            # Pagination controls frame
            pagination_frame = tk.Frame(uploads_win, bg="white", relief="solid", bd=1)
            pagination_frame.pack(fill="x", padx=20, pady=(0, 10))
            
            pagination_inner = tk.Frame(pagination_frame, bg="white")
            pagination_inner.pack(fill="x", padx=20, pady=10)
            
            # Page info label
            page_info_label = tk.Label(pagination_inner, text="",
                                      font=("Poppins", 10),
                                      bg="white", fg="#374151")
            page_info_label.pack(side="left", padx=(0, 20))
            
            # Previous button
            prev_btn = tk.Button(pagination_inner, text="◀ Previous",
                                font=("Poppins", 10, "bold"),
                                bg="#6b7280", fg="white",
                                activebackground="#4b5563",
                                relief="flat", padx=15, pady=5,
                                cursor="hand2",
                                state="disabled")
            prev_btn.pack(side="left", padx=(0, 10))
            
            # Next button
            next_btn = tk.Button(pagination_inner, text="Next ▶",
                                font=("Poppins", 10, "bold"),
                                bg="#10b981", fg="white",
                                activebackground="#059669",
                                relief="flat", padx=15, pady=5,
                                cursor="hand2")
            next_btn.pack(side="left")
            
            # Page size selector
            tk.Label(pagination_inner, text="Items per page:",
                     font=("Poppins", 10), bg="white", fg="#6b7280").pack(side="right", padx=(20, 5))
            
            page_size_var = tk.StringVar(value="50")
            page_size_combo = ttk.Combobox(pagination_inner, textvariable=page_size_var,
                                          width=5, state="readonly",
                                          font=("Poppins", 10),
                                          values=["25", "50", "100"])
            page_size_combo.pack(side="right")
            
            def update_table(reset_page=False):
                """Update table based on filters with pagination"""
                nonlocal total_count, total_pages, page_size

                if reset_page:
                    current_page[0] = 1
                    last_doc[0] = None
                    first_docs[0] = None

                # Update page size if changed
                try:
                    new_page_size = int(page_size_var.get())
                    if new_page_size != page_size:
                        page_size = new_page_size
                        current_page[0] = 1
                        last_doc[0] = None
                        first_docs[0] = None
                except:
                    pass

                # Clear existing items
                for item in tree.get_children():
                    tree.delete(item)

                # Build query with filters
                selected_transaction = filter_var.get()
                selected_date = date_filter_var.get()

                # Start with base query
                query = db.collection("Uploaded_Images").where("branch", "==", branch).order_by("timestamp", direction=firestore.Query.DESCENDING)

                # Apply filters
                if selected_transaction != "All":
                    query = query.where("transaction_type", "==", selected_transaction)

                if selected_date != "All":
                    query = query.where("date", "==", selected_date)

                try:
                    # A type Super Admin has hidden for this branch's group
                    # must not show here either - the dropdown already hides
                    # it as a filter OPTION (see load_transaction_types), but
                    # without this, "All" still pulled every record straight
                    # from Firestore regardless. Firestore can't efficiently
                    # do "not in a possibly-large hidden list" server-side, so
                    # (same as the existing total_count query right below,
                    # which already fully streams this branch's data) we
                    # fetch and filter client-side, then paginate in Python.
                    # There was no real cursor-based pagination here before
                    # this (no .start_after()/.offset() anywhere - Next just
                    # re-ran the same query) so this also fixes Next/Previous
                    # actually advancing.
                    all_matching = list(query.stream())

                    if selected_transaction == "All":
                        visible_types = set(get_transaction_type_names(group=get_branch_group()))
                        all_matching = [
                            doc for doc in all_matching
                            if (doc.to_dict() or {}).get("transaction_type", "") in visible_types
                        ]

                    total_count = len(all_matching)
                    total_pages = max(1, (total_count + page_size - 1) // page_size)
                    total_label.config(text=f"Total: {total_count} images")

                    start = (current_page[0] - 1) * page_size
                    uploads = all_matching[start:start + page_size]

                    # Populate table
                    for upload in uploads:
                        data = upload.to_dict()
                        doc_id = upload.id

                        date_val = data.get("date", "N/A")
                        transaction_val = data.get("transaction_type", "N/A")
                        filename_val = data.get("filename", "N/A")
                        uploaded_by_val = data.get("uploaded_by", "N/A")

                        tree.insert("", "end", iid=doc_id,
                                   values=(date_val, transaction_val, filename_val, uploaded_by_val, "👁 View"))

                    # Update page info
                    start_item = start + 1 if uploads else 0
                    end_item = start + len(uploads)
                    page_info_label.config(text=f"Page {current_page[0]} of {total_pages} | Showing {start_item}-{end_item} of {total_count}")

                    # Update button states
                    if current_page[0] <= 1:
                        prev_btn.config(state="disabled", bg="#9ca3af")
                    else:
                        prev_btn.config(state="normal", bg="#6b7280")

                    if current_page[0] >= total_pages or total_count == 0:
                        next_btn.config(state="disabled", bg="#9ca3af")
                    else:
                        next_btn.config(state="normal", bg="#10b981")

                    # Store uploads in closure for click handler
                    update_table.current_uploads = {upload.id: upload.to_dict() for upload in uploads}

                except Exception as e:
                    print(f"Error updating table: {e}")
                    messagebox.showerror("Error", f"Failed to load data: {str(e)}")
            
            # Initialize current_uploads dict
            update_table.current_uploads = {}
            
            def go_to_next_page():
                """Navigate to next page"""
                if current_page[0] < total_pages:
                    current_page[0] += 1
                    update_table()
            
            def go_to_prev_page():
                """Navigate to previous page"""
                if current_page[0] > 1:
                    current_page[0] -= 1
                    update_table()
            
            # Bind pagination buttons
            next_btn.config(command=go_to_next_page)
            prev_btn.config(command=go_to_prev_page)
            
            # Bind page size change
            page_size_combo.bind("<<ComboboxSelected>>", lambda e: update_table(reset_page=True))
            
            # Now that update_table is defined, add the refresh button
            refresh_btn = tk.Button(filter_inner, text="🔍 Apply",
                                   font=("Poppins", 10, "bold"),
                                   bg="#10b981", fg="white",
                                   relief="flat", padx=15, pady=5,
                                   cursor="hand2",
                                   command=lambda: update_table(reset_page=True))
            refresh_btn.pack(side="left")
            
            def on_tree_click(event):
                """Handle click on table row"""
                item_id = tree.identify_row(event.y)
                col = tree.identify_column(event.x)
                
                if item_id and col == "#5":  # View column
                    # Get the document data from current_uploads
                    if item_id in update_table.current_uploads:
                        data = update_table.current_uploads[item_id]
                        image_url = data.get("image_url")
                        if image_url:
                            view_uploaded_image(data)
            
            tree.bind("<ButtonRelease-1>", on_tree_click)
            
            def view_uploaded_image(data):
                """Display uploaded image in a new window"""
                image_url = data.get("image_url")
                filename = data.get("filename", "Image")
                
                img_win = tk.Toplevel(uploads_win)
                img_win.title(f"View Image - {filename}")
                
                # Responsive image window
                img_width = max(700, min(int(dash.winfo_width() * 0.7), 1000))
                img_height = max(600, min(int(dash.winfo_height() * 0.8), 850))
                
                img_win.geometry(f"{img_width}x{img_height}")
                img_win.configure(bg="#f8f9fa")
                img_win.minsize(600, 500)
                
                # Header with image info
                header = tk.Frame(img_win, bg="#1e293b", height=80)
                header.pack(fill="x")
                header.pack_propagate(False)
                
                header_left = tk.Frame(header, bg="#1e293b")
                header_left.pack(side="left", fill="both", expand=True, padx=20, pady=15)
                
                tk.Label(header_left, text=filename,
                        font=("Poppins", 14, "bold"), bg="#1e293b", fg="white").pack(anchor="w")
                
                info_text = f"Transaction: {data.get('transaction_type', 'N/A')} | Date: {data.get('date', 'N/A')} | Uploaded by: {data.get('uploaded_by', 'N/A')}"
                tk.Label(header_left, text=info_text,
                        font=("Poppins", 9), bg="#1e293b", fg="#94a3b8").pack(anchor="w")
                
                # Image container
                img_container = tk.Frame(img_win, bg="white", relief="solid", bd=1)
                img_container.pack(expand=True, fill="both", padx=20, pady=20)
                
                # Try to load and display image from URL
                try:
                    loading_label = tk.Label(img_container, text="Loading image...",
                                           font=("Poppins", 12), bg="white", fg="#6b7280")
                    loading_label.pack(expand=True)
                    img_win.update()
                    
                    response = requests.get(image_url, timeout=10)
                    response.raise_for_status()
                    
                    image_data = io.BytesIO(response.content)
                    img = Image.open(image_data)
                    
                    # Scale image to fit
                    max_width = img_width - 100
                    max_height = img_height - 250
                    img.thumbnail((max_width, max_height))
                    
                    img_tk = ImageTk.PhotoImage(img)
                    
                    loading_label.destroy()
                    
                    img_label = tk.Label(img_container, image=img_tk, bg="white")
                    img_label.image = img_tk  # Keep reference
                    img_label.pack(expand=True, pady=20)
                    
                except Exception as e:
                    loading_label.config(text=f"Error loading image: {str(e)}", fg="#ef4444")
                    print(f"Error loading image from URL: {e}")
                
                # Buttons
                btn_frame = tk.Frame(img_win, bg="#f8f9fa")
                btn_frame.pack(fill="x", padx=20, pady=(0, 20))
                
                # Open in browser button
                def open_in_browser():
                    webbrowser.open(image_url)
                
                browser_btn = tk.Button(btn_frame, text="🌐 Open in Browser",
                                       font=("Poppins", 10, "bold"),
                                       bg="#3b82f6", fg="white",
                                       activebackground="#2563eb",
                                       relief="flat", padx=20, pady=8,
                                       cursor="hand2",
                                       command=open_in_browser)
                browser_btn.pack(side="left")
                
                # Close button
                close_btn = tk.Button(btn_frame, text="Close",
                                     font=("Poppins", 10, "bold"),
                                     bg="#6b7280", fg="white",
                                     activebackground="#4b5563",
                                     relief="flat", padx=20, pady=8,
                                     cursor="hand2",
                                     command=img_win.destroy)
                close_btn.pack(side="right")
            
            # Initial table population
            update_table()
            
            # Close button at bottom
            bottom_frame = tk.Frame(uploads_win, bg="#f8f9fa")
            bottom_frame.pack(fill="x", padx=20, pady=(0, 20))
            
            close_main_btn = tk.Button(bottom_frame, text="Close",
                                      font=("Poppins", 11, "bold"),
                                      bg="#6b7280", fg="white",
                                      activebackground="#4b5563",
                                      relief="flat", padx=30, pady=10,
                                      cursor="hand2",
                                      command=uploads_win.destroy)
            close_main_btn.pack(side="right")
            
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load uploads: {str(e)}")
            print(f"Error in view_my_uploads: {e}")

    def view_memos():
        """Display all memos posted by admins - visible to all branches"""
        try:
            from firebase_config import get_all_memos
            MEMOS_PER_PAGE = 10
            # get_all_memos() already returns newest-first (uploaded_at DESCENDING)
            memos = get_all_memos()
            total_pages = max(1, (len(memos) + MEMOS_PER_PAGE - 1) // MEMOS_PER_PAGE)
            current_page = [1]

            memos_win = tk.Toplevel(dash)
            memos_win.title("Memo Board")

            popup_width = max(700, min(int(dash.winfo_width() * 0.8), 1000))
            popup_height = max(600, min(int(dash.winfo_height() * 0.9), 800))
            x_offset = dash.winfo_rootx() + (dash.winfo_width() - popup_width) // 2
            y_offset = dash.winfo_rooty() + (dash.winfo_height() - popup_height) // 2
            memos_win.geometry(f"{popup_width}x{popup_height}+{x_offset}+{y_offset}")
            memos_win.configure(bg="#f8f9fa")
            memos_win.grab_set()
            memos_win.minsize(600, 450)

            header_frame = tk.Frame(memos_win, bg="#1e293b", height=60)
            header_frame.pack(fill="x")
            header_frame.pack_propagate(False)
            tk.Label(header_frame, text="📋 Memo Board", font=("Poppins", 16, "bold"),
                     bg="#1e293b", fg="white").pack(side="left", padx=30, pady=15)
            total_label = tk.Label(header_frame, text=f"Total: {len(memos)} memos", font=("Poppins", 12),
                                   bg="#1e293b", fg="#94a3b8")
            total_label.pack(side="right", padx=30)

            def do_mark_as_read():
                set_last_read_memo_time(branch, datetime.datetime.now(datetime.timezone.utc).isoformat())
                refresh_memo_indicator()
                mark_read_btn.config(text="✓ Marked as Read", state="disabled")

            mark_read_btn = tk.Button(header_frame, text="✓ Mark as Read", font=("Poppins", 10, "bold"),
                                      bg="#334155", fg="white", activebackground="#475569",
                                      relief="flat", cursor="hand2", padx=12, pady=6,
                                      command=do_mark_as_read)
            mark_read_btn.pack(side="right", padx=(0, 10))

            list_container = tk.Frame(memos_win, bg="#f8f9fa")
            list_container.pack(fill="both", expand=True, padx=20, pady=(20, 10))

            memo_canvas = tk.Canvas(list_container, bg="#f8f9fa", highlightthickness=0)
            memo_scrollbar = ttk.Scrollbar(list_container, orient="vertical", command=memo_canvas.yview)
            memo_inner = tk.Frame(memo_canvas, bg="#f8f9fa")

            memo_inner.bind("<Configure>", lambda e: memo_canvas.configure(scrollregion=memo_canvas.bbox("all")))
            memo_canvas.create_window((0, 0), window=memo_inner, anchor="nw", width=popup_width - 60)
            memo_canvas.configure(yscrollcommand=memo_scrollbar.set)
            memo_canvas.pack(side="left", fill="both", expand=True)
            memo_scrollbar.pack(side="right", fill="y")

            def _memo_scroll(event):
                memo_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            memo_canvas.bind("<MouseWheel>", _memo_scroll)
            memo_inner.bind("<MouseWheel>", _memo_scroll)

            # Pagination controls
            pagination_frame = tk.Frame(memos_win, bg="white", relief="solid", bd=1)
            pagination_frame.pack(fill="x", padx=20, pady=(0, 20))
            pagination_inner = tk.Frame(pagination_frame, bg="white")
            pagination_inner.pack(fill="x", padx=20, pady=10)

            page_info_label = tk.Label(pagination_inner, text="", font=("Poppins", 10),
                                       bg="white", fg="#374151")
            page_info_label.pack(side="left")

            def render_page():
                for w in memo_inner.winfo_children():
                    w.destroy()
                memo_canvas.yview_moveto(0)

                if not memos:
                    tk.Label(memo_inner, text="No memos have been posted yet.",
                             font=("Poppins", 12), bg="#f8f9fa", fg="#6b7280").pack(pady=40)
                else:
                    start = (current_page[0] - 1) * MEMOS_PER_PAGE
                    page_memos = memos[start:start + MEMOS_PER_PAGE]

                    for memo in page_memos:
                        card = tk.Frame(memo_inner, bg="white", relief="solid", bd=1)
                        card.pack(fill="x", pady=6, padx=2)

                        card_body = tk.Frame(card, bg="white")
                        card_body.pack(fill="x", padx=15, pady=12)

                        tk.Label(card_body, text=memo.get('title', 'Untitled'),
                                 font=("Poppins", 12, "bold"), bg="white", fg="#1f2937",
                                 anchor="w", wraplength=popup_width - 120, justify="left").pack(fill="x")

                        uploaded_at = memo.get('uploaded_at')
                        date_str = uploaded_at.strftime("%Y-%m-%d %H:%M") if hasattr(uploaded_at, 'strftime') else ""
                        meta = f"By {memo.get('uploaded_by', 'Admin')}  •  {date_str}"
                        tk.Label(card_body, text=meta, font=("Poppins", 9),
                                 bg="white", fg="#6b7280", anchor="w").pack(fill="x", pady=(2, 0))

                        description = memo.get('description', '')
                        if description:
                            tk.Label(card_body, text=description, font=("Poppins", 10),
                                     bg="white", fg="#374151", anchor="w", justify="left",
                                     wraplength=popup_width - 120).pack(fill="x", pady=(8, 0))

                        action_row = tk.Frame(card_body, bg="white")
                        action_row.pack(fill="x", pady=(10, 0))

                        def make_open(url=memo.get('url')):
                            return lambda: webbrowser.open(url) if url else messagebox.showwarning("Unavailable", "This memo's file is unavailable.")

                        open_btn = tk.Button(action_row, text=f"🔗 Open Attachment ({memo.get('filename', 'file')})",
                                              font=("Poppins", 9, "bold"), bg="#3b82f6", fg="white",
                                              activebackground="#2563eb", relief="flat", cursor="hand2",
                                              padx=12, pady=6, command=make_open())
                        open_btn.pack(side="left")

                page_info_label.config(text=f"Page {current_page[0]} of {total_pages}")
                prev_btn.config(state="normal" if current_page[0] > 1 else "disabled")
                next_btn.config(state="normal" if current_page[0] < total_pages else "disabled")

            def go_prev():
                if current_page[0] > 1:
                    current_page[0] -= 1
                    render_page()

            def go_next():
                if current_page[0] < total_pages:
                    current_page[0] += 1
                    render_page()

            nav_buttons = tk.Frame(pagination_inner, bg="white")
            nav_buttons.pack(side="right")

            prev_btn = tk.Button(nav_buttons, text="◀ Previous", font=("Poppins", 10, "bold"),
                                 bg="#e2e8f0", fg="#334155", activebackground="#cbd5e1",
                                 relief="flat", cursor="hand2", padx=15, pady=6, command=go_prev)
            prev_btn.pack(side="left", padx=(0, 8))

            next_btn = tk.Button(nav_buttons, text="Next ▶", font=("Poppins", 10, "bold"),
                                 bg="#e2e8f0", fg="#334155", activebackground="#cbd5e1",
                                 relief="flat", cursor="hand2", padx=15, pady=6, command=go_next)
            next_btn.pack(side="left")

            render_page()

            close_frame = tk.Frame(memos_win, bg="#f8f9fa")
            close_frame.pack(fill="x", padx=20, pady=(0, 20))
            tk.Button(close_frame, text="Close", font=("Poppins", 11, "bold"),
                      bg="#6b7280", fg="white", activebackground="#4b5563",
                      relief="flat", padx=30, pady=10, cursor="hand2",
                      command=memos_win.destroy).pack(side="right")

        except Exception as e:
            messagebox.showerror("Error", f"Failed to load memos: {str(e)}")
            print(f"Error in view_memos: {e}")

    VERSION = "v1.1.7"

    dash = tk.Tk()
    dash.title(f"Record Management System - {branch} ({VERSION})") 
    screen_width = dash.winfo_screenwidth() 
    screen_height = dash.winfo_screenheight() 
    window_width = max(900, min(int(screen_width * 0.8), 1400))
    window_height = max(700, min(int(screen_height * 0.85), 900)) 
    x_position = (screen_width - window_width) // 2
    y_position = (screen_height - window_height) // 2
    dash.geometry(f"{window_width}x{window_height}+{x_position}+{y_position}")
    dash.configure(bg="#f8f9fa")
    dash.resizable(True, True)
    dash.minsize(800, 600)

    
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("TCombobox",
                    fieldbackground="white",
                    background="white",
                    foreground="#374151",
                    font=("Poppins", 11),
                    relief="solid",
                    borderwidth=1)

    # Header
    # Fixed-height frame (pack_propagate(False)) with two stacked lines of text
    # in both header_left and header_right - height must comfortably fit both
    # lines plus their pady, or the second line clips at the bottom edge.
    header = tk.Frame(dash, bg="#1e293b", height=96)
    header.pack(fill="x")
    header.pack_propagate(False)

    header_left = tk.Frame(header, bg="#1e293b")
    header_left.pack(side="left", fill="both", expand=True, padx=(10, 30), pady=14)

    # TEMP: sidebar removed, hamburger has nothing to toggle - see SHOW_SIDEBAR
    # below. Restore this button when SHOW_SIDEBAR goes back to True.
    # hamburger_btn = tk.Button(header_left, text="☰", font=("Poppins", 16, "bold"),
    #                           bg="#1e293b", fg="white", activebackground="#334155",
    #                           activeforeground="white", relief="flat", bd=0,
    #                           cursor="hand2", padx=12, command=lambda: toggle_sidebar())
    # hamburger_btn.pack(side="left", padx=(0, 15))

    title_block = tk.Frame(header_left, bg="#1e293b")
    title_block.pack(side="left", fill="both", expand=True)

    tk.Label(title_block, text="Record Management System",
             font=("Poppins", 20, "bold"), bg="#1e293b", fg="white").pack(anchor="w")

    def do_logout():
        if messagebox.askyesno("Log Out", "Are you sure you want to log out?"):
            dash.destroy()
            import login_gui
            login_gui.main()

    # TEMP: Logout moved here from the sidebar (which is temporarily removed -
    # see SHOW_SIDEBAR below). Packed first so it's the rightmost element in
    # the header; move this back into build_sidebar()'s logout_btn when the
    # sidebar is restored.
    header_logout_frame = tk.Frame(header, bg="#1e293b")
    header_logout_frame.pack(side="right", padx=(0, 30), pady=14)

    header_logout_btn = tk.Button(header_logout_frame, text="🚪  Logout", font=("Poppins", 11, "bold"),
                                  bg="#1e293b", fg="#f87171", activebackground="#334155",
                                  activeforeground="#f87171", relief="flat", bd=0,
                                  cursor="hand2", padx=12, pady=8, command=do_logout)
    header_logout_btn.pack()
    header_logout_btn.bind("<Enter>", lambda e: header_logout_btn.config(bg="#334155"))
    header_logout_btn.bind("<Leave>", lambda e: header_logout_btn.config(bg="#1e293b"))

    header_right = tk.Frame(header, bg="#1e293b")
    header_right.pack(side="right", padx=30, pady=14)

    tk.Label(header_right, text=f"Branch: {branch}",
             font=("Poppins", 12, "bold"), bg="#1e293b", fg="#e2e8f0").pack(anchor="e")
    tk.Label(header_right, text=f"Corporation: {corporation}",
             font=("Poppins", 10, "bold"), bg="#1e293b", fg="#cbd5e1").pack(anchor="e", pady=(3, 0))

    # ✅ BODY: side navigation drawer + scrollable main content area
    body_container = tk.Frame(dash, bg="#f8f9fa")
    body_container.pack(expand=True, fill="both", padx=0, pady=0)

    # TEMP: sidebar (and with it, View Uploads) hidden - flip back to True to
    # restore. Logout was moved to the header for the duration; see
    # header_logout_btn above build_sidebar() still exists unchanged below so
    # restoring is just re-enabling this flag.
    SHOW_SIDEBAR = False

    SIDEBAR_WIDTH = 230
    sidebar_frame = tk.Frame(body_container, bg="#1e293b", width=SIDEBAR_WIDTH)
    sidebar_state = {"open": True}
    memo_nav_btn_ref = [None]
    memo_dot_ref = [None]
    MEMO_BOARD_LABEL = "📋  Memo Board"

    def refresh_memo_indicator():
        """Show a small red dot on the Memo Board nav item when there are unread memos."""
        try:
            from firebase_config import get_all_memos
            memos = get_all_memos()
            unread = count_unread_memos(memos, branch)
            btn, dot = memo_nav_btn_ref[0], memo_dot_ref[0]
            if btn and btn.winfo_exists() and dot and dot.winfo_exists():
                if unread > 0:
                    dot.place(in_=btn, relx=1.0, x=-16, rely=0.5, anchor="center")
                else:
                    dot.place_forget()
        except Exception as e:
            print(f"[dashboard.py] Could not refresh memo indicator: {e}")

    def build_sidebar():
        for w in sidebar_frame.winfo_children():
            w.destroy()

        branch_block = tk.Frame(sidebar_frame, bg="#0f172a")
        branch_block.pack(fill="x")
        tk.Label(branch_block, text="🏢", font=("Poppins", 22), bg="#0f172a", fg="white").pack(pady=(20, 5))
        tk.Label(branch_block, text=branch, font=("Poppins", 13, "bold"), bg="#0f172a", fg="white",
                 wraplength=SIDEBAR_WIDTH - 30, justify="center").pack(pady=(0, 20), padx=15)

        nav_frame = tk.Frame(sidebar_frame, bg="#1e293b")
        nav_frame.pack(fill="x", pady=(20, 0))

        def make_nav_button(text, command):
            btn = tk.Button(nav_frame, text=text, font=("Poppins", 11, "bold"),
                            bg="#1e293b", fg="#e2e8f0", activebackground="#334155",
                            activeforeground="white", relief="flat", bd=0,
                            cursor="hand2", anchor="w", padx=25, pady=14,
                            command=command)
            btn.pack(fill="x")
            btn.bind("<Enter>", lambda e: btn.config(bg="#334155"))
            btn.bind("<Leave>", lambda e: btn.config(bg="#1e293b"))
            return btn

        make_nav_button("📁  View Uploads", lambda: view_my_uploads())

        # Memo Board can be switched off system-wide by Super Admin
        try:
            from firebase_config import get_system_setting
            memo_board_enabled = get_system_setting('memo_board_enabled', True)
        except Exception:
            memo_board_enabled = True

        if memo_board_enabled:
            memo_nav_btn_ref[0] = make_nav_button(MEMO_BOARD_LABEL, lambda: view_memos())

            # Small red "unread" dot, drawn (not emoji) so its size is exact and
            # consistent - overlaid on the button's edge, shown/hidden as needed.
            memo_dot_ref[0] = tk.Canvas(nav_frame, width=8, height=8, bg="#1e293b",
                                        highlightthickness=0, bd=0)
            memo_dot_ref[0].create_oval(0, 0, 8, 8, fill="#ef4444", outline="")
            refresh_memo_indicator()

        # Spacer pushes Logout to the bottom of the sidebar
        spacer = tk.Frame(sidebar_frame, bg="#1e293b")
        spacer.pack(fill="both", expand=True)

        logout_btn = tk.Button(sidebar_frame, text="🚪  Logout", font=("Poppins", 11, "bold"),
                               bg="#1e293b", fg="#f87171", activebackground="#334155",
                               activeforeground="#f87171", relief="flat", bd=0,
                               cursor="hand2", anchor="w", padx=25, pady=16,
                               command=do_logout)
        logout_btn.pack(fill="x", side="bottom")
        logout_btn.bind("<Enter>", lambda e: logout_btn.config(bg="#334155"))
        logout_btn.bind("<Leave>", lambda e: logout_btn.config(bg="#1e293b"))

    def toggle_sidebar():
        if sidebar_state["open"]:
            sidebar_frame.pack_forget()
            sidebar_state["open"] = False
        else:
            sidebar_frame.pack(side="left", fill="y", before=main_container)
            sidebar_frame.pack_propagate(False)
            sidebar_state["open"] = True

    if SHOW_SIDEBAR:
        build_sidebar()
        sidebar_frame.pack(side="left", fill="y")
        sidebar_frame.pack_propagate(False)

    # ✅ SCROLLABLE MAIN CONTENT AREA
    main_container = tk.Frame(body_container, bg="#f8f9fa")
    main_container.pack(side="left", expand=True, fill="both", padx=0, pady=0)

    # Create canvas with scrollbar
    canvas = tk.Canvas(main_container, bg="#f8f9fa", highlightthickness=0, relief="flat")
    canvas.pack(side="left", fill="both", expand=True)

    scrollbar = ttk.Scrollbar(main_container, orient="vertical", command=canvas.yview)
    scrollbar.pack(side="right", fill="y")

    canvas.configure(yscrollcommand=scrollbar.set)

 
    scrollable_frame = tk.Frame(canvas, bg="#f8f9fa")
    canvas_window = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")

    # NOTE: deliberately NOT using bind_all here. A Combobox dropdown (and any
    # other popup - Memo Board, View Uploads, etc.) is its own separate
    # top-level window; bind_all fires for the whole application regardless of
    # which window is under the cursor, so scrolling an open dropdown would
    # also scroll the dashboard underneath it. Instead we bind only the main
    # canvas and its own content widgets, so nothing outside this window ever
    # triggers it.
    def on_mousewheel(event):
        canvas.yview_scroll(int(-1*(event.delta/120)), "units")

    def on_linux_scroll(event):
        if event.num == 5:
            canvas.yview_scroll(3, "units")
        elif event.num == 4:
            canvas.yview_scroll(-3, "units")

    def bind_mousewheel_to_widget_tree(widget, visited=None, depth=0):
        """Recursively bind scroll handlers to the dashboard's own widgets only
        (never bind_all) so popups/dropdowns are never affected."""
        if visited is None:
            visited = set()
        if depth > 50 or id(widget) in visited:
            return
        visited.add(id(widget))

        try:
            if widget.winfo_exists():
                widget.bind("<MouseWheel>", on_mousewheel, add="+")
                widget.bind("<Button-4>", on_linux_scroll, add="+")
                widget.bind("<Button-5>", on_linux_scroll, add="+")
        except (tk.TclError, RuntimeError, AttributeError):
            return

        try:
            for child in widget.winfo_children():
                bind_mousewheel_to_widget_tree(child, visited, depth + 1)
        except (tk.TclError, RuntimeError):
            pass

    canvas.bind("<MouseWheel>", on_mousewheel, add="+")
    canvas.bind("<Button-4>", on_linux_scroll, add="+")
    canvas.bind("<Button-5>", on_linux_scroll, add="+")

  
    def on_frame_configure(event=None):
        canvas.configure(scrollregion=canvas.bbox("all"))
        
        canvas_width = canvas.winfo_width()
        if canvas_width > 1:
            canvas.itemconfig(canvas_window, width=canvas_width)

    scrollable_frame.bind("<Configure>", on_frame_configure)
    canvas.bind("<Configure>", on_frame_configure)

    # Upload form card (inside scrollable frame)
    form_card = tk.Frame(scrollable_frame, bg="white", relief="solid", bd=1)
    form_card.pack(fill="both", expand=True, padx=30, pady=30)

    # Form header
    form_header = tk.Frame(form_card, bg="#f1f5f9")
    form_header.pack(fill="x")
    tk.Label(form_header, text="Upload Documents", font=("Poppins", 16, "bold"),
             bg="#f1f5f9", fg="#1f2937").pack(side="left", padx=30, pady=15)

    # Form body
    form_body = tk.Frame(form_card, bg="white")
    form_body.pack(fill="both", expand=True, padx=30, pady=30)

    # Form fields container
    fields_frame = tk.Frame(form_body, bg="white")
    fields_frame.pack(fill="x")

    # Transaction type field
    transaction_frame = tk.Frame(fields_frame, bg="white")
    transaction_frame.pack(fill="x", pady=(0, 20))

    tk.Label(transaction_frame, text="Transaction Type", font=("Poppins", 12, "bold"),
             bg="white", fg="#374151").pack(anchor="w")
    tk.Label(transaction_frame, text="Select the type of transaction for these documents",
             font=("Poppins", 9), bg="white", fg="#6b7280").pack(anchor="w", pady=(2, 8))

    # Import corporation groups to determine allowed transaction types
    from corporations import group1_corporations, group2_corporations, group3_corporations

    def get_branch_group():
        """Determine which admin group the branch belongs to based on corporation."""
        corp = corporation.strip().upper()
        if corp in group1_corporations:
            return 'group1'  # Group 1 branches show Global Reliance transactions
        elif corp in group2_corporations:
            return 'group2'
        elif corp in group3_corporations:
            return 'group3'
        else:
            return 'group1'  # Default to Group 1

    def load_transaction_types():
        """Load transaction types from Firebase, filtered by whatever Super Admin
        has hidden for this branch's group (see Manage Transaction Types)."""
        branch_group = get_branch_group()

        try:
            firebase_types = get_transaction_type_names(group=branch_group)
            if firebase_types:
                return firebase_types
        except Exception as e:
            print(f"⚠️ Could not fetch transaction types from Firebase: {e}")

        # Fallback to hardcoded list if Firebase is unreachable (no per-group
        # hiding applied here - that's Firebase-driven and unavailable offline)
        return ["Money Changer Buy", "Palawan Sendout", "Palawan Payout", "Money Changer Sell",
                "Cars & Motors", "Auction Sales", "KYC Individual Records", "KYC Corporate Records",
                "RIA In", "RIA Out", "Gcash In", "Gcash Out", "i2i In", "i2i Out",
                "Palawan Pay In", "Palawan Pay Out", "Jewelry New", "Jewelry Renew",
                "Jewelry Redeem", "Storage New", "Storage Renew", "Storage Redeem",
                "Cars & Motors New", "Cars & Motors Renew", "Cars & Motors Redeem",
                "Utilities - Electric", "Utilities - Water", "Utilities - Internet",
                "LBC Padala", "Rental Receipt"]

    transaction_types = load_transaction_types()

    transaction_var = tk.StringVar(value=transaction_types[0])
    transaction_dropdown = ttk.Combobox(transaction_frame, textvariable=transaction_var,
                                        values=transaction_types, state="readonly",
                                        font=("Poppins", 11), height=10)
    transaction_dropdown.current(0)
    transaction_dropdown.pack(fill="x")
    
    palawan_field_frame = tk.Frame(fields_frame, bg="white")
    palawan_field_frame.pack(fill="x", pady=(0, 20))

    def on_transaction_change(*args):
        # Clear previous widgets in palawan/lotes frame
        for widget in palawan_field_frame.winfo_children():
            widget.destroy()

        selected_transaction = transaction_var.get()
        
        # Check if this transaction type requires lotes field (from Firebase)
        try:
            requires_lotes = is_lotes_required(selected_transaction)
        except:
            # Fallback: show lotes for all transactions
            requires_lotes = True
        
        if requires_lotes:
            tk.Label(palawan_field_frame, text="Lotes", font=("Poppins", 12, "bold"),
                     bg="white", fg="#374151").pack(anchor="w")
            tk.Label(palawan_field_frame, text="Enter lotes",
                     font=("Poppins", 9), bg="white", fg="#6b7280").pack(anchor="w", pady=(2, 8))

            palawan_entry = tk.Entry(palawan_field_frame, font=("Poppins", 11),
                                     relief="solid", bd=1)
            palawan_entry.pack(fill="x", ipady=8)

            # Store reference to entry for later use
            palawan_field_frame.palawan_entry = palawan_entry
        else:
            # Clear the entry reference if lotes not required
            if hasattr(palawan_field_frame, 'palawan_entry'):
                delattr(palawan_field_frame, 'palawan_entry')

    # Bind the transaction dropdown to trigger the function
    transaction_var.trace("w", on_transaction_change)
    
    # Trigger initial check for lotes field
    on_transaction_change()

    # Date field - COMPLETE REWRITE: Custom solution to avoid DateEntry issues
    date_frame = tk.Frame(fields_frame, bg="white")
    date_frame.pack(fill="x", pady=(0, 20))

    tk.Label(date_frame, text="Transaction Date", font=("Poppins", 12, "bold"),
             bg="white", fg="#374151").pack(anchor="w")
    tk.Label(date_frame, text="Date when the transaction occurred",
             font=("Poppins", 9), bg="white", fg="#6b7280").pack(anchor="w", pady=(2, 8))

    # Create container for date input and button
    date_input_frame = tk.Frame(date_frame, bg="white")
    date_input_frame.pack(fill="x")

    today_str = datetime.date.today().strftime("%Y-%m-%d")
    date_var = tk.StringVar(value=today_str)

    # ✅ BULLETPROOF SOLUTION: Custom date entry with separate calendar popup
    date_entry = tk.Entry(date_input_frame,
                          textvariable=date_var,
                          font=("Poppins", 11),
                          state="readonly",
                          relief="solid",
                          bd=1,
                          bg="#f9fafb",
                          fg="#374151",
                          cursor="hand2")
    date_entry.pack(side="left", fill="x", expand=True, ipady=8)

    # Calendar button
    calendar_btn = tk.Button(date_input_frame,
                             text="📅",
                             font=("Poppins", 12),
                             bg="#10b981",
                             fg="white",
                             relief="flat",
                             bd=1,
                             padx=8,
                             pady=8,
                             cursor="hand2",
                             activebackground="#059669")
    calendar_btn.pack(side="right", padx=(5, 0))

    def open_calendar_popup():
        """Open a reliable calendar popup window"""
        # Create popup window
        cal_popup = tk.Toplevel(dash)
        cal_popup.title("Select Date")
        cal_popup.geometry("300x300")
        cal_popup.configure(bg="#f8f9fa")
        cal_popup.resizable(False, False)
        cal_popup.grab_set()  # Make it modal

        # Center the popup
        cal_popup.geometry(f"+{dash.winfo_rootx() + 200}+{dash.winfo_rooty() + 200}")

        # Header
        header_frame = tk.Frame(cal_popup, bg="#1e293b", height=40)
        header_frame.pack(fill="x")
        header_frame.pack_propagate(False)
        tk.Label(header_frame, text="Select Transaction Date",
                 font=("Poppins", 12, "bold"),
                 bg="#1e293b", fg="white").pack(pady=10)

        # Calendar widget (this time without readonly issues)
        from tkcalendar import Calendar

        # Parse current date
        try:
            current_date = datetime.datetime.strptime(date_var.get(), "%Y-%m-%d").date()
        except:
            current_date = datetime.date.today()

        cal = Calendar(cal_popup,
                       selectmode='day',
                       date_pattern='yyyy-mm-dd',
                       font=("Poppins", 10),
                       selectbackground="#10b981",
                       selectforeground="white",
                       normalbackground="white",
                       normalforeground="black",
                       weekendbackground="#f1f5f9",
                       weekendforeground="black",
                       othermonthforeground="#6b7280",
                       othermonthbackground="white",
                       bordercolor="#e5e7eb",
                       headersbackground="#10b981",
                       headersforeground="white",
                       showweeknumbers=False)

        cal.selection_set(current_date)
        cal.pack(expand=True, fill="both", padx=20, pady=20)

        # Buttons frame
        btn_frame = tk.Frame(cal_popup, bg="#f8f9fa")
        btn_frame.pack(fill="x", padx=20, pady=(0, 20))

        def select_date():
            selected_date = cal.selection_get()
            date_var.set(selected_date.strftime("%Y-%m-%d"))
            cal_popup.destroy()

        def cancel_selection():
            cal_popup.destroy()

        # Cancel button
        cancel_btn = tk.Button(btn_frame, text="Cancel",
                               font=("Poppins", 10, "bold"),
                               bg="#6b7280", fg="white",
                               relief="flat", padx=20, pady=8,
                               cursor="hand2",
                               command=cancel_selection)
        cancel_btn.pack(side="left")

        # Select button
        select_btn = tk.Button(btn_frame, text="Select Date",
                               font=("Poppins", 10, "bold"),
                               bg="#10b981", fg="white",
                               relief="flat", padx=20, pady=8,
                               cursor="hand2",
                               command=select_date)
        select_btn.pack(side="right")

        # Double-click to select
        cal.bind("<<CalendarSelected>>", lambda e: select_date())

    # Bind calendar opening to both entry and button
    calendar_btn.configure(command=open_calendar_popup)
    date_entry.bind('<Button-1>', lambda e: open_calendar_popup())
    date_entry.bind('<Double-Button-1>', lambda e: open_calendar_popup())
    date_entry.bind('<Return>', lambda e: open_calendar_popup())
    date_entry.bind('<space>', lambda e: open_calendar_popup())

    # Name field
    name_frame = tk.Frame(fields_frame, bg="white")
    name_frame.pack(fill="x", pady=(0, 30))

    tk.Label(name_frame, text="Uploaded By", font=("Poppins", 12, "bold"),
             bg="white", fg="#374151").pack(anchor="w")
    tk.Label(name_frame, text="Enter your full name for record keeping",
             font=("Poppins", 9), bg="white", fg="#6b7280").pack(anchor="w", pady=(2, 8))

    name_var = tk.StringVar()
    name_entry = tk.Entry(name_frame, textvariable=name_var, font=("Poppins", 11),
                          relief="solid", bd=1, bg="#f9fafb", fg="#374151")
    name_entry.pack(fill="x", ipady=8)

    # Progress section
    progress_frame = tk.Frame(form_body, bg="white")
    progress_frame.pack(fill="x", pady=(10, 0))

    progress_label = tk.Label(progress_frame, text="", font=("Poppins", 11, "bold"),
                              fg="#10b981", bg="white")
    progress_label.pack(pady=(0, 5))

    # Progress bar (initially hidden)
    progress_bar = ttk.Progressbar(progress_frame, mode='determinate', length=400)

    # Action buttons
    buttons_frame = tk.Frame(form_body, bg="white")
    buttons_frame.pack(fill="x", pady=(20, 0))

    # One calm, unified button style: a single solid primary action (Upload),
    # and quiet outlined buttons for everything else - icons carry the
    # distinction instead of a stack of clashing, fully-saturated colors.
    def make_primary_button(parent, text, command):
        btn = tk.Button(parent, text=text, font=("Poppins", 12, "bold"),
                        bg="#2563eb", fg="white", activebackground="#1d4ed8",
                        activeforeground="white", relief="flat", cursor="hand2",
                        bd=0, padx=30, pady=12, command=command)
        btn.bind("<Enter>", lambda e: btn.config(bg="#1d4ed8"))
        btn.bind("<Leave>", lambda e: btn.config(bg="#2563eb"))
        return btn

    def make_secondary_button(parent, text, command):
        btn = tk.Button(parent, text=text, font=("Poppins", 12, "bold"),
                        bg="white", fg="#334155", activebackground="#f1f5f9",
                        activeforeground="#334155", relief="solid", bd=1,
                        highlightbackground="#cbd5e1", cursor="hand2",
                        padx=30, pady=11, command=command)
        btn.bind("<Enter>", lambda e: btn.config(bg="#f8fafc"))
        btn.bind("<Leave>", lambda e: btn.config(bg="white"))
        return btn

    upload_btn = make_primary_button(buttons_frame, "📤  Select & Upload Images", upload_images)
    upload_btn.pack(fill="x", pady=(0, 10))

    camera_btn = make_secondary_button(buttons_frame, "📸  Capture from Camera", capture_and_upload)
    camera_btn.pack(fill="x", pady=(0, 10))

    # Footer
    footer = tk.Frame(dash, bg="#f8f9fa", height=40)
    footer.pack(fill="x")
    footer.pack_propagate(False)

    tk.Label(footer, text="© 2026 Developed by IT Department ",
             font=("Poppins", 9), bg="#f8f9fa", fg="#6b7280").pack(pady=10)

    # Bind scroll-to-canvas on the scrollable content's own widgets now that
    # they all exist - never on bind_all, so dropdowns/popups stay unaffected.
    bind_mousewheel_to_widget_tree(scrollable_frame)

    dash.mainloop()
