from django.shortcuts import render, redirect
from django.http import JsonResponse
from .models import Transaction, StockQuote, AssetHistory # 記得引入 AssetHistory
import yfinance as yf
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login

# === 智慧抓價函式 ===
def get_smart_price(symbol):
    target_symbol = symbol.upper()
    yahoo_symbol = f"{target_symbol}.TW" if target_symbol.isdigit() else target_symbol
    
    # 檢查資料庫
    quote = StockQuote.objects.filter(symbol=target_symbol).first()
    
    now = timezone.now()
    is_stale = False
    
    if quote:
        time_diff = (now - quote.updated_at).total_seconds()
        if time_diff > 1800: # 30分鐘過期
            is_stale = True
    else:
        is_stale = True

    # 如果資料很新鮮，直接回傳
    if quote and not is_stale:
        return float(quote.price)

    # 否則去 Yahoo 抓
    try:
        stock = yf.Ticker(yahoo_symbol)
        hist = stock.history(period="1d")
        
        if not hist.empty:
            new_price = hist['Close'].iloc[-1]
            StockQuote.objects.update_or_create(
                symbol=target_symbol,
                defaults={'price': new_price}
            )
            return float(new_price)
            
    except Exception as e:
        print(f"Error fetching {symbol}: {e}")
        
    if quote:
        return float(quote.price)
        
    return 0.0

# === 1. 新增交易 ===
@login_required 
def add_transaction(request):
    if request.method == 'POST':
        Transaction.objects.create(
            user=request.user,
            symbol=request.POST.get('symbol'),
            market=request.POST.get('market'),
            action=request.POST.get('action'),
            date=request.POST.get('date'),
            quantity=request.POST.get('quantity'),
            price=request.POST.get('price'),
            exchange_rate=request.POST.get('exchange_rate'),
            fees=request.POST.get('fees', 0),
        )
        return redirect('dashboard') 

    return render(request, 'add_transaction.html')

# === 2. API ===
@login_required
def get_stock_price(request):
    symbol = request.GET.get('symbol')
    date_str = request.GET.get('date')
    
    response_data = {'price': 0, 'rate': 32.0, 'error': ''}

    try:
        target_symbol = symbol.upper()
        if target_symbol.isdigit():
            target_symbol = f"{target_symbol}.TW"
            
        stock = yf.Ticker(target_symbol)
        history = stock.history(start=date_str, period="5d")
        
        if not history.empty:
            response_data['price'] = round(history['Close'].iloc[0], 2)
        else:
            response_data['error'] = "找不到股價"

        if ".TW" not in target_symbol:
            forex = yf.Ticker("TWD=X")
            fx_hist = forex.history(period="1d")
            if not fx_hist.empty:
                response_data['rate'] = round(fx_hist['Close'].iloc[-1], 2)
        else:
            response_data['rate'] = 1.0

    except Exception as e:
        response_data['error'] = str(e)

    return JsonResponse(response_data)

# === 3. Dashboard (戰情室) ===
@login_required
def dashboard(request):
    # 只抓目前使用者的股票
    symbols = Transaction.objects.filter(user=request.user).values_list('symbol', flat=True).distinct()
    
    portfolio = []
    total_net_worth = 0
    total_invested = 0
    
    # 預先抓匯率
    usd_rate = get_smart_price("TWD=X")
    if usd_rate == 0: usd_rate = 32.0
    
    for symbol in symbols:
        txs = Transaction.objects.filter(user=request.user, symbol=symbol).order_by('date')
        
        qty_held = 0
        cost_basis = 0
        
        for t in txs:
            if t.action == 'BUY':
                qty_held += t.quantity
                cost_basis += (t.quantity * t.price) + t.fees
            elif t.action == 'SELL':
                if qty_held > 0:
                    avg_cost = cost_basis / qty_held
                    cost_basis -= avg_cost * t.quantity
                    qty_held -= t.quantity
        
        if qty_held <= 0:
            continue

        current_price = get_smart_price(symbol)
            
        exchange_rate = 1.0
        ticker_name = symbol.upper()
        if not ticker_name.isdigit() and ".TW" not in ticker_name:
             exchange_rate = usd_rate

        market_value_twd = float(qty_held) * float(current_price) * float(exchange_rate)
        total_cost_twd = float(cost_basis) * float(exchange_rate)
        
        unrealized_pl = market_value_twd - total_cost_twd
        pl_percentage = (unrealized_pl / total_cost_twd * 100) if total_cost_twd > 0 else 0

        portfolio.append({
            'symbol': symbol,
            'quantity': round(qty_held, 2),
            'current_price': round(current_price, 2),
            'market_value_twd': round(market_value_twd, 0),
            'unrealized_pl': round(unrealized_pl, 0),
            'pl_percentage': round(pl_percentage, 2),
            'type': 'TW' if '.TW' in ticker_name or ticker_name.isdigit() else 'US'
        })
        
        total_net_worth += market_value_twd
        total_invested += total_cost_twd

    # === 自動記錄歷史資產 (縮排要跟上面的 for 對齊，不能在 for 裡面) ===
    today = timezone.now().date()
    if total_net_worth > 0:
        AssetHistory.objects.update_or_create(
            user=request.user,
            date=today,
            defaults={'total_assets': total_net_worth}
        )

    # === 準備畫圖資料 ===
    histories = AssetHistory.objects.filter(user=request.user).order_by('date')
    history_dates = [h.date.strftime('%Y-%m-%d') for h in histories]
    history_values = [float(h.total_assets) for h in histories]

    # 算總報酬
    total_pl = total_net_worth - total_invested
    total_pl_percentage = (total_pl / total_invested * 100) if total_invested > 0 else 0

    context = {
        'portfolio': portfolio,
        'total_net_worth': round(total_net_worth, 0),
        'total_pl': round(total_pl, 0),
        'total_pl_percentage': round(total_pl_percentage, 2),
        'history_dates': history_dates,
        'history_values': history_values,
    }
    return render(request, 'dashboard.html', context)

# === 4. 會員註冊 ===
def signup(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            # 註冊成功後直接幫他登入
            login(request, user)
            return redirect('dashboard')
    else:
        form = UserCreationForm()
    
    return render(request, 'registration/signup.html', {'form': form})
