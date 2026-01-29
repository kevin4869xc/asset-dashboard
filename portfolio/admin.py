from django.contrib import admin
# 引入所有 Models (包含舊的與新加入的)
from .models import (
    Transaction, AssetHistory, StockQuote, GeneralAsset, Liability, 
    Record, Category, Subscription, Profile
)

# === 1. 交易紀錄 (保留原設定) ===
@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('user', 'symbol', 'action', 'date', 'quantity', 'price', 'total_cost_twd_display')
    list_filter = ('user', 'action', 'market')
    search_fields = ('symbol',)

    # 這是為了讓後台顯示 total_cost_twd 計算結果
    def total_cost_twd_display(self, obj):
        return round(obj.total_cost_twd(), 0)
    total_cost_twd_display.short_description = "台幣總額"


# === 2. 資產歷史 (保留原設定) ===
@admin.register(AssetHistory)
class AssetHistoryAdmin(admin.ModelAdmin):
    list_display = ('user', 'date', 'total_assets') 
    list_filter = ('user',) 
    ordering = ('-date',)   


# === 3. 一般資產 (保留原設定) ===
@admin.register(GeneralAsset)
class GeneralAssetAdmin(admin.ModelAdmin):
    list_display = ('user', 'name', 'asset_type', 'amount')
    list_filter = ('user', 'asset_type')


# === 4. 負債 (保留原設定) ===
@admin.register(Liability)
class LiabilityAdmin(admin.ModelAdmin):
    list_display = ('user', 'name', 'amount', 'interest_rate')
    list_filter = ('user',)


# === 5. 股票報價快取 (簡單註冊即可) ===
admin.site.register(StockQuote)


# === ✨ 6. 記帳流水帳 (新功能) ✨ ===
@admin.register(Record)
class RecordAdmin(admin.ModelAdmin):
    list_display = ('user', 'date', 'record_type', 'category', 'amount', 'out_asset', 'in_asset')
    list_filter = ('user', 'record_type', 'date')
    search_fields = ('note', 'category__name')


# === ✨ 7. 記帳分類 (新功能) ✨ ===
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'type', 'icon')
    list_filter = ('type',)


# === ✨ 8. 訂閱管理 (VIP 人工開通專用) ✨ ===
@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('user', 'plan_name', 'end_date', 'status_light')
    list_filter = ('plan_name', 'is_active')
    search_fields = ('user__username', 'user__email')
    
    # 顯示紅綠燈狀態 (VIP 是否有效)
    def status_light(self, obj):
        return obj.is_valid()
    status_light.boolean = True # 這會讓 True/False 變成漂亮的勾選/叉叉圖示
    status_light.short_description = "VIP 有效"


# === ✨ 9. 個人設定檔 (財富目標) ✨ ===
@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'wealth_goal')
