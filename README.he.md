<div dir="rtl">

# AdGuard Home Plus

**עיצוב מודרני, עוזר AI, תיקון עצמי ותרגום מלא לעברית (RTL) עבור ממשק הניהול של AdGuard Home.**

[English](README.md) · [התקנה](#התקנה) · [יכולות](#יכולות) · [פיתוח](#פיתוח)

![לוח הבקרה](docs/screenshots/dashboard-he.png)

AdGuard Home Plus יושב כשכבת פרוקסי שקופה וקלת משקל לפני הממשק המובנה של AdGuard Home. אופן הסינון של AdGuard Home לא משתנה, ההתחברות נשארת זהה, ועדכונים אוטומטיים של AdGuard Home לא דורסים אותו.

## יכולות

- 🎨 **עיצוב מודרני**: מצב כהה ובהיר, גופן Heebo, סרגל עליון מזוגג, כרטיסים מעוגלים ואריחי סטטיסטיקה צבעוניים. מותאם גם לנייד.
- 🌐 **עברית או אנגלית**: תרגום מלא מימין לשמאל (RTL) של ממשק AdGuard Home, עם מעבר מהיר בלחיצה.
- 🤖 **עוזר AI**: אפשר לשאול *"למה האתר הזה לא נטען?"*, *"איזה מכשיר הכי פעיל היום?"* או *"יש משהו חשוד ברשת היום?"*. העוזר קורא נתונים חיים מ-AdGuard Home לפני שהוא עונה.
- 🩺 **אבחון ותיקון עצמי**: בודק זמינות AdGuard Home, פענוח DNS, עדכניות רשימות חסימה, מקום בדיסק וזיכרון, ומבצע תיקונים בטוחים.
- 🔍 **למה האתר חסום?**: בודק ישירות מול `/control/filtering/check_host`, מציג קטגוריה וסיבה מדויקת, ומאפשר התרה או חסימה בלחיצה.
- 📱 **מכשירים בבית**: רשימת מכשירים עם יצרן, ניתוק זמני בלחיצה ומצב שיעורים.
- 🛡️ **ציון אבטחה (0–100)**: בודק הגנה פעילה, DNSSEC, רשימות חסימה, הגבלת קצב ו-Upstream DNS מוצפן (DoH/DoT).
- 💾 **גיבוי אוטומטי**: גיבוי של `AdGuardHome.yaml` והגדרות AdGuard Plus ל-`/var/backups/adguard-plus`.
- ⌨️ **חיפוש מהיר (`Ctrl+K`)**: פתיחת כל כלי, בדיקת דומיין או שאלה ל-AI מתיבה אחת.
- ⏻ **תפריט הפעלה**: עדכון רשימות חסימה, הפעלה מחדש או עדכון AdGuard Home, ואתחול השרת.

| עוזר AI | בריאות השרת ותיקון עצמי | למה האתר חסום? |
|---|---|---|
| ![](docs/screenshots/ai-he.png) | ![](docs/screenshots/health-he.png) | ![](docs/screenshots/check-he.png) |

| מכשירים בבית | לוח בקרה (בהיר, אנגלית) | במובייל |
|---|---|---|
| ![](docs/screenshots/devices-he.png) | ![](docs/screenshots/dashboard-en-light.png) | ![](docs/screenshots/mobile-dashboard-he.png) |

## התקנה

דרישות: **AdGuard Home** על לינוקס עם systemd, `python3` (3.8+) ו-`curl`.

<div dir="ltr">

```bash
curl -fsSL https://raw.githubusercontent.com/dor2500/adguard-plus/main/install.sh | sudo bash
```

</div>

לאחר ההתקנה פותחים את `http://<כתובת-השרת>:8088/` ומתחברים עם פרטי AdGuard Home הרגילים.

## פיתוח

תיקיית `demo/` כוללת שרת דמו עצמאי ומחולל צילומי מסך:

<div dir="ltr">

```bash
python demo/demo_server.py
python demo/screenshots.py
```

</div>

## רישיון

MIT. פרויקט עצמאי, אינו קשור ל-AdGuard Software Limited.

</div>
