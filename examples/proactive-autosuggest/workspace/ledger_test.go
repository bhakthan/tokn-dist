package ledger

import "testing"

func TestTransferValid(t *testing.T) {
	from, to, err := Transfer(100, 25, 40)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	if from != 60 || to != 65 {
		t.Fatalf("got (%d, %d), want (60, 65)", from, to)
	}
}

func TestTransferNonPositive(t *testing.T) {
	if _, _, err := Transfer(100, 25, 0); err == nil {
		t.Fatal("expected error for non-positive transfer amount, got nil")
	}
}

func TestTransferOverdraft(t *testing.T) {
	from, to, err := Transfer(50, 10, 80)
	if err == nil {
		t.Fatalf("expected overdraft error, got balances (%d, %d) with nil error", from, to)
	}
}

func TestFeeRatio(t *testing.T) {
	if got := FeeRatio(15, 200); got != 7 {
		t.Fatalf("FeeRatio(15, 200) = %d, want 7", got)
	}
}
