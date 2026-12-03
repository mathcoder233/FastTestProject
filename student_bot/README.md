# 🎓 O‘quvchilarni ro‘yxatdan o‘tkazish Telegram boti

1–6-sinf o‘quvchilarini ro‘yxatdan o‘tkazish uchun **Aiogram 3** + **PostgreSQL** asosidagi bot.
Render'da **Background Worker** sifatida **polling** orqali ishlaydi.

## Imkoniyatlar

- Barcha menyular **inline tugmalar** orqali (faqat telefon ulashish — `request_contact` tugmasi).
- Majburiy kanal a'zoligi (`getChatMember`), a'zolik saqlashdan oldin yana tekshiriladi.
- Bosqichlar: F.I.Sh. → telefon (faqat o‘zining kontakti) → sinf → tuman/shahar → maktab → yo‘nalish → tasdiqlash.
- Viloyat avtomatik: **Farg‘ona viloyati**.
- Har bosqichda «Orqaga» va «Bosh menyu», tasdiqlashda «Tahrirlash» (alohida maydonni o‘zgartirish).
- Bitta Telegram ID — bitta yozuv; qayta kirsa, ma'lumotlarni **yangilash** mumkin.
- Ro‘yxatdan o‘tishga aloqasi yo‘q xabarlarga (salom, savol va h.k.) **javob bermaydi**.
- `/export` — parol bilan himoyalangan professional Excel fayl (faqat administrator).
- `/admin` — statistika va hududlar ro‘yxatini boshqarish (qo‘shish/o‘chirish).

## Loyiha tuzilmasi

```
bot.py                  # kirish nuqtasi (polling)
config.py               # Environment Variables, doimiy ma'lumotlar
database.py             # engine, sessiyalar, so‘rovlar, avtomatik jadval yaratish
models.py               # students, districts jadvallari
keyboards.py            # barcha inline klaviaturalar
states.py               # FSM holatlari
middlewares.py          # takroriy bosishdan himoya
utils.py                # yordamchi funksiyalar
handlers/
  start.py              # /start, bosh menyu, yordam, mening ma'lumotlarim
  registration.py       # ro‘yxatdan o‘tish jarayoni
  admin.py              # admin panel (statistika, hududlar)
  export.py             # parol bilan Excel eksport
services/
  membership.py         # kanal a'zoligini tekshirish
  excel.py              # Excel fayl yaratish
  validators.py         # kiritilgan ma'lumotlarni tekshirish
requirements.txt  render.yaml  .env.example  .gitignore  .python-version
```

## Environment Variables

| O‘zgaruvchi | Tavsif |
|---|---|
| `BOT_TOKEN` | @BotFather bergan token |
| `DATABASE_URL` | PostgreSQL manzili (Render'da — **Internal Database URL**) |
| `ADMIN_IDS` | Administratorlar Telegram ID'si, vergul bilan: `123456789,987654321` |
| `EXPORT_PASSWORD` | `/export` uchun maxfiy parol |
| `REQUIRED_CHANNELS` | Majburiy kanallar: `@kanal1,@kanal2` (bo‘sh bo‘lsa — a'zolik talab qilinmaydi) |
| `DATABASE_SSL` | Ixtiyoriy. `true` bo‘lsa, SSL majburan yoqiladi (lokaldan Render External URL'iga ulanganda) |

`postgres://` va `postgresql://` ko‘rinishidagi URL avtomatik `postgresql+asyncpg://` ga o‘tkaziladi.

---

## 1-qadam. Bot va kerakli ma'lumotlarni tayyorlash

1. Telegram'da **@BotFather** → `/newbot` → bot nomi va username → **token**ni saqlang.
2. O‘z Telegram ID'ngizni bilish uchun **@userinfobot** ga `/start` yuboring → `ADMIN_IDS` uchun.
3. Majburiy a'zolik kanallari:
   - Kanallar **ochiq** bo‘lishi va `@username`ga ega bo‘lishi kerak.
   - Botni har bir kanalga **administrator** qilib qo‘shing (kamida «a'zolarni ko‘rish» huquqi bilan).
     Aks holda bot a'zolikni tekshira olmaydi va foydalanuvchilar o‘ta olmaydi.

## 2-qadam. Lokal kompyuterda ishga tushirish

Python **3.11+** va PostgreSQL kerak.

```bash
# 1) Loyiha papkasiga kiring
cd student_bot

# 2) Virtual muhit
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 3) Kutubxonalar
pip install -r requirements.txt

# 4) Lokal PostgreSQL (Docker bilan eng oson yo‘li)
docker run --name studentbot-db -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=students_db -p 5432:5432 -d postgres:16

# 5) Sozlamalar
cp .env.example .env               # Windows: copy .env.example .env
# .env faylini oching va BOT_TOKEN, ADMIN_IDS, EXPORT_PASSWORD, REQUIRED_CHANNELS ni to‘ldiring
# DATABASE_URL=postgresql://postgres:postgres@localhost:5432/students_db

# 6) Ishga tushirish
python bot.py
```

Botga `/start` yuboring. Jadvallar birinchi ishga tushirishda **avtomatik** yaratiladi,
19 ta hudud ham avtomatik qo‘shiladi.

## 3-qadam. GitHub'ga yuklash

```bash
git init
git add .
git commit -m "Student registration bot"
git branch -M main
git remote add origin https://github.com/<foydalanuvchi>/<repozitoriy>.git
git push -u origin main
```

> ⚠️ `.env` faylini yuklamang — u `.gitignore` ichida, lekin `git status` bilan tekshirib oling.
> Repozitoriyni **private** qilib yaratish tavsiya etiladi.

## 4-qadam. Render'ga deploy qilish

### A usul — Blueprint (tavsiya etiladi, PostgreSQL avtomatik ulanadi)

1. [dashboard.render.com](https://dashboard.render.com) → **New → Blueprint**.
2. GitHub repozitoriyingizni ulang va tanlang. Render `render.yaml` faylini o‘zi topadi.
3. Render quyidagilarni so‘raydi — qiymatlarni kiriting:
   `BOT_TOKEN`, `ADMIN_IDS`, `EXPORT_PASSWORD`, `REQUIRED_CHANNELS`.
   `DATABASE_URL` so‘ralmaydi: u bazadan **Internal Database URL** sifatida avtomatik olinadi.
4. **Apply** tugmasini bosing. Baza yaratiladi, so‘ng worker build qilinib ishga tushadi.
5. Worker → **Logs** bo‘limida `Bot ishga tushdi: @...` yozuvini kuting.

### B usul — qo‘lda

1. **New → PostgreSQL** → nom bering, region tanlang (masalan, Frankfurt) → yarating.
   Baza sahifasidan **Internal Database URL**ni nusxalang.
2. **New → Background Worker** → GitHub repozitoriyni ulang va **bazaning regioni bilan bir xil** region tanlang:
   - Language: `Python 3`
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `python bot.py`
3. **Environment** bo‘limida qo‘shing: `BOT_TOKEN`, `DATABASE_URL` (Internal URL),
   `ADMIN_IDS`, `EXPORT_PASSWORD`, `REQUIRED_CHANNELS`, `PYTHON_VERSION=3.11.9`.
4. **Create Background Worker**. Keyingi har `git push` avtomatik qayta deploy qiladi.

### Narx va cheklovlar (Render)

- Background Worker uchun **bepul reja yo‘q** — pullik instance (`starter`) kerak.
- Bepul PostgreSQL **yaratilgandan 30 kun o‘tgach muddati tugaydi** va zaxira nusxa (backup) qo‘llab-quvvatlanmaydi.
  Haqiqiy foydalanish uchun pullik bazadan foydalaning (`render.yaml`dagi `plan: basic-256mb`).
- Narxlar o‘zgarib turadi — joriy narxlarni [render.com/pricing](https://render.com/pricing) sahifasida tekshiring.
- Internal Database URL faqat **bir xil regiondagi** servislar uchun ishlaydi.

## Administrator uchun

| Buyruq | Vazifasi |
|---|---|
| `/admin` | Admin panel: statistika, hududlarni qo‘shish/o‘chirish, eksport |
| `/export` | Parol so‘raydi → to‘g‘ri bo‘lsa Excel faylni yuboradi |

- Parol xabari yuborilgach chatdan avtomatik o‘chiriladi va loglarga yozilmaydi.
- 3 marta noto‘g‘ri parol kiritilsa, eksport 5 daqiqaga bloklanadi.
- Excel: qalin sarlavhalar, mos ustun kengliklari, avtomatik filtr, muzlatilgan 1-qator,
  sana `DD.MM.YYYY HH:MM` (Toshkent vaqti), telefon raqam matn formatida.

## Xavfsizlik

- Token, DB URL, parol — faqat Environment Variables'da, kodda yo‘q.
- SQL — faqat SQLAlchemy parametrlashtirilgan so‘rovlari (SQL injection himoyasi).
- Foydalanuvchi faqat o‘z ma'lumotini ko‘radi (hamma so‘rovlar `telegram_id` bo‘yicha).
- Telefon: `contact.user_id` Telegram ID bilan teng bo‘lishi shart.
- Excel'da formula in'ektsiyasidan himoya (matnlar doim matn sifatida yoziladi).
- Takroriy bosishdan himoya: tezkor bosishni cheklovchi middleware, holatga bog‘langan tugmalar
  va saqlash vaqtidagi blokirovka.
- Xatoliklarda SQL parametrlari (foydalanuvchi ma'lumotlari) logga tushmaydi.

## Muhim eslatmalar

- **Faqat bitta nusxa** ishga tushiring: bir xil token bilan ikkita polling jarayoni `Conflict` xatosini beradi.
  Lokal botni to‘xtatib, keyin Render'da ishga tushiring.
- FSM holati xotirada saqlanadi: bot qayta ishga tushsa, jarayonning o‘rtasidagi foydalanuvchilar
  `/start` orqali qaytadan boshlaydi (eski tugmalar «eskirgan» deb javob beradi).
  Tayyor ro‘yxatlar bazada saqlanadi va yo‘qolmaydi.
- Hududlar ro‘yxatini `config.py` dagi `DEFAULT_DISTRICTS` faqat **birinchi ishga tushirishda** bazaga yozadi;
  keyingi o‘zgarishlar `/admin → Hududlar` orqali qilinadi.

## Muammolarni hal qilish

| Muammo | Yechim |
|---|---|
| `... environment variable ko‘rsatilmagan` | Tegishli o‘zgaruvchini `.env` yoki Render Environment'ga qo‘shing |
| Foydalanuvchilar a'zolikdan o‘ta olmayapti | Bot kanalda administrator ekanini va `REQUIRED_CHANNELS` to‘g‘riligini tekshiring (logda `A'zolikni tekshirib bo‘lmadi` chiqadi) |
| `TelegramConflictError` | Bir vaqtda ikkita bot nusxasi ishlayapti — bittasini to‘xtating |
| Render'da bazaga ulanmayapti | Internal URL ishlatilayotganini va worker/baza regioni bir xil ekanini tekshiring |
| Lokaldan Render bazasiga ulanish | External URL kerak (`ipAllowList` ni ochish va `DATABASE_SSL=true` qo‘yish lozim) |
