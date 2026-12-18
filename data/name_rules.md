# Name rules – Shagun Ledger

How to turn a messy envelope name into a clean "match key", so the same relative is recognised under different spellings. All names below are **made up**.

## Step 1 – Normalise
1. Lowercase everything. Transliterate Malayalam / Devanagari / Tamil script to English letters first (Gemini can do this).
2. Remove punctuation: `. , - ' ( ) /` and extra spaces. "R.Kumar" → "r kumar".
3. Remove a trailing place (after a comma, or a known town): "Rameshettan, Kollam" → name = "rameshettan", place = "kollam". **Keep the place in a separate field** — it helps tell apart two people with the same name.
4. Strip the words in Step 2 (as whole words, *and* as endings glued to a name, e.g. "Rameshettan" → "ramesh").

## Step 2 – Words to remove

### Kinship / honorific words (stand-alone or as suffix)
| Language | Words |
|---|---|
| English | uncle, aunty, auntie, aunt, bro, brother, sister, sis, grandpa, grandma, cousin, mr, mrs, ms, miss, dr, shri, smt, sri, kum |
| Malayalam | ettan, chettan, chetan, ettai, chechi, chechy, edathi, ammachi, amma, achan, appachan, appooppan, ammoomma, valyachan, valiyachan, kunjachan, elayachan, ammavan, ammayi, maama, mama, ammai, aliyan, ikka, itha, umma, uppa, mol, mon, kutty, kuttan |
| Hindi | ji, jee, bhai, bhaiya, bhaiyya, bhabhi, didi, behen, behenji, chacha, chachi, mama, mami, mausa, mausi, mausiji, bua, phupha, phufa, nana, nani, dada, dadi, tau, tauji, taiji, jija, jijaji, saheb, sahab, babu |
| Tamil | anna, annan, akka, thambi, thangai, maama, mama, maami, athai, chithi, chithappa, periyappa, periyamma, paati, thatha, appa, amma, machan, machaan, athan, anni, mapillai |
| Group words | family, & family, and family, kudumbam, parivar, sahit, & co, household, house, veedu, with family, sakudumbam |

**Careful – only strip when they are a separate word or a clear suffix:**
- "amma"/"mama"/"anna" can be part of a real name: *Ammini*, *Mamatha*, *Annamma*, *Annapoorna*. Rule: strip as a suffix only if what remains is ≥ 3 letters and is a known first name (or the remainder matches another entry in the ledger).
- "ji" only at the end of a word or alone ("Sharmaji" → "sharma"), never inside ("Jijo", "Vijayan").
- "bhai" can be a surname in Gujarati names — keep if it's the only name left.

### Common suffix spellings to collapse
`-ettan / -chettan / -chetan / -ettai → ""` · `-chechi / -chechy → ""` · `-ji / -jee → ""` · `-anna / -annan → ""` · `-akka → ""` · `-kutty / -kuttan → ""` (Malayalam pet suffix)

## Step 3 – Spelling normalisation (apply after stripping)
| Pattern | Normalise to | Example |
|---|---|---|
| double letters | single | "Sreekkuttan" → "srekutan" |
| ee / i at end | i | "Sree", "Sri", "Shri" → "sri" |
| oo / u | u | "Gopu", "Goopu" |
| th / t | t | "Suneeth", "Suneet" |
| sh / s at start (S/Sh/Sri) | s | "Shyam", "Syam" |
| v / w | v | "Vinod", "Winod" |
| final a dropped | drop | "Suresha", "Suresh" |
| initials | expand only if the same surname/house name + place appears in ledger | "R. Kumar" ↔ "Ramesh Kumar" |

Then compare keys with a fuzzy score (e.g. Jaro-Winkler ≥ 0.88 **plus** same place, or exact key match). If the score is borderline, **ask the user** ("Is *R. Kumar, Kollam* the same as *Rameshettan, Kollam*?") instead of auto-merging.

## Step 4 – 15 tricky name groups that are the SAME person (made-up)

| # | Variations seen on envelopes | Canonical name | Why it's tricky |
|---|---|---|---|
| 1 | Ramesh Uncle · R. Kumar · Rameshettan, Kollam | Ramesh Kumar (Kollam) | honorific + initial + Malayalam suffix |
| 2 | Sreekumari Chechi · Sreekumari Amma · Sreekumari P. | Sreekumari P. | "amma" here is a title, not a name part |
| 3 | Gopalakrishnan Nair · Gopan Mama · G.K. Nair | Gopalakrishnan Nair | nickname "Gopan" is a short form |
| 4 | Sharma ji · Anil Sharma · A.K. Sharma & Family | Anil Kumar Sharma | surname-only + initials + "& family" |
| 5 | Lathika Aunty · Latha Menon · Lathika M. | Lathika Menon | Latha / Lathika short form |
| 6 | Babu Chettan · Suresh Babu · Babu, Thrissur | Suresh Babu (Thrissur) | people go by second name "Babu" |
| 7 | Kunjumon · Thomas Kurian · T. Kurian & family | Thomas Kurian | pet name (Kunjumon) has no letters in common |
| 8 | Meenakshi Akka · Meena · Meenakshi Sundaram | Meenakshi Sundaram | Tamil "akka" + short form |
| 9 | Vijay Bhaiya · Vijay Kumar Gupta · VK Gupta | Vijay Kumar Gupta | "VK" with no dots |
| 10 | Unni · Unnikrishnan · Unnikuttan, Palakkad | Unnikrishnan (Palakkad) | "-kuttan" pet suffix |
| 11 | Pushpa Didi · Pushpa Devi · Pushpaji | Pushpa Devi | "ji" glued to name |
| 12 | Sasi Ettan · Sasidharan · Sasidharan Pillai & Kudumbam | Sasidharan Pillai | Malayalam "kudumbam" = family |
| 13 | Ammini Ammachi · Ammini · Ammini Varghese | Ammini Varghese | "Ammini" contains "amm" — must **not** be stripped |
| 14 | Mohammed Ikka · Muhammad Ashraf · M. Ashraf | Muhammed Ashraf | Mohammed / Muhammad / Muhammed spellings |
| 15 | Jayan Mama · Jayakumar · Jayakumar & Sheela | Jayakumar | couple written together on one envelope – credit to household |

## Look-alikes that are DIFFERENT people (don't merge!)
- "Ramesh Kumar, Kollam" vs "Ramesh Kumar, Kottayam" → different place = different person unless the user confirms.
- "Latha Menon" vs "Latha Nair" → same first name, different family name.
- "Babu (Suresh Babu)" vs "Babu (Babu Joseph)" → same nickname.
- Father and son: "K. Raghavan" vs "Raghavan Jr." / "R. Kiran" (Kerala initials are the father's name!).

**Tip for the AI prompt:** in South Indian names the initial is usually the *father's or house name*, not a surname, so "R. Kumar" can mean "Kumar, son of Raghavan". Ask Gemini to return `{first_name, initial, house_or_surname, place, honorific_removed}` separately.
