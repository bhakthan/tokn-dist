package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"sort"
	"strings"
	"time"
)

var routeTools = map[string]bool{
	"tokn_route_context":      true,
	"tokn_route_harness":      true,
	"tokn_route_intelligence": true,
	"tokn_route_token":        true,
}

var requiredResources = map[string]bool{
	"tokn://introspect/contract":     true,
	"tokn://lessons/sovereignty":     true,
	"tokn://lessons/harness-routing": true,
}

type mcpClient struct {
	cmd     *exec.Cmd
	stdin   io.WriteCloser
	lines   chan string
	scanErr chan error
	stderr  chan []byte
	nextID  int
}

func main() {
	toknArg := flag.String("tokn", "tokn", "TOKN executable or PATH name")
	flag.Parse()
	if err := verify(*toknArg); err != nil {
		fmt.Fprintln(os.Stderr, "FAIL:", err)
		os.Exit(1)
	}
	fmt.Println("ALL CHECKS PASSED")
}

func verify(toknArg string) error {
	tokn, err := resolveExecutable(toknArg)
	if err != nil {
		return err
	}
	_, source, _, ok := runtime.Caller(0)
	if !ok {
		return errors.New("cannot locate verifier source directory")
	}
	root, err := filepath.Abs(filepath.Dir(source))
	if err != nil {
		return err
	}
	exampleRoot := filepath.Dir(root)
	tempRoot, err := os.MkdirTemp("", "copilot-tokn-mcp-verify-")
	if err != nil {
		return fmt.Errorf("create disposable verifier home: %w", err)
	}
	defer os.RemoveAll(tempRoot)

	home := filepath.Join(tempRoot, "home")
	env, err := isolatedEnv(home)
	if err != nil {
		return err
	}
	if err := verifyConnect(tokn, tempRoot, home, env); err != nil {
		return err
	}
	fmt.Println("PASS connect copilot preview/apply/backup/remove")
	if err := run(tokn, tempRoot, env, "connect", "project", "--yes"); err != nil {
		return err
	}
	projectConfig := filepath.Join(tempRoot, ".mcp.json")
	project, err := readJSONFile(projectConfig)
	if err != nil {
		return fmt.Errorf("read project MCP config: %w", err)
	}
	if !hasServer(project, "tokn") {
		return errors.New("connect project --yes did not add mcpServers.tokn")
	}
	fmt.Println("PASS connect project")

	mcpWork := filepath.Join(tempRoot, "mcp-work")
	if err := os.MkdirAll(filepath.Join(mcpWork, "data"), 0700); err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Join(mcpWork, ".nospace"), 0700); err != nil {
		return err
	}
	if err := copyFile(
		filepath.Join(exampleRoot, "data", "copilot-routing-snapshot.json"),
		filepath.Join(mcpWork, "data", "copilot-routing-snapshot.json"),
	); err != nil {
		return err
	}
	if err := copyFile(
		filepath.Join(exampleRoot, "data", "sovereignty-de-battery.json"),
		filepath.Join(mcpWork, ".nospace", "sovereignty.json"),
	); err != nil {
		return err
	}
	mcpEnv, err := isolatedEnv(filepath.Join(tempRoot, "mcp-home"))
	if err != nil {
		return err
	}

	cliBytes, err := runOutput(
		tokn,
		mcpWork,
		mcpEnv,
		"route", "harness",
		"--snapshot", "data/copilot-routing-snapshot.json",
		"--external-host", "mcp",
		"--json",
	)
	if err != nil {
		return err
	}
	var cliPlan map[string]any
	if err := json.Unmarshal(cliBytes, &cliPlan); err != nil {
		return fmt.Errorf("decode CLI route receipt: %w\n%s", err, cliBytes)
	}
	cliHash, _ := cliPlan["plan_hash"].(string)
	if cliHash == "" {
		return errors.New("CLI route receipt has no plan_hash")
	}

	client, err := startMCP(tokn, mcpWork, mcpEnv)
	if err != nil {
		return err
	}
	defer client.close()
	if _, err := client.request("initialize", map[string]any{
		"protocolVersion": "2024-11-05",
		"capabilities":    map[string]any{},
		"clientInfo": map[string]any{
			"name":    "tokn-copilot-go-verifier",
			"version": "1",
		},
	}); err != nil {
		return err
	}
	if err := client.notify("notifications/initialized", map[string]any{}); err != nil {
		return err
	}
	tools, err := client.list("tools/list", "tools")
	if err != nil {
		return err
	}
	if len(tools) != len(routeTools) {
		return fmt.Errorf("expected 4 prefixed route tools; got %d", len(tools))
	}
	for _, item := range tools {
		name, _ := item["name"].(string)
		if !routeTools[name] {
			return fmt.Errorf("unexpected MCP tool in route slice: %q", name)
		}
	}
	resources, err := client.list("resources/list", "resources")
	if err != nil {
		return err
	}
	if len(resources) != 214 {
		return fmt.Errorf("expected 214 built-in MCP resources; found %d", len(resources))
	}
	for _, item := range resources {
		uri, _ := item["uri"].(string)
		delete(requiredResources, uri)
	}
	if len(requiredResources) != 0 {
		return fmt.Errorf("missing required MCP resources: %v", sortedKeys(requiredResources))
	}
	fmt.Println("PASS MCP discovers 4 prefixed route tools and 214 resources")

	snapshotBytes, err := os.ReadFile(filepath.Join(mcpWork, "data", "copilot-routing-snapshot.json"))
	if err != nil {
		return err
	}
	var snapshot map[string]any
	if err := json.Unmarshal(snapshotBytes, &snapshot); err != nil {
		return fmt.Errorf("decode routing fixture: %w", err)
	}
	toolResult, err := client.request("tools/call", map[string]any{
		"name": "tokn_route_harness",
		"arguments": map[string]any{
			"snapshot": snapshot,
		},
	})
	if err != nil {
		return err
	}
	if isError, _ := toolResult["isError"].(bool); isError {
		return errors.New("tokn_route_harness returned isError=true")
	}
	mcpHash := findString(toolResult, "plan_hash")
	if mcpHash == "" || mcpHash != cliHash {
		return fmt.Errorf("MCP/CLI plan_hash mismatch: MCP=%q CLI=%q", mcpHash, cliHash)
	}
	fmt.Println("PASS MCP tokn_route_harness plan_hash matches CLI")
	return nil
}

func verifyConnect(tokn, work, home string, env []string) error {
	configPath := filepath.Join(home, ".copilot", "mcp-config.json")
	if err := run(tokn, work, env, "connect", "copilot"); err != nil {
		return err
	}
	if _, err := os.Stat(configPath); !os.IsNotExist(err) {
		return errors.New("connect copilot preview unexpectedly created a config file")
	}
	if _, err := os.Stat(filepath.Dir(configPath)); !os.IsNotExist(err) {
		return errors.New("connect copilot preview unexpectedly created .copilot")
	}

	if err := os.MkdirAll(filepath.Dir(configPath), 0700); err != nil {
		return err
	}
	original := []byte("{\n  \"mcpServers\": {\n    \"safe-peer\": {\"command\":\"peer\",\"args\":[\"serve\"]}\n  }\n}\n")
	if err := os.WriteFile(configPath, original, 0600); err != nil {
		return err
	}
	if err := run(tokn, work, env, "connect", "copilot"); err != nil {
		return err
	}
	previewBytes, err := os.ReadFile(configPath)
	if err != nil {
		return err
	}
	if !bytes.Equal(previewBytes, original) {
		return errors.New("connect copilot preview modified an existing config")
	}
	if err := run(tokn, work, env, "connect", "copilot", "--yes"); err != nil {
		return err
	}
	connected, err := readJSONFile(configPath)
	if err != nil {
		return err
	}
	if !hasServer(connected, "tokn") {
		return errors.New("connect copilot --yes did not add mcpServers.tokn")
	}
	backup, err := os.ReadFile(configPath + ".tokn-bak")
	if err != nil {
		return fmt.Errorf("read automatic .tokn-bak: %w", err)
	}
	if !bytes.Equal(backup, original) {
		return errors.New("automatic .tokn-bak does not preserve prior config bytes")
	}
	if err := run(tokn, work, env, "connect", "copilot", "--remove", "--yes"); err != nil {
		return err
	}
	disconnected, err := readJSONFile(configPath)
	if err != nil {
		return err
	}
	if hasServer(disconnected, "tokn") {
		return errors.New("connect copilot --remove --yes left the TOKN entry")
	}
	servers, _ := disconnected["mcpServers"].(map[string]any)
	if _, ok := servers["safe-peer"]; !ok {
		return errors.New("Copilot disconnect removed the unrelated safe-peer entry")
	}
	return nil
}

func startMCP(tokn, cwd string, env []string) (*mcpClient, error) {
	args := []string{
		"serve", "--mode", "mcp", "--profile", "simple",
		"--tools", "route_", "--tool-prefix", "tokn_",
	}
	cmd := exec.Command(tokn, args...)
	cmd.Dir = cwd
	cmd.Env = env
	stdin, err := cmd.StdinPipe()
	if err != nil {
		return nil, err
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return nil, err
	}
	stderr, err := cmd.StderrPipe()
	if err != nil {
		return nil, err
	}
	if err := cmd.Start(); err != nil {
		return nil, fmt.Errorf("start TOKN MCP server: %w", err)
	}
	client := &mcpClient{
		cmd:     cmd,
		stdin:   stdin,
		lines:   make(chan string, 64),
		scanErr: make(chan error, 1),
		stderr:  make(chan []byte, 1),
		nextID:  1,
	}
	go func() {
		scanner := bufio.NewScanner(stdout)
		scanner.Buffer(make([]byte, 64*1024), 16*1024*1024)
		for scanner.Scan() {
			client.lines <- scanner.Text()
		}
		client.scanErr <- scanner.Err()
		close(client.lines)
	}()
	go func() {
		data, _ := io.ReadAll(stderr)
		client.stderr <- data
	}()
	return client, nil
}

func (c *mcpClient) request(method string, params map[string]any) (map[string]any, error) {
	id := c.nextID
	c.nextID++
	request := map[string]any{
		"jsonrpc": "2.0",
		"id":      id,
		"method":  method,
		"params":  params,
	}
	if err := json.NewEncoder(c.stdin).Encode(request); err != nil {
		return nil, fmt.Errorf("send MCP %s: %w", method, err)
	}
	deadline := time.NewTimer(30 * time.Second)
	defer deadline.Stop()
	for {
		select {
		case line, ok := <-c.lines:
			if !ok {
				var stderr []byte
				select {
				case stderr = <-c.stderr:
				default:
				}
				return nil, fmt.Errorf("MCP server exited before %s response: %s", method, strings.TrimSpace(string(stderr)))
			}
			var response map[string]json.RawMessage
			if err := json.Unmarshal([]byte(line), &response); err != nil {
				return nil, fmt.Errorf("MCP server emitted non-JSON stdout %q: %w", line, err)
			}
			var responseID int
			if err := json.Unmarshal(response["id"], &responseID); err != nil || responseID != id {
				continue
			}
			if raw, ok := response["error"]; ok {
				return nil, fmt.Errorf("MCP %s error: %s", method, raw)
			}
			var result map[string]any
			if err := json.Unmarshal(response["result"], &result); err != nil {
				return nil, fmt.Errorf("decode MCP %s result: %w", method, err)
			}
			return result, nil
		case <-deadline.C:
			return nil, fmt.Errorf("timed out waiting for MCP %s response", method)
		}
	}
}

func (c *mcpClient) notify(method string, params map[string]any) error {
	return json.NewEncoder(c.stdin).Encode(map[string]any{
		"jsonrpc": "2.0",
		"method":  method,
		"params":  params,
	})
}

func (c *mcpClient) list(method, key string) ([]map[string]any, error) {
	items := make([]map[string]any, 0)
	params := map[string]any{}
	for {
		result, err := c.request(method, params)
		if err != nil {
			return nil, err
		}
		page, _ := result[key].([]any)
		for _, raw := range page {
			item, ok := raw.(map[string]any)
			if ok {
				items = append(items, item)
			}
		}
		cursor, _ := result["nextCursor"].(string)
		if cursor == "" {
			return items, nil
		}
		params = map[string]any{"cursor": cursor}
	}
}

func (c *mcpClient) close() {
	if c.stdin != nil {
		_ = c.stdin.Close()
	}
	done := make(chan error, 1)
	go func() { done <- c.cmd.Wait() }()
	select {
	case <-done:
	case <-time.After(8 * time.Second):
		_ = c.cmd.Process.Kill()
		<-done
	}
}

func resolveExecutable(value string) (string, error) {
	if filepath.IsAbs(value) || strings.ContainsRune(value, filepath.Separator) {
		path, err := filepath.Abs(value)
		if err != nil {
			return "", err
		}
		info, err := os.Stat(path)
		if err != nil || info.IsDir() {
			return "", fmt.Errorf("TOKN executable not found: %s; install v0.3.158 or pass --tokn <path>", value)
		}
		return path, nil
	}
	path, err := exec.LookPath(value)
	if err != nil {
		return "", fmt.Errorf("TOKN executable %q not found on PATH; install v0.3.158 or pass --tokn <path>", value)
	}
	return path, nil
}

func isolatedEnv(home string) ([]string, error) {
	toknHome := filepath.Join(home, "tokn-home")
	if err := os.MkdirAll(toknHome, 0700); err != nil {
		return nil, err
	}
	values := make(map[string]string)
	for _, entry := range os.Environ() {
		key, value, ok := strings.Cut(entry, "=")
		if ok {
			values[strings.ToUpper(key)] = value
		}
	}
	values["HOME"] = home
	values["USERPROFILE"] = home
	values["TOKN_HOME"] = toknHome
	values["TOKN_NO_REGISTER"] = "1"
	values["TOKN_NO_UPDATE_CHECK"] = "1"
	keys := make([]string, 0, len(values))
	for key := range values {
		keys = append(keys, key)
	}
	// Environment ordering is not semantically significant.
	result := make([]string, 0, len(values))
	for _, key := range keys {
		result = append(result, key+"="+values[key])
	}
	return result, nil
}

func run(tokn, cwd string, env []string, args ...string) error {
	_, err := runOutput(tokn, cwd, env, args...)
	return err
}

func runOutput(tokn, cwd string, env []string, args ...string) ([]byte, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 45*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, tokn, args...)
	cmd.Dir = cwd
	cmd.Env = env
	output, err := cmd.CombinedOutput()
	if ctx.Err() == context.DeadlineExceeded {
		return nil, fmt.Errorf("TOKN command timed out: %s", strings.Join(args, " "))
	}
	if err != nil {
		return nil, fmt.Errorf("TOKN command %s failed: %w\n%s", strings.Join(args, " "), err, output)
	}
	return output, nil
}

func readJSONFile(path string) (map[string]any, error) {
	data, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	var value map[string]any
	if err := json.Unmarshal(data, &value); err != nil {
		return nil, err
	}
	return value, nil
}

func hasServer(config map[string]any, name string) bool {
	servers, _ := config["mcpServers"].(map[string]any)
	_, ok := servers[name]
	return ok
}

func copyFile(source, destination string) error {
	data, err := os.ReadFile(source)
	if err != nil {
		return err
	}
	return os.WriteFile(destination, data, 0600)
}

func findString(value any, key string) string {
	switch typed := value.(type) {
	case map[string]any:
		if found, ok := typed[key].(string); ok {
			return found
		}
		for _, child := range typed {
			if found := findString(child, key); found != "" {
				return found
			}
		}
	case []any:
		for _, child := range typed {
			if found := findString(child, key); found != "" {
				return found
			}
		}
	case string:
		var decoded any
		if json.Unmarshal([]byte(typed), &decoded) == nil {
			return findString(decoded, key)
		}
	}
	return ""
}

func sortedKeys(values map[string]bool) []string {
	keys := make([]string, 0, len(values))
	for key := range values {
		keys = append(keys, key)
	}
	sort.Strings(keys)
	return keys
}
