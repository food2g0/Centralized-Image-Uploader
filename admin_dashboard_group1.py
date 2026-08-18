"""
Admin Dashboard Group 1
========================
This file uses the shared_admin_dashboard module.
All changes should be made in shared_admin_dashboard.py
"""
from shared_admin_dashboard import create_admin_dashboard
from corporations import group1_corporations
from add_user_group1 import open_add_user_popup_group1


def open_admin_dashboard_group1(admin_data, switch_group_callback=None):
    """Open admin dashboard for Group 1 using shared module"""
    # Unregistered branches to hide
    hidden_branches = {
        'CADIZ',
        'BACOLOD HOMESITE',
        'MUZON',
        'SUBIC ZAMBALES',
        'ISABELA NEGROS',
        'JUBAN'
    }

    create_admin_dashboard(
        admin_data=admin_data,
        group_corporations=group1_corporations,
        add_user_popup_func=open_add_user_popup_group1,
        group_name_display="Group 1",
        switch_group_callback=switch_group_callback,
        filter_branches=hidden_branches
    )


# ============================================================
