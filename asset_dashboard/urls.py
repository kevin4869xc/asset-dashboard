from django.contrib import admin
from django.urls import path, include # <--- 記得加入 include
from portfolio import views 

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # 讓 Django 幫我們處理登入登出
    path('accounts/', include('django.contrib.auth.urls')), 
    path('signup/', views.signup, name='signup'),
    path('add/', views.add_transaction, name='add_transaction'),
    path('api/get_price/', views.get_stock_price, name='get_price'),
    path('', views.dashboard, name='dashboard'), 
]
