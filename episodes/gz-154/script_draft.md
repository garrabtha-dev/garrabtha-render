# GZ-154 — السكريبت المنطوق

> **الملف ده متولّد، مش مكتوب بإيد. أي تعديل فيه بيتمسح وأي اختلاف فيه بيفشل البناء.**
>
> المصدر: `episodes/gz-154/narration.json` (السطور + facts)، و`listings.json` (الأسعار)، و`cards.json` (شرائح البيان)، و`notes.md` (الملاحظات اللي مفيهاش أرقام).
>
> الأرقام مش مكتوبة في السطور: كل سعر أو وات أو موديل مرجع لحقل، وبيتوسع بالكلمة اللي الناطق بيقولها عبر `tools/arabic_numbers.py`. عشان كده السطر والرقم مش ممكن يختلفوا.
>
> للتحديث: `python3 tools/gen_script.py --episode gz-154`

وقت القراءة: 2026-12-13T17:16:00+02:00

الطابع على الشرائح: الأسعار يوم 13 ديسمبر 2026 — لحظة قراءة، وبتتغير

## الأسعار

| المتجر | السعر | اللي على الصفحة | ملاحظة | الرابط |
|---|---|---|---|---|
| Jumia | 3799 | كان 6000 | بلندر نينجا محمول، وAdd to cart موجود، والصفحة بتقول وحدتين فاضلين. | https://www.jumia.com.eg/ninja-bc151smbk-blast-portable-blender-cordless-18oz.-vessel-personal-blender-for-shakes-smoothies-bpa-free-leakproof-lid-sip-spout-usb-c-rechargeable-dishwasher-safe-parts-black-134135937.html |
| Jumia | 999 |  | بلندر 2.5 لتر، وAdd to cart موجود، والصفحة بتقول 5 units left. | https://www.jumia.com.eg/hotel-style-german-blender-2.5-liters-crushes-ice-4500-watts-15-speeds-with-control-function-jar-one-year-warranty-from-silver-crescent-generic-mpg3924964.html |

## السكريبت

| # | اللي بيتقال | الشريحة | ملاحظة |
|---|---|---|---|
| 00 | بلندر محمول صغير، وبلندر كبير للكيتشن. | product |  |
| 01 | واحد بتشيله معاك، والتاني بيقعد على الطاولة. | product |  |
| 02 | المحمول سعره تلات آلاف وسبعمية وتسعة وتسعين جنيه، وكان ست آلاف. | ninja |  |
| 03 | الكبير سعره تسعمية وتسعة وتسعين جنيه. | hotel |  |
| 04 | الفرق بينهم ألفين وتمنمية جنيه، وده حسابي أنا من السعرين. | product |  |
| 05 | الأسعار دي وقت بناء الفيديو، والفرق هنا في الحجم والاستخدام. | product |  |

