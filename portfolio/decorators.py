from django.shortcuts import redirect
from django.contrib import messages
from functools import wraps
from django.utils import timezone

def vip_required(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        # 1. 檢查是否有 Subscription (防呆)
        if not hasattr(request.user, 'subscription'):
            return view_func(request, *args, **kwargs)
            
        # 2. 檢查是否有效
        sub = request.user.subscription
        if sub.is_valid():
            # 是 VIP 且未過期 -> 放行
            return view_func(request, *args, **kwargs)
        else:
            # 不是 VIP -> 擋下來，回傳錯誤訊息 (如果是 API 則回傳 JSON)
            if request.path.startswith('/api/'):
                from django.http import JsonResponse
                return JsonResponse({'error': '此為 VIP 專屬功能，請升級方案！'}, status=403)
            else:
                messages.warning(request, "🔒 這是 PRO 會員專屬功能，請升級方案解鎖！")
                return redirect('dashboard') 
            
    return _wrapped_view
