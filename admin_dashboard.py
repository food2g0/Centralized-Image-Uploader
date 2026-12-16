"""
Admin Dashboard Group 3
========================
This file uses the shared_admin_dashboard module.
All changes should be made in shared_admin_dashboard.py
"""
from shared_admin_dashboard import create_admin_dashboard
from corporations import group3_corporations
from add_user import open_add_user_popup_group3


def open_admin_dashboard_group3(admin_data, switch_group_callback=None):
    """Open admin dashboard for Group 3 using shared module"""
    # Branches to hide (unregistered)
    hidden_branches = {
        'Glorietta 4',
        'Naga',
        'Alicia New',
        'Dagupan',
        'Del Carmen',
        'Sunshine Mall',
        'Felisa',
        'Hinigaran',
        'San Juan Taytay',
        'Himamaylan',
        'Aklan',
        'Mapalad',
        'Bacolod Eastside',
        'Tagum 2',
        'Azalea',
        'Baybay City',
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
        group3_allowed_types = get_transaction_type_names(group='group3') or None
    except Exception:
        group3_allowed_types = None

    create_admin_dashboard(
        admin_data=admin_data,
        group_corporations=group3_corporations,
        add_user_popup_func=open_add_user_popup_group3,
        group_name_display="Group 3",
        switch_group_callback=switch_group_callback,
        filter_transaction_type=group3_allowed_types,
        group_key='group3',
        # TEMP: branch filter disabled for audit period, see memory audit_temporary_changes
        # filter_branches=hidden_branches
    )


# ============================================================
