package ledger

import "errors"

// Transfer moves amount from fromBal to toBal and returns the updated balances.
func Transfer(fromBal, toBal, amount int) (int, int, error) {
	if amount <= 0 {
		return fromBal, toBal, errors.New("amount must be positive")
	}
	return fromBal - amount, toBal + amount, nil
}

// FeeRatio returns the whole-percentage fee ratio (fee * 100 / total).
func FeeRatio(fee, total int) int {
	return (fee * 100) / total
}
