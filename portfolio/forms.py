from django import forms
from .models import Transaction, GeneralAsset, Liability
from .models import Transaction, GeneralAsset, Liability, Record, Category # 新增 Record, Category

# === 1. 股票交易表單 (Transaction - 記交易用) ===
class TransactionForm(forms.ModelForm):
    class Meta:
        model = Transaction
        # ✨ 完整欄位：包含市場、匯率、以及新增的備註(note) ✨
        fields = ['market', 'symbol', 'action', 'date', 'quantity', 'price', 'fees', 'exchange_rate', 'note']
        widgets = {
            # 市場選擇：使用 Radio 按鈕，並綁定 JS 切換事件
            'market': forms.RadioSelect(attrs={'class': 'btn-check', 'onchange': 'toggleStockMarket(this)'}), 
            
            'symbol': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '例如：2330 或 AAPL'}),
            'action': forms.Select(attrs={'class': 'form-select'}),
            'date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control'}),
            'price': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '自動抓取收盤價'}),
            'fees': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '選填'}),
            'exchange_rate': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            
            # 新增備註欄位的外觀
            'note': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '例如：國泰證券、家人帳戶'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 設定預設選項與數值
        self.fields['market'].choices = [('TW', '台股 (TWD)'), ('US', '美股 (USD)')]
        self.fields['market'].initial = 'TW'
        self.fields['exchange_rate'].initial = 1.0


# === 2. 股票庫存表單 (Stock Position - 記庫存用，手動定義欄位) ===
class StockPositionForm(forms.Form):
    # 市場選擇
    market = forms.ChoiceField(
        choices=[('TW', '台股 (TWD)'), ('US', '美股 (USD)')],
        widget=forms.RadioSelect(attrs={'class': 'btn-check', 'onchange': 'toggleStockMarket(this)'}),
        initial='TW',
        label="市場"
    )
    
    symbol = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '例如：2330 或 AAPL'}),
        label="股票代號"
    )
    
    # ✨ 新增：帳戶/備註欄位 ✨
    note = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '例如：國泰、元大'}),
        label="帳戶備註"
    )
    
    quantity = forms.DecimalField(
        widget=forms.NumberInput(attrs={'class': 'form-control'}),
        label="持有股數"
    )
    
    # 兩種成本輸入模式 (單價 vs 總價)
    avg_price = forms.DecimalField(
        required=False, 
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '每股單價 (原幣)'}),
        label="平均單價"
    )
    
    total_cost = forms.DecimalField(
        required=False, 
        widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '總成本 (原幣)'}),
        label="總成本"
    )
    
    exchange_rate = forms.DecimalField(
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
        initial=1.0,
        label="匯率 (對台幣)"
    )


# === 3. 一般資產表單 (General Asset - 含多幣別與房產) ===
class GeneralAssetForm(forms.ModelForm):
    class Meta:
        model = GeneralAsset
        fields = ['asset_type', 'name', 'currency', 'original_amount', 'location', 'area', 'cost', 'price_per_ping', 'amount']
        widgets = {
            'asset_type': forms.Select(attrs={'class': 'form-select', 'onchange': 'toggleAssetType()'}),
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '例如：美金定存'}),
            
            # 幣別與原幣金額
            'currency': forms.Select(attrs={'class': 'form-select', 'onchange': 'fetchExchangeRate()'}),
            'original_amount': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '請輸入原幣金額'}),
            
            # 房產相關
            'location': forms.Select(attrs={'class': 'form-select'}),
            'area': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '權狀坪數'}),
            'cost': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '當初買入總價 (萬元)'}),
            'price_per_ping': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '系統自動帶入'}),
            
            # 最終台幣市值 (唯讀，由 JS 計算填入)
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'readonly': 'readonly', 'placeholder': '自動計算台幣總值'}),
        }


# === 4. 負債表單 (Liability) ===
class LiabilityForm(forms.ModelForm):
    class Meta:
        model = Liability
        fields = ['name', 'amount', 'interest_rate']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '例如：房貸、車貸'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control'}),
            'interest_rate': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
        }
# === 5. 記帳表單 (新增) ===
class RecordForm(forms.ModelForm):
    class Meta:
        model = Record
        fields = ['record_type', 'date', 'amount', 'category', 'sub_category', 'out_asset', 'in_asset', 'note']
        widgets = {
            'date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'amount': forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '金額'}),
            'category': forms.Select(attrs={'class': 'form-select'}),
            'sub_category': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '子分類 (例如: 早餐)'}),
            'note': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '備註說明'}),
            'out_asset': forms.Select(attrs={'class': 'form-select'}),
            'in_asset': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 只顯示該用戶的資產 (過濾掉股票或負債，只留現金/銀行/其他)
        # 通常記帳是針對 CASH, BOND(少見), OTHER, ESTATE(少見)
        # 這裡我們寬鬆一點，除了股票以外的 GeneralAsset 都可以選
        user_assets = GeneralAsset.objects.filter(user=user)
        self.fields['out_asset'].queryset = user_assets
        self.fields['in_asset'].queryset = user_assets
        
        # 分類選單
        self.fields['category'].queryset = Category.objects.all()
