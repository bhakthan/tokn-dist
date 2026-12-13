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
	"sort"
	"strings"
	"time"
)

type mcpResponse struct {
	JSONRPC string          `json:"jsonrpc"`
	ID      *int            `json:"id"`
	Result  json.RawMessage `json:"result"`
	Error   json.RawMessage `json:"error"`
}

type mcpClient struct {
	cmd    *exec.Cmd
	stdin  io.WriteCloser
	lines  chan []byte
	cancel context.CancelFunc
	stderr bytes.Buffer
	nextID int
}

func main() {
	toknArg := flag.String("tokn", "tokn", "TOKN CLI executable or path")
	flag.Parse()

	binary, err := resolveBinary(*toknArg)
	if err != nil {
		fail(err)
	}
	root, err := os.Getwd()
	if err != nil {
		fail(err)
	}
	tempRoot, err := os.MkdirTemp(root, ".codex-mcp-verify-")
	if err != nil {
		fail(fmt.Errorf("create isolated directory under %s: %w", root, err))
	}
	defer os.RemoveAll(tempRoot)

	if err := verifyCase(binary, root, tempRoot, "powergrid", "US", false); err != nil {
		fail(err)
	}
	if err := verifyCase(binary, root, tempRoot, "physai-airgap", "LOCAL", true); err != nil {
		fail(err)
	}
	fmt.Println("PASS isolated temporary home cleaned under the example directory")
	fmt.Println("ALL CHECKS PASSED")
}

func fail(err error) {
	fmt.Fprintln(os.Stderr, "FAIL:", err)
	os.Exit(1)
}

func resolveBinary(value string) (string, error) {
	if strings.ContainsAny(value, `/\`) {
		absolute, err := filepath.Abs(value)
		if err != nil {
			return "", err
		}
		if _, err := os.Stat(absolute); err != nil {
			return "", fmt.Errorf("TOKN CLI not found at %q: install v0.3.158+ from https://github.com/bhakthan/tokn-dist/releases, verify SHA256SUMS, and retry", absolute)
		}
		return absolute, nil
	}
	path, err := exec.LookPath(value)
	if err != nil {
		return "", fmt.Errorf("TOKN CLI %q is not on PATH: install v0.3.158+ from https://github.com/bhakthan/tokn-dist/releases, verify SHA256SUMS, and retry", value)
	}
	return path, nil
}

func environment(home, region string) []string {
	values := map[string]string{
		"HOME":                 home,
		"USERPROFILE":          home,
		"TOKN_HOME":            home,
		"APPDATA":              home,
		"LOCALAPPDATA":         home,
		"XDG_CONFIG_HOME":      home,
		"TMP":                  home,
		"TEMP":                 home,
		"TMPDIR":               home,
		"TOKN_NO_REGISTER":     "1",
		"TOKN_NO_UPDATE_CHECK": "1",
		"TOKN_LOG_LEVEL":       "quiet",
		"TOKN_LOG_FILE":        filepath.Join(home, "tokn.log"),
	}
	if region != "" {
		values["TOKN_SOVEREIGNTY"] = region
	}
	var result []string
	for _, entry := range os.Environ() {
		name, _, ok := strings.Cut(entry, "=")
		if !ok {
			continue
		}
		if _, replaced := values[strings.ToUpper(name)]; !replaced {
			result = append(result, entry)
		}
	}
	for name, value := range values {
		result = append(result, name+"="+value)
	}
	sort.Strings(result)
	return result
}

func readSnapshot(root, filename string) (map[string]any, string, error) {
	path := filepath.Join(root, "data", filename)
	content, err := os.ReadFile(path)
	if err != nil {
		return nil, "", err
	}
	var snapshot map[string]any
	if err := json.Unmarshal(content, &snapshot); err != nil {
		return nil, "", fmt.Errorf("decode %s: %w", filename, err)
	}
	tools, ok := snapshot["authorized_tools"].([]any)
	if !ok || len(tools) == 0 {
		return nil, "", fmt.Errorf("%s has no authorized_tools", filename)
	}
	return snapshot, path, nil
}

func verifyCase(binary, root, tempRoot, name, region string, local bool) error {
	filename := "powergrid-codex-snapshot.json"
	if local {
		filename = "physai-airgap-snapshot.json"
	}
	snapshot, snapshotPath, err := readSnapshot(root, filename)
	if err != nil {
		return err
	}
	if local && snapshot["air_gap"] != true {
		return errors.New("physai snapshot must require air-gap routing")
	}

	home, err := os.MkdirTemp(tempRoot, name+"-home-")
	if err != nil {
		return err
	}
	defer os.RemoveAll(home)

	client, err := startMCP(binary, home, region)
	if err != nil {
		return err
	}
	defer client.close()

	if err := client.initialize(); err != nil {
		return err
	}
	resourceCount, err := client.checkToolsAndResources()
	if err != nil {
		return err
	}
	fmt.Printf("PASS %s MCP initialize/tools/list/resources/list: 4 route tools, %d resources\n", name, resourceCount)

	mcpPlan, err := client.routeHarness(snapshot)
	if err != nil {
		return err
	}
	cliPlan, err := runCLI(binary, snapshotPath, home, region, local)
	if err != nil {
		return err
	}
	if err := validateAdvisory(name+" CLI", cliPlan); err != nil {
		return err
	}
	if err := validateAdvisory(name+" MCP", mcpPlan); err != nil {
		return err
	}
	if cliPlan.PlanHash == "" || cliPlan.PlanHash != mcpPlan.PlanHash {
		return fmt.Errorf("%s plan_hash mismatch: CLI=%q MCP=%q", name, cliPlan.PlanHash, mcpPlan.PlanHash)
	}
	fmt.Printf("PASS %s CLI/MCP plan_hash %s\n", name, cliPlan.PlanHash)

	if local {
		expected := []string{"local_retrieval", "spill_and_slice", "compact_with_pins", "subagent_isolate"}
		if !equalStrings(cliPlan.Context.Operations, expected) {
			return fmt.Errorf("physai context order mismatch: %v", cliPlan.Context.Operations)
		}
		if cliPlan.Context.RemoteEmbeddingsAllowed || cliPlan.Context.Feasible != true {
			return errors.New("physai air-gap route is infeasible or permits remote embeddings")
		}
		if cliPlan.Token.SelectedDeploymentID == "remote-frontier" {
			return errors.New("physai air-gap selected the remote candidate")
		}
		fmt.Println("PASS physai air-gap keeps context local and orders all four operations")
	}
	return nil
}

func startMCP(binary, home, region string) (*mcpClient, error) {
	ctx, cancel := context.WithTimeout(context.Background(), 90*time.Second)
	cmd := exec.CommandContext(
		ctx,
		binary,
		"serve",
		"--mode",
		"mcp",
		"--profile",
		"simple",
		"--tools",
		"route_",
		"--tool-prefix",
		"tokn_",
	)
	cmd.Dir = home
	cmd.Env = environment(home, region)
	stdin, err := cmd.StdinPipe()
	if err != nil {
		cancel()
		return nil, err
	}
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		cancel()
		return nil, err
	}
	client := &mcpClient{
		cmd:    cmd,
		stdin:  stdin,
		lines:  make(chan []byte, 16),
		cancel: cancel,
	}
	cmd.Stderr = &client.stderr
	if err := cmd.Start(); err != nil {
		cancel()
		return nil, fmt.Errorf("start TOKN MCP server: %w", err)
	}
	go func() {
		reader := bufio.NewReader(stdout)
		for {
			line, err := reader.ReadBytes('\n')
			if len(line) > 0 {
				client.lines <- line
			}
			if err != nil {
				close(client.lines)
				return
			}
		}
	}()
	return client, nil
}

func (client *mcpClient) close() {
	_ = client.stdin.Close()
	client.cancel()
	_ = client.cmd.Wait()
}

func (client *mcpClient) send(message any) error {
	encoded, err := json.Marshal(message)
	if err != nil {
		return err
	}
	encoded = append(encoded, '\n')
	_, err = client.stdin.Write(encoded)
	return err
}

func (client *mcpClient) request(method string, params any, target any) error {
	client.nextID++
	id := client.nextID
	if err := client.send(map[string]any{
		"jsonrpc": "2.0",
		"id":      id,
		"method":  method,
		"params":  params,
	}); err != nil {
		return err
	}
	timer := time.NewTimer(30 * time.Second)
	defer timer.Stop()
	for {
		select {
		case <-timer.C:
			return fmt.Errorf("timed out waiting for MCP %s", method)
		case line, ok := <-client.lines:
			if !ok {
				return fmt.Errorf("TOKN MCP server closed stdout while handling %s: %s", method, strings.TrimSpace(client.stderr.String()))
			}
			var response mcpResponse
			if err := json.Unmarshal(line, &response); err != nil {
				continue
			}
			if response.ID == nil || *response.ID != id {
				continue
			}
			if len(response.Error) > 0 && string(response.Error) != "null" {
				return fmt.Errorf("MCP %s error: %s", method, response.Error)
			}
			if err := json.Unmarshal(response.Result, target); err != nil {
				return fmt.Errorf("decode MCP %s result: %w", method, err)
			}
			return nil
		}
	}
}

func (client *mcpClient) notify(method string, params any) error {
	return client.send(map[string]any{
		"jsonrpc": "2.0",
		"method":  method,
		"params":  params,
	})
}

func (client *mcpClient) initialize() error {
	var result struct {
		ServerInfo struct {
			Name    string `json:"name"`
			Version string `json:"version"`
		} `json:"serverInfo"`
	}
	if err := client.request(
		"initialize",
		map[string]any{
			"protocolVersion": "2025-03-26",
			"capabilities":    map[string]any{},
			"clientInfo":      map[string]string{"name": "verify-codex-mcp-go", "version": "1.0"},
		},
		&result,
	); err != nil {
		return err
	}
	if result.ServerInfo.Name != "tokn" {
		return fmt.Errorf("unexpected MCP server name %q", result.ServerInfo.Name)
	}
	return client.notify("notifications/initialized", map[string]any{})
}

func (client *mcpClient) checkToolsAndResources() (int, error) {
	var toolsResult struct {
		Tools []struct {
			Name string `json:"name"`
		} `json:"tools"`
	}
	if err := client.request("tools/list", map[string]any{}, &toolsResult); err != nil {
		return 0, err
	}
	tools := make(map[string]bool)
	for _, tool := range toolsResult.Tools {
		tools[tool.Name] = true
	}
	expectedTools := []string{
		"tokn_route_context",
		"tokn_route_harness",
		"tokn_route_intelligence",
		"tokn_route_token",
	}
	for _, name := range expectedTools {
		if !tools[name] {
			return 0, fmt.Errorf("MCP tools/list omitted %s", name)
		}
	}
	if len(tools) != len(expectedTools) {
		return 0, fmt.Errorf("expected exactly four routing tools, got %d", len(tools))
	}

	var resourceResult struct {
		Resources []struct {
			URI string `json:"uri"`
		} `json:"resources"`
	}
	if err := client.request("resources/list", map[string]any{}, &resourceResult); err != nil {
		return 0, err
	}
	if len(resourceResult.Resources) != 214 {
		return len(resourceResult.Resources), fmt.Errorf("expected 214 MCP resources, got %d", len(resourceResult.Resources))
	}
	required := map[string]bool{
		"tokn://introspect/contract":     false,
		"tokn://lessons/harness-routing": false,
		"tokn://lessons/sovereignty":     false,
	}
	for _, resource := range resourceResult.Resources {
		if _, ok := required[resource.URI]; ok {
			required[resource.URI] = true
		}
	}
	for uri, found := range required {
		if !found {
			return len(resourceResult.Resources), fmt.Errorf("MCP resources/list omitted %s", uri)
		}
	}
	return len(resourceResult.Resources), nil
}

type routePlan struct {
	PlanHash           string `json:"plan_hash"`
	Status             string `json:"status"`
	ExecutionAuthority string `json:"execution_authority"`
	Token              struct {
		SelectedDeploymentID string `json:"selected_deployment_id"`
	} `json:"token_routing"`
	Context struct {
		Feasible                bool     `json:"feasible"`
		RemoteEmbeddingsAllowed bool     `json:"remote_embeddings_allowed"`
		Operations              []string `json:"-"`
	} `json:"context_routing"`
}

func (plan *routePlan) UnmarshalJSON(data []byte) error {
	type alias routePlan
	var decoded struct {
		*alias
		Context struct {
			Feasible                bool `json:"feasible"`
			RemoteEmbeddingsAllowed bool `json:"remote_embeddings_allowed"`
			Operations              []struct {
				Op string `json:"op"`
			} `json:"operations"`
		} `json:"context_routing"`
	}
	decoded.alias = (*alias)(plan)
	if err := json.Unmarshal(data, &decoded); err != nil {
		return err
	}
	plan.Context.Feasible = decoded.Context.Feasible
	plan.Context.RemoteEmbeddingsAllowed = decoded.Context.RemoteEmbeddingsAllowed
	for _, operation := range decoded.Context.Operations {
		plan.Context.Operations = append(plan.Context.Operations, operation.Op)
	}
	return nil
}

func (client *mcpClient) routeHarness(snapshot map[string]any) (*routePlan, error) {
	var result struct {
		IsError           bool            `json:"isError"`
		StructuredContent json.RawMessage `json:"structuredContent"`
		Content           []struct {
			Type string `json:"type"`
			Text string `json:"text"`
		} `json:"content"`
	}
	if err := client.request(
		"tools/call",
		map[string]any{
			"name": "tokn_route_harness",
			"arguments": map[string]any{
				"snapshot": snapshot,
			},
		},
		&result,
	); err != nil {
		return nil, err
	}
	if result.IsError {
		if len(result.Content) > 0 {
			return nil, fmt.Errorf("tokn_route_harness failed: %s", result.Content[0].Text)
		}
		return nil, errors.New("tokn_route_harness returned isError")
	}
	data := result.StructuredContent
	if len(data) == 0 || string(data) == "null" {
		for _, item := range result.Content {
			if item.Type == "text" {
				data = []byte(item.Text)
				break
			}
		}
	}
	var plan routePlan
	if len(data) == 0 {
		return nil, errors.New("tokn_route_harness returned no plan")
	}
	if err := json.Unmarshal(data, &plan); err != nil {
		return nil, fmt.Errorf("decode MCP route plan: %w", err)
	}
	return &plan, nil
}

func runCLI(binary, snapshotPath, home, region string, local bool) (*routePlan, error) {
	args := []string{
		"route",
		"harness",
		"--snapshot",
		snapshotPath,
		"--external-host",
		"mcp",
		"--json",
	}
	if local {
		args = append(args, "--air-gap", "--sovereignty", "LOCAL")
	}
	cmd := exec.Command(binary, args...)
	cmd.Dir = home
	cmd.Env = environment(home, region)
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr
	if err := cmd.Run(); err != nil {
		return nil, fmt.Errorf("tokn %s failed: %w: %s", strings.Join(args, " "), err, strings.TrimSpace(stderr.String()))
	}
	var plan routePlan
	if err := json.Unmarshal(stdout.Bytes(), &plan); err != nil {
		return nil, fmt.Errorf("decode CLI route output: %w: %s", err, strings.TrimSpace(stderr.String()))
	}
	return &plan, nil
}

func validateAdvisory(label string, plan *routePlan) error {
	if plan.Status != "advisory" {
		return fmt.Errorf("%s status is %q, want advisory", label, plan.Status)
	}
	if plan.ExecutionAuthority != "advisory_only" {
		return fmt.Errorf("%s execution authority is %q, want advisory_only", label, plan.ExecutionAuthority)
	}
	if plan.PlanHash == "" {
		return fmt.Errorf("%s plan_hash is empty", label)
	}
	return nil
}

func equalStrings(left, right []string) bool {
	if len(left) != len(right) {
		return false
	}
	for i := range left {
		if left[i] != right[i] {
			return false
		}
	}
	return true
}
