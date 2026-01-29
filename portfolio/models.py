from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.db.models.signals import post_save, post_delete


# === 1. 使用者個人設定檔 (財富目標) ===
class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    wealth_goal = models.DecimalField(max_digits=15, decimal_places=0, default=20000000, verbose_name="財富自由目標")

    def __str__(self):
        return f"{self.user.username} 的設定檔"

# === 訊號：自動建立/儲存設定檔 ===
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    # 使用 try-except 處理舊帳號沒有 profile 的情況
    try:
        instance.profile.save()
    except Profile.DoesNotExist:
        Profile.objects.create(user=instance)


# === 2. 股票報價 (快取用) ===
class StockQuote(models.Model):
    symbol = models.CharField(max_length=20, unique=True, verbose_name="代號")
    price = models.DecimalField(max_digits=15, decimal_places=4, verbose_name="最新收盤價")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="最後更新時間")

    def __str__(self):
        return f"{self.symbol} - ${self.price}"


# === 3. 股票交易紀錄 (新增 note 欄位) ===
class Transaction(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transactions', verbose_name="用戶")

    ACTION_CHOICES = [
        ('BUY', '買入'),
        ('SELL', '賣出'),
        ('DIVIDEND', '股息'),
    ]
    MARKET_CHOICES = [
        ('US', '美股 (USD)'),
        ('TW', '台股 (TWD)'),
    ]

    symbol = models.CharField(max_length=20, verbose_name="股票代號")
    market = models.CharField(max_length=10, choices=MARKET_CHOICES, default='TW', verbose_name="市場")
    action = models.CharField(max_length=10, choices=ACTION_CHOICES, default='BUY', verbose_name="動作")
    date = models.DateField(default=timezone.now, verbose_name="交易日期")
    
    quantity = models.DecimalField(max_digits=15, decimal_places=4, verbose_name="股數") 
    price = models.DecimalField(max_digits=15, decimal_places=4, verbose_name="成交價(原幣)")
    fees = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="手續費(原幣)")
    exchange_rate = models.DecimalField(max_digits=10, decimal_places=4, default=1.0, verbose_name="當下匯率(對台幣)")
    
    # ✨ 新增：帳戶/備註欄位 (例如：國泰、元大) ✨
    note = models.CharField(max_length=50, blank=True, null=True, verbose_name="帳戶/備註")

    def total_cost_twd(self):
        cost = self.quantity * self.price
        if self.action == 'BUY':
            final_amount = cost + self.fees
        else:
            final_amount = cost - self.fees
        return final_amount * self.exchange_rate

    def __str__(self):
        return f"{self.user.username} - {self.symbol} ({self.action})"

    class Meta:
        ordering = ['-date']


# === 4. 資產歷史紀錄 (畫圖用) ===
class AssetHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='history')
    date = models.DateField(default=timezone.now, verbose_name="紀錄日期")
    total_assets = models.DecimalField(max_digits=15, decimal_places=0, verbose_name="總資產(台幣)")

    class Meta:
        ordering = ['date']
        unique_together = ['user', 'date']
    
    def __str__(self):
        return f"{self.user.username} - {self.date} : {self.total_assets}"


# === 5. 一般資產 (含房地產、多幣別擴充) ===
class GeneralAsset(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='general_assets')
    
    ASSET_TYPE_CHOICES = [
        ('CASH', '現金'),
        ('BOND', '債券'),
        ('ESTATE', '房地產'),
        ('CRYPTO', '加密貨幣'),
        ('OTHER', '其他'),
    ]
    
    # 幣別選單
    CURRENCY_CHOICES = [
        ('TWD', '新台幣 (TWD)'),
        ('USD', '美金 (USD)'),
        ('JPY', '日圓 (JPY)'),
        ('EUR', '歐元 (EUR)'),
        ('CNY', '人民幣 (CNY)'),
        ('AUD', '澳幣 (AUD)'),
        ('ZAR', '南非幣 (ZAR)'),
    ]
    
    # 地點選單 (主要縣市)
    LOCATION_CHOICES = [
        ('', '請選擇縣市'),
        ('TPE', '台北市'),
        ('NTP', '新北市'),
        ('TYN', '桃園市'),
        ('HSC', '新竹縣市'),
        ('TXG', '台中市'),
        ('TNN', '台南市'),
        ('KHH', '高雄市'),
        ('OTH', '其他地區'),
    ]
    
    name = models.CharField(max_length=100, verbose_name="資產名稱")
    asset_type = models.CharField(max_length=20, choices=ASSET_TYPE_CHOICES, default='CASH', verbose_name="資產類別")
    
    # 幣別設定
    currency = models.CharField(max_length=5, choices=CURRENCY_CHOICES, default='TWD', verbose_name="幣別")
    original_amount = models.DecimalField(max_digits=15, decimal_places=2, default=0, verbose_name="原幣金額")
    
    # 房地產專用欄位
    location = models.CharField(max_length=50, choices=LOCATION_CHOICES, blank=True, null=True, verbose_name="地點")
    area = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="坪數")
    price_per_ping = models.DecimalField(max_digits=10, decimal_places=1, default=0, verbose_name="目前單價(萬/坪)")
    cost = models.DecimalField(max_digits=15, decimal_places=2, default=0, verbose_name="買入總成本(萬元)")
    
    # 最終市值 (台幣)
    amount = models.DecimalField(max_digits=15, decimal_places=0, verbose_name="目前市值(台幣)")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.amount}"


# === 6. 負債 ===
class Liability(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='liabilities')
    
    name = models.CharField(max_length=100, verbose_name="負債名稱")
    amount = models.DecimalField(max_digits=15, decimal_places=0, verbose_name="剩餘金額(台幣)")
    interest_rate = models.DecimalField(max_digits=5, decimal_places=2, default=2.0, verbose_name="年利率(%)")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.amount}"

# === 7.記帳分類 (參考 CWMoney) ===
class Category(models.Model):
    TYPE_CHOICES = [('EXPENSE', '支出'), ('INCOME', '收入')]
    type = models.CharField(max_length=10, choices=TYPE_CHOICES, default='EXPENSE')
    name = models.CharField(max_length=50, verbose_name="主分類名稱") # 如：食品酒水
    icon = models.CharField(max_length=50, default='fas fa-tag', verbose_name="圖示Class") # FontAwesome

    def __str__(self):
        return f"{self.get_type_display()} - {self.name}"

# === 8. 記帳流水帳 ===
class Record(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='records')
    
    RECORD_TYPE_CHOICES = [
        ('EXPENSE', '支出'),
        ('INCOME', '收入'),
        ('TRANSFER', '轉帳'),
    ]

    record_type = models.CharField(max_length=10, choices=RECORD_TYPE_CHOICES, default='EXPENSE', verbose_name="類型")
    date = models.DateField(default=timezone.now, verbose_name="日期")
    amount = models.DecimalField(max_digits=15, decimal_places=0, verbose_name="金額")
    
    # 分類 (支出/收入用)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="分類")
    sub_category = models.CharField(max_length=50, blank=True, null=True, verbose_name="子分類") # 如：早餐、午餐
    
    # 關聯資產 (核心連動部分)
    # 支出：從 out_asset 扣錢
    # 收入：存入 in_asset
    # 轉帳：從 out_asset 轉到 in_asset
    out_asset = models.ForeignKey(GeneralAsset, on_delete=models.CASCADE, related_name='out_records', null=True, blank=True, verbose_name="轉出/支付帳戶")
    in_asset = models.ForeignKey(GeneralAsset, on_delete=models.CASCADE, related_name='in_records', null=True, blank=True, verbose_name="轉入/存入帳戶")
    
    note = models.CharField(max_length=100, blank=True, null=True, verbose_name="備註")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.date} {self.get_record_type_display()} ${self.amount}"

    class Meta:
        ordering = ['-date', '-created_at']

# === 9. 自動連動資產餘額 (Signals) ===
# 邏輯：當 Record 儲存後，自動去更新 GeneralAsset 的 amount
@receiver(post_save, sender=Record)
def update_asset_balance_on_save(sender, instance, created, **kwargs):
    if created:
        # 新增紀錄時，直接計算
        if instance.record_type == 'EXPENSE' and instance.out_asset:
            instance.out_asset.amount -= instance.amount
            instance.out_asset.save()
        elif instance.record_type == 'INCOME' and instance.in_asset:
            instance.in_asset.amount += instance.amount
            instance.in_asset.save()
        elif instance.record_type == 'TRANSFER' and instance.out_asset and instance.in_asset:
            instance.out_asset.amount -= instance.amount
            instance.out_asset.save()
            instance.in_asset.amount += instance.amount
            instance.in_asset.save()
    else:
        # 修改紀錄時比較複雜，建議先簡單處理：不支援直接修改金額連動，
        # 建議使用者「刪除重記」以確保帳務正確，或是您需要更複雜的邏輯來處理差額。
        pass

@receiver(post_delete, sender=Record)
def revert_asset_balance_on_delete(sender, instance, **kwargs):
    # 刪除紀錄時，要把錢補回去 (反向操作)
    if instance.record_type == 'EXPENSE' and instance.out_asset:
        instance.out_asset.amount += instance.amount
        instance.out_asset.save()
    elif instance.record_type == 'INCOME' and instance.in_asset:
        instance.in_asset.amount -= instance.amount
        instance.in_asset.save()
    elif instance.record_type == 'TRANSFER' and instance.out_asset and instance.in_asset:
        instance.out_asset.amount += instance.amount
        instance.out_asset.save()
        instance.in_asset.amount -= instance.amount
        instance.in_asset.save()

# === 10. 訂閱管理系統 (Subscription) ===
class Subscription(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='subscription', verbose_name="用戶")
    
    PLAN_CHOICES = [
        ('FREE', '免費版'),
        ('PRO', '專業版 (VIP)'),
    ]
    plan_name = models.CharField(max_length=10, choices=PLAN_CHOICES, default='FREE', verbose_name="目前方案")
    
    is_active = models.BooleanField(default=False, verbose_name="啟用狀態")
    start_date = models.DateTimeField(auto_now_add=True, verbose_name="訂閱開始日")
    end_date = models.DateTimeField(null=True, blank=True, verbose_name="到期日")
    
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        status = "啟用中" if self.is_valid() else "已過期/無效"
        return f"{self.user.username} - {self.get_plan_name_display()} [{status}]"

    def is_valid(self):
        """核心邏輯：判斷 VIP 是否有效"""
        # 1. 如果被手動關閉 -> 無效
        if not self.is_active:
            return False
        # 2. 如果是免費版 -> 雖然有效，但沒有 VIP 功能 (由 View 判斷)
        if self.plan_name == 'FREE':
            return False 
        # 3. 如果是 PRO 版，檢查日期
        if self.plan_name == 'PRO':
            if self.end_date and self.end_date < timezone.now():
                return False # 過期了
            return True # 在期限內
        return False

# === 自動化訊號：註冊時自動建立「免費版」紀錄 ===
@receiver(post_save, sender=User)
def create_user_subscription(sender, instance, created, **kwargs):
    if created:
        Subscription.objects.create(user=instance, plan_name='FREE', is_active=True)

@receiver(post_save, sender=User)
def save_user_subscription(sender, instance, **kwargs):
    try:
        instance.subscription.save()
    except Subscription.DoesNotExist:
        Subscription.objects.create(user=instance, plan_name='FREE', is_active=True)
