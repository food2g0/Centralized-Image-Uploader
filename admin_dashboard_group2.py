"""
Admin Dashboard Group 2
========================
This file uses the shared_admin_dashboard module.
All changes should be made in shared_admin_dashboard.py
"""
from shared_admin_dashboard import create_admin_dashboard
from corporations import group2_corporations
from add_user_group2 import open_add_user_popup_group2


def open_admin_dashboard_group2(admin_data, switch_group_callback=None):
    """Open admin dashboard for Group 2 using shared module"""
    # Branches to hide (unregistered)
    hidden_branches = {
        'Maliwalo',
        'Bayombong',
        'Calizo',
        'Maco',
        'Marulas',
        'Poca',
        'CADIZ',
        'BACOLOD HOMESITE',
        'MUZON',
        'SUBIC ZAMBALES',
        'ISABELA NEGROS',
        'JUBAN'
    }

    # Super Admin can hide specific transaction types for this group
    # (Manage Transaction Types -> per-group visibility)
    try:
        from firebase_config import get_transaction_type_names
        group2_allowed_types = get_transaction_type_names(group='group2') or None
    except Exception:
        group2_allowed_types = None

    create_admin_dashboard(
        admin_data=admin_data,
        group_corporations=group2_corporations,
        add_user_popup_func=open_add_user_popup_group2,
        group_name_display="Group 2",
        switch_group_callback=switch_group_callback,
        filter_transaction_type=group2_allowed_types,
        group_key='group2',
        # TEMP: branch filter disabled for audit period, see memory audit_temporary_changes
        # filter_branches=hidden_branches
    )


# ============================================================
