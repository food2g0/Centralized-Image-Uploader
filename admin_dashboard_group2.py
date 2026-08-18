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

    create_admin_dashboard(
        admin_data=admin_data,
        group_corporations=group2_corporations,
        add_user_popup_func=open_add_user_popup_group2,
        group_name_display="Group 2",
        switch_group_callback=switch_group_callback,
        filter_branches=hidden_branches,
        filter_transaction_type=['Jewelry Renew', 'Jewelry New', 'Jewelry Redeem', 'Palawan Payout', 'Palawan Sendout', 'KYC Individual Records', 'KYC Corporate Records']
    )


# ============================================================
