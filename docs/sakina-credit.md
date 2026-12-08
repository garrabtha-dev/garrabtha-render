---
id: sakina-credit
type: procedure
---
# Crediting Tanzil in every «سكينة» description

Read from https://tanzil.net/docs/Text_License on 2026-12-08. What the license
asks of a channel that quotes the text:

- the source, **Tanzil Project**, is clearly indicated;
- a **link to tanzil.net** is made;
- the text is not changed (verbatim only);
- the copyright notice is reproduced where a substantial portion is carried.

Saying «مصحف Tanzil» alone does not meet the first two. Every سكينة description
carries this block, verbatim, and `tools/check_religious.py` refuses a package
that quotes Quran without it:

```
المصدر: Tanzil Project — https://tanzil.net — ترخيص CC BY 3.0، والنص منقول زي ما هو من غير تعديل.
Tanzil Quran Text, Copyright (C) 2007-2021 Tanzil Project.
```

The verse text and the hadith citation stay exactly as the package holds them.
