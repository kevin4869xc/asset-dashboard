from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
import yfinance as yf
from .decorators import vip_required # ✨ 引入 VIP 裝飾器

# 引入 Models
from .models import Transaction, StockQuote, AssetHistory, GeneralAsset, Liability, Profile, Record, Category

# 引入 Forms
from .forms import TransactionForm, GeneralAssetForm, LiabilityForm, StockPositionForm, RecordForm

# 引入 Utils
from .utils import get_smart_price, get_estate_avg_price, get_currency_rate


# === Dashboard (戰情室) ===
@login_required
def dashboard(request):
    # 1. 取得使用者的財富目標 (若無則建立預設值)
    profile, created = Profile.objects.get_or_create(user=request.user)
    WEALTH_GOAL = float(profile.wealth_goal)

    # 2. === 計算股票資產 ===
    symbols = Transaction.objects.filter(user=request.user).values_list('symbol', flat=True).distinct()
    portfolio_stocks = []
    total_stock_value = 0
    
    # 取得當下美金匯率 (用於計算美股現值)
    usd_rate = get_currency_rate("USD")
    if usd_rate == 0 or usd_rate is None: 
        usd_rate = 32.5 # 防呆預設值

    all_assets_list = [] 

    for symbol in symbols:
        txs = Transaction.objects.filter(user=request.user, symbol=symbol).order_by('date')
        qty_held = 0
        cost_basis = 0
        
        # 計算持股成本與數量
        for t in txs:
            if t.action == 'BUY':
                qty_held += t.quantity
                # 成本 = (股數 * 單價) + 手續費
                # 注意：這裡我們先算原幣成本
                cost_in_original_currency = (t.quantity * t.price) + t.fees
                # 換算成台幣成本 (使用交易當下的匯率)
                cost_basis += cost_in_original_currency * t.exchange_rate
                
            elif t.action == 'SELL':
                if qty_held > 0:
                    # 賣出時，依比例扣除成本 (移動平均法)
                    avg_cost = cost_basis / qty_held
                    cost_basis -= avg_cost * t.quantity
                    qty_held -= t.quantity
        
        if qty_held <= 0: continue

        # 取得最新現價 (原幣)
        current_price = get_smart_price(symbol)
        
        # === 判斷匯率邏輯 (修正 00720B 問題) ===
        exchange_rate_now = 1.0
        ticker_name = symbol.upper().strip()
        
        # 判斷邏輯：只要包含 .TW 或是「數字開頭」(如 2330, 00720B)，就視為台股 (匯率=1)
        # 否則視為美股 (匯率=usd_rate)
        is_tw_stock = ".TW" in ticker_name or (len(ticker_name) > 0 and ticker_name[0].isdigit())
        
        if not is_tw_stock:
             exchange_rate_now = usd_rate

        # 計算市值 (現價 x 股數 x 當下匯率)
        market_value_twd = float(qty_held) * float(current_price) * float(exchange_rate_now)
        
        # 總成本 (已經在迴圈中累積為台幣)
        total_cost_twd = float(cost_basis)
        
        # 計算損益
        unrealized_pl = market_value_twd - total_cost_twd
        pl_percentage = (unrealized_pl / total_cost_twd * 100) if total_cost_twd > 0 else 0

        stock_data = {
            'name': symbol,
            'type': '股票',
            'value': round(market_value_twd, 0),
            'cost': round(total_cost_twd, 0),
            'pl': round(unrealized_pl, 0),
            'pl_pct': round(pl_percentage, 2),
            # 傳遞給前端顯示明細用
            'qty': round(qty_held, 0),
            'current_price': round(current_price, 2)
        }
        portfolio_stocks.append(stock_data)
        all_assets_list.append(stock_data)
        total_stock_value += market_value_twd

    # 3. === 獲取其他資產 (現金/房產) ===
    general_assets = GeneralAsset.objects.filter(user=request.user)
    total_general_assets_value = 0
    
    for asset in general_assets:
        val = float(asset.amount) # 這是已經存入資料庫的台幣市值
        
        # 成本處理
        if asset.asset_type == 'ESTATE' and asset.cost > 0:
            cost = float(asset.cost) * 10000 # 房產成本單位是萬元
        else:
            # 現金類資產暫時將成本視為市值 (避免損益顯示異常)
            cost = val 
            
        total_general_assets_value += val
        
        pl = val - cost
        pl_pct = (pl / cost * 100) if cost > 0 else 0

        all_assets_list.append({
            'name': asset.name,
            'type': asset.get_asset_type_display(),
            'value': val,
            'cost': cost,
            'pl': pl,
            'pl_pct': round(pl_pct, 1)
        })

    # 4. === 獲取負債 ===
    liabilities = Liability.objects.filter(user=request.user)
    total_liabilities_amount = sum([float(l.amount) for l in liabilities])

    # 5. === 計算總淨值 ===
    total_assets = total_stock_value + total_general_assets_value
    net_worth = total_assets - total_liabilities_amount
    
    # 進度條計算
    progress_pct = (net_worth / WEALTH_GOAL * 100) if WEALTH_GOAL > 0 else 0
    progress_pct = min(progress_pct, 100)
    remaining_goal = max(WEALTH_GOAL - net_worth, 0)

    # 6. === 計算今日變化 (與昨天相比) ===
    yesterday = timezone.now().date() - timezone.timedelta(days=1)
    yesterday_record = AssetHistory.objects.filter(user=request.user, date=yesterday).first()
    
    day_change = 0
    day_change_pct = 0
    
    if yesterday_record:
        yesterday_assets = float(yesterday_record.total_assets)
        day_change = net_worth - yesterday_assets
        if yesterday_assets > 0:
            day_change_pct = (day_change / yesterday_assets) * 100

    # 7. === Top 5 與 圓餅圖 ===
    top_5_assets = sorted(all_assets_list, key=lambda x: x['value'], reverse=True)[:5]
    for asset in top_5_assets:
        asset['weight'] = round((asset['value'] / total_assets) * 100, 1) if total_assets > 0 else 0

    allocation_data = {}
    for asset in all_assets_list:
        category = asset['type']
        if category == '股票':
            # 確保 00720B 等數字開頭的也被歸類為台股
            if ".TW" in asset['name'].upper() or asset['name'].isdigit() or (len(asset['name']) > 0 and asset['name'][0].isdigit()):
                category = "台股"
            else:
                category = "美股"
        allocation_data[category] = allocation_data.get(category, 0) + asset['value']

    # 8. === 存入歷史紀錄 ===
    today = timezone.now().date()
    if net_worth > 0 or AssetHistory.objects.filter(user=request.user).exists():
        AssetHistory.objects.update_or_create(
            user=request.user, date=today,
            defaults={'total_assets': net_worth}
        )
    
    histories = AssetHistory.objects.filter(user=request.user).order_by('date')
    
    # 9. === 獲取交易明細 (供刪除/編輯用) ===
    transactions = Transaction.objects.filter(user=request.user).order_by('-date')

    # ✨ 10. === 獲取近期記帳流水帳 (新增) === ✨
    # 取最新的 20 筆記帳紀錄
    recent_records = Record.objects.filter(user=request.user).order_by('-date', '-created_at')[:20]

    context = {
        'portfolio_stocks': portfolio_stocks,
        'general_assets': general_assets,
        'liabilities': liabilities,
        'transactions': transactions,
        'recent_records': recent_records, # ✨ 傳遞給前端顯示，讓帳務流水帳可以運作
        'total_stock_value': total_stock_value,
        'total_general_assets_value': total_general_assets_value,
        'total_liabilities_amount': total_liabilities_amount,
        'net_worth': net_worth,
        'wealth_goal': WEALTH_GOAL,
        'progress_pct': round(progress_pct, 1),
        'remaining_goal': remaining_goal,
        'day_change': day_change,
        'day_change_pct': day_change_pct,
        'top_5_assets': top_5_assets,
        'total_assets': total_assets,
        'chart_labels': list(allocation_data.keys()),
        'chart_data': list(allocation_data.values()),
        'history_dates': [h.date.strftime('%Y-%m-%d') for h in histories],
        'history_values': [float(h.total_assets) for h in histories],
    }
    return render(request, 'dashboard.html', context)


# === 新增/整合資產 (三合一頁面) ===
@login_required
def add_general_asset(request):
    # 使用 prefix 避免 ID 衝突 (tx=交易, pos=庫存)
    stock_form = TransactionForm(prefix='tx')       
    position_form = StockPositionForm(prefix='pos')  
    asset_form = GeneralAssetForm()
    liability_form = LiabilityForm()

    if request.method == 'POST':
        # 1. 股票-交易模式 (TransactionForm 會自動處理 note，不用改)
        if 'stock_submit' in request.POST:
            stock_form = TransactionForm(request.POST, prefix='tx') # 接收時也要加 prefix
            if stock_form.is_valid():
                tx = stock_form.save(commit=False)
                tx.user = request.user
                # 如果使用者沒填價格(雖然表單必填，但以防萬一)，後端補抓
                if not tx.price: 
                    p = get_smart_price(tx.symbol, date=tx.date)
                    tx.price = p if p else 0
                tx.save()
                return redirect('dashboard')
        
        # 2. 股票-庫存模式 (更新：優先使用總成本，並存入 market, exchange_rate, note)
        elif 'position_submit' in request.POST:
            position_form = StockPositionForm(request.POST, prefix='pos') # 接收時也要加 prefix
            if position_form.is_valid():
                market = position_form.cleaned_data['market']
                exchange_rate = position_form.cleaned_data['exchange_rate']
                symbol = position_form.cleaned_data['symbol']
                qty = position_form.cleaned_data['quantity']
                
                # ✨ 取出 note (帳戶/備註) ✨
                note = position_form.cleaned_data['note']
                
                # 處理價格
                price = position_form.cleaned_data['avg_price']
                total_cost = position_form.cleaned_data['total_cost']
                
                # === 關鍵修正：只要有填總成本，就強制使用總成本回推單價 ===
                if total_cost:
                    price = float(total_cost) / float(qty)
                
                # 建立交易紀錄
                Transaction.objects.create(
                    user=request.user,
                    market=market,               # 存入市場
                    exchange_rate=exchange_rate, # 存入匯率
                    symbol=symbol,
                    action='BUY',
                    quantity=qty,
                    price=price,
                    note=note,                   # ✨ 存入備註 ✨
                    date=timezone.now().date()
                )
                return redirect('dashboard')
        
        # 3. 資產模式
        elif 'asset_submit' in request.POST:
            asset_form = GeneralAssetForm(request.POST)
            if asset_form.is_valid():
                asset = asset_form.save(commit=False)
                asset.user = request.user
                asset.save()
                return redirect('dashboard')
        
        # 4. 負債模式
        elif 'liability_submit' in request.POST:
            liability_form = LiabilityForm(request.POST)
            if liability_form.is_valid():
                liability = liability_form.save(commit=False)
                liability.user = request.user
                liability.save()
                return redirect('dashboard')

    return render(request, 'add_asset.html', {
        'stock_form': stock_form,
        'position_form': position_form, 
        'asset_form': asset_form,
        'liability_form': liability_form
    })


# === 編輯功能 (Edit) ===
@login_required
def edit_transaction(request, id):
    tx = get_object_or_404(Transaction, id=id, user=request.user)
    if request.method == 'POST':
        form = TransactionForm(request.POST, instance=tx)
        if form.is_valid():
            form.save()
            return redirect('dashboard')
    else:
        form = TransactionForm(instance=tx)
    return render(request, 'edit_record.html', {'form': form, 'title': f'編輯交易 - {tx.symbol}', 'type': 'stock'})

@login_required
def edit_general_asset(request, id):
    asset = get_object_or_404(GeneralAsset, id=id, user=request.user)
    if request.method == 'POST':
        form = GeneralAssetForm(request.POST, instance=asset)
        if form.is_valid():
            form.save()
            return redirect('dashboard')
    else:
        form = GeneralAssetForm(instance=asset)
    return render(request, 'edit_record.html', {'form': form, 'title': f'編輯資產 - {asset.name}', 'type': 'asset'})

@login_required
def edit_liability(request, id):
    liability = get_object_or_404(Liability, id=id, user=request.user)
    if request.method == 'POST':
        form = LiabilityForm(request.POST, instance=liability)
        if form.is_valid():
            form.save()
            return redirect('dashboard')
    else:
        form = LiabilityForm(instance=liability)
    return render(request, 'edit_record.html', {'form': form, 'title': f'編輯負債 - {liability.name}', 'type': 'liability'})


# === 刪除功能 (Delete) ===
@login_required
def delete_transaction(request, id):
    tx = get_object_or_404(Transaction, id=id, user=request.user)
    tx.delete()
    return redirect('dashboard')

@login_required
def delete_general_asset(request, id):
    asset = get_object_or_404(GeneralAsset, id=id, user=request.user)
    asset.delete()
    return redirect('dashboard')

@login_required
def delete_liability(request, id):
    liability = get_object_or_404(Liability, id=id, user=request.user)
    liability.delete()
    return redirect('dashboard')


# === 修改財富目標 ===
@login_required
def update_wealth_goal(request):
    if request.method == 'POST':
        new_goal = request.POST.get('wealth_goal')
        if new_goal:
            clean_goal = new_goal.replace(',', '')
            profile, created = Profile.objects.get_or_create(user=request.user)
            profile.wealth_goal = clean_goal
            profile.save()
    return redirect('dashboard')


# === API: 自動抓價 (VIP 專屬) ===
@login_required
@vip_required # ✨ 這裡加上了 VIP 鎖，沒付錢不能用！
def get_stock_price_api(request):
    symbol = request.GET.get('symbol')
    date_str = request.GET.get('date')
    
    if not symbol:
        return JsonResponse({'error': 'No symbol provided'}, status=400)
    
    price = get_smart_price(symbol, date=date_str)
    
    if price:
        return JsonResponse({'price': price})
    else:
        return JsonResponse({'error': 'Price not found'}, status=404)

# === API: 房產估價 ===
@login_required
def get_estate_price_api(request):
    location = request.GET.get('location')
    price = get_estate_avg_price(location)
    return JsonResponse({'price_per_ping': price})

# === API: 匯率查詢 (新增) ===
@login_required
def get_currency_rate_api(request):
    currency = request.GET.get('currency')
    rate = get_currency_rate(currency)
    return JsonResponse({'rate': rate})


# === 舊功能相容與註冊 ===
@login_required 
def add_transaction(request):
    return redirect('add_general_asset')

def signup(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            Profile.objects.get_or_create(user=user)
            login(request, user)
            return redirect('dashboard')
    else:
        form = UserCreationForm()
    return render(request, 'registration/signup.html', {'form': form})

# === 新增：記帳頁面 ===
@login_required
def add_record(request):
    # 檢查並初始化預設分類 (CWMoney 風格)
    if not Category.objects.exists():
        init_cwmoney_categories()

    if request.method == 'POST':
        form = RecordForm(request.user, request.POST)
        if form.is_valid():
            record = form.save(commit=False)
            record.user = request.user
            record.save() # 這裡會觸發 models.py 裡的 Signal，自動更新資產餘額
            return redirect('dashboard')
    else:
        form = RecordForm(request.user, initial={'date': timezone.now().date()})

    return render(request, 'add_record.html', {'form': form})

# === 輔助：初始化分類 (寫死在代碼裡，第一次執行會自動建立) ===
def init_cwmoney_categories():
    expenses = [
        ('食品酒水', 'fas fa-utensils'), ('居家物業', 'fas fa-home'), 
        ('行車交通', 'fas fa-car'), ('交流通訊', 'fas fa-mobile-alt'),
        ('休閒娛樂', 'fas fa-umbrella-beach'), ('進修學習', 'fas fa-book'),
        ('人情往來', 'fas fa-gift'), ('醫療保健', 'fas fa-medkit'),
        ('金融保險', 'fas fa-university'), ('其他雜項', 'fas fa-list')
    ]
    incomes = [
        ('薪資收入', 'fas fa-briefcase'), ('投資收入', 'fas fa-chart-line'), 
        ('兼職收入', 'fas fa-hand-holding-usd'), ('其他收入', 'fas fa-plus-circle')
    ]
    
    for name, icon in expenses:
        Category.objects.get_or_create(type='EXPENSE', name=name, defaults={'icon': icon})
    
    for name, icon in incomes:
        Category.objects.get_or_create(type='INCOME', name=name, defaults={'icon': icon})

# === 新增：資產歷程詳情頁 ===
@login_required
def asset_history_view(request):
    # 1. 抓取該用戶所有的歷史紀錄 (由新到舊排序)
    histories = list(AssetHistory.objects.filter(user=request.user).order_by('-date'))
    
    daily_changes = []
    
    # 2. 迴圈計算每一天與前一天的差額
    # 我們從第 0 筆 (最新) 跑到 倒數第 2 筆
    for i in range(len(histories) - 1):
        today_record = histories[i]
        yesterday_record = histories[i+1] # 下一筆就是前一天的紀錄
        
        diff_amount = today_record.total_assets - yesterday_record.total_assets
        
        # 避免除以 0 的錯誤
        if yesterday_record.total_assets > 0:
            diff_pct = (diff_amount / yesterday_record.total_assets) * 100
        else:
            diff_pct = 0
            
        daily_changes.append({
            'date': today_record.date,
            'amount': today_record.total_assets,
            'diff': diff_amount,
            'pct': round(diff_pct, 2)
        })
        
    # 處理最後一筆 (最舊的紀錄)，因為沒有前一天可以比較，diff 設為 0
    if histories:
        last_record = histories[-1]
        daily_changes.append({
            'date': last_record.date,
            'amount': last_record.total_assets,
            'diff': 0,
            'pct': 0
        })

    # 3. 計算頂部總結 (區間成長)
    total_growth = 0
    total_growth_pct = 0
    start_date = timezone.now().date()
    end_date = timezone.now().date()

    if len(histories) >= 2:
        latest = histories[0]
        oldest = histories[-1] # 這裡暫時用全部區間，您也可以改成只取最近30天
        
        total_growth = latest.total_assets - oldest.total_assets
        if oldest.total_assets > 0:
            total_growth_pct = (total_growth / oldest.total_assets) * 100
            
        start_date = oldest.date
        end_date = latest.date
    elif len(histories) == 1:
        start_date = histories[0].date
        end_date = histories[0].date

    context = {
        'daily_changes': daily_changes,
        'total_growth': total_growth,
        'total_growth_pct': round(total_growth_pct, 1),
        'start_date': start_date,
        'end_date': end_date,
    }
    
    return render(request, 'asset_history.html', context)
