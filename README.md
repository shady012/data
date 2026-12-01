# موقع منشورات صفحاتي (Facebook Graph API)

خادم Flask يقرأ منشورات الصفحات التي تديرها عبر Graph API الرسمي، وواجهة عربية RTL تعرضها.
لا كشط ولا خطر حظر، والرمز يبقى في الخادم ولا يصل للمتصفح.

## 1) التشغيل المحلي

```bash
python -m venv venv
source venv/bin/activate          # ويندوز: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # ثم ضع الرمز داخل .env
python app.py
```

افتح http://localhost:5000
(في Codespaces: ستظهر نافذة "Open in Browser" للمنفذ 5000.)

## 2) الحصول على الرمز FB_USER_TOKEN

1. في developers.facebook.com أنشئ تطبيقاً (Business) وانسخ **App ID** و **App Secret** من Settings ثم Basic.
2. افتح **Graph API Explorer**، اختر تطبيقك، وأضف الصلاحيات:
   `pages_show_list` و `pages_read_engagement` و `pages_read_user_engagement`
   ثم اضغط **Generate Access Token** ووافق على اختيار صفحاتك.
3. حوّل الرمز القصير إلى طويل الأمد (افتح الرابط في المتصفح بعد استبدال القيم):

```
https://graph.facebook.com/v25.0/oauth/access_token?grant_type=fb_exchange_token&client_id=APP_ID&client_secret=APP_SECRET&fb_exchange_token=SHORT_TOKEN
```

4. انسخ قيمة `access_token` من النتيجة إلى `FB_USER_TOKEN` في `.env`.

الخادم يستدعي `me/accounts` بهذا الرمز ليحصل وحده على رموز صفحاتك.

## 3) النشر

```bash
gunicorn app:app --bind 0.0.0.0:$PORT
```

على Render أو Railway: أضف المتغيرات (`FB_USER_TOKEN` وغيرها) من لوحة الإعدادات، ولا ترفع ملف `.env` إلى GitHub.

## مشاكل شائعة

- **انتهت صلاحية الرمز (code 190):** أعد الخطوتين 2 و 3.
- **صلاحيات ناقصة:** تأكد أنك اخترت صفحاتك وقت التفويض، وأنك مدير لها.
- **قائمة الصفحات فارغة:** الحساب الذي ولّد الرمز ليس مديراً للصفحة، أو لم تختر الصفحة وقت الموافقة.
- **تطبيق في وضع التطوير:** يعمل مع حسابك كمدير للتطبيق. فتحه لغيرك قد يتطلب مراجعة ميتا (App Review).
