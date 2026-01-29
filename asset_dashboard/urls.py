# C:\Users\kevin\asset_dashboard\asset_dashboard\urls.py

from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),
    # 關鍵：把所有功能轉發給 portfolio 資料夾裡的 urls.py
    path('', include('portfolio.urls')), 
]
