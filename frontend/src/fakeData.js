// Fake data from the project brief. Used until the backend API URL is ready.
export const FAKE_SCAN_RESULT = {
  envelopes: [
    {
      name: 'Ramesh Nair',
      name_native: 'രമേശ് നായർ',
      place: 'Kollam',
      amount: 2001,
      amount_words: 'two thousand one',
      message: 'Best wishes',
      script: 'ml',
      confidence: { name: 0.92, place: 0.6, amount: 0.97 },
    },
  ],
}

// A few saved gifts so the Ledger screen has something to show.
export const FAKE_LEDGER = [
  { id: 'g1', name: 'Ramesh Nair', name_native: 'രമേശ് നായർ', place: 'Kollam', amount: 2001, message: 'Best wishes', event: 'Anu’s wedding', date: '2026-11-22' },
  { id: 'g2', name: 'Sreedevi Pillai', name_native: 'ശ്രീദേവി പിള്ള', place: 'Kottayam', amount: 1001, message: 'God bless', event: 'Anu’s wedding', date: '2026-11-22' },
  { id: 'g3', name: 'Rajesh Kumar', name_native: 'राजेश कुमार', place: 'Delhi', amount: 5100, message: 'Shubh vivah', event: 'Anu’s wedding', date: '2026-11-22' },
  { id: 'g4', name: 'Lakshmi Menon', name_native: 'ലക്ഷ്മി മേനോൻ', place: 'Thrissur', amount: 501, message: '', event: 'Housewarming', date: '2025-06-08' },
  { id: 'g5', name: 'Muthu Selvam', name_native: 'முத்து செல்வம்', place: 'Madurai', amount: 1101, message: 'Vazhthukkal', event: 'Housewarming', date: '2025-06-08' },
]

// What WE gave to other families (the other half of the timeline).
export const FAKE_GIVEN = [
  { id: 'o1', name: 'Ramesh Nair', place: 'Kollam', amount: 1001, event: 'Ramesh’s son’s naming ceremony', date: '2019-03-10' },
  { id: 'o2', name: 'Ramesh Nair', place: 'Kollam', amount: 1501, event: 'Ramesh’s housewarming', date: '2022-08-21' },
  { id: 'o3', name: 'Sreedevi Pillai', place: 'Kottayam', amount: 1001, event: 'Sreedevi’s daughter’s wedding', date: '2023-01-15' },
  { id: 'o4', name: 'Rajesh Kumar', place: 'Delhi', amount: 2100, event: 'Rajesh’s wedding', date: '2021-11-28' },
]

// What the AI returns for a wedding invite card (ai/README.md format).
export const FAKE_INVITE = {
  couple: 'Meera & Arjun',
  host_family: 'Nair family',
  date: '2027-01-24',
  venue: 'Kollam',
  confidence: { couple: 0.95, host_family: 0.9, date: 0.92, venue: 0.88 },
}
