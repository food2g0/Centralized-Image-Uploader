"""
Admin Dashboard - Global Reliance Management and Holdings Corp
===============================================================
This file uses the shared_admin_dashboard module.
All changes should be made in shared_admin_dashboard.py
"""
from shared_admin_dashboard import create_admin_dashboard
from corporations import global_reliance_branches
from add_user import open_add_user_popup_global_reliance


def open_admin_dashboard_global_reliance(admin_data, switch_group_callback=None):
    """Open admin dashboard for Global Reliance Management and Holdings Corp using shared module"""
    # Unregistered branches to hide
    hidden_branches = {
        'CADIZ',
        'BACOLOD HOMESITE',
        'MUZON',
        'SUBIC ZAMBALES',
        'ISABELA NEGROS',
        'JUBAN'
    }

    # Super Admin can hide specific transaction types for Global Reliance
    # (Manage Transaction Types -> per-group visibility)
    try:
        from firebase_config import get_transaction_type_names
        global_reliance_allowed_types = get_transaction_type_names(group='global_reliance') or None
    except Exception:
        global_reliance_allowed_types = None

    create_admin_dashboard(
        admin_data=admin_data,
        group_corporations=global_reliance_branches,
        add_user_popup_func=open_add_user_popup_global_reliance,
        group_name_display="Global Reliance Management and Holdings Corp",
        switch_group_callback=switch_group_callback,
        branches_only=True,  # Skip corporation selection for Global Reliance
        filter_transaction_type=global_reliance_allowed_types,
        group_key='global_reliance',
        # TEMP: branch filter disabled for audit period, see memory audit_temporary_changes
        # filter_branches=hidden_branches
    )
