from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User

class StockQuote(models.Model):
    symbol = models.CharField(max_length=20, unique=True, verbose_name="代號")
    price = models.DecimalField(max_digits=15, decimal_places=4, verbose_name="最新收盤價")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="最後更新時間")

    def __str__(self):
        return f"{self.symbol} - ${self.price}"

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
    market = models.CharField(max_length=10, choices=MARKET_CHOICES, default='US', verbose_name="市場")
    action = models.CharField(max_length=10, choices=ACTION_CHOICES, default='BUY', verbose_name="動作")
    date = models.DateField(default=timezone.now, verbose_name="交易日期")
    quantity = models.DecimalField(max_digits=15, decimal_places=4, verbose_name="股數") 
    price = models.DecimalField(max_digits=15, decimal_places=4, verbose_name="成交價(原幣)")
    fees = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="手續費(原幣)")
    exchange_rate = models.DecimalField(max_digits=10, decimal_places=4, default=32.0, verbose_name="當下匯率(對台幣)")

    # === 這就是剛剛遺失的部分 ===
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

class AssetHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='history')
    date = models.DateField(default=timezone.now, verbose_name="紀錄日期")
    total_assets = models.DecimalField(max_digits=15, decimal_places=0, verbose_name="總資產(台幣)")

    class Meta:
        ordering = ['date'] # 按日期排序，畫圖才不會亂跳
        unique_together = ['user', 'date'] # 確保同一個使用者一天只有一筆紀錄
    
    def __str__(self):
        return f"{self.user.username} - {self.date} : {self.total_assets}"
