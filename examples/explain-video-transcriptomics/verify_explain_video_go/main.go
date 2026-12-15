package main

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
)

func findTokn() (string, error) {
	if p := strings.TrimSpace(os.Getenv("TOKN_BIN")); p != "" {
		if _, err := os.Stat(p); err == nil {
			return p, nil
		}
	}
	for _, name := range []string{"tokn.exe", "tokn"} {
		if p, err := exec.LookPath(name); err == nil {
			return p, nil
		}
	}
	return "", fmt.Errorf("tokn binary not found on PATH (set TOKN_BIN or install from https://github.com/bhakthan/tokn-dist/releases/latest)")
}

func runTokn(bin, dir string, args ...string) (string, string, error) {
	cmd := exec.Command(bin, args...)
	cmd.Dir = dir
	cmd.Env = append(os.Environ(), "TOKN_NO_REGISTER=1", "TOKN_NO_UPDATE_CHECK=1")
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	err := cmd.Run()
	return stdout.String(), stderr.String(), err
}

func parseJSON(raw string) (map[string]any, error) {
	idx := strings.IndexByte(raw, '{')
	if idx < 0 {
		return nil, fmt.Errorf("no JSON object found in output: %q", raw)
	}
	dec := json.NewDecoder(strings.NewReader(raw[idx:]))
	dec.UseNumber()
	var out map[string]any
	if err := dec.Decode(&out); err != nil {
		return nil, err
	}
	return out, nil
}

func main() {
	bin, err := findTokn()
	if err != nil {
		fmt.Fprintln(os.Stderr, "ERROR:", err)
		os.Exit(1)
	}
	exampleRoot, err := filepath.Abs("..")
	if err != nil {
		fmt.Fprintln(os.Stderr, "ERROR:", err)
		os.Exit(1)
	}
	if _, err := os.Stat(filepath.Join(exampleRoot, "fixtures", "alderbrook_rnaseq_receipt.json")); err != nil {
		// Allow invoking directly from example root: go run ./verify_explain_video_go
		cwd, _ := os.Getwd()
		exampleRoot = cwd
	}

	passed, failed := 0, 0
	check := func(ok bool, name, detail string) {
		if ok {
			passed++
			fmt.Printf("  [PASS] %s (%s)\n", name, detail)
		} else {
			failed++
			fmt.Fprintf(os.Stderr, "  [FAIL] %s: %s\n", name, detail)
		}
	}

	// 1. Doctor JSON contract.
	out, stderr, err := runTokn(bin, exampleRoot, "explain-video", "doctor", "--model", "gpt-6.3-astra", "--json")
	check(err == nil, "go_doctor_exit_zero", fmt.Sprintf("err=%v", err))
	doc, jerr := parseJSON(out)
	check(jerr == nil && doc["cinema_html_ready"] == true && doc["frontier_code_video"] == true, "go_doctor_tier0_and_astra", "cinema_html_ready + frontier_code_video")

	tmp, err := os.MkdirTemp("", "tokn-xvid-go-*")
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	defer os.RemoveAll(tmp)

	// 2. Generate verified bundle and cross-check SHA-256 + manifest self-consistency in Go.
	bundleDir := filepath.Join(tmp, "bundle")
	out, stderr, err = runTokn(bin, exampleRoot,
		"explain-video", "generate",
		"--domain", "transcriptomics",
		"--receipts", "fixtures/alderbrook_rnaseq_receipt.json",
		"--repo-root", exampleRoot,
		"--backend", "all",
		"--out", bundleDir,
		"--json",
	)
	_ = stderr
	check(err == nil, "go_generate_exit_zero", fmt.Sprintf("err=%v", err))
	gen, jerr := parseJSON(out)
	recBytes, rerr := os.ReadFile(filepath.Join(bundleDir, "receipts.json"))
	sum := sha256.Sum256(recBytes)
	hexSum := hex.EncodeToString(sum[:])
	check(jerr == nil && rerr == nil && gen["receipt_sha256"] == hexSum, "go_independent_sha256_match", hexSum[:12])
	check(strings.Contains(string(recBytes), "9007199254740993"), "go_lossless_int_preserved", "9007199254740993")

	manifestRaw, merr := os.ReadFile(filepath.Join(bundleDir, "manifest.json"))
	check(merr == nil && strings.Contains(string(manifestRaw), `"manifest.json"`), "go_manifest_self_inventory", "manifest.json lists itself")

	// 3. Verify passes clean, then rejects tampered receipts.json fail-closed.
	out, _, err = runTokn(bin, exampleRoot, "explain-video", "verify", bundleDir, "--json")
	ver, verr := parseJSON(out)
	check(err == nil && verr == nil && ver["passed"] == true, "go_verify_clean_pass", "5/5 gates")

	_ = os.WriteFile(filepath.Join(bundleDir, "receipts.json"), append(recBytes, ' '), 0o600)
	_, _, terr := runTokn(bin, exampleRoot, "explain-video", "verify", bundleDir, "--json")
	check(terr != nil, "go_verify_rejects_tamper", "non-zero exit on mutated receipt")

	// 4. Astra prompt JSON pins receipt SHA-256.
	out, _, err = runTokn(bin, exampleRoot,
		"explain-video", "prompt",
		"--domain", "transcriptomics",
		"--receipts", "fixtures/alderbrook_rnaseq_receipt.json",
		"--repo-root", exampleRoot,
		"--target", "cpp",
		"--model", "gpt-6.3-astra",
		"--json",
	)
	pMap, perr := parseJSON(out)
	check(err == nil && perr == nil && pMap["receipt_sha256"] == hexSum, "go_prompt_json_sha256_pinned", hexSum[:12])

	fmt.Printf("\nGO SUMMARY: %d passed, %d failed\n", passed, failed)
	if failed > 0 {
		os.Exit(1)
	}
}
