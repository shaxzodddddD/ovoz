# VOICE - Render uchun wrapper
# Render avtomatik 'gunicorn app:app' deb ishga tushiradi
# Bizning asosiy faylimiz main.py bo'lgani uchun, bu fayl uni import qiladi
from main import app

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
