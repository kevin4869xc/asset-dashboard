# portfolio/management/commands/update_daily_net_worth.py

from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from portfolio.models import Transaction, GeneralAsset, Liability, AssetHistory
from portfolio.utils import get_smart_price

class Command(BaseCommand):
    help = '自動計算並儲存所有使用者的每日淨資產'

    def handle(self, *args, **kwargs):
        users = User.objects.all()
        today = timezone.now().date()
        
        self.stdout.write(f"開始執行每日資產更新: {today}")

        for user in users:
            try:
                # 1. === 計算股票資產 ===
                symbols = Transaction.objects.filter(user=user).values_list('symbol', flat=True).distinct()
                total_stock_value = 0
                
                # 取得匯率
                usd_rate = get_smart_price("TWD=X")
                if usd_rate == 0: usd_rate = 32.5

                for symbol in symbols:
                    txs = Transaction.objects.filter(user=user, symbol=symbol).order_by('date')
                    qty_held = 0
                    
                    # 計算持股數
                    for t in txs:
                        if t.action == 'BUY':
                            qty_held += t.quantity
                        elif t.action == 'SELL':
                            qty_held -= t.quantity
                    
                    if qty_held <= 0: continue

                    # 取得目前股價
                    current_price = get_smart_price(symbol)
                    
                    # 匯率處理
                    exchange_rate = 1.0
                    ticker_name = symbol.upper()
                    is_tw_stock = ".TW" in ticker_name or (ticker_name.isdigit())
                    if not is_tw_stock:
                         exchange_rate = usd_rate

                    # 計算市值
                    market_value = float(qty_held) * float(current_price) * float(exchange_rate)
                    total_stock_value += market_value

                # 2. === 計算其他資產 (現金/房產) ===
                general_assets = GeneralAsset.objects.filter(user=user)
                total_general_value = sum([float(asset.amount) for asset in general_assets])

                # 3. === 計算負債 ===
                liabilities = Liability.objects.filter(user=user)
                total_liability_amount = sum([float(l.amount) for l in liabilities])

                # 4. === 計算淨值 ===
                net_worth = total_stock_value + total_general_value - total_liability_amount

                # 5. === 存入歷史紀錄 ===
                # 如果今天已經有紀錄，就更新；沒有就新增
                obj, created = AssetHistory.objects.update_or_create(
                    user=user, date=today,
                    defaults={'total_assets': net_worth}
                )
                
                status = "新增" if created else "更新"
                self.stdout.write(self.style.SUCCESS(f"用戶 {user.username}: {status} 淨資產 NT$ {int(net_worth)}"))

            except Exception as e:
                self.stdout.write(self.style.ERROR(f"用戶 {user.username} 更新失敗: {e}"))

        self.stdout.write(self.style.SUCCESS("--- 所有用戶更新完成 ---"))
