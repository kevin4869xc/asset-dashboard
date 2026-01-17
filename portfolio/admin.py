from django.contrib import admin
from .models import Transaction, AssetHistory, StockQuote

# 設定 Transaction 顯示方式
@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('user', 'symbol', 'action', 'date', 'quantity', 'price', 'total_cost_twd_display')
    list_filter = ('user', 'action', 'market')
    search_fields = ('symbol',)

    # 這是為了讓後台顯示 total_cost_twd 計算結果
    def total_cost_twd_display(self, obj):
        return round(obj.total_cost_twd(), 0)
    total_cost_twd_display.short_description = "台幣總額"

# === 新增這段：註冊 AssetHistory ===
@admin.register(AssetHistory)
class AssetHistoryAdmin(admin.ModelAdmin):
    list_display = ('user', 'date', 'total_assets') # 列表顯示這三個欄位
    list_filter = ('user',) # 可以用使用者過濾
    ordering = ('-date',)   # 預設從最新日期排到最舊
