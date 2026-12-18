# cpi.csv – notes

**What it is:** India, Consumer Price Index (CPI) – **Combined (Rural + Urban), All India, General Index**.
**Value:** calendar-year average (Jan–Dec) of the monthly index, rounded to 1 decimal.
**Base:** 2012 = 100 for every row.

| Year | Status |
|---|---|
| 2015–2025 | Final. Average of all 12 official monthly values (base 2012=100). |
| 2026 | **PARTIAL / ESTIMATE.** Only Jan–Nov 2026 published so far (Nov is provisional; Dec 2026 comes out ~12 Jan 2027). |

## Why 2026 needed a conversion
From January 2026 MOSPI switched CPI to a **new base, 2024 = 100**. The 2012 series stops at December 2025.
To keep one comparable column, the 2026 Jan–Nov average on the new base (107.14) was divided by MOSPI's
official **linking factor 0.5267** (Combined General): 107.14 / 0.5267 ≈ 203.4.
Check: Dec 2025 on new base = 104.10 → 104.10 / 0.5267 = 197.6 vs official old-base 198.0, so the splice is good to within ~0.2%.

Note: April–May 2020 index values were imputed by MOSPI (COVID lockdown, limited price collection).

## How to use it (gift inflation adjustment)
`amount_today = amount_then × CPI[current_year] / CPI[gift_year]`
Example: ₹1,001 given in 2019 ≈ 1001 × 203.4 / 143.9 ≈ ₹1,415 in 2026 money.

## Year-on-year inflation implied
2016 5.0% · 2017 3.3% · 2018 4.0% · 2019 3.7% · 2020 6.7% · 2021 5.1% · 2022 6.8% · 2023 5.6% · 2024 5.0% · 2025 2.2% · 2026 ~4.3% (partial)

## Sources
- MOSPI eSankhyiki CPI API (base 2012, monthly Combined General Index, 2015–2025): https://api.mospi.gov.in/api/cpi/getCPIIndex
- MOSPI press release, CPI for November 2026 (base 2024=100, Jan–Nov 2026): https://www.mospi.gov.in/uploads/latestReleases/latest_release_1797244360891_8394876e-f412-48b4-b0b5-0ebbf643aa45_Press_Release_of_CPI_for_November_2026.pdf
- PIB/MOSPI note on new CPI series (linking factor 0.5267, Dec 2025 = 198.0 old base): https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/feb/doc2026212787501.pdf
