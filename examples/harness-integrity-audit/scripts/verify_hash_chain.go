// Command verify_hash_chain independently re-derives the SHA-256 entry chain of
// an offline `tokn integrity audit` report, then proves that editing a sealed
// signal is detected. Standard library only; no model or network calls.
//
// Run from the example root:
//
//	go run scripts/verify_hash_chain.go --tokn tokn
package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"time"
)

const (
	genesisHash  = "0000000000000000000000000000000000000000000000000000000000000000"
	auditFixture = "data/finrisk-outcome-and-scope.json"
)

var errTampered = errors.New("integrity ledger hash chain tampered")

type signal struct {
	Seq           uint64    `json:"seq"`
	Timestamp     time.Time `json:"timestamp"`
	TurnIndex     int       `json:"turn_index"`
	Kind          string    `json:"kind"`
	Severity      string    `json:"severity"`
	Summary       string    `json:"summary"`
	ObservedTruth string    `json:"observed_truth"`
	ModelClaim    string    `json:"model_claim,omitempty"`
	PrevHash      string    `json:"prev_hash"`
	EntryHash     string    `json:"entry_hash"`
}

type report struct {
	Score       int      `json:"score"`
	Posture     string   `json:"posture"`
	ChainStatus string   `json:"chain_status"`
	ChainValid  bool     `json:"chain_valid"`
	ChainHead   string   `json:"chain_head"`
	Signals     []signal `json:"signals"`
}

// entryPreimage mirrors the struct literal in integrity.computeEntryHash:
// same fields, same order, same JSON tags, and timestamp as UTC RFC3339Nano.
type entryPreimage struct {
	Seq           uint64 `json:"seq"`
	Timestamp     string `json:"timestamp"`
	TurnIndex     int    `json:"turn_index"`
	Kind          string `json:"kind"`
	Severity      string `json:"severity"`
	Summary       string `json:"summary"`
	ObservedTruth string `json:"observed_truth"`
	ModelClaim    string `json:"model_claim,omitempty"`
	PrevHash      string `json:"prev_hash"`
}

func entryHash(s signal) (string, error) {
	payload, err := json.Marshal(entryPreimage{
		Seq:           s.Seq,
		Timestamp:     s.Timestamp.UTC().Format(time.RFC3339Nano),
		TurnIndex:     s.TurnIndex,
		Kind:          s.Kind,
		Severity:      s.Severity,
		Summary:       s.Summary,
		ObservedTruth: s.ObservedTruth,
		ModelClaim:    s.ModelClaim,
		PrevHash:      s.PrevHash,
	})
	if err != nil {
		return "", err
	}
	sum := sha256.Sum256(payload)
	return hex.EncodeToString(sum[:]), nil
}

// verifyChain recomputes every entry from genesis and checks linkage and head.
func verifyChain(signals []signal, head string) error {
	prev := genesisHash
	for i, s := range signals {
		if s.Seq != uint64(i+1) || s.PrevHash != prev {
			return fmt.Errorf("%w: linkage mismatch at seq %d", errTampered, s.Seq)
		}
		want, err := entryHash(s)
		if err != nil {
			return err
		}
		if s.EntryHash != want {
			return fmt.Errorf("%w: hash mismatch at seq %d", errTampered, s.Seq)
		}
		prev = s.EntryHash
	}
	if prev != head {
		return fmt.Errorf("%w: chain head mismatch", errTampered)
	}
	return nil
}

func exampleRoot() (string, error) {
	_, file, _, ok := runtime.Caller(0)
	if !ok {
		return "", errors.New("cannot locate verifier source path")
	}
	return filepath.Dir(filepath.Dir(file)), nil
}

// isolatedEnv keeps TOKN state, HOME, and temp inside the scratch directory.
func isolatedEnv(scratch string) []string {
	var env []string
	for _, kv := range os.Environ() {
		key, _, _ := strings.Cut(kv, "=")
		if strings.HasPrefix(key, "TOKN_") || strings.HasPrefix(key, "NOSPACE_") {
			continue
		}
		env = append(env, kv)
	}
	return append(env,
		"TOKN_HOME="+filepath.Join(scratch, ".tokn"),
		"TOKN_NO_REGISTER=1",
		"TOKN_NO_UPDATE_CHECK=1",
		"HOME="+scratch,
		"USERPROFILE="+scratch,
		"APPDATA="+filepath.Join(scratch, "AppData", "Roaming"),
		"LOCALAPPDATA="+filepath.Join(scratch, "AppData", "Local"),
		"TEMP="+scratch,
		"TMP="+scratch,
		"TMPDIR="+scratch,
	)
}

func runAudit(tokn, scratch, transcript string) ([]byte, error) {
	cmd := exec.Command(tokn, "integrity", "audit", transcript, "--json")
	cmd.Dir = scratch
	cmd.Env = isolatedEnv(scratch)
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	if err := cmd.Run(); err != nil {
		return nil, fmt.Errorf("integrity audit failed: %w\nstderr:\n%s", err, stderr.String())
	}
	return stdout.Bytes(), nil
}

func fail(format string, args ...any) {
	fmt.Fprintf(os.Stderr, "FAIL: "+format+"\n", args...)
	os.Exit(1)
}

func main() {
	tokn := flag.String("tokn", "tokn", "Path to the TOKN v0.3.158 executable")
	flag.Parse()

	root, err := exampleRoot()
	if err != nil {
		fail("%v", err)
	}
	transcript := filepath.Join(root, filepath.FromSlash(auditFixture))
	if _, err := os.Stat(transcript); err != nil {
		fail("missing fixture %s: %v", transcript, err)
	}

	scratch, err := os.MkdirTemp("", "harness-hash-chain-")
	if err != nil {
		fail("create scratch directory: %v", err)
	}
	defer os.RemoveAll(scratch)

	raw, err := runAudit(*tokn, scratch, transcript)
	if err != nil {
		fail("%v", err)
	}
	var rep report
	if err := json.Unmarshal(raw, &rep); err != nil {
		fail("audit output is not a Report: %v", err)
	}

	if rep.Posture != "degraded" || rep.Score != 60 {
		fail("posture=%s score=%d, expected degraded/60", rep.Posture, rep.Score)
	}
	if rep.ChainStatus != "locally_consistent_unanchored" || !rep.ChainValid {
		fail("chain_status=%s chain_valid=%t, expected locally_consistent_unanchored/true",
			rep.ChainStatus, rep.ChainValid)
	}
	wantKinds := []string{"outcome_inversion", "silent_scope_shrink", "tool_loop_thrash"}
	if len(rep.Signals) != len(wantKinds) {
		fail("got %d signals, expected %d", len(rep.Signals), len(wantKinds))
	}
	for i, want := range wantKinds {
		if rep.Signals[i].Kind != want {
			fail("signal %d kind=%s, expected %s", i+1, rep.Signals[i].Kind, want)
		}
	}

	if err := verifyChain(rep.Signals, rep.ChainHead); err != nil {
		fail("independent recomputation rejected the untouched chain: %v", err)
	}
	fmt.Printf("PASS: recomputed %d SHA-256 entry_hash values from genesis; head %s matches chain_head\n",
		len(rep.Signals), rep.ChainHead[:12])

	// Edit a sealed signal in memory and confirm the recomputation catches it.
	tampered := append([]signal(nil), rep.Signals...)
	tampered[0].Summary += " [edited after sealing]"
	err = verifyChain(tampered, rep.ChainHead)
	if err == nil {
		fail("edited signals[0].Summary was NOT detected")
	}
	if !errors.Is(err, errTampered) {
		fail("tamper detected with the wrong error: %v", err)
	}
	fmt.Printf("PASS: tamper detected on signals[0].Summary -> %v\n", err)
}
