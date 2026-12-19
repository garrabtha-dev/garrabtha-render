# EZ-073 — السكريبت المنطوق

> **الملف ده متولّد، مش مكتوب بإيد. أي تعديل فيه بيتمسح وأي اختلاف فيه بيفشل البناء.**
>
> المصدر: `episodes/ez-073/narration.json` (السطور + facts)، و`listings.json` (الأسعار)، و`cards.json` (شرائح البيان)، و`notes.md` (الملاحظات اللي مفيهاش أرقام).
>
> الأرقام مش مكتوبة في السطور: كل سعر أو وات أو موديل مرجع لحقل، وبيتوسع بالكلمة اللي الناطق بيقولها عبر `tools/arabic_numbers.py`. عشان كده السطر والرقم مش ممكن يختلفوا.
>
> للتحديث: `python3 tools/gen_script.py --episode ez-073`

وقت القراءة: 2026-12-19T11:10:00+02:00

الطابع على الشرائح: الأسعار يوم 19 ديسمبر 2026 الساعة 11:10 القاهرة — لحظة قراءة، وبتتغير

## الأسعار

| المتجر | السعر | اللي على الصفحة | ملاحظة | الرابط |
|---|---|---|---|---|
| Jumia | 3699 |  | الصفحة كاتبة EGP 3,699.00، 3 units left، Add to cart، 61 مفتاح، 300 نغمة وإيقاع، 5 أوكتافات، منفذ USB، مخرج سماعة. مفيش سعر قديم مكتوب. | https://www.jumia.com.eg/yongmei-ym-823-electronic-keyboard-61-keys-portable-piano-organ-with-usb-port-headphone-output-300-tones-rhythms-power-adapter-note-stand-manual-for-students-beginners-5-octaves-39920887.html |
| Jumia | 4649 |  | الصفحة كاتبة EGP 4,649.00، 3 units left، Add to cart، 61 مفتاح، 300 نغمة وإيقاع، 5 أوكتافات، منافذ USB وMIDI وSD. مفيش سعر قديم في القراءة دي. | https://www.jumia.com.eg/angelet-xts-690-electronic-keyboard-61-keys-portable-piano-organ-with-usb-midi-sd-ports-300-tones-rhythms-adapter-note-stand-manual-5-octaves-135341224.html |

## السكريبت

| # | اللي بيتقال | الشريحة | ملاحظة |
|---|---|---|---|
| 00 | أورجين، نفس المقاس، سعرين مختلفين. | product |  |
| 01 | يونج مي بـتلات آلاف وستمية وتسعة وتسعين جنيه. | ym |  |
| 02 | أنجليت بـأربع آلاف وستمية وتسعة وأربعين جنيه، والفرق تسعمية وخمسين جنيه. | xts |  |
| 03 | والفرق ده حسابي أنا من السعرين. | product |  |
| 04 | الأنجليت فيه منافذ توصيل أكتر، واليونج مي فيه مخرج سماعة. | product |  |
| 05 | والاتنين متوفرين على جوميا لحظة القراءة، والسعر بيتغير. | product |  |

