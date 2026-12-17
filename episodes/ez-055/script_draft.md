# EZ-055 — السكريبت المنطوق

> **الملف ده متولّد، مش مكتوب بإيد. أي تعديل فيه بيتمسح وأي اختلاف فيه بيفشل البناء.**
>
> المصدر: `episodes/ez-055/narration.json` (السطور + facts)، و`listings.json` (الأسعار)، و`cards.json` (شرائح البيان)، و`notes.md` (الملاحظات اللي مفيهاش أرقام).
>
> الأرقام مش مكتوبة في السطور: كل سعر أو وات أو موديل مرجع لحقل، وبيتوسع بالكلمة اللي الناطق بيقولها عبر `tools/arabic_numbers.py`. عشان كده السطر والرقم مش ممكن يختلفوا.
>
> للتحديث: `python3 tools/gen_script.py --episode ez-055`

وقت القراءة: 2026-12-17T11:01:00+02:00

الطابع على الشرائح: الأسعار يوم 17 ديسمبر 2026 — لحظة قراءة، وبتتغير

## الأسعار

| المتجر | السعر | اللي على الصفحة | ملاحظة | الرابط |
|---|---|---|---|---|
| Jumia | 15900 | كان 16299 | الصفحة كاتبة EGP 15,900.00 وكان 16,299.00، خصم 2%، 1 units left، Add to cart. | https://www.jumia.com.eg/apple-watch-se-2nd-gen-gps-44mm-smartwatch-with-midnight-aluminum-case-with-ink-sport-loop-one-size.-fitness-and-sleep-trackers-crash-detection-heart-rate-monitor-carbon-neutral-135255769.html |
| Jumia | 22222 |  | الصفحة كاتبة EGP 22,222.00 من غير سعر قديم، 1 units left، من غير تقييمات، Add to cart. | https://www.jumia.com.eg/huawei-watch-gt-7-pro-46mm-smart-watch-battery-up-to-21-daysblack-titanium-alloy-case-and-nano-tech-ceramic-bezel-ecg-heart-rate-monitoring-golf-skiing-cycling-135354216.html |

## السكريبت

| # | اللي بيتقال | الشريحة | ملاحظة |
|---|---|---|---|
| 00 | الفرق ست آلاف وتلاتمية واتنين وعشرين جنيه بين ساعتين، والفئة مختلفة. | product |  |
| 01 | ساعتين ذكية على جوميا، واحدة اقتصادية والتانية رائدة. | product |  |
| 02 | أبل واتش بـخمستاشر ألف وتسعمية جنيه، وبتشتغل مع آيفون بس. | apple |  |
| 03 | هواوي واتش بـاتنين وعشرين ألف وميتين واتنين وعشرين جنيه، وبطاريتها أطول. | huawei |  |
| 04 | الأرخص بتشتغل مع آيفون بس، والأغلى بطاريتها أطول. | product |  |
| 05 | الأسعار دي وقت بناء الفيديو، ومفيش حكم على أي ساعة من غير ما تلبسها. | product |  |

