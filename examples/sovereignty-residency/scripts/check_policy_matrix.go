// Command check_policy_matrix verifies TOKN's sovereignty endpoint matrix
// through the public `tokn sovereignty check` contract. Every case runs in a
// scratch home and repository that are removed on exit. It uses only the Go
// standard library.
//
// Usage:
//
//	go run scripts/check_policy_matrix.go --tokn tokn
package main

import (
	"bytes"
	"errors"
	"flag"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
)

const violation = "sovereignty violation"

var jurisdictions = []string{"DE", "CH", "EU", "FR", "IN", "JP", "SG", "LOCAL"}

type endpointRow struct {
	name     string
	url      string
	accepted []string
}

// matrix lists the jurisdictions that must return ALLOWED for each endpoint.
// Every other jurisdiction in the column set must refuse it.
var matrix = []endpointRow{
	{"DE Frankfurt Bedrock", "https://bedrock-runtime.eu-central-1.amazonaws.com/v1", []string{"DE", "EU"}},
	{"CH Zurich Bedrock", "https://bedrock-runtime.eu-central-2.amazonaws.com/v1", []string{"CH"}},
	{"FR Paris Bedrock", "https://bedrock-runtime.eu-west-3.amazonaws.com/v1", []string{"EU", "FR"}},
	{"FR named host mistral", "https://api.mistral.ai/v1", []string{"EU", "FR"}},
	{"IN Mumbai Bedrock", "https://bedrock-runtime.ap-south-1.amazonaws.com/v1", []string{"IN"}},
	{"JP Tokyo Bedrock", "https://bedrock-runtime.ap-northeast-1.amazonaws.com/v1", []string{"JP"}},
	{"SG Singapore Bedrock", "https://bedrock-runtime.ap-southeast-1.amazonaws.com/v1", []string{"SG"}},
	{"LOCAL loopback Ollama", "http://127.0.0.1:11434/api/chat", jurisdictions},
	{"US Virginia Bedrock", "https://bedrock-runtime.us-east-1.amazonaws.com/v1", nil},
}

type refusalCase struct {
	name   string
	region string
	url    string
}

var spoofCases = []refusalCase{
	{"AWS tenant label imitates eu-central-1", "EU", "https://eu-central-1.us-east-1.amazonaws.com/v1"},
	{"AWS region hidden before foreign suffix", "DE", "https://bedrock-runtime.eu-central-1.amazonaws.com.evil.example/v1"},
	{"AWS region in tenant position", "DE", "https://eu-central-1.example.amazonaws.com/v1"},
	{"unrecognized AWS region token", "DE", "https://bedrock-runtime.xx-fake-1.amazonaws.com/v1"},
}

type checker struct {
	binary string
	home   string
	repo   string
}

func main() {
	tokn := flag.String("tokn", "tokn", "path to the TOKN executable")
	flag.Parse()
	if err := run(*tokn); err != nil {
		fmt.Fprintf(os.Stderr, "FAIL  %v\n", err)
		os.Exit(1)
	}
	fmt.Println("ALL CHECKS PASSED")
}

func run(tokn string) error {
	binary, err := exec.LookPath(tokn)
	if err != nil {
		return fmt.Errorf(`TOKN executable %q was not found.
  What is missing: the TOKN CLI, v0.3.158 or newer.
  Why it is needed: every case runs "tokn sovereignty check".
  Fix: put tokn on PATH, or pass --tokn <path-to-binary>.
  Verify: tokn version`, tokn)
	}
	scratch, err := os.MkdirTemp("", "sovereignty-matrix-")
	if err != nil {
		return err
	}
	defer os.RemoveAll(scratch)

	c := checker{
		binary: binary,
		home:   filepath.Join(scratch, "home"),
		repo:   filepath.Join(scratch, "repo"),
	}
	if err := os.MkdirAll(c.home, 0o755); err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Join(c.repo, ".nospace"), 0o755); err != nil {
		return err
	}
	if err := c.verifyMatrix(); err != nil {
		return err
	}
	return c.verifyRefusals()
}

func (c checker) verifyMatrix() error {
	for _, row := range matrix {
		for _, jurisdiction := range jurisdictions {
			out, code, err := c.invoke("sovereignty", "check", row.url, "--region", jurisdiction)
			if err != nil {
				return err
			}
			if err := expectOutcome(out, code, slices.Contains(row.accepted, jurisdiction), jurisdiction, row.url); err != nil {
				return fmt.Errorf("%s: %w", row.name, err)
			}
		}
		fmt.Printf("PASS  %-24s allowed in %s\n", row.name, listOrNone(row.accepted))
	}
	return nil
}

func (c checker) verifyRefusals() error {
	for _, sc := range spoofCases {
		out, code, err := c.invoke("sovereignty", "check", sc.url, "--region", sc.region)
		if err != nil {
			return err
		}
		if err := expectOutcome(out, code, false, sc.region, sc.url); err != nil {
			return fmt.Errorf("%s: %w", sc.name, err)
		}
		fmt.Printf("PASS  fail-closed: %s (%s)\n", sc.name, sc.region)
	}

	out, code, err := c.invoke("sovereignty", "check", "https://api.mistral.ai/v1", "--region", "ZZ")
	if err != nil {
		return err
	}
	if code == 0 || !strings.Contains(out, `unknown sovereignty region "ZZ"`) {
		return fmt.Errorf("--region ZZ must fail closed as an unknown region, got exit %d:\n%s", code, out)
	}
	fmt.Println(`PASS  fail-closed: --region ZZ is an unknown sovereignty region`)

	out, code, err = c.invoke("sovereignty", "check", "https://api.mistral.ai/v1")
	if err != nil {
		return err
	}
	if code == 0 || !strings.Contains(out, "no sovereignty region active") {
		return fmt.Errorf("check without an active region must refuse to answer, got exit %d:\n%s", code, out)
	}
	fmt.Println("PASS  fail-closed: check with no active region refuses to answer")
	return nil
}

func expectOutcome(out string, code int, allowed bool, region, url string) error {
	if allowed {
		if code == 0 && strings.Contains(out, fmt.Sprintf("ALLOWED [%s]: %s", region, url)) {
			return nil
		}
		return fmt.Errorf("%s expected ALLOWED for %s, got exit %d:\n%s", region, url, code, out)
	}
	if code != 0 && strings.Contains(out, violation) {
		return nil
	}
	return fmt.Errorf("%s expected a %q refusal for %s, got exit %d:\n%s", region, violation, url, code, out)
}

func (c checker) invoke(args ...string) (string, int, error) {
	var out bytes.Buffer
	cmd := exec.Command(c.binary, args...)
	cmd.Dir = c.repo
	cmd.Env = c.environment()
	cmd.Stdout = &out
	cmd.Stderr = &out
	err := cmd.Run()
	var exitErr *exec.ExitError
	switch {
	case err == nil:
		return out.String(), 0, nil
	case errors.As(err, &exitErr):
		return out.String(), exitErr.ExitCode(), nil
	default:
		return "", 0, err
	}
}

func (c checker) environment() []string {
	var env []string
	for _, kv := range os.Environ() {
		key, _, _ := strings.Cut(kv, "=")
		if strings.HasPrefix(strings.ToUpper(key), "TOKN_SOVEREIGNTY") {
			continue
		}
		env = append(env, kv)
	}
	return append(env,
		"TOKN_HOME="+c.home,
		"HOME="+c.home,
		"USERPROFILE="+c.home,
		"LOCALAPPDATA="+filepath.Join(c.home, "localappdata"),
		"XDG_CONFIG_HOME="+filepath.Join(c.home, "config"),
		"XDG_CACHE_HOME="+filepath.Join(c.home, "cache"),
		"TOKN_NO_REGISTER=1",
		"TOKN_NO_UPDATE_CHECK=1",
	)
}

func listOrNone(items []string) string {
	if len(items) == 0 {
		return "no jurisdiction"
	}
	return strings.Join(items, ",")
}
