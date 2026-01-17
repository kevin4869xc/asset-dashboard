#!/usr/bin/env bash
# exit on error
set -o errexit

# 1. 安裝套件
pip install -r requirements.txt

# 2. 收集靜態檔案 (CSS/JS)
python manage.py collectstatic --no-input

# 3. 更新資料庫結構
python manage.py migrate