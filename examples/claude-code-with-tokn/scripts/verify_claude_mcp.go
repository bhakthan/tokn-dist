package main

import (
	"bufio"
	"bytes"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"
)

type rpcError struct {
	Code    int    `json:"code"`
	Message string `json:"message"`
}

type rpcResponse struct {
	JSONRPC string          `json:"jsonrpc"`
	ID      json.RawMessage `json:"id"`
	Result  json.RawMessage `json:"result"`
	Error   *rpcError       `json:"error"`
}

type lineRead struct {
	data []byte
	err  error
}

type mcpClient struct {
	cmd    *exec.Cmd
	stdin  io.WriteCloser
	lines  chan lineRead
	nextID int
	stderr bytes.Buffer
}

func main() {
	toknArg := flag.String("tokn", "tokn", "path to the TOKN v0.3.158 executable")
	flag.Parse()
	if err := verify(*toknArg); err != nil {
		fmt.Fprintln(os.Stderr, "FAIL:", err)
		os.Exit(1)
	}
	fmt.Println("ALL CHECKS PASSED")
}

func verify(toknArg string) error {
	root, err := os.Getwd()
	if err != nil {
		return err
	}
	if _, err := os.Stat(filepath.Join(root, "data", "synbio-routing-snapshot.json")); err != nil {
		return fmt.Errorf("run this verifier from the example directory: %w", err)
	}
	tokn, err := exec.LookPath(toknArg)
	if err != nil {
		return fmt.Errorf("TOKN executable not found: %s", toknArg)
	}
	// Keep the isolated user state and any Go tool scratch beneath this owned
	// example directory; cleanup runs on both success and failure.
	scratch, err := os.MkdirTemp(root, ".verify-mcp-")
	if err != nil {
		return fmt.Errorf("create in-example scratch directory: %w", err)
	}
	defer os.RemoveAll(scratch)
	env := isolatedEnv(os.Environ(), scratch)
	version, err := runCLI(tokn, []string{"version"}, scratch, env)
	if err != nil {
		return err
	}
	if !strings.Contains(string(version), "0.3.158") {
		return fmt.Errorf("expected TOKN v0.3.158, got %s", strings.TrimSpace(string(version)))
	}

	snapshotPath := filepath.Join(root, "data", "synbio-routing-snapshot.json")
	snapshot, err := readSnapshot(snapshotPath)
	if err != nil {
		return err
	}
	cliPlan, err := cliRoute(tokn, scratch, env, snapshotPath)
	if err != nil {
		return err
	}
	if _, err := planHash(cliPlan); err != nil {
		return err
	}
	if err := assertSynbioExclusion(snapshot, cliPlan); err != nil {
		return err
	}
	fmt.Println("PASS: CLI synbio plan requires adversarial cross-family verification and excludes Anthropic")

	client, err := startMCP(tokn, scratch, env)
	if err != nil {
		return err
	}
	defer func() {
		if closeErr := client.close(); closeErr != nil {
			fmt.Fprintln(os.Stderr, "MCP shutdown warning:", closeErr)
		}
	}()

	initialized, err := client.request("initialize", map[string]any{
		"protocolVersion": "2024-11-05",
		"capabilities":    map[string]any{},
		"clientInfo":      map[string]any{"name": "tokn-claude-mcp-verifier", "version": "1.0"},
	})
	if err != nil {
		return err
	}
	var initResult map[string]any
	if err := json.Unmarshal(initialized, &initResult); err != nil {
		return fmt.Errorf("decode initialize result: %w", err)
	}
	if initResult["protocolVersion"] == nil {
		return errors.New("MCP initialize omitted protocolVersion")
	}
	if err := client.notify("notifications/initialized"); err != nil {
		return err
	}
	fmt.Println("PASS: live MCP initialize handshake")

	listed, err := client.request("tools/list", map[string]any{})
	if err != nil {
		return err
	}
	var toolList struct {
		Tools []struct {
			Name string `json:"name"`
		} `json:"tools"`
	}
	if err := json.Unmarshal(listed, &toolList); err != nil {
		return fmt.Errorf("decode tools/list: %w", err)
	}
	wantTools := map[string]bool{
		"tokn_route_harness":      false,
		"tokn_route_token":        false,
		"tokn_route_context":      false,
		"tokn_route_intelligence": false,
	}
	for _, tool := range toolList.Tools {
		if _, ok := wantTools[tool.Name]; ok {
			wantTools[tool.Name] = true
		}
	}
	for name, found := range wantTools {
		if !found {
			return fmt.Errorf("tools/list omitted %s", name)
		}
	}
	if len(toolList.Tools) != len(wantTools) {
		return fmt.Errorf("route-only MCP surface contains %d tools, want %d", len(toolList.Tools), len(wantTools))
	}
	fmt.Println("PASS: tools/list exposes four tokn_route_* tools")

	called, err := client.request("tools/call", map[string]any{
		"name":      "tokn_route_harness",
		"arguments": map[string]any{"snapshot": snapshot},
	})
	if err != nil {
		return err
	}
	mcpPlan, err := unpackToolPlan(called)
	if err != nil {
		return err
	}
	if err := assertSynbioExclusion(snapshot, mcpPlan); err != nil {
		return err
	}
	cliHash, _ := planHash(cliPlan)
	mcpHash, err := planHash(mcpPlan)
	if err != nil {
		return err
	}
	if cliHash != mcpHash {
		return fmt.Errorf("synbio plan_hash differs: CLI=%s MCP=%s", cliHash, mcpHash)
	}
	fmt.Println("PASS: tools/call to tokn_route_harness preserves synbio plan_hash and Anthropic exclusion")
	return nil
}

func isolatedEnv(source []string, home string) []string {
	out := append([]string(nil), source...)
	for key, value := range map[string]string{
		"HOME":                    home,
		"USERPROFILE":             home,
		"APPDATA":                 filepath.Join(home, "AppData", "Roaming"),
		"LOCALAPPDATA":            filepath.Join(home, "AppData", "Local"),
		"TOKN_HOME":               home,
		"TOKN_NO_REGISTER":        "1",
		"TOKN_NO_UPDATE_CHECK":    "1",
		"TOKN_SOVEREIGNTY":        "",
		"TOKN_SOVEREIGNTY_LOCKED": "",
		"TOKN_AIR_GAP":            "",
		"NOSPACE_AIR_GAP":         "",
		"TOKN_OFFLINE":            "",
	} {
		out = setEnv(out, key, value)
	}
	for _, key := range []string{"ANTHROPIC_API_KEY", "OPENAI_API_KEY", "AZURE_OPENAI_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "MISTRAL_API_KEY"} {
		out = unsetEnv(out, key)
	}
	return out
}

func setEnv(env []string, key, value string) []string {
	prefix := strings.ToUpper(key) + "="
	out := make([]string, 0, len(env)+1)
	for _, item := range env {
		if !strings.HasPrefix(strings.ToUpper(item), prefix) {
			out = append(out, item)
		}
	}
	return append(out, key+"="+value)
}

func unsetEnv(env []string, key string) []string {
	prefix := strings.ToUpper(key) + "="
	out := make([]string, 0, len(env))
	for _, item := range env {
		if !strings.HasPrefix(strings.ToUpper(item), prefix) {
			out = append(out, item)
		}
	}
	return out
}

func runCLI(tokn string, args []string, dir string, env []string) ([]byte, error) {
	cmd := exec.Command(tokn, args...)
	cmd.Dir = dir
	cmd.Env = env
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	if err := cmd.Run(); err != nil {
		return nil, fmt.Errorf("tokn %s failed: %w\n%s", strings.Join(args, " "), err, stderr.String())
	}
	return stdout.Bytes(), nil
}

func readSnapshot(path string) (map[string]any, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	var snapshot map[string]any
	if err := json.Unmarshal(data, &snapshot); err != nil {
		return nil, fmt.Errorf("decode %s: %w", path, err)
	}
	return snapshot, nil
}

func cliRoute(tokn, root string, env []string, snapshotPath string) (map[string]any, error) {
	raw, err := runCLI(tokn, []string{"route", "harness", "--snapshot", snapshotPath, "--json"}, root, env)
	if err != nil {
		return nil, err
	}
	var plan map[string]any
	if err := json.Unmarshal(raw, &plan); err != nil {
		return nil, fmt.Errorf("decode CLI routing output: %w\n%s", err, raw)
	}
	return plan, nil
}

func startMCP(tokn, root string, env []string) (*mcpClient, error) {
	cmd := exec.Command(tokn, "serve", "--mode", "mcp", "--profile", "simple", "--tools", "route_", "--tool-prefix", "tokn_")
	cmd.Dir = root
	cmd.Env = env
	stdin, err := cmd.StdinPipe()
	if err != nil {
		return nil, err
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return nil, err
	}
	client := &mcpClient{cmd: cmd, stdin: stdin, lines: make(chan lineRead, 8)}
	cmd.Stderr = &client.stderr
	if err := cmd.Start(); err != nil {
		return nil, fmt.Errorf("start MCP stdio server: %w", err)
	}
	go func() {
		scanner := bufio.NewScanner(stdout)
		scanner.Buffer(make([]byte, 4096), 16<<20)
		for scanner.Scan() {
			line := append([]byte(nil), scanner.Bytes()...)
			client.lines <- lineRead{data: line}
		}
		client.lines <- lineRead{err: scanner.Err()}
	}()
	return client, nil
}

func (c *mcpClient) send(message map[string]any) error {
	data, err := json.Marshal(message)
	if err != nil {
		return err
	}
	data = append(data, '\n')
	_, err = c.stdin.Write(data)
	return err
}

func (c *mcpClient) notify(method string) error {
	return c.send(map[string]any{"jsonrpc": "2.0", "method": method})
}

func (c *mcpClient) request(method string, params any) (json.RawMessage, error) {
	c.nextID++
	id := c.nextID
	if err := c.send(map[string]any{"jsonrpc": "2.0", "id": id, "method": method, "params": params}); err != nil {
		return nil, fmt.Errorf("write MCP %s: %w", method, err)
	}
	timer := time.NewTimer(20 * time.Second)
	defer timer.Stop()
	for {
		select {
		case line := <-c.lines:
			if line.err != nil {
				return nil, fmt.Errorf("read MCP %s response: %w; stderr: %s", method, line.err, c.stderr.String())
			}
			var response rpcResponse
			if err := json.Unmarshal(line.data, &response); err != nil {
				return nil, fmt.Errorf("MCP emitted invalid JSON: %w; line=%s", err, line.data)
			}
			var responseID int
			if err := json.Unmarshal(response.ID, &responseID); err != nil || responseID != id {
				continue
			}
			if response.Error != nil {
				return nil, fmt.Errorf("MCP %s error %d: %s", method, response.Error.Code, response.Error.Message)
			}
			if len(response.Result) == 0 {
				return nil, fmt.Errorf("MCP %s response has no result", method)
			}
			return response.Result, nil
		case <-timer.C:
			return nil, fmt.Errorf("MCP %s timed out; stderr: %s", method, c.stderr.String())
		}
	}
}

func (c *mcpClient) close() error {
	if c.cmd.Process == nil {
		return nil
	}
	_ = c.stdin.Close()
	done := make(chan error, 1)
	go func() { done <- c.cmd.Wait() }()
	select {
	case err := <-done:
		if err != nil {
			return fmt.Errorf("MCP process exited: %w; stderr: %s", err, c.stderr.String())
		}
		return nil
	case <-time.After(5 * time.Second):
		_ = c.cmd.Process.Kill()
		<-done
		return errors.New("MCP process did not stop after stdin closed; killed the verifier child process")
	}
}

func unpackToolPlan(raw json.RawMessage) (map[string]any, error) {
	var result struct {
		IsError           bool            `json:"isError"`
		StructuredContent json.RawMessage `json:"structuredContent"`
		Content           []struct {
			Type string `json:"type"`
			Text string `json:"text"`
		} `json:"content"`
	}
	if err := json.Unmarshal(raw, &result); err != nil {
		return nil, fmt.Errorf("decode tools/call result: %w", err)
	}
	if result.IsError {
		return nil, errors.New("tokn_route_harness returned isError=true")
	}
	if len(result.StructuredContent) > 0 {
		var plan map[string]any
		if err := json.Unmarshal(result.StructuredContent, &plan); err == nil {
			return plan, nil
		}
	}
	for _, item := range result.Content {
		if item.Type != "text" {
			continue
		}
		var plan map[string]any
		if err := json.Unmarshal([]byte(item.Text), &plan); err == nil {
			return plan, nil
		}
	}
	return nil, fmt.Errorf("tools/call contained no JSON routing plan: %s", raw)
}

func planHash(plan map[string]any) (string, error) {
	hash, ok := plan["plan_hash"].(string)
	if !ok || len(hash) != 64 {
		return "", fmt.Errorf("routing plan has invalid plan_hash: %v", plan["plan_hash"])
	}
	return hash, nil
}

func assertSynbioExclusion(snapshot, plan map[string]any) error {
	intel, ok := plan["intelligence_routing"].(map[string]any)
	if !ok {
		return errors.New("routing plan omitted intelligence_routing")
	}
	if intel["topology"] != "adversarial_council" || intel["verification_required"] != true || intel["cross_family_diversity_met"] != true {
		return errors.New("synbio plan did not require a diverse adversarial council")
	}
	obligations, ok := intel["obligations"].(map[string]any)
	if !ok {
		return errors.New("synbio plan omitted domain obligations")
	}
	forbidden, _ := obligations["forbidden_families"].([]any)
	foundAnthropic := false
	for _, family := range forbidden {
		if strings.EqualFold(fmt.Sprint(family), "anthropic") {
			foundAnthropic = true
		}
	}
	if !foundAnthropic {
		return errors.New("synbio plan did not declare Anthropic as forbidden")
	}
	selected := map[string]bool{
		fmt.Sprint(intel["worker_deployment_id"]):   true,
		fmt.Sprint(intel["verifier_deployment_id"]): true,
	}
	candidates, _ := snapshot["candidates"].([]any)
	for _, raw := range candidates {
		candidate, _ := raw.(map[string]any)
		id := fmt.Sprint(candidate["id"])
		provider := strings.ToLower(fmt.Sprint(candidate["provider"]))
		family := strings.ToLower(fmt.Sprint(candidate["family"]))
		model := strings.ToLower(fmt.Sprint(candidate["model"]))
		if selected[id] && (strings.Contains(provider, "anthropic") || strings.Contains(family, "anthropic") || strings.Contains(model, "claude")) {
			return fmt.Errorf("synbio selected Anthropic-marked candidate %s", id)
		}
	}
	return nil
}
