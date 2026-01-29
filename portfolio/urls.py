# C:\Users\kevin\asset_dashboard\portfolio\urls.py

from django.urls import path
from . import views

urlpatterns = [
    # === 1. 核心頁面 ===
    path('', views.dashboard, name='dashboard'),
    path('signup/', views.signup, name='signup'),

    # === 2. 新增功能 ===
    path('add_asset/', views.add_general_asset, name='add_general_asset'),
    path('add_record/', views.add_record, name='add_record'),
    path('add/', views.add_transaction, name='add_transaction'),

    # === 3. 查詢與報表 ===
    path('asset_history/', views.asset_history_view, name='asset_history'),

    # === 4. 編輯功能 ===
    path('edit_transaction/<int:id>/', views.edit_transaction, name='edit_transaction'),
    path('edit_asset/<int:id>/', views.edit_general_asset, name='edit_general_asset'),
    path('edit_liability/<int:id>/', views.edit_liability, name='edit_liability'),
    
    # === 5. 刪除功能 ===
    path('delete_transaction/<int:id>/', views.delete_transaction, name='delete_transaction'),
    path('delete_asset/<int:id>/', views.delete_general_asset, name='delete_general_asset'),
    path('delete_liability/<int:id>/', views.delete_liability, name='delete_liability'),

    # === 6. 設定與 API ===
    path('update_goal/', views.update_wealth_goal, name='update_wealth_goal'),
    path('api/get_price/', views.get_stock_price_api, name='get_stock_price_api'),
    path('api/get_estate_price/', views.get_estate_price_api, name='get_estate_price_api'),
    path('api/get_currency_rate/', views.get_currency_rate_api, name='get_currency_rate_api'),
]
