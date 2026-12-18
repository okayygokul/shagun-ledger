export const rupees = (n) =>
  '₹' + Number(n || 0).toLocaleString('en-IN')

export const LOW_CONFIDENCE = 0.7

export const SCRIPT_NAMES = { ml: 'Malayalam', ta: 'Tamil', hi: 'Hindi', te: 'Telugu', kn: 'Kannada', en: 'English' }
