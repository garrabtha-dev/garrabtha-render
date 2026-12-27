# gz: the unit-price comparison is the default, two stores is the exception (2026-12-27)

Main, 2026-12-27 10:38 Cairo: «صيغة «نفس المنتج في متجرين» بتفشل بشكل متكرر لأن المتجر
التاني غالبًا من غير تقييمات. ده مش عيب في البوابة، ده واقع في البيانات. فخلّي القاعدة على
جنيه زيادة: الافتراضي هو مقارنة داخل نفس المتجر (سعر الوحدة، الحجم الأكبر، النسختين)،
و«متجرين» يبقى استثناء لما تلاقي زوج يعدي فعلًا. متضيّعش وقتك في الدوران على زوج مش موجود.»

## What the shelf actually showed on 27 Dec

The 30W power-bank pair could not be built:

| listing | store | price | rating on its page |
|---|---|---|---|
| Anker Zolo A1688H11 10,000mAh 30W | Jumia (seller A) | 1,999 | 0 out of 5 |
| Anker Zolo A1688H11 10,000mAh 30W | Jumia (seller B) | 1,699 | 0 out of 5 |
| Ugreen PB584 10,000mAh 30W | Jumia | 2,069 | 0 out of 5 |
| Anker A1384H11 20,000mAh 30W | Jumia | 2,549 | 3 out of 5, 1 rating |
| Anker A1384H11 20,000mAh 30W | 2B | 2,379 | 0.0, 0 reviews |

B.TECH returned a Cloudflare 520 from its own origin on two attempts.

## The rule

- **Default:** gz compares inside one store — price per unit (per kg, per litre, per wash),
  the larger pack against the smaller ones, or two variants of the same product. Both cards
  are read on their own product pages, with their own ratings and stock words.
- **Exception:** a cross-store pair, only when both cards carry a review base that clears the
  listing gate (known brand + one real rating, or unknown brand + 50). If the second store's
  page has no reviews, the pair is not built; no time is spent hunting for a replacement pair.
- The gate is unchanged. The default changed.
