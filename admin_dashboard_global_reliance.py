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

    create_admin_dashboard(
        admin_data=admin_data,
        group_corporations=global_reliance_branches,
        add_user_popup_func=open_add_user_popup_global_reliance,
        group_name_display="Global Reliance Management and Holdings Corp",
        switch_group_callback=switch_group_callback,
        branches_only=True,  # Skip corporation selection for Global Reliance
        filter_branches=hidden_branches,
        filter_transaction_type=['Palawan Payout', 'Palawan Sendout', 'KYC Individual Records', 'KYC Corporate Records']  # Only show Palawan (Payout, Sendout) and KYC
    )
