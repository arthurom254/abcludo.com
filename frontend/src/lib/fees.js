/** Same rule as the server (ledger.services.withdraw_fee): FEE_PERCENT of the coins rounded up to a whole coin, never below FEE_MIN.
 *  `limits` is what GET /api/withdraw and /api/terms return, which comes from the server's settings. The server's figure is the one charged. */
export const withdrawFee = (coins, { feePercent, feeMin }) => Math.max(feeMin, Math.ceil(Number(((coins * feePercent) / 100).toFixed(6))));

/** What a withdrawal of `coins` costs and pays: { fee, net, kes }. */
export const quote = (coins, limits, coinPriceKes) => {
  const fee = withdrawFee(coins, limits);
  return { fee, net: coins - fee, kes: (coins - fee) * coinPriceKes };
};

export const ksh = (n) => `Ksh ${Number(n).toLocaleString("en-KE")}`;
