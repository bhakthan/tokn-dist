// route_mcp_client.go is a stdlib-only MCP stdio client for the 3-Pillar
// Harness-First Routing co-exist surface. It starts
//
//	tokn serve --mode mcp --profile simple --tools route_ --tool-prefix tokn_
//
// performs the MCP handshake, calls tokn_route_harness for two shipped
// snapshots, and requires each returned plan_hash to equal the plan_hash that
// `tokn route harness --external-host mcp --json` prints for the same file.
//
// Run from the example directory:
//
//	go run scripts/route_mcp_client.go --tokn <path-to-tokn>
//
// Exit status is 0 only when every plan_hash matches.
package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"
	"time"
)

const (
	serveProtocolVersion = "2025-06-18"
	toolName             = "tokn_route_harness"
	expectedToolCount    = 4
)

type scenario struct {
	file      string
	cliFlags  []string
	mcpFields map[string]any
}

var scenarios = []scenario{
	{
		file:      "synbio-safety-council.json",
		cliFlags:  []string{"--live-case", "SB-2026-K12-01"},
		mcpFields: map[string]any{"live_case_id": "SB-2026-K12-01"},
	},
	{file: "powergrid-pareto-cache.json"},
}

type rpcRequest struct {
	JSONRPC string `json:"jsonrpc"`
	ID      *int   `json:"id,omitempty"`
	Method  string `json:"method"`
	Params  any    `json:"params,omitempty"`
}

type rpcResponse struct {
	ID     *int            `json:"id"`
	Result json.RawMessage `json:"result"`
	Error  *struct {
		Message string `json:"message"`
	} `json:"error"`
}

type toolResult struct {
	IsError           bool `json:"isError"`
	StructuredContent struct {
		PlanHash string `json:"plan_hash"`
	} `json:"structuredContent"`
}

type session struct {
	stdin  io.WriteCloser
	stdout *bufio.Reader
	stderr *bytes.Buffer
	nextID int
}

func (s *session) send(req rpcRequest) error {
	raw, err := json.Marshal(req)
	if err != nil {
		return err
	}
	_, err = s.stdin.Write(append(raw, '\n'))
	return err
}

// call writes one request and reads lines until the response with the same id
// arrives. Server notifications and responses to other ids are skipped.
func (s *session) call(method string, params any) (json.RawMessage, error) {
	s.nextID++
	id := s.nextID
	if err := s.send(rpcRequest{JSONRPC: "2.0", ID: &id, Method: method, Params: params}); err != nil {
		return nil, fmt.Errorf("send %s: %w", method, err)
	}
	for {
		line, err := s.stdout.ReadBytes('\n')
		if err != nil {
			return nil, fmt.Errorf("read response to %s: %w (server stderr: %s)", method, err, s.stderr.String())
		}
		var resp rpcResponse
		if err := json.Unmarshal(line, &resp); err != nil {
			return nil, fmt.Errorf("decode response to %s: %w", method, err)
		}
		if resp.ID == nil || *resp.ID != id {
			continue
		}
		if resp.Error != nil {
			return nil, fmt.Errorf("%s returned JSON-RPC error: %s", method, resp.Error.Message)
		}
		return resp.Result, nil
	}
}

func cliPlanHash(tokn, snapshot string, flags []string) (string, error) {
	args := append([]string{"route", "harness", "--snapshot", snapshot}, flags...)
	args = append(args, "--external-host", "mcp", "--json")
	cmd := exec.Command(tokn, args...)
	cmd.Env = childEnv()
	var stderr bytes.Buffer
	cmd.Stderr = &stderr
	out, err := cmd.Output()
	if err != nil {
		return "", fmt.Errorf("tokn route harness: %w: %s", err, stderr.String())
	}
	var plan struct {
		PlanHash string `json:"plan_hash"`
	}
	if err := json.Unmarshal(out, &plan); err != nil {
		return "", fmt.Errorf("decode tokn route output: %w", err)
	}
	return plan.PlanHash, nil
}

func resolveTokn(name string) (string, error) {
	if path, err := exec.LookPath(name); err == nil {
		return path, nil
	}
	if info, err := os.Stat(name); err == nil && !info.IsDir() {
		return name, nil
	}
	return "", fmt.Errorf(`tokn was not found: %q

This client starts "tokn serve --mode mcp", so it needs a tokn binary of
v0.3.158 or newer. Install the public build from
https://github.com/bhakthan/tokn-dist/releases, put it on PATH (or pass its
location), then rerun:
  go run scripts/route_mcp_client.go --tokn <path-to-tokn>`, name)
}

func childEnv() []string {
	var env []string
	for _, kv := range os.Environ() {
		if hasScrubbedPrefix(kv) {
			continue
		}
		env = append(env, kv)
	}
	return append(env, "TOKN_NO_UPDATE_CHECK=1", "TOKN_NO_REGISTER=1")
}

func hasScrubbedPrefix(kv string) bool {
	for _, prefix := range []string{"TOKN_SOVEREIGNTY", "TOKN_AIR_GAP", "NOSPACE_AIR_GAP", "TOKN_OFFLINE"} {
		if strings.HasPrefix(kv, prefix) {
			return true
		}
	}
	return false
}

func run() error {
	_, thisFile, _, _ := runtime.Caller(0)
	exampleDir := filepath.Dir(filepath.Dir(thisFile))

	toknFlag := flag.String("tokn", envOr("TOKN_BIN", "tokn"), "path to the tokn v0.3.158+ binary")
	dataDir := flag.String("data-dir", filepath.Join(exampleDir, "data"), "directory holding the shipped snapshots")
	flag.Parse()

	tokn, err := resolveTokn(*toknFlag)
	if err != nil {
		return err
	}

	logDir := filepath.Join(exampleDir, ".tokn", "logs")
	if err := os.MkdirAll(logDir, 0o755); err != nil {
		return err
	}
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Minute)
	defer cancel()

	cmd := exec.CommandContext(ctx, tokn,
		"serve", "--mode", "mcp", "--profile", "simple",
		"--tools", "route_", "--tool-prefix", "tokn_",
		"--log-file", filepath.Join(logDir, "verify-mcp-go.log"),
	)
	cmd.Dir = exampleDir
	cmd.Env = childEnv()
	var stderr bytes.Buffer
	cmd.Stderr = &stderr
	stdin, err := cmd.StdinPipe()
	if err != nil {
		return err
	}
	stdoutPipe, err := cmd.StdoutPipe()
	if err != nil {
		return err
	}
	if err := cmd.Start(); err != nil {
		return fmt.Errorf("start tokn serve: %w", err)
	}
	s := &session{stdin: stdin, stdout: bufio.NewReader(stdoutPipe), stderr: &stderr}

	if _, err := s.call("initialize", map[string]any{
		"protocolVersion": serveProtocolVersion,
		"capabilities":    map[string]any{},
		"clientInfo":      map[string]any{"name": "route-mcp-client", "version": "1"},
	}); err != nil {
		return err
	}
	if err := s.send(rpcRequest{JSONRPC: "2.0", Method: "notifications/initialized"}); err != nil {
		return err
	}

	listed, err := s.call("tools/list", map[string]any{})
	if err != nil {
		return err
	}
	var list struct {
		Tools []struct {
			Name string `json:"name"`
		} `json:"tools"`
	}
	if err := json.Unmarshal(listed, &list); err != nil {
		return fmt.Errorf("decode tools/list: %w", err)
	}
	if len(list.Tools) != expectedToolCount {
		return fmt.Errorf("tools/list returned %d tools, want %d", len(list.Tools), expectedToolCount)
	}
	foundTarget := false
	for _, tool := range list.Tools {
		if tool.Name == toolName {
			foundTarget = true
		}
	}
	if !foundTarget {
		return fmt.Errorf("tools/list does not expose %q (single tokn_ prefix expected)", toolName)
	}

	mismatches := 0
	for _, sc := range scenarios {
		path := filepath.Join(*dataDir, sc.file)
		raw, err := os.ReadFile(path)
		if err != nil {
			return err
		}
		args := map[string]any{"snapshot": json.RawMessage(raw)}
		for key, value := range sc.mcpFields {
			args[key] = value
		}
		result, err := s.call("tools/call", map[string]any{"name": toolName, "arguments": args})
		if err != nil {
			return fmt.Errorf("%s: %w", sc.file, err)
		}
		var tr toolResult
		if err := json.Unmarshal(result, &tr); err != nil {
			return fmt.Errorf("%s: decode tools/call result: %w", sc.file, err)
		}
		cliHash, err := cliPlanHash(tokn, path, sc.cliFlags)
		if err != nil {
			return fmt.Errorf("%s: %w", sc.file, err)
		}
		match := !tr.IsError && tr.StructuredContent.PlanHash == cliHash
		if !match {
			mismatches++
		}
		verdict := "PASS"
		if !match {
			verdict = "FAIL"
		}
		fmt.Printf("%s %s  mcp=%s  cli=%s\n", verdict, sc.file, tr.StructuredContent.PlanHash, cliHash)
	}

	_ = stdin.Close()
	if err := cmd.Wait(); err != nil {
		return fmt.Errorf("tokn serve exited with error: %w: %s", err, stderr.String())
	}
	if mismatches > 0 {
		return fmt.Errorf("%d plan_hash mismatch(es) between MCP and CLI", mismatches)
	}
	fmt.Printf("\nparity: %d/%d plan_hash values identical between tokn_route_harness and tokn route harness\n", len(scenarios), len(scenarios))
	return nil
}

func envOr(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, "route_mcp_client:", err)
		os.Exit(1)
	}
}
