

def create_admin_dashboard(admin_data, group_corporations, add_user_popup_func, group_name_display, switch_group_callback=None, filter_transaction_type=None, branches_only=False, allow_add_user=True, filter_branches=None, group_key=None):

    import tkinter as tk
    from tkinter import messagebox, filedialog, ttk
    from firebase_config import db, bucket, get_branches_from_index, decrement_branch_index
    from PIL import Image, ImageTk
    import requests
    from io import BytesIO
    import time
    import datetime
    import os
    import webbrowser
    from head_office_popup import open_head_office_popup
    from head_office_images import open_head_office_images
    from Colors import COLORS
    from notification_system import NotificationSystem
    import threading
    from typing import Dict, List, Optional, Tuple, Any

    # Font system: Use Poppins (modern, professional)
    # Font sizes adjusted for optimal spacing with image display
    FONT_NAME = "Poppins"

    VERSION = "1.1.7"
    
    # Threading lock for safe UI updates
    ui_lock = threading.Lock()
    class OptimizedFirestoreManager:


        def __init__(self, db, bucket):
            self.db = db
            self.bucket = bucket
            self.cache = {}
            self.cache_timeout = 300  # 5 minutes cache for heavy queries (reduced from 30min)
            self.page_size = 25
            self.max_branch_discovery = 100

            self.required_indexes = [
                # For branch queries with filters
                ("branch", "timestamp"),
                ("branch", "transaction_type", "timestamp"),
                ("branch", "date", "timestamp"),
                ("branch", "transaction_type", "date", "timestamp"),

                # For corporation queries with filters
                ("corporations", "timestamp"),
                ("corporations", "transaction_type", "timestamp"),
                ("corporations", "date", "timestamp"),
                ("corporations", "transaction_type", "date", "timestamp"),

                # For efficient branch discovery
                ("corporations", "branch"),
            ]

        def _get_cache_key(self, query_type: str, **params) -> str:
            """Generate consistent cache key"""
            sorted_params = sorted(params.items())
            return f"{query_type}_{hash(str(sorted_params))}"

        def _is_cache_valid(self, cache_key: str) -> bool:
            """Check if cached data is still valid"""
            if cache_key not in self.cache:
                return False
            return time.time() - self.cache[cache_key]['timestamp'] < self.cache_timeout

        def _cache_result(self, cache_key: str, data: Any, custom_timeout: int = None):
            """Cache query result with custom timeout"""
            timeout = custom_timeout or self.cache_timeout
            self.cache[cache_key] = {
                'data': data,
                'timestamp': time.time(),
                'timeout': timeout
            }

        def clear_cache(self, cache_key_pattern: str = None):
            """Clear cache entries. If pattern provided, clear matching keys."""
            if cache_key_pattern is None:
                # Clear all cache
                self.cache.clear()
            else:
                # Clear matching pattern
                keys_to_delete = [k for k in self.cache.keys() if cache_key_pattern in k]
                for k in keys_to_delete:
                    del self.cache[k]

        def load_branches_ultra_optimized(self, group_corps: List[str]) -> List[str]:
            """ULTRA-OPTIMIZED: Load unique branches with absolute minimal reads"""
            cache_key = self._get_cache_key("branches_ultra", corps=str(sorted(group_corps)))

            if self._is_cache_valid(cache_key):
                return self.cache[cache_key]['data']

            try:
                branches_set = set()
                total_reads = 0

                # Strategy 1: Use aggregation query if available (Firestore Count queries)
                # This is the most cost-effective approach for large datasets

                # Strategy 2: Batch corporations and use SELECT with strict limits
                corp_batches = [group_corps[i:i + 10] for i in range(0, len(group_corps), 10)]

                for batch in corp_batches:
                    # CRITICAL: Only select 'branch' field to minimize data transfer cost
                    query = (self.db.collection("Uploaded_Images")
                             .where("corporations", "in", batch)
                             .select(["branch"])  # Only read branch field - MASSIVE cost reduction
                             .limit(self.max_branch_discovery))  # Strict limit

                    docs = query.stream()
                    batch_count = 0

                    for doc in docs:
                        total_reads += 1
                        batch_count += 1

                        data = doc.to_dict()
                        if data and "branch" in data:
                            branch = data.get("branch", "").strip()
                            if branch:
                                branches_set.add(branch)

                        # Early termination to control costs
                        if len(branches_set) >= 50 or total_reads >= self.max_branch_discovery:
                            break

                    if len(branches_set) >= 50 or total_reads >= self.max_branch_discovery:
                        break

                branches_list = sorted(list(branches_set))

                # Cache for longer time since branches don't change often
                self._cache_result(cache_key, branches_list, custom_timeout=120)  # 2 minutes cache (reduced from 1 hour)

                return branches_list

            except Exception as e:
                messagebox.showerror("Error", f"Failed to load branches: {e}")
                return []

        def load_branch_data_cursor_paginated(self, branch_name: str, page_size: int = 25,
                                              cursor_doc=None, filters: Dict = None) -> Tuple[
            List[dict], Optional[Any], bool]:
            """CURSOR-BASED PAGINATION: Most efficient for large datasets"""

            cache_key = self._get_cache_key("branch_cursor",
                                            branch=branch_name,
                                            cursor=str(cursor_doc.id if cursor_doc else None),
                                            filters=str(filters))

            if self._is_cache_valid(cache_key):
                cached = self.cache[cache_key]['data']
                return cached['data'], cached['last_doc'], cached['has_more']

            try:
                # Build optimized query with composite indexes
                query = (self.db.collection("Uploaded_Images")
                         .where("branch", "==", branch_name)
                         .order_by("timestamp", direction="DESCENDING")
                         .limit(page_size + 1))  # +1 to check if there are more pages

                # Apply filters with proper indexing
                if filters:
                    if filters.get('transaction_type') and filters['transaction_type'] != 'All':
                        query = query.where("transaction_type", "==", filters['transaction_type'])

                    if filters.get('start_date'):
                        query = query.where("date", ">=", filters['start_date'])

                    if filters.get('end_date'):
                        query = query.where("date", "<=", filters['end_date'])

                # Apply cursor for pagination
                if cursor_doc:
                    query = query.start_after(cursor_doc)

                docs = list(query.stream())

                # Check if there are more pages
                has_more = len(docs) > page_size
                if has_more:
                    docs = docs[:-1]  # Remove the extra document

                branch_data = []
                last_doc = None

                for doc in docs:
                    data = doc.to_dict()
                    if data:
                        data["doc_id"] = doc.id
                        branch_data.append(data)
                        last_doc = doc

                result = {
                    'data': branch_data,
                    'last_doc': last_doc,
                    'has_more': has_more
                }

                # Cache for shorter time for dynamic data
                self._cache_result(cache_key, result, custom_timeout=300)  # 5 minutes

                return branch_data, last_doc, has_more

            except Exception as e:
                messagebox.showerror("Error", f"Failed to load branch data: {e}")
                return [], None, False

        def get_document_count_estimate(self, branch_name: str = None, corp_name: str = None,
                                        filters: Dict = None) -> int:
            """Get approximate document count using efficient aggregation"""

            cache_key = self._get_cache_key("count_estimate",
                                            branch=branch_name,
                                            corp=corp_name,
                                            filters=str(filters))

            if self._is_cache_valid(cache_key):
                return self.cache[cache_key]['data']

            try:

                base_query = self.db.collection("Uploaded_Images")

                if branch_name:
                    base_query = base_query.where("branch", "==", branch_name)
                elif corp_name:
                    base_query = base_query.where("corporations", "==", corp_name)

                # Apply filters
                if filters:
                    if filters.get('transaction_type') and filters['transaction_type'] != 'All':
                        base_query = base_query.where("transaction_type", "==", filters['transaction_type'])
                    if filters.get('start_date'):
                        base_query = base_query.where("date", ">=", filters['start_date'])
                    if filters.get('end_date'):
                        base_query = base_query.where("date", "<=", filters['end_date'])

                # For large datasets, use sampling approach
                sample_query = base_query.select([]).limit(1000)  # Empty select for counting
                sample_docs = list(sample_query.stream())

                # If we got exactly 1000, there are likely more - estimate
                if len(sample_docs) == 1000:
                    
                    estimated_count = 1000  # Conservative estimate
                else:
                    estimated_count = len(sample_docs)

                # Cache count estimates for longer
                self._cache_result(cache_key, estimated_count, custom_timeout=300)  # 5 minutes (reduced from 30 minutes)

                return estimated_count

            except Exception:
                return 0

        def bulk_operation_optimized(self, operations: List[Dict], batch_size: int = 500):


            try:
    
                for i in range(0, len(operations), batch_size):
                    batch = self.db.batch()
                    batch_ops = operations[i:i + batch_size]

                    for op in batch_ops:
                        if op['type'] == 'delete':
                            doc_ref = self.db.collection("Uploaded_Images").document(op['doc_id'])
                            batch.delete(doc_ref)
                        elif op['type'] == 'update':
                            doc_ref = self.db.collection("Uploaded_Images").document(op['doc_id'])
                            batch.update(doc_ref, op['data'])

                    # Commit batch
                    batch.commit()

                return True

            except Exception as e:
                messagebox.showerror("Error", f"Bulk operation failed: {e}")
                return False

        def search_documents_optimized(self, search_term: str, context: Dict,
                                       page_size: int = 25) -> List[dict]:
            """Optimized document search with proper indexing"""

            cache_key = self._get_cache_key("search",
                                            term=search_term.lower(),
                                            context=str(context))

            if self._is_cache_valid(cache_key):
                return self.cache[cache_key]['data']

            try:
                # For filename search, we need to implement proper text search
                # Firestore doesn't have full-text search, so we use array-contains for keywords

                base_query = self.db.collection("Uploaded_Images")

                # Apply context filters first
                if context.get('type') == 'branch':
                    base_query = base_query.where("branch", "==", context['value'])
                elif context.get('type') == 'corporation':
                    base_query = base_query.where("corporations", "==", context['value'])

                # For better search, you should store filename keywords in an array field
                # and use array-contains-any for efficient searching
                query = (base_query
                         .order_by("timestamp", direction="DESCENDING")
                         .limit(page_size * 5))  # Get more to filter client-side

                docs = list(query.stream())

                # Client-side filtering (not ideal for large datasets)
                search_results = []
                search_lower = search_term.lower()

                for doc in docs:
                    data = doc.to_dict()
                    if data:
                        filename = data.get("filename", "").lower()
                        if search_lower in filename:
                            data["doc_id"] = doc.id
                            search_results.append(data)

                            if len(search_results) >= page_size:
                                break

                # Cache search results briefly
                self._cache_result(cache_key, search_results, custom_timeout=300)

                return search_results

            except Exception as e:
                messagebox.showerror("Error", f"Search failed: {e}")
                return []

        def clear_cache_smart(self):
            """Smart cache clearing - only clear expired entries"""
            current_time = time.time()
            expired_keys = []

            for key, cached_data in self.cache.items():
                timeout = cached_data.get('timeout', self.cache_timeout)
                if current_time - cached_data['timestamp'] > timeout:
                    expired_keys.append(key)

            for key in expired_keys:
                del self.cache[key]


    # Usage in your main application
    def create_optimized_admin_dashboard(admin_data):
        """Modified version of your admin dashboard with optimized operations"""

        # Initialize optimized manager
        optimizer = OptimizedFirestoreManager(db, bucket)

        # Global state management
        class AppState:
            def __init__(self):
                self.current_data = []
                self.current_context = {"type": None, "value": None}
                self.current_cursor = None
                self.has_more_pages = True
                self.page_number = 0

            def reset(self):
                self.current_data.clear()
                self.current_cursor = None
                self.has_more_pages = True
                self.page_number = 0

        app_state = AppState()

        def load_page_data(context, page_size=25, reset_pagination=False):
            """Load data with proper cursor-based pagination"""

            if reset_pagination:
                app_state.reset()

            try:
                if context["type"] == "branch":
                    data, cursor, has_more = optimizer.load_branch_data_cursor_paginated(
                        context["value"],
                        page_size=page_size,
                        cursor_doc=app_state.current_cursor if not reset_pagination else None
                    )
                elif context["type"] == "corporation":
                    data, cursor, has_more = optimizer.load_corporation_data_cursor_paginated(
                        context["value"],
                        page_size=page_size,
                        cursor_doc=app_state.current_cursor if not reset_pagination else None
                    )
                else:
                    return [], None, False

                if reset_pagination:
                    app_state.current_data = data
                else:
                    app_state.current_data.extend(data)

                app_state.current_cursor = cursor
                app_state.has_more_pages = has_more
                app_state.current_context = context

                if not reset_pagination:
                    app_state.page_number += 1

                return data, cursor, has_more

            except Exception as e:
                messagebox.showerror("Error", f"Failed to load data: {e}")
                return [], None, False

        def optimized_search(search_term, context):

            if not search_term.strip():
                return app_state.current_data

            return optimizer.search_documents_optimized(search_term, context)

        def bulk_delete_optimized(selected_doc_ids):

            operations = [{"type": "delete", "doc_id": doc_id} for doc_id in selected_doc_ids]

            return optimizer.bulk_operation_optimized(operations)


        def schedule_cache_cleanup():

            optimizer.clear_cache_smart()

            admin.after(600000, schedule_cache_cleanup)


        admin.after(600000, schedule_cache_cleanup)

        return optimizer, app_state, load_page_data, optimized_search, bulk_delete_optimized

    admin = tk.Tk()

    admin.title(f"Admin Dashboard - Record Management System v{VERSION}")
    admin.state('zoomed')
    admin.configure(bg=COLORS['background'])

    screen_width = admin.winfo_screenwidth()
    screen_height = admin.winfo_screenheight()

    min_width = max(1024, int(screen_width * 0.8))
    min_height = max(768, int(screen_height * 0.8))

    admin.minsize(min_width, min_height)
    admin.geometry(f"{min_width}x{min_height}")

    # Responsive scaling factors
    scale_factor = min(screen_width / 1920, screen_height / 1080)
    font_scale = max(0.8, min(1.2, scale_factor)) * 0.85  # Reduce font sizes by 15% for Poppins

    sidebar_width = max(280, min(380, int(screen_width * 0.22)))

    # Responsive font sizes
    def get_font_size(base_size):
        return max(8, int(base_size * font_scale))


    notification_system = NotificationSystem(admin, admin_data)


    current_loaded_data = []
    current_context = {"type": None, "value": None}
    image_refs = []
    branches = set()
    current_page = [0]
    display_images_page_ref = [None]  # Will be set to display_images_page after it's defined
    active_filters_label_ref = [None]  # Will be set after filter label is created
    active_filters_text_ref = [None]  # Will be set after filter details text is created
    filter_panel_collapsed = [False]  # Persists across show_images() rebuilds (branch switch, refresh)

    def count_group_visible(data_list):
        """How many of these records are visible for this group once Super
        Admin's per-group hidden transaction types (filter_transaction_type,
        an allowlist computed from get_transaction_type_names(group=...)) are
        excluded. Used to keep the 'Total Records' stat honest instead of
        showing the raw pre-filter count."""
        if not filter_transaction_type:
            return len(data_list)
        if isinstance(filter_transaction_type, list):
            return len([img for img in data_list if img.get("transaction_type", "").strip() in filter_transaction_type])
        return len([img for img in data_list if img.get("transaction_type", "").strip() == filter_transaction_type])

    # Pagination state for "Load More" functionality
    pagination_state = {
        "last_doc": None,
        "has_more": False,
        "page_size": 50,
        "total_loaded": 0
    }

    # Transaction type color scheme (for better visual organization)
    TRANSACTION_COLORS = {
        'KYC Individual Records': '#3b82f6',      # Blue
        'KYC Corporate Records': '#1d4ed8',       # Dark Blue
        'Jewelry Renew': '#f59e0b',                # Amber/Gold
        'Jewelry New': '#fbbf24',                  # Light Gold
        'Jewelry Redeem': '#d97706',               # Dark Gold
        'Palawan Payout': '#10b981',               # Green
        'Palawan Sendout': '#34d399',              # Light Green
        'Money Changer Buy': '#8b5cf6',            # Purple
        'Money Changer Sell': '#a78bfa',           # Light Purple
        'Utilities - Electric': '#eab308',         # Yellow
        'Utilities - Water': '#0ea5e9',            # Sky Blue
        'Utilities - Internet': '#6366f1',         # Indigo
        'LBC Padala': '#ec4899',                   # Pink
        'Rental Receipt': '#14b8a6',                # Teal
    }

    # Stats tracking
    stats_data = {
        'total_records': 0,
        'filtered_records': 0,
        'selected_records': 0
    }


    style = ttk.Style()
    style.theme_use('clam')

    style.configure('Modern.TButton',
                    background=COLORS['secondary'],
                    foreground='white',
                    borderwidth=0,
                    focuscolor='none',
                    relief='flat',
                    padding=(int(20 * font_scale), int(10 * font_scale)))

    style.map('Modern.TButton',
              background=[('active', '#2563eb'), ('pressed', '#1d4ed8')])


    def get_file_icon(filename):

        if not filename:
            return "📄", "Unknown File"

        filename_lower = filename.lower()
        if filename_lower.endswith(('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.jfif' )):
            return "🖼️", "Image File"
        elif filename_lower.endswith('.pdf'):
            return "📄", "PDF Document"
        elif filename_lower.endswith(('.doc', '.docx')):
            return "📝", "Word Document"
        elif filename_lower.endswith(('.xls', '.xlsx')):
            return "📊", "Excel File"
        elif filename_lower.endswith('.txt'):
            return "📃", "Text File"
        else:
            return "📄", "Document"


    def create_default_image(icon, file_type, size=(200, 200)):
        """Create a default image with icon and file type text"""
        # Create a simple colored background image
        img = Image.new('RGB', size, color='#f1f5f9')
        return img


    # Professional Sidebar with depth effect
    sidebar_outer = tk.Frame(admin, bg='#0a0f1a', width=sidebar_width + 4)
    sidebar_outer.pack(side="left", fill="y")
    sidebar_outer.pack_propagate(False)
    
    sidebar = tk.Frame(sidebar_outer, width=sidebar_width, bg=COLORS['sidebar'], relief="flat")
    sidebar.pack(side="left", fill="both", expand=True)
    sidebar.pack_propagate(False)

    # Remove hamburger button (cleaner look)
    # hamburger_btn = tk.Button(...)

    # Main content area with responsive padding
    responsive_padding = max(10, int(20 * font_scale))
    main_frame = tk.Frame(admin, bg=COLORS['background'])
    main_frame.pack(side="left", fill=tk.BOTH, expand=True, padx=responsive_padding, pady=responsive_padding)


    # Professional Header with subtle shadow effect
    header_shadow = tk.Frame(main_frame, bg='#e2e8f0', height=3)
    header_shadow.pack(fill="x", pady=(0, 0))
    
    header_frame = tk.Frame(main_frame, bg=COLORS['surface'], relief="flat", bd=0)
    header_frame.pack(fill="x", pady=(0, responsive_padding), ipady=int(18 * font_scale))

    # Left side - Title with icon
    title_frame = tk.Frame(header_frame, bg=COLORS['surface'])
    title_frame.pack(side="left", fill="both", expand=True, padx=(int(25 * font_scale), 0))

    # App icon and title row
    title_row = tk.Frame(title_frame, bg=COLORS['surface'])
    title_row.pack(anchor="w", pady=(int(8 * font_scale), 0))
    
    tk.Label(
        title_row,
        text="📊",
        font=(FONT_NAME, get_font_size(24)),
        bg=COLORS['surface'],
        fg=COLORS['primary']
    ).pack(side="left", padx=(0, int(10 * font_scale)))

    tk.Label(
        title_row,
        text="Record Management System",
        font=(FONT_NAME, get_font_size(22), "bold"),
        bg=COLORS['surface'],
        fg=COLORS['text']
    ).pack(side="left")
    
    # Subtitle with Group Name
    subtitle_text = f"Welcome back, {admin_data.get('name', 'Admin')} • {group_name_display}"
    tk.Label(
        title_frame,
        text=subtitle_text,
        font=(FONT_NAME, get_font_size(12), "bold"),
        bg=COLORS['surface'],
        fg=COLORS['accent']
    ).pack(anchor="w", pady=(int(4 * font_scale), 0))


    buttons_frame = tk.Frame(header_frame, bg=COLORS['surface'])
    buttons_frame.pack(side="right", padx=int(20 * font_scale), pady=int(10 * font_scale))

    # Breadcrumb navigation
    breadcrumb_frame = tk.Frame(main_frame, bg=COLORS['background'])
    breadcrumb_frame.pack(fill="x", pady=(0, int(8 * font_scale)))

    breadcrumb_text = tk.Label(
        breadcrumb_frame,
        text="Dashboard",
        font=(FONT_NAME, get_font_size(10)),
        bg=COLORS['background'],
        fg=COLORS['accent']
    )
    breadcrumb_text.pack(anchor="w")

    content_frame = tk.Frame(main_frame, bg=COLORS['background'])
    content_frame.pack(fill=tk.BOTH, expand=True)

    # Responsive image viewer
    viewer_frame = tk.Frame(content_frame, bg=COLORS['surface'], relief="flat", bd=1)
    viewer_frame.pack(side="left", fill=tk.BOTH, expand=True, padx=(0, int(10 * font_scale)))
    viewer_frame.pack_propagate(False)

    # Dashboard stats cards (display overview)
    stats_frame = tk.Frame(viewer_frame, bg=COLORS['surface'])
    stats_frame.pack(side="top", fill="x", padx=int(15 * font_scale), pady=(int(15 * font_scale), int(8 * font_scale)))

    stats_labels = {}

    def create_stat_card(parent, label_text, initial_value="0"):
        """Create a stat card widget"""
        card = tk.Frame(parent, bg='#e0e7ff', relief="solid", bd=1)
        card.pack(side="left", padx=int(5 * font_scale), fill="both", expand=True)

        label = tk.Label(card, text=label_text, font=(FONT_NAME, get_font_size(9)),
                        bg='#e0e7ff', fg='#4f46e5')
        label.pack(pady=(int(5 * font_scale), 0))

        value = tk.Label(card, text=initial_value, font=(FONT_NAME, get_font_size(14), "bold"),
                        bg='#e0e7ff', fg='#4f46e5')
        value.pack(pady=(0, int(5 * font_scale)))

        return value

    stats_labels['total'] = create_stat_card(stats_frame, "Total Records", "0")
    stats_labels['filtered'] = create_stat_card(stats_frame, "Filtered", "0")
    stats_labels['selected'] = create_stat_card(stats_frame, "Selected", "0")

    # Create sticky filter panel (outside scrollable area)
    sticky_filter_frame = tk.Frame(viewer_frame, bg='#f1f5f9', relief="solid", bd=1)
    sticky_filter_frame.pack(side="top", fill="x", padx=int(15 * font_scale), pady=(int(8 * font_scale), int(12 * font_scale)))

    canvas = tk.Canvas(viewer_frame, bg=COLORS['surface'], highlightthickness=0, bd=0)

    scrollbar_width = max(12, int(16 * font_scale))
    scrollbar = tk.Scrollbar(viewer_frame, orient="vertical", command=canvas.yview,
                             bg=COLORS['border'], troughcolor=COLORS['background'],
                             activebackground=COLORS['secondary'], width=scrollbar_width)
    canvas.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side="right", fill="y", padx=(2, 0))
    canvas.pack(side="left", fill="both", expand=True)

    last_branch = [None]
    last_corporation = [None]

    scroll_frame = tk.Frame(canvas, bg=COLORS['surface'])
    scroll_window = canvas.create_window((0, 0), window=scroll_frame, anchor="nw")

    def on_frame_configure(event):
        canvas.configure(scrollregion=canvas.bbox("all"))
        canvas.itemconfig(scroll_window, width=canvas.winfo_width())

    scroll_frame.bind("<Configure>", on_frame_configure)

    def _on_mousewheel(event):
        # Handle mouse wheel scrolling - works on Windows
        try:
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except:
            pass

    def _on_mousewheel_linux_up(event):
        canvas.yview_scroll(-3, "units")

    def _on_mousewheel_linux_down(event):
        canvas.yview_scroll(3, "units")

    # Bind mouse wheel events to the canvas and related widgets
    canvas.bind("<MouseWheel>", _on_mousewheel, add="+")  # Windows
    canvas.bind("<Button-4>", _on_mousewheel_linux_up, add="+")  # Linux wheel up
    canvas.bind("<Button-5>", _on_mousewheel_linux_down, add="+")  # Linux wheel down

    scroll_frame.bind("<MouseWheel>", _on_mousewheel, add="+")
    sticky_filter_frame.bind("<MouseWheel>", _on_mousewheel, add="+")


    canvas.focus_set()

    def bind_mousewheel_to_main_widgets(widget, visited=None, depth=0):
        """Safe recursive binding with cycle detection and depth limit"""
        if visited is None:
            visited = set()

        if depth > 50:
            return

        # Prevent cycles
        widget_id = id(widget)
        if widget_id in visited:
            return
        visited.add(widget_id)

        try:
            if widget.winfo_exists():
                widget.bind("<MouseWheel>", _on_mousewheel, add="+")
                widget.bind("<Button-4>", _on_mousewheel_linux_up, add="+")
                widget.bind("<Button-5>", _on_mousewheel_linux_down, add="+")
        except (tk.TclError, RuntimeError, AttributeError):
            return

        try:
            children = widget.winfo_children()
            for child in children:
                bind_mousewheel_to_main_widgets(child, visited, depth + 1)
        except (tk.TclError, RuntimeError):
            # Widget or children are destroyed, skip
            pass



    def load_branches_only():
        """Load unique branches using Branches_Index for FAST loading"""
        try:
            # For branches_only mode (Global Reliance), group_corporations are already branch names
            if branches_only:
                branches_list = sorted(list(group_corporations))
                try:
                    from firebase_config import get_all_branches_with_status, _branch_hidden_for_group
                    hidden_branches = {
                        b["branch"] for b in get_all_branches_with_status()
                        if _branch_hidden_for_group(b, group_key)
                    }
                    branches_list = [b for b in branches_list if b not in hidden_branches]
                except Exception:
                    pass
            else:
                # Use the optimized Branches_Index collection for corporation-based queries
                branches_list = get_branches_from_index(list(group_corporations), group=group_key)

                if branches_list:
                    pass
                else:
                    # Fallback to old method if index is empty
                    branches_set = set()

                    # Iterate through all corporations to collect branches
                    for corp in group_corporations:
                        try:
                            docs = db.collection("Uploaded_Images").where("corporations", "==", corp).select(["branch"]).limit(500).stream()

                            for doc in docs:
                                data = doc.to_dict()
                                if data and "branch" in data:
                                    branch = data.get("branch", "").strip()
                                    if branch:
                                        branches_set.add(branch)
                        except Exception as e:
                            continue

                    branches_list = sorted(list(branches_set))

                    # The fallback path reads Uploaded_Images directly and doesn't
                    # know about Super Admin's hidden-branch flag(s) on Branches_Index -
                    # apply it here so hidden branches can't leak back in.
                    try:
                        from firebase_config import get_all_branches_with_status, _branch_hidden_for_group
                        hidden_branches = {
                            b["branch"] for b in get_all_branches_with_status()
                            if _branch_hidden_for_group(b, group_key)
                        }
                        branches_list = [b for b in branches_list if b not in hidden_branches]
                    except Exception:
                        pass

            # Filter out branches if filter_branches is specified (case-insensitive)
            if filter_branches:
                hidden_lower = {b.lower().strip() for b in filter_branches}
                branches_list = [b for b in branches_list if b.lower().strip() not in hidden_lower]

            return branches_list

        except Exception as e:
            messagebox.showerror("Error", f"Failed to load branches: {e}")
            return []

    def load_branch_data(branch_name, page_size=50, last_doc=None, start_date=None, end_date=None):
        """Load branch data with pagination and optional date filtering"""
        try:
            query = db.collection("Uploaded_Images").where("branch", "==", branch_name)

            # Try with date filters first
            try:
                # Apply date filters if provided
                if start_date:
                    query = query.where("date", ">=", start_date)
                if end_date:
                    query = query.where("date", "<=", end_date)

                query = query.order_by("date", direction="DESCENDING")

                if last_doc:
                    query = query.start_after(last_doc)

                query = query.limit(page_size)
                docs = list(query.stream())

            except Exception as index_error:
                # Fallback if composite index doesn't exist - load without date filters
                if "index" in str(index_error).lower():
                    query = db.collection("Uploaded_Images").where("branch", "==", branch_name)
                    query = query.order_by("date", direction="DESCENDING")
                    if last_doc:
                        query = query.start_after(last_doc)
                    query = query.limit(page_size)
                    docs = list(query.stream())
                else:
                    raise

            branch_data = []
            last_document = None

            for doc in docs:
                data = doc.to_dict()
                if data:
                    data["doc_id"] = doc.id
                    data["_doc_snapshot"] = doc
                    branch_data.append(data)
                    last_document = doc

            has_more = len(docs) == page_size
            return branch_data, last_document, has_more

        except Exception as e:
            messagebox.showerror("Error", f"Failed to load branch data for '{branch_name}': {e}")
            return [], None, False

    def load_branch_data_threaded(branch_name, callback, page_size=50):
        """Load branch data in background thread to keep UI responsive"""
        def _load():
            try:
                data, last_doc, has_more = load_branch_data(branch_name, page_size)
                admin.after(0, lambda: callback(data, last_doc, has_more))
            except Exception as e:
                admin.after(0, lambda: messagebox.showerror("Error", f"Failed to load data: {e}"))
        
        thread = threading.Thread(target=_load, daemon=True)
        thread.start()
        return thread

    def load_corporation_data(corporation_name, page_size=50, last_doc=None, start_date=None, end_date=None):
        """Load data for a specific corporation with pagination and optional date filtering"""
        try:
            query = db.collection("Uploaded_Images").where("corporations", "==", corporation_name)

            # Try with date filters first
            try:
                # Apply date filters if provided
                if start_date:
                    query = query.where("date", ">=", start_date)
                if end_date:
                    query = query.where("date", "<=", end_date)

                query = query.order_by("date", direction="DESCENDING")

                if last_doc:
                    query = query.start_after(last_doc)

                query = query.limit(page_size)
                docs = list(query.stream())

            except Exception as index_error:
                # Fallback if composite index doesn't exist - load without date filters
                if "index" in str(index_error).lower():
                    query = db.collection("Uploaded_Images").where("corporations", "==", corporation_name)
                    query = query.order_by("date", direction="DESCENDING")
                    if last_doc:
                        query = query.start_after(last_doc)
                    query = query.limit(page_size)
                    docs = list(query.stream())
                else:
                    raise

            corp_data = []
            last_document = None

            for doc in docs:
                data = doc.to_dict()
                if data:
                    data["doc_id"] = doc.id
                    data["_doc_snapshot"] = doc
                    corp_data.append(data)
                    last_document = doc

            has_more = len(docs) == page_size
            return corp_data, last_document, has_more

        except Exception as e:
            messagebox.showerror("Error", f"Failed to load corporation data for '{corporation_name}': {e}")
            return [], None, False

    def load_corporation_data_threaded(corporation_name, callback, page_size=50):
        """Load corporation data in background thread"""
        def _load():
            try:
                data, last_doc, has_more = load_corporation_data(corporation_name, page_size)
                admin.after(0, lambda: callback(data, last_doc, has_more))
            except Exception as e:
                admin.after(0, lambda: messagebox.showerror("Error", f"Failed to load data: {e}"))
        
        thread = threading.Thread(target=_load, daemon=True)
        thread.start()
        return thread

    # Initialize with lightweight branch loading
    available_branches = load_branches_only()
    branches.update(available_branches)


    def refresh_data():
        global current_loaded_data, current_context, pagination_state

        current_time = time.time()

        # Prevent rapid successive calls
        if hasattr(refresh_data, '_last_refresh'):
            if current_time - refresh_data._last_refresh < 2.0:
                return

        # Prevent concurrent refreshes
        if hasattr(refresh_data, '_refreshing') and refresh_data._refreshing:
            return

        def do_refresh():
            try:
                refresh_data._refreshing = True
                refresh_data._last_refresh = current_time

                # Show loading indicator with animation on main thread
                loading_label_ref = [None]
                spinner_chars = ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏']
                spinner_idx = [0]

                def show_loading():
                    for widget in scroll_frame.winfo_children():
                        widget.destroy()
                    image_refs.clear()

                    loading_frame = tk.Frame(scroll_frame, bg=COLORS['surface'], relief="flat", bd=1)
                    loading_frame.pack(pady=50, padx=20, fill="x", ipady=30)

                    loading_label_ref[0] = tk.Label(
                        loading_frame,
                        text=f"{spinner_chars[0]} Refreshing data...",
                        font=(FONT_NAME, get_font_size(16), "bold"),
                        bg=COLORS['surface'],
                        fg=COLORS['secondary']
                    )
                    loading_label_ref[0].pack()
                    admin.update_idletasks()
                    animate_spinner()

                def animate_spinner():
                    if loading_label_ref[0] and refresh_data._refreshing:
                        spinner_idx[0] = (spinner_idx[0] + 1) % len(spinner_chars)
                        loading_label_ref[0].config(text=f"{spinner_chars[spinner_idx[0]]} Refreshing data...")
                        admin.after(150, animate_spinner)

                admin.after(0, show_loading)

                # Fetch data in background thread (blocking operations here)
                new_data = []
                context_type = current_context.get("type")
                context_value = current_context.get("value")

                if context_type == "branch" and context_value:
                    last_doc = None
                    has_more = True
                    while has_more:
                        data_result = load_branch_data(context_value, page_size=10000, start_date=None, end_date=None, last_doc=last_doc)
                        if isinstance(data_result, tuple):
                            batch_data, last_doc, has_more = data_result
                        else:
                            batch_data = data_result
                            has_more = False
                        new_data.extend(batch_data)
                elif context_type == "corporation" and context_value:
                    last_doc = None
                    has_more = True
                    while has_more:
                        data_result = load_corporation_data(context_value, page_size=10000, start_date=None, end_date=None, last_doc=last_doc)
                        if isinstance(data_result, tuple):
                            batch_data, last_doc, has_more = data_result
                        else:
                            batch_data = data_result
                            has_more = False
                        new_data.extend(batch_data)
                elif not context_type:
                    # No context, just refresh branches
                    admin.after(0, lambda: admin.after_cancel(getattr(do_refresh, '_ui_schedule', None)) if hasattr(do_refresh, '_ui_schedule') else None)
                    admin.after(0, lambda: (setattr(refresh_data, '_refreshing', False), show_branch_buttons()))
                    return

                # Update UI on main thread
                def update_ui():
                    try:
                        current_loaded_data.clear()
                        current_loaded_data.extend(new_data)
                        pagination_state["total_loaded"] = len(current_loaded_data)
                        visible_count = count_group_visible(current_loaded_data)
                        stats_data['total_records'] = visible_count
                        stats_labels['total'].config(text=str(visible_count))
                        current_page[0] = 0
                        if display_images_page_ref[0]:
                            display_images_page_ref[0]()
                    finally:
                        refresh_data._refreshing = False

                admin.after(0, update_ui)

            except Exception as e:
                messagebox.showerror("Refresh Error", f"Failed to refresh data: {str(e)}")
                refresh_data._refreshing = False

        # Run refresh in separate thread - data fetching happens here
        threading.Thread(target=do_refresh, daemon=True).start()

    def show_notifications():
        """Show notifications - placeholder function"""
        notification_system.open_notifications()

    # Modern button styling helper
    def create_modern_button(parent, text, bg_color, command, icon=""):
        """Create a modern styled button with hover effects"""
        btn = tk.Button(
            parent,
            text=f"{icon} {text}" if icon else text,
            font=(FONT_NAME, get_font_size(10), "bold"),
            bg=bg_color,
            fg="white",
            bd=0,
            relief="flat",
            cursor="hand2",
            padx=int(18 * font_scale),
            pady=int(10 * font_scale),
            activebackground=bg_color,
            activeforeground="white",
            command=command
        )
        
        # Hover effects
        original_bg = bg_color
        def darken_color(hex_color):
            # Simple darkening
            r = max(0, int(hex_color[1:3], 16) - 20)
            g = max(0, int(hex_color[3:5], 16) - 20)
            b = max(0, int(hex_color[5:7], 16) - 20)
            return f'#{r:02x}{g:02x}{b:02x}'
        
        hover_bg = darken_color(bg_color)
        
        def on_enter(e):
            btn.config(bg=hover_bg)
        def on_leave(e):
            btn.config(bg=original_bg)
        
        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        
        return btn

    # Create notification button (modern style) - hide for Global Reliance
    admin_group = admin_data.get('group', '').lower() if admin_data else ''
    # Create refresh button (modern style)
    refresh_btn = create_modern_button(
        buttons_frame, "Refresh", COLORS['primary'], refresh_data, "🔄"
    )
    refresh_btn.pack(side="left")

    # Create switch group button if callback is provided (for supervisor/liaison accounts)
    if switch_group_callback:
        def switch_group():
            admin.destroy()
            switch_group_callback()

        switch_group_btn = create_modern_button(
            buttons_frame, "Switch Group", COLORS['secondary'], switch_group, "🔀"
        )
        switch_group_btn.pack(side="left", padx=(int(8 * font_scale), 0))
    # Add switch group button for Liaison-Compliance users (without callback, they have their own handler)
    elif filter_transaction_type and admin_data.get('role', '').lower() == 'liaison-compliance':
        def switch_liaison_group():
            admin.destroy()
            # This will trigger the group selection dialog again in head_office_dashboard
            from head_office_dashboard import show_branch_selection_for_liaison
            show_branch_selection_for_liaison(admin_data, admin)

        switch_group_btn = create_modern_button(
            buttons_frame, "Switch Group", COLORS['secondary'], switch_liaison_group, "🔀"
        )
        switch_group_btn.pack(side="left", padx=(int(8 * font_scale), 0))

    # === MEMO BOARD (admin uploads, all branches can view) ===
    def open_upload_memo_popup():
        from firebase_config import upload_memo

        popup = tk.Toplevel(admin)
        popup.title("Upload Memo")
        popup.geometry("520x620")
        popup.configure(bg=COLORS['surface'])
        popup.grab_set()
        popup.transient(admin)
        popup.minsize(480, 520)

        header = tk.Frame(popup, bg=COLORS['secondary'], height=60)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="📋 Upload Memo", font=(FONT_NAME, get_font_size(16), "bold"),
                 bg=COLORS['secondary'], fg="white").pack(pady=15)

        # Footer (status + buttons) packed first so it's always visible at the bottom,
        # regardless of how tall the form body ends up being.
        footer = tk.Frame(popup, bg=COLORS['surface'])
        footer.pack(side="bottom", fill="x", padx=25, pady=(0, 20))

        body = tk.Frame(popup, bg=COLORS['surface'])
        body.pack(fill="both", expand=True, padx=25, pady=20)

        tk.Label(body, text="Title", font=(FONT_NAME, get_font_size(11), "bold"),
                 bg=COLORS['surface'], fg=COLORS['text']).pack(anchor="w")
        title_var = tk.StringVar(master=admin)
        title_entry = tk.Entry(body, textvariable=title_var, font=(FONT_NAME, get_font_size(11)),
                                relief="solid", bd=1)
        title_entry.pack(fill="x", ipady=6, pady=(4, 15))

        tk.Label(body, text="Description (optional)", font=(FONT_NAME, get_font_size(11), "bold"),
                 bg=COLORS['surface'], fg=COLORS['text']).pack(anchor="w")
        desc_text = tk.Text(body, height=6, font=(FONT_NAME, get_font_size(10)), relief="solid", bd=1, wrap="word")
        desc_text.pack(fill="x", pady=(4, 15))

        tk.Label(body, text="Attached File", font=(FONT_NAME, get_font_size(11), "bold"),
                 bg=COLORS['surface'], fg=COLORS['text']).pack(anchor="w")

        selected_file = {"path": None}
        file_label = tk.Label(body, text="No file selected", font=(FONT_NAME, get_font_size(9)),
                               bg=COLORS['surface'], fg=COLORS['muted'], anchor="w")
        file_label.pack(fill="x", pady=(4, 10))

        def choose_file():
            path = filedialog.askopenfilename(title="Select memo file")
            if path:
                selected_file["path"] = path
                file_label.config(text=os.path.basename(path), fg=COLORS['text'])

        choose_btn = create_modern_button(body, "Choose File", COLORS['primary'], choose_file, "📎")
        choose_btn.pack(anchor="w", pady=(0, 15))

        status_label = tk.Label(footer, text="", font=(FONT_NAME, get_font_size(9)),
                                 bg=COLORS['surface'], fg=COLORS['muted'])
        status_label.pack(fill="x")

        btn_row = tk.Frame(footer, bg=COLORS['surface'])
        btn_row.pack(fill="x", pady=(10, 0))

        def do_submit():
            title = title_var.get().strip()
            description = desc_text.get("1.0", "end").strip()
            file_path = selected_file["path"]

            if not title:
                messagebox.showwarning("Missing Title", "Please enter a title for the memo.")
                return
            if not file_path:
                messagebox.showwarning("Missing File", "Please choose a file to attach.")
                return

            submit_btn.config(state="disabled")
            status_label.config(text="Uploading memo...", fg=COLORS['primary'])
            popup.update_idletasks()

            def do_upload():
                result = upload_memo(
                    file_path, title, description,
                    admin_data.get('username', 'Unknown Admin'),
                    admin_data.get('group', '')
                )

                def finish():
                    if result.get('success'):
                        messagebox.showinfo("Memo Uploaded", "The memo was uploaded and is now visible to all branches.")
                        popup.destroy()
                    else:
                        submit_btn.config(state="normal")
                        status_label.config(text="", fg=COLORS['muted'])
                        messagebox.showerror("Upload Failed", f"Failed to upload memo: {result.get('error', 'Unknown error')}")

                admin.after(0, finish)

            threading.Thread(target=do_upload, daemon=True).start()

        submit_btn = create_modern_button(btn_row, "Upload Memo", COLORS['success'], do_submit, "📤")
        submit_btn.pack(side="left")

        cancel_btn = create_modern_button(btn_row, "Cancel", COLORS['muted'], popup.destroy, "")
        cancel_btn.pack(side="left", padx=(10, 0))

    def open_manage_memos_popup():
        from firebase_config import get_all_memos, delete_memo

        popup = tk.Toplevel(admin)
        popup.title("Manage Memos")
        popup.geometry("800x550")
        popup.configure(bg=COLORS['surface'])
        popup.grab_set()
        popup.transient(admin)

        MEMOS_PER_PAGE = 10
        memos_cache = []
        current_page = [1]

        header = tk.Frame(popup, bg=COLORS['secondary'], height=60)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="📋 Manage Memos", font=(FONT_NAME, get_font_size(16), "bold"),
                 bg=COLORS['secondary'], fg="white").pack(side="left", padx=20, pady=15)
        total_label_m = tk.Label(header, text="", font=(FONT_NAME, get_font_size(10)),
                                  bg=COLORS['secondary'], fg="white")
        total_label_m.pack(side="right", padx=20)

        list_frame = tk.Frame(popup, bg=COLORS['surface'])
        list_frame.pack(fill="both", expand=True, padx=15, pady=(15, 5))

        canvas_m = tk.Canvas(list_frame, bg=COLORS['surface'], highlightthickness=0)
        scroll_m = ttk.Scrollbar(list_frame, orient="vertical", command=canvas_m.yview)
        inner_m = tk.Frame(canvas_m, bg=COLORS['surface'])

        inner_m.bind("<Configure>", lambda e: canvas_m.configure(scrollregion=canvas_m.bbox("all")))
        canvas_m.create_window((0, 0), window=inner_m, anchor="nw", width=740)
        canvas_m.configure(yscrollcommand=scroll_m.set)
        canvas_m.pack(side="left", fill="both", expand=True)
        scroll_m.pack(side="right", fill="y")

        # Pagination controls
        pagination_frame_m = tk.Frame(popup, bg=COLORS['surface'])
        pagination_frame_m.pack(fill="x", padx=15, pady=(0, 15))

        page_info_label_m = tk.Label(pagination_frame_m, text="", font=(FONT_NAME, get_font_size(9)),
                                      bg=COLORS['surface'], fg=COLORS['muted'])
        page_info_label_m.pack(side="left")

        nav_buttons_m = tk.Frame(pagination_frame_m, bg=COLORS['surface'])
        nav_buttons_m.pack(side="right")

        def go_prev_m():
            if current_page[0] > 1:
                current_page[0] -= 1
                render_page()

        def go_next_m():
            total_pages = max(1, (len(memos_cache) + MEMOS_PER_PAGE - 1) // MEMOS_PER_PAGE)
            if current_page[0] < total_pages:
                current_page[0] += 1
                render_page()

        prev_btn_m = tk.Button(nav_buttons_m, text="◀ Previous", font=(FONT_NAME, get_font_size(9), "bold"),
                                bg=COLORS['light'], fg=COLORS['text'], relief="flat", cursor="hand2",
                                padx=12, pady=5, command=go_prev_m)
        prev_btn_m.pack(side="left", padx=(0, 6))

        next_btn_m = tk.Button(nav_buttons_m, text="Next ▶", font=(FONT_NAME, get_font_size(9), "bold"),
                                bg=COLORS['light'], fg=COLORS['text'], relief="flat", cursor="hand2",
                                padx=12, pady=5, command=go_next_m)
        next_btn_m.pack(side="left")

        def render_page():
            for w in inner_m.winfo_children():
                w.destroy()
            canvas_m.yview_moveto(0)

            total_pages = max(1, (len(memos_cache) + MEMOS_PER_PAGE - 1) // MEMOS_PER_PAGE)
            total_label_m.config(text=f"Total: {len(memos_cache)} memos")

            if not memos_cache:
                tk.Label(inner_m, text="No memos uploaded yet.", font=(FONT_NAME, get_font_size(11)),
                         bg=COLORS['surface'], fg=COLORS['muted']).pack(pady=30)
                page_info_label_m.config(text="")
                prev_btn_m.config(state="disabled")
                next_btn_m.config(state="disabled")
                return

            start = (current_page[0] - 1) * MEMOS_PER_PAGE
            page_memos = memos_cache[start:start + MEMOS_PER_PAGE]

            for memo in page_memos:
                row = tk.Frame(inner_m, bg="white", relief="solid", bd=1)
                row.pack(fill="x", pady=5, padx=5)

                # Pack the actions column FIRST so it reserves its space on the
                # right before the info column expands to fill the row - packing
                # the expanding side first would starve actions of any width.
                actions = tk.Frame(row, bg="white")
                actions.pack(side="right", padx=12, pady=10)

                def make_open(url=memo.get('url')):
                    return lambda: webbrowser.open(url) if url else None

                open_btn = tk.Button(actions, text="🔗 Open", font=(FONT_NAME, get_font_size(9), "bold"),
                                      bg=COLORS['primary'], fg="white", relief="flat", cursor="hand2",
                                      padx=10, pady=5, command=make_open())
                open_btn.pack(side="left", padx=(0, 6))

                def make_delete(doc_id=memo.get('doc_id'), storage_path=memo.get('storage_path'), title=memo.get('title', 'this memo')):
                    def _delete():
                        if messagebox.askyesno("Confirm Delete", f"Delete memo '{title}'? This cannot be undone."):
                            if delete_memo(doc_id, storage_path):
                                refresh_list()
                            else:
                                messagebox.showerror("Delete Failed", "Could not delete this memo.")
                    return _delete

                del_btn = tk.Button(actions, text="🗑 Delete", font=(FONT_NAME, get_font_size(9), "bold"),
                                     bg=COLORS['danger'], fg="white", relief="flat", cursor="hand2",
                                     padx=10, pady=5, command=make_delete())
                del_btn.pack(side="left")

                info = tk.Frame(row, bg="white")
                info.pack(side="left", fill="both", expand=True, padx=12, pady=10)

                tk.Label(info, text=memo.get('title', 'Untitled'), font=(FONT_NAME, get_font_size(11), "bold"),
                         bg="white", fg=COLORS['text'], anchor="w").pack(fill="x")

                uploaded_at = memo.get('uploaded_at')
                date_str = uploaded_at.strftime("%Y-%m-%d %H:%M") if hasattr(uploaded_at, 'strftime') else ""
                meta = f"By {memo.get('uploaded_by', 'Unknown')}  •  {date_str}  •  {memo.get('filename', '')}"
                tk.Label(info, text=meta, font=(FONT_NAME, get_font_size(9)),
                         bg="white", fg=COLORS['muted'], anchor="w").pack(fill="x")

            page_info_label_m.config(text=f"Page {current_page[0]} of {total_pages}")
            prev_btn_m.config(state="normal" if current_page[0] > 1 else "disabled")
            next_btn_m.config(state="normal" if current_page[0] < total_pages else "disabled")

        def refresh_list():
            # get_all_memos() already returns newest-first (uploaded_at DESCENDING)
            memos_cache[:] = get_all_memos()
            total_pages = max(1, (len(memos_cache) + MEMOS_PER_PAGE - 1) // MEMOS_PER_PAGE)
            current_page[0] = min(current_page[0], total_pages)
            render_page()

        refresh_list()

    try:
        from firebase_config import get_system_setting
        _memo_board_enabled = get_system_setting('memo_board_enabled', True)
    except Exception:
        _memo_board_enabled = True

    if _memo_board_enabled and admin_data.get('role', '').lower() != 'liaison-compliance':
        upload_memo_btn = create_modern_button(
            buttons_frame, "Upload Memo", COLORS['accent'], open_upload_memo_popup, "📋"
        )
        upload_memo_btn.pack(side="left", padx=(int(8 * font_scale), 0))

        manage_memos_btn = create_modern_button(
            buttons_frame, "View Memos", COLORS['secondary'], open_manage_memos_popup, "📄"
        )
        manage_memos_btn.pack(side="left", padx=(int(8 * font_scale), 0))

    def show_images(branch=None, corporation=None, force_reload=False):
        global current_loaded_data, current_context, pagination_state

        # Ensure variables are properly initialized
        try:
            _ = current_context.get("type")
            len(current_loaded_data)
        except (NameError, AttributeError):
            current_loaded_data = []
            current_context = {"type": None, "value": None}
            pagination_state = {"last_doc": None, "has_more": False, "page_size": 10000, "total_loaded": 0}

        # Determine what data we need
        if corporation:
            context_key = ("corporation", corporation)
        elif branch:
            context_key = ("branch", branch)
        else:
            return

        # Check if we need to reload data
        need_reload = (force_reload or
                       current_context.get("type") != context_key[0] or
                       current_context.get("value") != context_key[1] or
                       len(current_loaded_data) == 0)

        if need_reload:
            # Clear existing UI
            for widget in scroll_frame.winfo_children():
                widget.destroy()
            image_refs.clear()

            # Show loading indicator
            loading_frame = tk.Frame(scroll_frame, bg=COLORS['surface'], relief="flat", bd=1)
            loading_frame.pack(pady=50, padx=20, fill="x", ipady=30)

            loading_label = tk.Label(
                loading_frame,
                text=f"🔄 Loading {context_key[0]}: {context_key[1]}...",
                font=(FONT_NAME, get_font_size(16), "bold"),
                bg=COLORS['surface'],
                fg=COLORS['secondary']
            )
            loading_label.pack()

            # Update UI to show loading
            admin.update_idletasks()

            # Extract date filters if set
            start_date_str = start_date_var.get().strip() if 'start_date_var' in locals() else ""
            end_date_str = end_date_var.get().strip() if 'end_date_var' in locals() else ""

            start_date_param = None
            end_date_param = None
            try:
                if start_date_str:
                    start_date_param = start_date_str
                if end_date_str:
                    end_date_param = end_date_str
            except:
                pass

            # Load ALL data - keep fetching until no more records
            current_loaded_data = []
            last_doc = None
            has_more = True
            batch_num = 0

            if corporation:
                while has_more:
                    batch_num += 1
                    data_result = load_corporation_data(corporation, page_size=pagination_state["page_size"], start_date=start_date_param, end_date=end_date_param, last_doc=last_doc)
                    if isinstance(data_result, tuple):
                        batch_data, last_doc, has_more = data_result
                    else:
                        batch_data = data_result
                        last_doc = None
                        has_more = False
                    current_loaded_data.extend(batch_data)
            elif branch:
                while has_more:
                    batch_num += 1
                    data_result = load_branch_data(branch, page_size=pagination_state["page_size"], start_date=start_date_param, end_date=end_date_param, last_doc=last_doc)
                    if isinstance(data_result, tuple):
                        batch_data, last_doc, has_more = data_result
                    else:
                        batch_data = data_result
                        last_doc = None
                        has_more = False
                    current_loaded_data.extend(batch_data)

            pagination_state["total_loaded"] = len(current_loaded_data)
            pagination_state["has_more"] = False

            # Update stats display
            visible_count = count_group_visible(current_loaded_data)
            stats_data['total_records'] = visible_count
            stats_labels['total'].config(text=str(visible_count))

            # Update current context
            current_context = {"type": context_key[0], "value": context_key[1]}

            # Remove loading indicator
            loading_frame.destroy()

        # Clear UI for fresh display
        for widget in scroll_frame.winfo_children():
            widget.destroy()
        image_refs.clear()

        # Use current_loaded_data instead of images_by_branch
        all_images = current_loaded_data

        # === MODERN FILTER PANEL (STICKY AT TOP) ===
        filter_panel_bg = '#f1f5f9'  # Light neutral background

        # Clear previous filters from sticky panel
        for widget in sticky_filter_frame.winfo_children():
            widget.destroy()

        # Use sticky_filter_frame (outside scroll area) instead of scroll_frame
        filter_frame = sticky_filter_frame

        # Filter header with title and icon
        filter_header = tk.Frame(filter_frame, bg='#0f172a')
        filter_header.pack(fill="both", expand=False)
        admin.update_idletasks()

        tk.Label(
            filter_header,
            text="   FILTERS",
            font=(FONT_NAME, get_font_size(11), "bold"),
            bg='#0f172a',
            fg="white",
            pady=int(8 * font_scale)
        ).pack(side="left")

        # Active filters indicator - always visible with minimum width
        active_filters_label = tk.Label(
            filter_header,
            text="",
            font=(FONT_NAME, get_font_size(10), "bold"),  # Slightly larger font
            bg='#0f172a',
            fg='#fbbf24',  # Gold color for visibility
            width=25,
            height=1,
            anchor="w",
            padx=int(8 * font_scale),
            pady=int(4 * font_scale)
        )
        active_filters_label.pack(side="left", padx=int(10 * font_scale), pady=int(5 * font_scale))
        active_filters_label_ref[0] = active_filters_label  # Store reference for filter updates

        # Collapse/expand toggle - lets the filter form get out of the way so
        # more upload cards fit on screen, without losing the filters (the
        # header bar with active-filter count stays visible either way)
        def toggle_filter_panel():
            filter_panel_collapsed[0] = not filter_panel_collapsed[0]
            if filter_panel_collapsed[0]:
                active_filters_details.pack_forget()
                filter_content.pack_forget()
                toggle_filter_btn.config(text="▼ Show Filters")
            else:
                active_filters_details.pack(fill="x", padx=int(10 * font_scale), pady=(int(5 * font_scale), 0))
                filter_content.pack(fill="x", padx=int(15 * font_scale), pady=int(12 * font_scale))
                toggle_filter_btn.config(text="▲ Hide Filters")

        toggle_filter_btn = tk.Button(
            filter_header,
            text="▲ Hide Filters",
            font=(FONT_NAME, get_font_size(9), "bold"),
            bg='#0f172a',
            fg="#94a3b8",
            activebackground='#1e293b',
            activeforeground="white",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=int(10 * font_scale),
            command=lambda: toggle_filter_panel()
        )
        toggle_filter_btn.pack(side="right", padx=int(10 * font_scale))

        # Active filter details section - shows which filters are active
        active_filters_details = tk.Frame(filter_frame, bg=filter_panel_bg, relief="solid", bd=1, height=int(35 * font_scale))
        active_filters_details.pack(fill="x", padx=int(10 * font_scale), pady=(int(5 * font_scale), 0))
        active_filters_details.pack_propagate(False)

        active_filters_text = tk.Label(
            active_filters_details,
            text="No active filters",
            font=(FONT_NAME, get_font_size(9)),
            bg=filter_panel_bg,
            fg='#64748b',
            anchor="w",
            padx=int(10 * font_scale),
            pady=int(5 * font_scale),
            wraplength=int(1200 * font_scale),
            height=1
        )
        active_filters_text.pack(fill="both", expand=False)
        active_filters_text_ref[0] = active_filters_text
        admin.update_idletasks()

        # Force update to get actual dimensions
        admin.update_idletasks()
        label_width = active_filters_label.winfo_width()
        label_height = active_filters_label.winfo_height()

        filename_search_var = tk.StringVar(master=admin)
        trans_type_var = tk.StringVar(master=admin, value="All")
        start_date_var = tk.StringVar(master=admin)
        end_date_var = tk.StringVar(master=admin)

        # Determine available transaction types
        if filter_transaction_type:
            if isinstance(filter_transaction_type, list):
                transaction_types = ["All"] + sorted(filter_transaction_type)
            else:
                transaction_types = ["All", filter_transaction_type]
        else:
            transaction_types = sorted(
                set(img.get("transaction_type", "") for img in all_images if img.get("transaction_type")))
            transaction_types = ["All"] + transaction_types

        # Content frame with proper padding
        filter_content = tk.Frame(filter_frame, bg=filter_panel_bg)
        filter_content.pack(fill="x", padx=int(15 * font_scale), pady=int(12 * font_scale))

        # SECTION 1: Text Filters
        section1_label = tk.Label(
            filter_content,
            text="Search & Filter",
            font=(FONT_NAME, get_font_size(10), "bold"),
            bg=filter_panel_bg,
            fg='#334155'
        )
        section1_label.pack(anchor="w", pady=(0, int(8 * font_scale)))

        # Transaction Type + Search in one row
        filter_row1 = tk.Frame(filter_content, bg=filter_panel_bg)
        filter_row1.pack(fill="x", pady=(0, int(12 * font_scale)))

        # Transaction Type
        trans_type_label = tk.Label(
            filter_row1,
            text="Type:",
            font=(FONT_NAME, get_font_size(9)),
            bg=filter_panel_bg,
            fg='#475569',
            width=8,
            anchor="w"
        )
        trans_type_label.pack(side="left", padx=(0, int(8 * font_scale)))

        # ttk.Combobox instead of tk.OptionMenu - a tk.Menu dropdown can't
        # scroll and just overflows off-screen once the type list gets long
        # (now that Super Admin can unhide everything at once). Combobox's
        # dropdown is a real scrollable listbox.
        trans_type_menu = ttk.Combobox(
            filter_row1,
            textvariable=trans_type_var,
            values=transaction_types,
            state="readonly",
            font=(FONT_NAME, get_font_size(9)),
            width=20
        )
        trans_type_menu.pack(side="left", fill="x", expand=True, padx=(0, int(12 * font_scale)))

        # Search by Filename
        search_label = tk.Label(
            filter_row1,
            text="Search:",
            font=(FONT_NAME, get_font_size(9)),
            bg=filter_panel_bg,
            fg='#475569',
            width=8,
            anchor="w"
        )
        search_label.pack(side="left", padx=(0, int(8 * font_scale)))

        filename_search_entry = tk.Entry(
            filter_row1,
            textvariable=filename_search_var,
            font=(FONT_NAME, get_font_size(9)),
            bg='white',
            fg=COLORS['text'],
            bd=1,
            relief="solid",
            insertbackground=COLORS['secondary']
        )
        filename_search_entry.pack(side="left", fill="x", expand=True)

        # Placeholder text behavior
        def on_filename_focus_in(event):
            if filename_search_entry.get() == "Enter filename...":
                filename_search_entry.delete(0, tk.END)
                filename_search_entry.config(fg=COLORS['text'])

        def on_filename_focus_out(event):
            if not filename_search_entry.get():
                filename_search_entry.insert(0, "Enter filename...")
                filename_search_entry.config(fg=COLORS['muted'])

        filename_search_entry.insert(0, "Enter filename...")
        filename_search_entry.config(fg=COLORS['muted'])
        filename_search_entry.bind("<FocusIn>", on_filename_focus_in)
        filename_search_entry.bind("<FocusOut>", on_filename_focus_out)

        # SECTION 2: Date Range
        section2_label = tk.Label(
            filter_content,
            text="Date Range",
            font=(FONT_NAME, get_font_size(10), "bold"),
            bg=filter_panel_bg,
            fg='#334155'
        )
        section2_label.pack(anchor="w", pady=(0, int(8 * font_scale)))

        filter_row2 = tk.Frame(filter_content, bg=filter_panel_bg)
        filter_row2.pack(fill="x", pady=(0, int(12 * font_scale)))

        try:
            from tkcalendar import DateEntry
        except ImportError:
            DateEntry = None

        # From date
        tk.Label(
            filter_row2,
            text="From:",
            font=(FONT_NAME, get_font_size(9)),
            bg=filter_panel_bg,
            fg='#475569',
            width=8,
            anchor="w"
        ).pack(side="left", padx=(0, int(8 * font_scale)))

        date_width = 12

        if 'DateEntry' in locals() and DateEntry:
            start_date_picker = DateEntry(
                filter_row2,
                textvariable=start_date_var,
                font=(FONT_NAME, get_font_size(9)),
                width=date_width,
                date_pattern='yyyy-mm-dd',
                background=COLORS['secondary'],
                foreground='white',
                borderwidth=1,
                relief="solid",
                selectmode='day',
                headersforeground='white',
                headersbackground=COLORS['secondary'],
                normalbackground='white',
                normalforeground='black',
                weekendforeground='#64748b',
                weekendbackground='#f1f5f9',
                othermonthforeground='#cbd5e1',
                othermonthweforeground='#cbd5e1',
                disabledforeground='#94a3b8'
            )
            start_date_picker.pack(side="left", padx=(0, int(12 * font_scale)))

            tk.Label(
                filter_row2,
                text="To:",
                font=(FONT_NAME, get_font_size(9)),
                bg=filter_panel_bg,
                fg='#475569',
                width=8,
                anchor="w"
            ).pack(side="left", padx=(0, int(8 * font_scale)))

            end_date_picker = DateEntry(
                filter_row2,
                textvariable=end_date_var,
                font=(FONT_NAME, get_font_size(9)),
                width=date_width,
                date_pattern='yyyy-mm-dd',
                background=COLORS['secondary'],
                foreground='white',
                borderwidth=1,
                relief="solid",
                selectmode='day',
                headersforeground='white',
                headersbackground=COLORS['secondary'],
                normalbackground='white',
                normalforeground='black',
                weekendforeground='#64748b',
                weekendbackground='#f1f5f9',
                othermonthforeground='#cbd5e1',
                othermonthweforeground='#cbd5e1'
            )
            end_date_picker.pack(side="left", padx=(0, 0))
        else:
            date_entry_style = {
                'font': (FONT_NAME, get_font_size(9)),
                'bg': 'white',
                'fg': COLORS['text'],
                'bd': 1,
                'relief': "solid",
                'insertbackground': COLORS['secondary']
            }
            tk.Entry(filter_row2, textvariable=start_date_var, width=date_width, **date_entry_style).pack(
                side="left", padx=(0, int(12 * font_scale)))
            tk.Label(filter_row2, text="To:", font=(FONT_NAME, get_font_size(9)),
                     bg=filter_panel_bg, fg='#475569', width=8, anchor="w").pack(side="left", padx=(0, int(8 * font_scale)))
            tk.Entry(filter_row2, textvariable=end_date_var, width=date_width, **date_entry_style).pack(
                side="left", padx=(0, 0))

        # SECTION 3: Settings & Actions
        section3_label = tk.Label(
            filter_content,
            text="Settings & Actions",
            font=(FONT_NAME, get_font_size(10), "bold"),
            bg=filter_panel_bg,
            fg='#334155'
        )
        section3_label.pack(anchor="w", pady=(0, int(8 * font_scale)))

        # Always load all records (no page size limit)
        pagination_state["page_size"] = 10000

        # Action buttons row
        buttons_row = tk.Frame(filter_content, bg=filter_panel_bg)
        buttons_row.pack(fill="x", pady=(0, 0))

        button_style = {
            'font': (FONT_NAME, get_font_size(9), "bold"),
            'bd': 0,
            'relief': "flat",
            'cursor': "hand2",
            'padx': int(12 * font_scale),
            'pady': int(6 * font_scale)
        }

        # Apply Filters button - placeholder, will update after filter functions are defined
        apply_filters_now = None

        apply_btn = tk.Button(
            buttons_row,
            text="Apply Filters",
            bg=COLORS['primary'],
            fg="white",
            command=lambda: apply_filters_now() if apply_filters_now else None,
            **button_style
        )
        apply_btn.pack(side="left", padx=(0, int(8 * font_scale)))

        # Reset Filters button
        def reset_filters():
            filename_search_var.set("")
            trans_type_var.set("All")
            start_date_var.set("")
            end_date_var.set("")
            if current_context.get("type") and current_context.get("value"):
                if current_context["type"] == "corporation":
                    show_images(corporation=current_context["value"], force_reload=True)
                elif current_context["type"] == "branch":
                    show_images(branch=current_context["value"], force_reload=True)

        reset_btn = tk.Button(
            buttons_row,
            text="Reset Filters",
            bg='#94a3b8',
            fg="white",
            command=reset_filters,
            **button_style
        )
        reset_btn.pack(side="left", padx=(0, int(8 * font_scale)))

        # Apply the persisted collapse state now that the whole filter form
        # exists - show_images() rebuilds this panel on every branch switch
        # and refresh, so without this the panel would always reopen expanded.
        if filter_panel_collapsed[0]:
            active_filters_details.pack_forget()
            filter_content.pack_forget()
            toggle_filter_btn.config(text="▼ Show Filters")

        # Responsive pagination - adjust per screen size
        if screen_width >= 1920:
            images_per_page = 15
        elif screen_width >= 1600:
            images_per_page = 12
        elif screen_width >= 1366:
            images_per_page = 10
        else:
            images_per_page = 8

        filtered_images = []
        selected_images = set()

        # Create floating toolbar for bulk actions (appears at bottom when items selected)
        # Use place() for true floating (doesn't affect layout)
        floating_toolbar = tk.Frame(admin, bg='#1e293b', relief="solid", bd=1)
        floating_toolbar.place(x=0, y=0, width=0, height=0)  # Hidden by default (0 size)

        toolbar_inner = tk.Frame(floating_toolbar, bg='#1e293b')
        toolbar_inner.pack(fill="both", padx=int(12 * font_scale), pady=int(8 * font_scale))

        selection_label = tk.Label(
            toolbar_inner,
            text="0 items selected",
            font=(FONT_NAME, get_font_size(11), "bold"),
            bg='#1e293b',
            fg='#fbbf24'
        )
        selection_label.pack(side="left", padx=(0, int(20 * font_scale)))

        # Compact button styling
        button_padding_x = max(8, int(10 * font_scale))
        button_padding_y = max(4, int(5 * font_scale))

        button_style = {
            'font': (FONT_NAME, get_font_size(9), "bold"),
            'bd': 0,
            'relief': "flat",
            'cursor': "hand2",
            'padx': button_padding_x,
            'pady': button_padding_y
        }

        download_selected_btn = tk.Button(
            filter_row2,
            text="📥 Download Selected",
            bg=COLORS['success'],
            fg="white",
            **button_style
        )
        # Removed: delete_selected_btn from filters - using toolbar delete button only

        # Toolbar buttons (will be wired up after functions are defined)
        delete_toolbar_btn = tk.Button(
            toolbar_inner,
            text="🗑️ Delete",
            bg=COLORS['danger'],
            fg="white",
            **button_style
        )
        # Hide delete button for Compliance-Liaison users (view-only)
        if admin_data.get('role', '').lower() != 'liaison-compliance':
            delete_toolbar_btn.pack(side="left", padx=int(5 * font_scale))

        select_all_toolbar_btn = tk.Button(
            toolbar_inner,
            text="☑️ Select All",
            bg=COLORS['primary'],
            fg="white",
            **button_style
        )
        select_all_toolbar_btn.pack(side="left", padx=int(5 * font_scale))

        clear_selection_btn = tk.Button(
            toolbar_inner,
            text="✕ Clear",
            bg='#64748b',
            fg="white",
            **button_style
        )
        clear_selection_btn.pack(side="left", padx=int(5 * font_scale))

        download_selected_btn.pack_forget()

        def update_selected_buttons():
            count = len(selected_images)
            if selected_images:
                download_selected_btn.pack(side="left", padx=5)
                # Use place() for true floating - CENTER at bottom without affecting layout
                toolbar_height = int(60 * font_scale)
                toolbar_width = int(600 * font_scale)
                admin_width = admin.winfo_width()
                x_pos = (admin_width - toolbar_width) // 2  # Center horizontally
                floating_toolbar.place(x=x_pos, y=admin.winfo_height() - toolbar_height - int(8 * font_scale),
                                      width=toolbar_width, height=toolbar_height)
                selection_label.config(text=f"{count} item{'s' if count != 1 else ''} selected")
            else:
                download_selected_btn.pack_forget()
                floating_toolbar.place(x=0, y=0, width=0, height=0)  # Hidden - 0 size

        def on_select(doc_id, var):
            if var.get():
                selected_images.add(doc_id)
            else:
                selected_images.discard(doc_id)
            update_selected_buttons()

        def download_selected_images():
            if not selected_images:
                messagebox.showinfo("No Selection", "No images selected for download.")
                return
            folder = filedialog.askdirectory(title="Select Download Folder")
            if not folder:
                return
            success, failed = 0, 0
            for img in filtered_images:
                if img["doc_id"] in selected_images:
                    try:
                        # Handle both image_url (legacy) and file_url (new)
                        url = img.get("file_url") or img.get("image_url")
                        fname = img.get("filename", "document")

                        if url:
                            response = requests.get(url, timeout=10)
                            if response.status_code == 200:
                                with open(f"{folder}/{fname}", "wb") as f:
                                    f.write(response.content)
                                success += 1
                            else:
                                failed += 1
                        else:
                            failed += 1
                    except:
                        failed += 1
            messagebox.showinfo("Download Complete", f"Downloaded: {success}, Failed: {failed}")

        def delete_selected_images():
            if not selected_images:
                messagebox.showinfo("No Selection", "No images selected for deletion.")
                return

            confirm = messagebox.askyesno("Confirm Delete",
                                          f"Are you sure you want to delete {len(selected_images)} selected files?")
            if not confirm:
                return

            success, failed = 0, 0
            to_delete = [img for img in filtered_images if img["doc_id"] in selected_images]

            for doc_data in to_delete:
                filename = doc_data.get("filename", "this file")
                try:
                    date = doc_data.get("date", "")
                    branch_folder = doc_data.get("branch", "Unknown_Branch")
                    storage_path = doc_data.get("storage_path", f"{branch_folder}/{date}/{filename}")

                    try:
                        blob = bucket.blob(storage_path)
                        blob.delete()
                    except Exception:
                        pass

                    db.collection("Uploaded_Images").document(doc_data["doc_id"]).delete()

                    # Remove from current loaded data
                    if doc_data in current_loaded_data:
                        current_loaded_data.remove(doc_data)
                    if doc_data in filtered_images:
                        filtered_images.remove(doc_data)
                    selected_images.discard(doc_data["doc_id"])
                    success += 1
                except Exception:
                    failed += 1

            # Update filtered images
            filtered_images[:] = [img for img in current_loaded_data if matches(img)]
            current_page[0] = 0
            display_images_page()
            messagebox.showinfo("Delete Complete", f"Deleted: {success}, Failed: {failed}")

        download_selected_btn.config(command=download_selected_images)

        # Wire up toolbar button commands (defined later in the flow)
        delete_toolbar_btn.config(command=delete_selected_images)

        def clear_all_selections():
            selected_images.clear()
            update_selected_buttons()
            display_images_page()

        clear_selection_btn.config(command=clear_all_selections)

        def select_all_page():
            # Select only items on current page, not entire filtered set
            start = current_page[0] * images_per_page
            end = start + images_per_page
            page_images = filtered_images[start:end]
            for img in page_images:
                selected_images.add(img["doc_id"])
            update_selected_buttons()
            display_images_page()

        select_all_toolbar_btn.config(command=select_all_page)

        def clean_date(date_str):
            return date_str.strip().replace("–", "-").replace("—", "-")

        def matches(img):
            img_type = img.get("transaction_type", "").strip()
            ttype = trans_type_var.get().strip()
            filename = img.get("filename", "")

            # First, check if image type is allowed by filter_transaction_type (if set)
            if filter_transaction_type:
                if isinstance(filter_transaction_type, list):
                    # Check if image type is in the allowed list
                    if img_type not in filter_transaction_type:
                        return False
                else:
                    # Single string - exact match
                    if img_type != filter_transaction_type:
                        return False

            # Then, check if user selected a specific type in dropdown
            img_type_lower = img_type.lower()
            if ttype.lower() != "all" and img_type_lower != ttype.lower():
                return False

            # Get date values from DateEntry widgets if available, otherwise from StringVars
            start_val = ""
            end_val = ""

            if 'start_date_picker' in locals():
                try:
                    # Get date directly from DateEntry widget
                    start_date_obj = start_date_picker.get_date()
                    if start_date_obj:
                        start_val = start_date_obj.strftime("%Y-%m-%d")
                except:
                    start_val = clean_date(start_date_var.get().strip())
            else:
                start_val = clean_date(start_date_var.get().strip())

            if 'end_date_picker' in locals():
                try:
                    # Get date directly from DateEntry widget
                    end_date_obj = end_date_picker.get_date()
                    if end_date_obj:
                        end_val = end_date_obj.strftime("%Y-%m-%d")
                except:
                    end_val = clean_date(end_date_var.get().strip())
            else:
                end_val = clean_date(end_date_var.get().strip())

            filename_query = filename_search_var.get().strip().lower()
            if filename_query and filename_query != "enter filename...":
                img_filename = img.get("filename", "").strip().lower()
                if filename_query not in img_filename:
                    return False

            start_date = None
            end_date = None

            # Try parsing the date with multiple formats to handle different inputs
            if start_val:
                for date_format in ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"]:
                    try:
                        start_date = datetime.datetime.strptime(start_val, date_format)
                        break
                    except ValueError:
                        continue

            if end_val:
                for date_format in ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"]:
                    try:
                        end_date = datetime.datetime.strptime(end_val, date_format)
                        break
                    except ValueError:
                        continue

            # Parse image date - if invalid, only exclude if date filters are active
            img_date_str = clean_date(img.get("date", ""))
            img_date = None
            try:
                if img_date_str:
                    img_date = datetime.datetime.strptime(img_date_str, "%Y-%m-%d")
            except Exception as e:
                pass  # img_date remains None

            # If date filters are active but image has no valid date, exclude it
            # If no date filters, show all images regardless of date validity
            if (start_date or end_date) and img_date is None:
                return False

            if start_date and img_date and img_date < start_date:
                return False
            if end_date and img_date and img_date > end_date:
                return False
            return True

        # IMPROVED FILTER APPLICATION WITH DEBOUNCING
        def create_debounced_filter():
            """Create a debounced filter function to prevent excessive calls"""
            filter_timer = [None]

            def debounced_apply_filters(*args):
                # Cancel previous timer if exists
                if filter_timer[0]:
                    admin.after_cancel(filter_timer[0])

                # Set new timer for delayed execution
                filter_timer[0] = admin.after(300, actual_apply_filters)  # 300ms delay

            def actual_apply_filters():
                """The actual filter function that does the work"""
                try:
                    filter_timer[0] = None  # Clear timer reference


                    # Apply filters
                    filtered = []

                    for i, img in enumerate(all_images):
                        if matches(img):
                            filtered.append(img)

                    # Update UI
                    filtered_images.clear()
                    filtered_images.extend(filtered)
                    current_page[0] = 0

                    # Update stats and active filters indicator
                    stats_data['filtered_records'] = len(filtered)
                    stats_labels['filtered'].config(text=str(len(filtered)))

                    # Count active filters (store for later update after display refresh)
                    active_filter_count = 0
                    if trans_type_var.get() != "All":
                        active_filter_count += 1
                    if start_date_var.get().strip():
                        active_filter_count += 1
                    if end_date_var.get().strip():
                        active_filter_count += 1
                    if filename_search_var.get().strip() and filename_search_var.get().strip().lower() != "enter filename...":
                        active_filter_count += 1

                    # Display images first (this recreates the filter panel)
                    display_images_page()

                    # THEN update the filter labels after panel is recreated
                    if active_filter_count > 0:
                        if active_filters_label_ref[0]:
                            label_text = f"({active_filter_count} active)"
                            active_filters_label_ref[0].config(text=label_text, fg='#fbbf24')

                        # Show Type filter (always show it, even if "All")
                        if active_filters_text_ref[0]:
                            type_value = trans_type_var.get() if trans_type_var.get() else "All"
                            active_filters_text_ref[0].config(text=f"Type: {type_value}", fg='#475569')
                    else:
                        if active_filters_label_ref[0]:
                            active_filters_label_ref[0].config(text="")
                        if active_filters_text_ref[0]:
                            active_filters_text_ref[0].config(text="No active filters", fg='#64748b')

                except Exception as e:
                    messagebox.showerror("Filter Error", f"Failed to apply filters: {str(e)}")

            return debounced_apply_filters

        apply_filters = create_debounced_filter()

        # NOTE: Trace bindings removed - filtering only happens on Apply Filters button click

        # Define the real apply_filters_now function now that apply_filters is ready
        def _apply_filters_now_impl():
            apply_filters()  # Call the debounced filter function

        apply_filters_now = _apply_filters_now_impl

        def download_all_images():
            if not filtered_images:
                messagebox.showinfo("No Files", "No filtered files to download.")
                return

            folder = filedialog.askdirectory(title="Select Download Folder")
            if not folder:
                return

            success, failed = 0, 0
            for img in filtered_images:
                try:
                    # Handle both image_url (legacy) and file_url (new)
                    url = img.get("file_url") or img.get("image_url")
                    fname = img.get("filename", "document")

                    if url:
                        response = requests.get(url, timeout=10)
                        if response.status_code == 200:
                            with open(f"{folder}/{fname}", "wb") as f:
                                f.write(response.content)
                            success += 1
                        else:
                            failed += 1
                    else:
                        failed += 1
                except:
                    failed += 1

            messagebox.showinfo("Download Complete", f"Downloaded: {success}, Failed: {failed}")

        def display_images_page():
            for widget in scroll_frame.winfo_children():
                if widget != filter_frame:
                    widget.destroy()
            image_refs.clear()

            start = current_page[0] * images_per_page
            end = start + images_per_page
            page_images = filtered_images[start:end]

            # Responsive search results info
            if filename_search_var.get().strip() and filename_search_var.get().strip().lower() != "enter filename...":
                search_info_frame = tk.Frame(scroll_frame, bg=COLORS['surface'], relief="flat", bd=1)
                search_info_frame.pack(fill="x", padx=int(20 * font_scale),
                                       pady=(int(5 * font_scale), int(8 * font_scale)),
                                       ipady=int(8 * font_scale))

                search_query = filename_search_var.get().strip()
                results_count = len(filtered_images)

                tk.Label(
                    search_info_frame,
                    text=f"Search results for '{search_query}': {results_count} files found",
                    font=(FONT_NAME, get_font_size(11), "bold"),
                    bg=COLORS['surface'],
                    fg=COLORS['secondary']
                ).pack(padx=int(10 * font_scale), pady=int(5 * font_scale))

            # Removed: select_all_var and on_select_all - functionality available in floating toolbar
            # Users can now use "Select All" button in the floating toolbar instead

            if not page_images:
                no_images_frame = tk.Frame(scroll_frame, bg=COLORS['surface'], relief="flat", bd=1)
                no_images_frame.pack(pady=int(30 * font_scale), padx=int(20 * font_scale), fill="x",
                                     ipady=int(30 * font_scale))

                if filename_search_var.get().strip() and filename_search_var.get().strip().lower() != "enter filename...":
                    tk.Label(
                        no_images_frame,
                        text="No files match your search",
                        font=(FONT_NAME, get_font_size(16), "bold"),
                        fg=COLORS['muted'],
                        bg=COLORS['surface']
                    ).pack()
                    tk.Label(
                        no_images_frame,
                        text=f"No files found with filename containing: '{filename_search_var.get().strip()}'",
                        font=(FONT_NAME, get_font_size(12)),
                        fg=COLORS['muted'],
                        bg=COLORS['surface']
                    ).pack(pady=(int(5 * font_scale), 0))
                else:
                    tk.Label(
                        no_images_frame,
                        text="No files found",
                        font=(FONT_NAME, get_font_size(16), "bold"),
                        fg=COLORS['muted'],
                        bg=COLORS['surface']
                    ).pack()
                    tk.Label(
                        no_images_frame,
                        text="Try adjusting your filters or select a different branch",
                        font=(FONT_NAME, get_font_size(12)),
                        fg=COLORS['muted'],
                        bg=COLORS['surface']
                    ).pack(pady=(int(5 * font_scale), 0))
                return

            def view_full_file(file_data):
                """Enhanced file viewer that handles different file types"""
                filename = file_data.get('filename', 'Unknown File')
                file_url = file_data.get("file_url") or file_data.get("image_url")

                if not file_url:
                    messagebox.showerror("Error", "No file URL available")
                    return

                top = tk.Toplevel(admin)
                top.title(f"{filename}")

                # Responsive popup size
                popup_width = max(800, min(1200, int(screen_width * 0.8)))
                popup_height = max(600, min(900, int(screen_height * 0.8)))
                top.geometry(f"{popup_width}x{popup_height}")
                top.configure(bg=COLORS['background'])

                # Check if it's an image file
                is_image = filename.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.jfif'))

                if is_image:
                    # Handle image files
                    try:
                        response = requests.get(file_url, timeout=10)
                        if response.status_code == 200:
                            image_data = BytesIO(response.content)
                            pil_image = Image.open(image_data).convert("RGB")

                            canvas_popup = tk.Canvas(top, bg=COLORS['surface'], highlightthickness=0, bd=0)
                            canvas_popup.pack(fill="both", expand=True, padx=int(20 * font_scale),
                                              pady=(int(20 * font_scale), int(10 * font_scale)))

                            zoom_factor = [1.0]
                            base_image = pil_image

                            def render_image():
                                new_size = (int(base_image.width * zoom_factor[0]),
                                            int(base_image.height * zoom_factor[0]))
                                resized_img = base_image.resize(new_size, Image.LANCZOS)
                                tk_image = ImageTk.PhotoImage(resized_img, master=top)

                                canvas_popup.delete("IMG")
                                canvas_popup.image_id = canvas_popup.create_image(canvas_popup.winfo_width() // 2,
                                                                                  canvas_popup.winfo_height() // 2,
                                                                                  anchor="center", image=tk_image,
                                                                                  tags="IMG")
                                canvas_popup.image = tk_image

                            def zoom(event):
                                if event.delta > 0 or event.num == 4:
                                    zoom_factor[0] *= 1.1
                                elif event.delta < 0 or event.num == 5:
                                    zoom_factor[0] /= 1.1
                                render_image()

                            drag_data = {"x": 0, "y": 0}

                            def start_drag(event):
                                drag_data["x"] = event.x
                                drag_data["y"] = event.y

                            def do_drag(event):
                                dx = event.x - drag_data["x"]
                                dy = event.y - drag_data["y"]
                                canvas_popup.move("IMG", dx, dy)
                                drag_data["x"] = event.x
                                drag_data["y"] = event.y

                            canvas_popup.bind("<MouseWheel>", zoom)
                            canvas_popup.bind("<Button-4>", zoom)
                            canvas_popup.bind("<Button-5>", zoom)
                            canvas_popup.bind("<ButtonPress-1>", start_drag)
                            canvas_popup.bind("<B1-Motion>", do_drag)

                            # Responsive zoom controls
                            zoom_frame = tk.Frame(top, bg=COLORS['surface'], relief="flat", bd=1)
                            zoom_frame.pack(fill="x", side="bottom", pady=(0, int(20 * font_scale)),
                                            padx=int(20 * font_scale), ipady=int(8 * font_scale))

                            zoom_btn_style = {
                                'font': (FONT_NAME, get_font_size(10), "bold"),
                                'bd': 0,
                                'relief': "flat",
                                'cursor': "hand2",
                                'padx': int(20 * font_scale),
                                'pady': int(8 * font_scale)
                            }

                            tk.Button(
                                zoom_frame,
                                text="Zoom In",
                                bg=COLORS['secondary'],
                                fg="white",
                                command=lambda: [zoom_factor.__setitem__(0, zoom_factor[0] * 1.1), render_image()],
                                **zoom_btn_style
                            ).pack(side="left", padx=(int(10 * font_scale), int(5 * font_scale)))

                            tk.Button(
                                zoom_frame,
                                text="Zoom Out",
                                bg=COLORS['muted'],
                                fg="white",
                                command=lambda: [zoom_factor.__setitem__(0, zoom_factor[0] / 1.1), render_image()],
                                **zoom_btn_style
                            ).pack(side="left", padx=int(5 * font_scale))

                            render_image()
                        else:
                            tk.Label(top, text="Failed to load image", bg=COLORS['background'], fg=COLORS['danger'],
                                     font=(FONT_NAME, get_font_size(12))).pack(pady=50)
                    except Exception as e:
                        tk.Label(top, text=f"Failed to load image: {e}", bg=COLORS['background'], fg=COLORS['danger'],
                                 font=(FONT_NAME, get_font_size(12))).pack(pady=50)
                else:
                    # Handle non-image files (PDF, DOCX, etc.)
                    info_frame = tk.Frame(top, bg=COLORS['background'])
                    info_frame.pack(fill="both", expand=True, padx=int(40 * font_scale), pady=int(40 * font_scale))

                    # File icon and info
                    icon, file_type = get_file_icon(filename)

                    tk.Label(
                        info_frame,
                        text=icon,
                        font=(FONT_NAME, get_font_size(48)),
                        bg=COLORS['background'],
                        fg=COLORS['secondary']
                    ).pack(pady=(0, int(20 * font_scale)))

                    tk.Label(
                        info_frame,
                        text=file_type,
                        font=(FONT_NAME, get_font_size(18), "bold"),
                        bg=COLORS['background'],
                        fg=COLORS['text']
                    ).pack(pady=(0, int(10 * font_scale)))

                    tk.Label(
                        info_frame,
                        text=filename,
                        font=(FONT_NAME, get_font_size(14)),
                        bg=COLORS['background'],
                        fg=COLORS['muted'],
                        wraplength=int(400 * font_scale)
                    ).pack(pady=(0, int(30 * font_scale)))

                    # Download button for non-image files
                    def download_file():
                        try:
                            file_path = filedialog.asksaveasfilename(
                                defaultextension="",
                                initialname=filename,
                                title="Save File As"
                            )
                            if file_path:
                                response = requests.get(file_url, timeout=30)
                                if response.status_code == 200:
                                    with open(file_path, 'wb') as f:
                                        f.write(response.content)
                                    messagebox.showinfo("Success", f"File downloaded successfully to:\n{file_path}")
                                else:
                                    messagebox.showerror("Error", "Failed to download file")
                        except Exception as e:
                            messagebox.showerror("Error", f"Download failed: {e}")

                    tk.Button(
                        info_frame,
                        text="Download File",
                        font=(FONT_NAME, get_font_size(12), "bold"),
                        bg=COLORS['success'],
                        fg="white",
                        bd=0,
                        relief="flat",
                        cursor="hand2",
                        padx=int(30 * font_scale),
                        pady=int(12 * font_scale),
                        command=download_file
                    ).pack(pady=int(10 * font_scale))

                    # File details
                    details_frame = tk.Frame(info_frame, bg=COLORS['surface'], relief="flat", bd=1)
                    details_frame.pack(fill="x", pady=int(20 * font_scale), ipady=int(15 * font_scale))

                    tk.Label(
                        details_frame,
                        text="File Details",
                        font=(FONT_NAME, get_font_size(14), "bold"),
                        bg=COLORS['surface'],
                        fg=COLORS['text']
                    ).pack(pady=(0, int(10 * font_scale)))

                    # Display file metadata
                    details_info = [
                        ("Filename", filename),
                        ("Branch", file_data.get("branch", "N/A")),
                        ("Uploaded By", file_data.get("uploaded_by", "N/A")),
                        ("Transaction Date", file_data.get("date", "N/A")),
                        ("Transaction Type", file_data.get("transaction_type", "N/A")),
                    ]

                    for label, value in details_info:
                        detail_row = tk.Frame(details_frame, bg=COLORS['surface'])
                        detail_row.pack(fill="x", padx=int(20 * font_scale), pady=int(3 * font_scale))

                        tk.Label(
                            detail_row,
                            text=f"{label}:",
                            font=(FONT_NAME, get_font_size(11), "bold"),
                            bg=COLORS['surface'],
                            fg=COLORS['text'],
                            width=18,
                            anchor="w"
                        ).pack(side="left")

                        tk.Label(
                            detail_row,
                            text=str(value),
                            font=(FONT_NAME, get_font_size(11)),
                            bg=COLORS['surface'],
                            fg=COLORS['muted'],
                            anchor="w",
                            wraplength=int(300 * font_scale)
                        ).pack(side="left", fill="x", expand=True)

            def format_timestamp(ts):
                import datetime
                if not isinstance(ts, str):
                    ts = str(ts) if ts is not None else ""
                ts = ts.replace("Z", "+00:00")
                try:
                    dt = datetime.datetime.fromisoformat(ts)
                    return dt.strftime("%Y-%m-%d %H:%M:%S")
                except Exception:
                    for fmt in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S",
                                "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
                        try:
                            dt = datetime.datetime.strptime(ts, fmt)
                            return dt.strftime("%Y-%m-%d %H:%M:%S")
                        except:
                            continue
                return ts

            def get_img_timestamp(img):
                ts = img.get("timestamp", "")
                try:
                    return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
                except Exception:
                    for fmt in ("%Y-%m-%dT%H:%M:%S.%f%z", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S",
                                "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
                        try:
                            return datetime.datetime.strptime(ts, fmt)
                        except:
                            continue
                date_str = clean_date(img.get("date", ""))
                try:
                    return datetime.datetime.strptime(date_str, "%Y-%m-%d")
                except:
                    return datetime.datetime.min

            # Modified create_default_icon function - no async loading needed
            def create_default_icon(file_data, img_label):
                """Create and display default icon immediately"""
                filename = file_data.get("filename", "")
                icon, file_type = get_file_icon(filename)

                # Create a simple icon display
                img_label.config(
                    text=f"{icon}\n{file_type}",
                    font=(FONT_NAME, get_font_size(12), "bold"),
                    fg=COLORS['secondary'],
                    bg=COLORS['surface'],
                    justify="center",
                    compound="top"
                )

                # Make it clickable
                img_label.bind("<Button-1>", lambda e, data=file_data: view_full_file(data))

                # Hover effects
                def on_enter(e):
                    img_label.config(bg="#f1f5f9")

                def on_leave(e):
                    img_label.config(bg=COLORS['surface'])

                img_label.bind("<Enter>", on_enter)
                img_label.bind("<Leave>", on_leave)

            # Professional file cards with hover effects
            for file_data in page_images:
                card_padding = max(18, int(22 * font_scale))

                # Card container with selection indicator
                is_selected = file_data["doc_id"] in selected_images
                shadow_bg = '#4f46e5' if is_selected else '#cbd5e1'  # Blue if selected
                card_shadow = tk.Frame(scroll_frame, bg=shadow_bg, relief="flat")
                card_shadow.pack(padx=int(22 * font_scale), pady=(int(6 * font_scale), int(10 * font_scale)), fill="x")
                
                card_frame = tk.Frame(
                    card_shadow,
                    bg=COLORS['surface'],
                    relief="flat",
                    bd=0,
                )
                card_frame.pack(fill="x", padx=(0, 2), pady=(0, 2), ipadx=card_padding, ipady=card_padding)
                card_frame.grid_columnconfigure(1, weight=1)
                
                # Card hover effect
                def on_card_enter(e, cf=card_frame):
                    cf.config(bg='#f8fafc')
                    for child in cf.winfo_children():
                        try:
                            child.config(bg='#f8fafc')
                        except:
                            pass
                
                def on_card_leave(e, cf=card_frame):
                    cf.config(bg=COLORS['surface'])
                    for child in cf.winfo_children():
                        try:
                            child.config(bg=COLORS['surface'])
                        except:
                            pass
                
                card_frame.bind("<Enter>", on_card_enter)
                card_frame.bind("<Leave>", on_card_leave)

                # Responsive file preview with default icon
                img_width = max(20, int(24 * font_scale))
                img_height = max(8, int(10 * font_scale))

                img_label = tk.Label(
                    card_frame,
                    bg=COLORS['surface'],
                    text="Loading...",
                    font=(FONT_NAME, get_font_size(11)),
                    fg=COLORS['muted'],
                    width=img_width,
                    height=img_height,
                    borderwidth=0,
                    relief="flat",
                    justify="center"
                )
                img_label.grid(row=0, column=0, padx=int(15 * font_scale), pady=int(10 * font_scale), sticky="nw")

                # Immediately create default icon (no async loading)
                create_default_icon(file_data, img_label)

                # Responsive info section
                info_frame = tk.Frame(card_frame, bg=COLORS['surface'])
                info_frame.grid(row=0, column=1, padx=int(15 * font_scale), sticky="nsew")

                # Enhanced filename display with search highlighting
                filename_text = file_data.get("filename", "")
                search_query = filename_search_var.get().strip().lower()
                if search_query and search_query != "enter filename..." and search_query in filename_text.lower():
                    filename_display = f"{filename_text}"
                    filename_color = COLORS['success']
                else:
                    filename_display = filename_text
                    filename_color = COLORS['muted']

                # Responsive info data
                info_data = [
                    ("File", filename_display, filename_color),
                    ("Branch", file_data.get("branch", ""), COLORS['muted']),
                    ("Uploaded By", file_data.get("uploaded_by", ""), COLORS['muted']),
                    ("Transaction Date", file_data.get("date", ""), COLORS['muted']),
                    ("Date Uploaded", format_timestamp(file_data.get("timestamp", "")), COLORS['muted']),
                ]

                for label, val, text_color in info_data:
                    row = tk.Frame(info_frame, bg=COLORS['surface'])
                    row.pack(anchor="w", pady=int(3 * font_scale), fill="x")

                    label_width = max(15, int(18 * font_scale))
                    tk.Label(
                        row,
                        text=f"{label}:",
                        font=(FONT_NAME, get_font_size(10), "bold"),
                        bg=COLORS['surface'],
                        fg=COLORS['text'],
                        width=label_width,
                        anchor="w"
                    ).pack(side="left")

                    # Responsive text wrapping
                    wrap_length = max(300, min(600, int(400 * (screen_width / 1920))))
                    tk.Label(
                        row,
                        text=val,
                        font=(FONT_NAME, get_font_size(10),
                              "bold" if label == "File" and text_color == COLORS['success'] else "normal"),
                        bg=COLORS['surface'],
                        fg=text_color,
                        anchor="w",
                        wraplength=wrap_length
                    ).pack(side="left")

                trans_type = file_data.get("transaction_type", "")
                badge_color = TRANSACTION_COLORS.get(trans_type, "#94a3b8")
                badge_text_color = "#ffffff"

                badge_row = tk.Frame(info_frame, bg=COLORS['surface'])
                badge_row.pack(anchor="w", pady=int(6 * font_scale), fill="x")

                tk.Label(
                    badge_row,
                    text="Type:",
                    font=(FONT_NAME, get_font_size(10), "bold"),
                    bg=COLORS['surface'],
                    fg=COLORS['text'],
                    width=label_width,
                    anchor="w"
                ).pack(side="left")

                badge_frame = tk.Frame(badge_row, bg=badge_color, relief="flat", bd=0)
                badge_frame.pack(side="left", padx=int(5 * font_scale))

                tk.Label(
                    badge_frame,
                    text=trans_type,
                    font=(FONT_NAME, get_font_size(9), "bold"),
                    bg=badge_color,
                    fg=badge_text_color,
                    padx=int(8 * font_scale),
                    pady=int(4 * font_scale)
                ).pack()


                actions_frame = tk.Frame(card_frame, bg=COLORS['surface'])
                actions_frame.grid(row=0, column=2, padx=int(10 * font_scale), pady=int(10 * font_scale), sticky="ne")

                action_btn_padding_x = max(6, int(8 * font_scale))
                action_btn_padding_y = max(2, int(4 * font_scale))

                is_selected = file_data["doc_id"] in selected_images
                checkbox_text = "☑" if is_selected else "☐"
                checkbox_color = COLORS['secondary'] if is_selected else '#94a3b8'

                def toggle_select(doc_id=file_data["doc_id"]):
                    if doc_id in selected_images:
                        selected_images.discard(doc_id)
                    else:
                        selected_images.add(doc_id)
                    update_selected_buttons()
                    display_images_page()

                select_btn = tk.Button(
                    actions_frame,
                    text=checkbox_text,
                    font=(FONT_NAME, get_font_size(12), "bold"),
                    bg=COLORS['surface'],
                    fg=checkbox_color,
                    bd=0,
                    relief="flat",
                    cursor="hand2",
                    command=toggle_select,
                    padx=int(4 * font_scale),
                    pady=int(2 * font_scale)
                )
                select_btn.pack(side="left", padx=int(2 * font_scale))

                # Compact view button - icon only
                view_btn = tk.Button(
                    actions_frame,
                    text="👁",
                    font=(FONT_NAME, get_font_size(10), "bold"),
                    bg=COLORS['accent'],
                    fg="white",
                    bd=0,
                    relief="flat",
                    cursor="hand2",
                    padx=action_btn_padding_x,
                    pady=action_btn_padding_y,
                    command=lambda data=file_data: view_full_file(data)
                )
                view_btn.pack(side="left", padx=int(2 * font_scale))

                # Rename button for editing filename
                def rename_file(doc_id, current_filename):
                    """Allow user to rename the uploaded file"""
                    import os

                    # Extract original file extension
                    _, original_ext = os.path.splitext(current_filename)

                    rename_window = tk.Toplevel(admin)
                    rename_window.title("Rename File")
                    rename_window.geometry("450x180")
                    rename_window.resizable(False, False)
                    rename_window.grab_set()

                    tk.Label(
                        rename_window,
                        text="Enter new filename:",
                        font=(FONT_NAME, 10, "bold")
                    ).pack(pady=10)

                    # Show filename without extension for easier editing
                    filename_without_ext = os.path.splitext(current_filename)[0]
                    filename_var = tk.StringVar(value=filename_without_ext)
                    filename_entry = tk.Entry(rename_window, textvariable=filename_var, width=40)
                    filename_entry.pack(pady=5)
                    filename_entry.focus()

                    # Show extension info
                    tk.Label(
                        rename_window,
                        text=f"Extension will be preserved: {original_ext}",
                        font=(FONT_NAME, 9),
                        fg="#666"
                    ).pack(pady=5)

                    def save_renamed_file():
                        new_filename = filename_var.get().strip()
                        if not new_filename:
                            messagebox.showwarning("Invalid", "Filename cannot be empty")
                            return

                        # Preserve the original file extension
                        final_filename = new_filename + original_ext

                        try:
                            # Update filename in database
                            db.collection("Uploaded_Images").document(doc_id).update({
                                "filename": final_filename
                            })
                            messagebox.showinfo("Success", f"File renamed successfully to: {final_filename}")
                            rename_window.destroy()
                            # Refresh the display
                            refresh_data()
                        except Exception as e:
                            messagebox.showerror("Error", f"Failed to rename file: {str(e)}")

                    tk.Button(
                        rename_window,
                        text="Save",
                        bg=COLORS['success'],
                        fg="white",
                        command=save_renamed_file,
                        padx=20
                    ).pack(pady=10)

                # Compact edit button - icon only (hidden for Compliance-Liaison users)
                if admin_data.get('role', '').lower() != 'liaison-compliance':
                    rename_btn = tk.Button(
                        actions_frame,
                        text="✏",
                        font=(FONT_NAME, get_font_size(10), "bold"),
                        bg='#f59e0b',
                        fg="white",
                        bd=0,
                        relief="flat",
                        cursor="hand2",
                        padx=action_btn_padding_x,
                        pady=action_btn_padding_y,
                        command=lambda doc_id=file_data["doc_id"], fname=file_data.get('filename', 'File'): rename_file(doc_id, fname)
                    )
                    rename_btn.pack(side="left", padx=int(2 * font_scale))

            # Professional navigation with shadow
            nav_shadow = tk.Frame(scroll_frame, bg='#cbd5e1')
            nav_shadow.pack(pady=int(15 * font_scale), padx=int(22 * font_scale), fill="x")
            
            nav_frame = tk.Frame(nav_shadow, bg=COLORS['surface'], relief="flat", bd=0)
            nav_frame.pack(fill="x", padx=(0, 2), pady=(0, 2), ipady=int(12 * font_scale))

            nav_btn_style = {
                'font': (FONT_NAME, get_font_size(10), "bold"),
                'bd': 0,
                'relief': "flat",
                'cursor': "hand2",
                'padx': int(22 * font_scale),
                'pady': int(10 * font_scale)
            }

            # Previous button with modern style
            prev_state = "normal" if current_page[0] > 0 else "disabled"
            prev_bg = COLORS['primary'] if current_page[0] > 0 else '#94a3b8'
            prev_btn = tk.Button(
                nav_frame,
                text="‹ Previous",
                state=prev_state,
                bg=prev_bg,
                fg="white",
                command=lambda: go_page(-1),
                **nav_btn_style
            )
            prev_btn.pack(side="left", padx=(int(15 * font_scale), int(8 * font_scale)))

            # Page info with styling
            total_pages = max(1, (len(filtered_images) - 1) // images_per_page + 1)
            page_frame = tk.Frame(nav_frame, bg=COLORS['surface'])
            page_frame.pack(side="left", padx=int(15 * font_scale))
            
            tk.Label(
                page_frame,
                text=f"Page ",
                bg=COLORS['surface'],
                fg=COLORS['muted'],
                font=(FONT_NAME, get_font_size(10))
            ).pack(side="left")
            
            tk.Label(
                page_frame,
                text=f"{current_page[0] + 1}",
                bg=COLORS['surface'],
                fg=COLORS['primary'],
                font=(FONT_NAME, get_font_size(12), "bold")
            ).pack(side="left")
            
            tk.Label(
                page_frame,
                text=f" of {total_pages}",
                bg=COLORS['surface'],
                fg=COLORS['muted'],
                font=(FONT_NAME, get_font_size(10))
            ).pack(side="left")

            # Next button with modern style
            next_state = "normal" if end < len(filtered_images) else "disabled"
            next_bg = COLORS['primary'] if end < len(filtered_images) else '#94a3b8'
            next_btn = tk.Button(
                nav_frame,
                text="Next ›",
                state=next_state,
                bg=next_bg,
                fg="white",
                command=lambda: go_page(1),
                **nav_btn_style
            )
            next_btn.pack(side="left", padx=(int(8 * font_scale), int(15 * font_scale)))
            
            # Load More button - only show if there are more images to load
            if pagination_state["has_more"]:
                load_more_btn = tk.Button(
                    nav_frame,
                    text=f"📥 Load More ({pagination_state['total_loaded']} loaded)",
                    bg=COLORS['success'],
                    fg="white",
                    font=(FONT_NAME, get_font_size(10), "bold"),
                    bd=0,
                    relief="flat",
                    cursor="hand2",
                    padx=int(18 * font_scale),
                    pady=int(8 * font_scale),
                    command=load_more_images
                )
                load_more_btn.pack(side="left", padx=int(10 * font_scale))
            
            # Results count
            tk.Label(
                nav_frame,
                text=f"Showing {start + 1}-{min(end, len(filtered_images))} of {len(filtered_images)} files" + 
                     (f" (more available)" if pagination_state["has_more"] else " (all loaded)"),
                bg=COLORS['surface'],
                fg=COLORS['muted'],
                font=(FONT_NAME, get_font_size(9))
            ).pack(side="right", padx=int(15 * font_scale))

            # Show selected items preview
            if selected_images:
                selected_preview_frame = tk.Frame(scroll_frame, bg='#4f46e5', relief="flat", bd=1)
                selected_preview_frame.pack(padx=int(20 * font_scale), pady=(int(15 * font_scale), int(10 * font_scale)), fill="x")

                preview_content = tk.Frame(selected_preview_frame, bg='#4f46e5')
                preview_content.pack(fill="both", expand=True, padx=int(15 * font_scale), pady=int(12 * font_scale))

                tk.Label(
                    preview_content,
                    text=f"📌 {len(selected_images)} Item{'s' if len(selected_images) != 1 else ''} Selected",
                    font=(FONT_NAME, get_font_size(12), "bold"),
                    bg='#4f46e5',
                    fg='white'
                ).pack(anchor="w", pady=(0, int(8 * font_scale)))

                # Show selected file names
                selected_files = [img.get("filename", "Unknown") for img in filtered_images if img["doc_id"] in selected_images]
                for filename in selected_files[:5]:  # Show first 5
                    tk.Label(
                        preview_content,
                        text=f"  ✓ {filename}",
                        font=(FONT_NAME, get_font_size(9)),
                        bg='#4f46e5',
                        fg='#e0e7ff'
                    ).pack(anchor="w")

                if len(selected_files) > 5:
                    tk.Label(
                        preview_content,
                        text=f"  ... and {len(selected_files) - 5} more",
                        font=(FONT_NAME, get_font_size(9)),
                        bg='#4f46e5',
                        fg='#a5b4fc'
                    ).pack(anchor="w")

        # Store reference to display_images_page for refresh_data to use
        display_images_page_ref[0] = display_images_page

        def go_page(direction):
            current_page[0] += direction
            display_images_page()

        def load_more_images():
            """Load more images from Firebase and append to current data"""
            global current_loaded_data, pagination_state
            
            if not pagination_state["has_more"] or not pagination_state["last_doc"]:
                messagebox.showinfo("Info", "All images have been loaded.")
                return
            
            # Show loading indicator
            loading_popup = tk.Toplevel(admin)
            loading_popup.title("Loading...")
            loading_popup.geometry("300x100")
            loading_popup.transient(admin)
            loading_popup.grab_set()
            loading_popup.configure(bg=COLORS['surface'])
            
            # Center the popup
            loading_popup.update_idletasks()
            x = admin.winfo_x() + (admin.winfo_width() - 300) // 2
            y = admin.winfo_y() + (admin.winfo_height() - 100) // 2
            loading_popup.geometry(f"+{x}+{y}")
            
            tk.Label(
                loading_popup,
                text="🔄 Loading more images...",
                font=(FONT_NAME, 12, "bold"),
                bg=COLORS['surface'],
                fg=COLORS['secondary']
            ).pack(expand=True)
            
            admin.update_idletasks()
            
            try:
                # Load more data based on current context
                if current_context["type"] == "corporation":
                    data_result = load_corporation_data(
                        current_context["value"],
                        page_size=pagination_state["page_size"],
                        last_doc=pagination_state["last_doc"]
                    )
                elif current_context["type"] == "branch":
                    data_result = load_branch_data(
                        current_context["value"],
                        page_size=pagination_state["page_size"],
                        last_doc=pagination_state["last_doc"]
                    )
                else:
                    loading_popup.destroy()
                    return
                
                if isinstance(data_result, tuple):
                    new_data, new_last_doc, new_has_more = data_result
                    
                    # Append new data to existing
                    current_loaded_data.extend(new_data)
                    pagination_state["last_doc"] = new_last_doc
                    pagination_state["has_more"] = new_has_more
                    pagination_state["total_loaded"] = len(current_loaded_data)
                    
                    # Update all_images reference and reapply filters
                    all_images.clear()
                    all_images.extend(current_loaded_data)
                    
                    loading_popup.destroy()
                    
                    # Reapply filters to include new data
                    apply_filters()
                    
                    messagebox.showinfo(
                        "Loaded", 
                        f"Loaded {len(new_data)} more images.\n"
                        f"Total: {pagination_state['total_loaded']} images loaded.\n"
                        f"{'More available.' if new_has_more else 'All images loaded.'}"
                    )
                else:
                    loading_popup.destroy()
                    messagebox.showerror("Error", "Failed to load more images.")
                    
            except Exception as e:
                loading_popup.destroy()
                messagebox.showerror("Error", f"Failed to load more images: {e}")

        # NOTE: DateEntry bindings removed - filtering only happens on Apply Filters button click

        # Clear search button - placed in the search row
        def clear_filename_search():
            filename_search_var.set("")
            filename_search_entry.delete(0, tk.END)
            filename_search_entry.insert(0, "Enter filename...")
            filename_search_entry.config(fg=COLORS['muted'])


        # Initialize filtered images with all loaded data
        filtered_images.clear()

        # If filter_transaction_type is set, filter immediately
        if filter_transaction_type:
            if isinstance(filter_transaction_type, list):
                # Filter by multiple transaction types
                filtered_images.extend([img for img in all_images if img.get("transaction_type", "").strip() in filter_transaction_type])
            else:
                # Filter by single transaction type
                filtered_images.extend([img for img in all_images if img.get("transaction_type", "").strip() == filter_transaction_type])
        else:
            filtered_images.extend(all_images)

        # "Total Records" was showing len(current_loaded_data) - the raw count
        # before Super Admin's per-group hidden transaction types are excluded.
        # filtered_images already excludes them (via filter_transaction_type
        # above), so reflect that here instead - matches the pagination
        # footer's "Showing X of Y" count.
        stats_data['total_records'] = len(filtered_images)
        stats_labels['total'].config(text=str(len(filtered_images)))

        display_images_page()

        # Ensure scroll wheel works on all main content widgets
        bind_mousewheel_to_main_widgets(scroll_frame)

        # Also bind to the canvas directly for better responsiveness
        canvas.bind("<Enter>", lambda e: canvas.focus_set())

        # Make sure the canvas updates its scroll region
        scroll_frame.update_idletasks()
        canvas.configure(scrollregion=canvas.bbox("all"))

    # Responsive Sidebar Design
    group_name = admin_data.get("group", group_name_display)

    # Professional sidebar header with gradient-like effect
    header_height = max(130, int(150 * font_scale))
    sidebar_header = tk.Frame(sidebar, bg='#1e293b', height=header_height)
    sidebar_header.pack(fill="x", pady=(0, int(5 * font_scale)))
    sidebar_header.pack_propagate(False)

    # Logo/Brand area
    brand_frame = tk.Frame(sidebar_header, bg='#1e293b')
    brand_frame.pack(fill="x", pady=(int(10 * font_scale), int(3 * font_scale)))

    tk.Label(
        brand_frame,
        text="📁",
        font=(FONT_NAME, get_font_size(20)),
        bg='#1e293b',
        fg=COLORS['accent']
    ).pack()

    tk.Label(
        sidebar_header,
        text="RMS Admin",
        font=(FONT_NAME, get_font_size(16), "bold"),
        bg='#1e293b',
        fg="white"
    ).pack(pady=(0, int(2 * font_scale)))

    tk.Label(
        sidebar_header,
        text=group_name,
        font=(FONT_NAME, get_font_size(13), "bold"),
        bg='#1e293b',
        fg=COLORS['accent']
    ).pack(pady=(int(2 * font_scale), 0))
    
    # Separator line
    tk.Frame(sidebar, bg='#334155', height=1).pack(fill="x", padx=int(15 * font_scale))

    # Responsive scrollable branches container
    available_height = screen_height - 200
    branches_container_height = max(150, min(300, int(available_height * 0.4)))

    branches_main_frame = tk.Frame(sidebar, bg=COLORS['sidebar'])
    branches_main_frame.pack(fill="both", expand=True, padx=int(5 * font_scale), pady=(0, int(5 * font_scale)))

    branches_canvas = tk.Canvas(branches_main_frame, bg=COLORS['sidebar'], highlightthickness=0, bd=0)
    scrollbar_width = max(10, int(12 * font_scale))
    branches_scrollbar = tk.Scrollbar(branches_main_frame, orient="vertical", command=branches_canvas.yview,
                                      bg=COLORS['border'], troughcolor=COLORS['sidebar'],
                                      activebackground=COLORS['secondary'], width=scrollbar_width)
    branches_canvas.configure(yscrollcommand=branches_scrollbar.set)

    branches_scrollbar.pack(side="right", fill="y")
    branches_canvas.pack(side="left", fill="both", expand=True)

    branches_frame = tk.Frame(branches_canvas, bg=COLORS['sidebar'])
    branches_canvas_window = branches_canvas.create_window((0, 0), window=branches_frame, anchor="nw")

    def on_branches_configure(event):
        branches_canvas.configure(scrollregion=branches_canvas.bbox("all"))
        canvas_width = branches_canvas.winfo_width()
        branches_canvas.itemconfig(branches_canvas_window, width=canvas_width)

    def on_canvas_configure(event):
        canvas_width = branches_canvas.winfo_width()
        branches_canvas.itemconfig(branches_canvas_window, width=canvas_width)

    branches_frame.bind("<Configure>", on_branches_configure)
    branches_canvas.bind("<Configure>", on_canvas_configure)

    def _on_branches_mousewheel(event):
        branches_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    branches_canvas.bind("<MouseWheel>", _on_branches_mousewheel)
    branches_canvas.bind("<Button-4>", _on_branches_mousewheel)
    branches_canvas.bind("<Button-5>", _on_branches_mousewheel)

    # Initialize variables for the sidebar components
    search_var = tk.StringVar(master=admin)
    selected_corp_var = tk.StringVar(master=admin)
    selected_corp_var.set("Select Corporation")

    corp_list = sorted(group_corporations)

    def show_corporation_selector():
        popup = tk.Toplevel(admin)
        popup.title("Select Corporation")

        # Responsive popup size
        popup_width = max(350, min(500, int(400 * font_scale)))
        popup_height = max(140, int(160 * font_scale))
        popup.geometry(f"{popup_width}x{popup_height}")
        popup.configure(bg=COLORS['surface'])
        popup.resizable(False, False)

        popup.transient(admin)
        popup.grab_set()

        header_height = max(40, int(50 * font_scale))
        header_frame = tk.Frame(popup, bg=COLORS['secondary'], height=header_height)
        header_frame.pack(fill="x")
        header_frame.pack_propagate(False)

        tk.Label(
            header_frame,
            text="Choose a Corporation",
            font=(FONT_NAME, get_font_size(14), "bold"),
            bg=COLORS['secondary'],
            fg="white"
        ).pack(pady=int(15 * font_scale))

        content_frame = tk.Frame(popup, bg=COLORS['surface'])
        content_frame.pack(fill="both", expand=True, padx=int(20 * font_scale), pady=int(20 * font_scale))

        corp_var = tk.StringVar(value="Select Corporation")

        corp_dropdown = tk.OptionMenu(content_frame, corp_var, *corp_list)
        dropdown_width = max(20, int(25 * font_scale))
        corp_dropdown.config(
            font=(FONT_NAME, get_font_size(11)),
            bg=COLORS['surface'],
            fg=COLORS['text'],
            activebackground=COLORS['secondary'],
            activeforeground='white',
            bd=1,
            relief="solid",
            width=dropdown_width
        )
        corp_dropdown["menu"].config(
            font=(FONT_NAME, get_font_size(11)),
            bg=COLORS['surface'],
            fg=COLORS['text'],
            activebackground=COLORS['secondary']
        )
        corp_dropdown.pack(pady=(0, int(15 * font_scale)))

        def on_confirm():
            selected = corp_var.get()
            if selected and selected != "Select Corporation":
                popup.destroy()
                last_branch[0] = None
                last_corporation[0] = selected
                show_images(corporation=selected)
            else:
                messagebox.showwarning("Select Corporation", "Please select a corporation.")

        tk.Button(
            content_frame,
            text="Show Files",
            font=(FONT_NAME, get_font_size(11), "bold"),
            bg=COLORS['success'],
            fg="white",
            bd=0,
            relief="flat",
            cursor="hand2",
            padx=int(20 * font_scale),
            pady=int(10 * font_scale),
            command=on_confirm
        ).pack()

    # Create a proper container for all bottom elements
    bottom_container = tk.Frame(sidebar, bg=COLORS['sidebar'])
    bottom_container.pack(fill="x", pady=(int(5 * font_scale), 0))

    # Search section - move this ABOVE the buttons
    search_section = tk.Frame(bottom_container, bg=COLORS['sidebar'])
    search_section.pack(fill="x", padx=int(15 * font_scale), pady=(0, int(8 * font_scale)))

    tk.Label(
        search_section,
        text="Search Branch:",
        font=(FONT_NAME, get_font_size(11), "bold"),
        bg=COLORS['sidebar'],
        fg="white"
    ).pack(pady=(0, int(3 * font_scale)))

    search_width = max(20, int(25 * font_scale))
    search_entry = tk.Entry(
        search_section,
        textvariable=search_var,
        font=(FONT_NAME, get_font_size(11)),
        bg=COLORS['surface'],
        fg=COLORS['text'],
        bd=1,
        relief="solid",
        width=search_width,
        insertbackground=COLORS['secondary']
    )
    search_entry.pack(pady=(0, int(3 * font_scale)))

    # Corporation dropdown section (skip if branches_only mode)
    if not branches_only:
        corp_section = tk.Frame(bottom_container, bg=COLORS['sidebar'])
        corp_section.pack(fill="x", padx=int(15 * font_scale), pady=(0, int(8 * font_scale)))

        tk.Label(
            corp_section,
            text="Corporation:",
            font=(FONT_NAME, get_font_size(11), "bold"),
            bg=COLORS['sidebar'],
            fg="white"
        ).pack(pady=(0, int(3 * font_scale)))

        def on_corp_selected(*args):
            selected_corp = selected_corp_var.get()
            if selected_corp and selected_corp != "Select Corporation":
                # Filter branches that have documents for this corporation
                # This would require a more complex query, but for now we'll show all branches
                show_branch_buttons(sorted(branches))

        corp_dropdown = tk.OptionMenu(corp_section, selected_corp_var, *corp_list, command=lambda _: on_corp_selected())
        dropdown_width = max(16, int(20 * font_scale))
        corp_dropdown.config(
            font=(FONT_NAME, get_font_size(10)),
            bg=COLORS['surface'],
            fg=COLORS['text'],
            activebackground=COLORS['secondary'],
            activeforeground='white',
            bd=1,
            relief="solid",
            width=dropdown_width
        )
        corp_dropdown["menu"].config(
            font=(FONT_NAME, get_font_size(10)),
            bg=COLORS['surface'],
            fg=COLORS['text'],
            activebackground=COLORS['secondary']
        )
        corp_dropdown.pack(pady=(0, int(3 * font_scale)))

        # Action buttons section
        button_section = tk.Frame(bottom_container, bg=COLORS['sidebar'])
        button_section.pack(fill="x", padx=int(15 * font_scale), pady=(int(3 * font_scale), 0))

        # Responsive action buttons
        button_width = max(18, int(22 * font_scale))
        action_btn_style = {
            'font': (FONT_NAME, get_font_size(11), "bold"),
            'bd': 0,
            'relief': "flat",
            'cursor': "hand2",
            'width': button_width,
            'pady': int(6 * font_scale)
        }

        tk.Button(
            button_section,
            text="Select Corporation",
            command=show_corporation_selector,
            bg=COLORS['secondary'],
            fg="white",
            **action_btn_style
        ).pack(pady=int(3 * font_scale), fill="x")
    else:
        # Branches only mode - action buttons section (branches will be displayed after initialization)
        button_section = tk.Frame(bottom_container, bg=COLORS['sidebar'])
        button_section.pack(fill="x", padx=int(15 * font_scale), pady=(int(10 * font_scale), 0))

    def logout():
        admin.destroy()
        try:
            import login_gui
            if hasattr(login_gui, 'open_login_gui'):
                login_gui.open_login_gui()
            elif hasattr(login_gui, 'main'):
                login_gui.main()
            else:
                messagebox.showerror("Error", "Could not open login: No valid entry point found.")
        except Exception as err:
            messagebox.showerror("Error", f"Could not open login: {err}")

    def head_office_menu():
        """Create a popup menu for head office options"""
        popup = tk.Toplevel(admin)
        popup.title("Head Office Options")

        # Responsive popup size
        popup_width = max(320, min(450, int(380 * font_scale)))
        popup_height = max(200, int(240 * font_scale))
        popup.geometry(f"{popup_width}x{popup_height}")
        popup.configure(bg=COLORS['surface'])
        popup.resizable(False, False)

        # Center the popup on the parent window
        popup.transient(admin)
        popup.grab_set()

        # Calculate position to center on parent
        x = admin.winfo_x() + (admin.winfo_width() // 2) - (popup_width // 2)
        y = admin.winfo_y() + (admin.winfo_height() // 2) - (popup_height // 2)
        popup.geometry(f"{popup_width}x{popup_height}+{x}+{y}")

        # Header with gradient effect
        header_frame = tk.Frame(popup, bg=COLORS['sidebar'], height=max(50, int(60 * font_scale)))
        header_frame.pack(fill="x", pady=(0, int(20 * font_scale)))
        header_frame.pack_propagate(False)

        tk.Label(
            header_frame,
            text="Head Office Options",
            font=(FONT_NAME, get_font_size(16), "bold"),
            bg=COLORS['sidebar'],
            fg="white"
        ).pack(expand=True)

        # Buttons container with better spacing
        content_frame = tk.Frame(popup, bg=COLORS['surface'])
        content_frame.pack(fill="both", expand=True, padx=int(25 * font_scale), pady=int(10 * font_scale))

        # Upload button is hidden - all admins only view documents

        # View button with hover effects
        view_btn = tk.Button(
            content_frame,
            text="View Documents",
            font=(FONT_NAME, get_font_size(12), "bold"),
            bg=COLORS['secondary'],
            fg="white",
            bd=0,
            relief="flat",
            cursor="hand2",
            padx=int(25 * font_scale),
            pady=int(12 * font_scale),
            command=lambda: [popup.destroy(), open_head_office_images(admin, admin_data)]
        )
        view_btn.pack(pady=int(8 * font_scale), fill="x")

        # Hover effects for view button
        def on_view_enter(e):
            view_btn.config(bg='#2563eb')

        def on_view_leave(e):
            view_btn.config(bg=COLORS['secondary'])

        view_btn.bind("<Enter>", on_view_enter)
        view_btn.bind("<Leave>", on_view_leave)

        # Close button with subtle styling
        close_btn = tk.Button(
            content_frame,
            text="Close",
            font=(FONT_NAME, get_font_size(10), "bold"),
            bg=COLORS['muted'],
            fg="white",
            bd=0,
            relief="flat",
            cursor="hand2",
            padx=int(20 * font_scale),
            pady=int(8 * font_scale),
            command=popup.destroy
        )
        close_btn.pack(pady=(int(15 * font_scale), 0))

        # Hover effect for close button
        def on_close_enter(e):
            close_btn.config(bg=COLORS['danger'])

        def on_close_leave(e):
            close_btn.config(bg=COLORS['muted'])

        close_btn.bind("<Enter>", on_close_enter)
        close_btn.bind("<Leave>", on_close_leave)

        # ESC key to close popup
        popup.bind('<Escape>', lambda e: popup.destroy())
        popup.focus_set()

    # Modern action buttons with icons
    def create_sidebar_action_btn(parent, text, icon, bg_color, hover_color, command):
        btn = tk.Button(
            parent,
            text=f"{icon}  {text}",
            font=(FONT_NAME, get_font_size(10), "bold"),
            bg=bg_color,
            fg="white",
            bd=0,
            relief="flat",
            cursor="hand2",
            anchor="w",
            padx=int(15 * font_scale),
            pady=int(12 * font_scale),
            activebackground=hover_color,
            activeforeground="white",
            command=command
        )
        btn.pack(pady=int(3 * font_scale), fill="x")
        
        def on_enter(e):
            btn.config(bg=hover_color)
        def on_leave(e):
            btn.config(bg=bg_color)
        btn.bind("<Enter>", on_enter)
        btn.bind("<Leave>", on_leave)
        return btn
    
    # Hide Add User and Logout buttons for liaison-compliance users viewing KYC
    if allow_add_user:
        create_sidebar_action_btn(button_section, "Add User", "➕", COLORS['success'], '#059669', lambda: add_user_popup_func(admin))

    # Head Office button can be switched off system-wide by Super Admin
    try:
        from firebase_config import get_system_setting
        _head_office_btn_enabled = get_system_setting('head_office_button_enabled', True)
    except Exception:
        _head_office_btn_enabled = True

    if _head_office_btn_enabled:
        create_sidebar_action_btn(button_section, "Head Office", "🏢", '#8b5cf6', '#7c3aed', head_office_menu)

    # Hide Logout button for liaison-compliance users viewing KYC
    if allow_add_user:
        create_sidebar_action_btn(button_section, "Logout", "🚪", COLORS['danger'], '#dc2626', logout)

    # Professional Footer section
    footer_section = tk.Frame(bottom_container, bg=COLORS['sidebar'])
    footer_section.pack(fill="x", pady=(int(15 * font_scale), int(10 * font_scale)))
    
    # Separator line
    tk.Frame(footer_section, bg='#334155', height=1).pack(fill="x", padx=int(15 * font_scale), pady=(0, int(10 * font_scale)))

    tk.Label(
        footer_section,
        text="© 2026 RMS",
        font=(FONT_NAME, get_font_size(9)),
        fg="#64748b",
        bg=COLORS['sidebar']
    ).pack()

    tk.Label(
        footer_section,
        text="by IT Department",
        font=(FONT_NAME, get_font_size(9)),
        fg=COLORS['accent'],
        bg=COLORS['sidebar']
    ).pack()

    def update_branch_search(*args):
        query = search_var.get().strip().lower()
        if query:
            filtered = [branch for branch in sorted(branches) if query in branch.lower()]
        else:
            filtered = sorted(branches)
        show_branch_buttons(filtered)

    # Add trace IMMEDIATELY after function definition (before show_branch_buttons is defined)
    search_var.trace_add("write", update_branch_search)

    def create_branch_button_handler(branch_name):
        """Create a handler for branch button clicks with proper loading"""

        def handler():
            last_branch[0] = branch_name
            last_corporation[0] = None
            show_images(branch=branch_name)

        return handler

    def show_branch_buttons(filtered=None):
        for widget in branches_frame.winfo_children():
            widget.destroy()

        show_list = filtered if filtered is not None else sorted(branches)

        # Modern branch button style with rounded corners feel
        branch_btn_style = {
            'font': (FONT_NAME, get_font_size(10)),
            'bg': '#334155',
            'fg': "#e2e8f0",
            'bd': 0,
            'relief': "flat",
            'cursor': "hand2",
            'anchor': "w",
            'padx': int(15 * font_scale),
            'pady': int(10 * font_scale)
        }

        for branch in show_list:
            btn = tk.Button(
                branches_frame,
                text=f"  📂  {branch}",
                command=create_branch_button_handler(branch),
                **branch_btn_style
            )
            btn.pack(pady=1, padx=int(10 * font_scale), fill="x")

            def on_enter(e, button=btn):
                button.config(bg=COLORS['primary'], fg="white")

            def on_leave(e, button=btn):
                button.config(bg='#334155', fg="#e2e8f0")

            btn.bind("<Enter>", on_enter)
            btn.bind("<Leave>", on_leave)
            btn.bind("<MouseWheel>", _on_branches_mousewheel)

        branches_frame.update_idletasks()
        branches_canvas.configure(scrollregion=branches_canvas.bbox("all"))

    # IMPROVED WINDOW RESIZE HANDLER WITH DEBOUNCING
    def create_resize_handler():
        """Create debounced window resize handler"""
        resize_timer = [None]
        last_size = [None, None]

        def on_window_resize(event):
            if event.widget != admin:
                return

            current_width = admin.winfo_width()
            current_height = admin.winfo_height()

            # Only process significant size changes
            if (last_size[0] is None or
                    abs(current_width - last_size[0]) > 50 or
                    abs(current_height - last_size[1]) > 50):

                # Cancel previous resize timer
                if resize_timer[0]:
                    admin.after_cancel(resize_timer[0])

                # Set new timer for delayed resize handling
                resize_timer[0] = admin.after(500, lambda: handle_resize(current_width, current_height))

        def handle_resize(width, height):
            """Handle the actual resize logic"""
            try:
                resize_timer[0] = None
                last_size[0] = width
                last_size[1] = height

            except Exception as e:
                messagebox.showerror("Error", f"Resize handling failed: {e}")

        return on_window_resize

    # Initialize branch buttons
    show_branch_buttons()

    # Handle window resize events with debouncing
    admin.bind("<Configure>", create_resize_handler())

    # SAFE WIDGET CLEANUP FUNCTION
    def cleanup_widgets():

        try:
            # Clear image references
            image_refs.clear()

            # Clear data structures
            current_loaded_data.clear()
            branches.clear()

            # Reset state variables
            last_branch[0] = None
            last_corporation[0] = None
            current_context.clear()

        except Exception as e:
            messagebox.showerror("Error", f"Cleanup failed: {e}")

    # Keyboard shortcuts
    def on_key_press(event):
        """Handle keyboard shortcuts"""
        if event.state & 0x4:  # Ctrl key
            if event.keysym == 'f':  # Ctrl+F - Focus search
                pass  # Search focus would go here
            elif event.keysym == 'r':  # Ctrl+Shift+R - Reset filters
                pass  # Reset filters would go here

    admin.bind("<Control-f>", on_key_press)
    admin.bind("<Control-r>", on_key_press)

    # Bind cleanup to window close event
    def on_closing():
        cleanup_widgets()
        admin.destroy()

    admin.protocol("WM_DELETE_WINDOW", on_closing)

    if branches:
        show_branch_buttons()

    admin.mainloop()
