import yfinance as yf
from datetime import datetime, timedelta

def get_smart_price(symbol, date=None):
    """
    智慧抓價 (強力版)：
    1. 自動判斷上市(.TW) 或 上櫃(.TWO)。
    2. 優先使用 history (K線) 抓價，解決 info 抓不到債券 ETF 的問題。
    """
    try:
        symbol = symbol.upper().strip()
        
        # === 步驟 1: 處理代號後綴 ===
        # 判斷是否為台股格式：數字開頭 (如 00720B, 2330) 且沒有小數點
        targets_to_try = []
        
        if (symbol.isdigit() or (len(symbol) > 0 and symbol[0].isdigit())) and "." not in symbol:
            # 建立嘗試清單：先試上市 (.TW)，再試上櫃 (.TWO)
            targets_to_try = [f"{symbol}.TW", f"{symbol}.TWO"]
        else:
            # 美股或其他，直接查原代號
            targets_to_try = [symbol]

        # === 步驟 2: 指定日期查詢 (歷史價) ===
        if date:
            target_date_str = date if isinstance(date, str) else date.strftime('%Y-%m-%d')
            end_date = datetime.strptime(target_date_str, "%Y-%m-%d") + timedelta(days=1)
            start_date = end_date - timedelta(days=7) # 往前多抓幾天避開假日
            
            for target in targets_to_try:
                try:
                    ticker = yf.Ticker(target)
                    hist = ticker.history(start=start_date, end=end_date)
                    if not hist.empty:
                        return float(hist['Close'].iloc[-1])
                except:
                    continue # 失敗就換下一個 (.TWO)
            return 0.0

        # === 步驟 3: 無指定日期 (即時現價) ===
        # 這裡改寫邏輯：直接抓 history，因為比 info 穩定非常多
        for target in targets_to_try:
            try:
                ticker = yf.Ticker(target)
                
                # 直接抓最近 1 天的交易資料
                hist = ticker.history(period="1d")
                
                if not hist.empty:
                    # 成功抓到！回傳最後一筆收盤價
                    price = hist['Close'].iloc[-1]
                    return float(price)
                
                # 如果 history 沒資料 (極少見)，才嘗試用 info 補救
                data = ticker.info
                if data and 'regularMarketPrice' in data:
                    return float(data['regularMarketPrice'])
                    
            except Exception:
                continue # 換下一個 (.TWO) 試試看

    except Exception as e:
        print(f"Error fetching price for {symbol}: {e}")
    
    return 0.0


def get_estate_avg_price(location_code):
    """
    回傳該縣市的概略平均房價 (單位：萬/坪)
    """
    PRICE_MAP = {
        'TPE': 85.0,  # 台北市
        'NTP': 50.0,  # 新北市
        'TYN': 32.0,  # 桃園市
        'HSC': 45.0,  # 新竹
        'TXG': 35.0,  # 台中市
        'TNN': 30.0,  # 台南市
        'KHH': 32.0,  # 高雄市
        'OTH': 20.0,  # 其他
    }
    return PRICE_MAP.get(location_code, 0)


def get_currency_rate(currency_code):
    """
    輸入幣別代號 (如 USD)，回傳對台幣的匯率
    """
    if not currency_code or currency_code == 'TWD':
        return 1.0
    
    try:
        symbol = f"{currency_code}TWD=X"
        ticker = yf.Ticker(symbol)
        
        # 匯率優先用 info 抓 (比較即時)，失敗才用 history
        price = None
        if ticker.info:
            if 'currentPrice' in ticker.info:
                price = ticker.info['currentPrice']
            elif 'bid' in ticker.info:
                price = ticker.info['bid']
        
        if not price:
            hist = ticker.history(period="1d")
            if not hist.empty:
                price = hist['Close'].iloc[-1]
                
        if price:
            return float(price)
            
    except Exception as e:
        print(f"匯率抓取失敗 {currency_code}: {e}")
        
    return 1.0
