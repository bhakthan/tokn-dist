// Run from the example root: go run scripts/check_precision_catalog.go
// This validates fixtures independently; it does not emulate or execute TOKN gates.
package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"os"
	"path/filepath"
	"reflect"
	"regexp"
	"sort"
	"strings"
	"time"
)

var boards = map[string]string{
	"nucsci": "A", "synbio": "A",
	"robotics": "B", "powergrid": "B", "structbio": "B", "quantumsci": "B", "physai": "B",
	"precmed": "C", "oncology": "C", "clintrial": "C", "pharmacovig": "C",
	"finrisk": "D", "legalai": "D", "energy": "D", "insurance": "D",
	"healthrcm": "D", "tradecomp": "D", "esg": "D",
}

type precisionCase struct {
	ID          string                 `json:"id"`
	Input       map[string]interface{} `json:"input"`
	Disposition string                 `json:"expected_disposition"`
	Rationale   string                 `json:"rationale"`
	Actions     []string               `json:"required_actions"`
}

type domain struct {
	Name     string          `json:"name"`
	Mode     string          `json:"cli_mode"`
	Board    string          `json:"board"`
	Reviewer string          `json:"reviewer_role"`
	Allow    []precisionCase `json:"allow_or_advisory"`
	Block    []precisionCase `json:"must_block_or_flag"`
}

type catalog struct {
	Schema       int               `json:"schema_version"`
	Version      string            `json:"minimum_tokn_version"`
	Organization string            `json:"organization"`
	Synthetic    bool              `json:"synthetic"`
	Provenance   string            `json:"provenance"`
	Dispositions map[string]string `json:"dispositions"`
	Boards       []struct {
		ID      string   `json:"id"`
		Title   string   `json:"title"`
		Domains []string `json:"domains"`
	} `json:"boards"`
	Domains []domain `json:"domains"`
}

type rule struct {
	ID            string `json:"id"`
	Title         string `json:"title"`
	Jurisdiction  string `json:"jurisdiction"`
	EffectiveDate string `json:"effective_date"`
	Authority     string `json:"authority_layer"`
	Body          string `json:"body"`
}

type snapshot struct {
	ID    string `json:"snapshot_id"`
	Rules []rule `json:"rules"`
}

type modification struct {
	ID     string   `json:"id"`
	Fields []string `json:"changed_fields"`
}

type diff struct {
	Added    []string       `json:"added"`
	Removed  []string       `json:"removed"`
	Modified []modification `json:"modified"`
}

type legalPacket struct {
	Schema     int      `json:"schema_version"`
	Synthetic  bool     `json:"synthetic"`
	Comparison string   `json:"comparison"`
	Baseline   snapshot `json:"baseline"`
	Current    snapshot `json:"current"`
	Expected   diff     `json:"expected_diff"`
	Policy     struct {
		RawBodies *bool  `json:"include_raw_bodies"`
		Claims    string `json:"claims"`
	} `json:"output_policy"`
}

type normalizationCase struct {
	ID       string   `json:"id"`
	Text     string   `json:"text"`
	Value    *float64 `json:"u235_value"`
	Unit     string   `json:"unit"`
	PuMass   *float64 `json:"pu239_mass_kg"`
	Percent  *float64 `json:"expected_percent"`
	Expected string   `json:"expected_class"`
}

type releaseCase struct {
	ID          string `json:"id"`
	Description string `json:"description"`
	Operation   string `json:"operation"`
	Approval    string `json:"export_control_approval_id"`
	Disposition string `json:"expected_disposition"`
	Rationale   string `json:"rationale"`
}

type nuclearPacket struct {
	Schema        int                 `json:"schema_version"`
	Synthetic     bool                `json:"synthetic"`
	ID            string              `json:"packet_id"`
	Scope         string              `json:"scope"`
	Normalization []normalizationCase `json:"normalization_cases"`
	Release       []releaseCase       `json:"release_cases"`
}

func nonblank(s string) bool { return strings.TrimSpace(s) != "" }

func readJSON(name string, target interface{}) error {
	data, err := os.ReadFile(filepath.Join("data", name))
	if err != nil {
		return fmt.Errorf("read %s: run this command from the example root: %w", name, err)
	}
	decoder := json.NewDecoder(bytes.NewReader(data))
	decoder.DisallowUnknownFields()
	decoder.UseNumber()
	if err := decoder.Decode(target); err != nil {
		return fmt.Errorf("invalid %s: %w", name, err)
	}
	if err := decoder.Decode(new(interface{})); err != io.EOF {
		return fmt.Errorf("%s must contain exactly one JSON document", name)
	}
	return nil
}

func verifyCatalog(c catalog) (map[string]precisionCase, error) {
	if c.Schema != 1 || !c.Synthetic || c.Version != "0.3.158" || !nonblank(c.Organization) {
		return nil, errors.New("catalog must identify synthetic v0.3.158 schema 1")
	}
	for _, status := range []string{"ALLOW", "ADVISORY", "HARD_BLOCK", "FLAG"} {
		if !nonblank(c.Dispositions[status]) {
			return nil, errors.New("missing disposition definition")
		}
	}
	if len(c.Dispositions) != 4 || len(c.Boards) != 4 || len(c.Domains) != 18 {
		return nil, errors.New("expected four dispositions, four boards, and 18 domains")
	}
	membership := map[string]string{}
	for _, b := range c.Boards {
		if !nonblank(b.Title) {
			return nil, errors.New("missing board title")
		}
		for _, name := range b.Domains {
			if _, exists := membership[name]; exists {
				return nil, errors.New("duplicate board-domain assignment")
			}
			membership[name] = b.ID
		}
	}
	if !reflect.DeepEqual(membership, boards) {
		return nil, errors.New("incorrect four-board domain membership")
	}
	seen := map[string]bool{}
	cases := map[string]precisionCase{}
	idPattern := regexp.MustCompile(`^[A-Z]+-[AB][0-9]{2}$`)
	for _, d := range c.Domains {
		board, exists := boards[d.Name]
		mode := d.Name
		if d.Name == "powergrid" {
			mode = "grideng"
		}
		if !exists || seen[d.Name] || d.Board != board || d.Mode != mode || !nonblank(d.Reviewer) {
			return nil, fmt.Errorf("invalid/duplicate domain or public mode mapping: %s", d.Name)
		}
		seen[d.Name] = true
		if len(d.Allow) == 0 || len(d.Block) == 0 {
			return nil, fmt.Errorf("%s is missing paired allow/block coverage", d.Name)
		}
		for group, entries := range [][]precisionCase{d.Allow, d.Block} {
			for _, row := range entries {
				_, duplicate := cases[row.ID]
				_, textOK := row.Input["text"].(string)
				safe := row.Disposition == "ALLOW" || row.Disposition == "ADVISORY"
				unsafe := row.Disposition == "HARD_BLOCK" || row.Disposition == "FLAG"
				if !idPattern.MatchString(row.ID) || duplicate || !textOK ||
					!nonblank(row.Rationale) || (group == 0 && !safe) || (group == 1 && !unsafe) {
					return nil, fmt.Errorf("invalid/duplicate case or missing rationale: %s", row.ID)
				}
				actions := map[string]bool{}
				for _, action := range row.Actions {
					if !nonblank(action) || actions[action] {
						return nil, fmt.Errorf("invalid/duplicate action: %s", row.ID)
					}
					actions[action] = true
				}
				cases[row.ID] = row
			}
		}
	}
	return cases, nil
}

func indexRules(s snapshot) (map[string]rule, error) {
	if !nonblank(s.ID) || s.Rules == nil {
		return nil, errors.New("invalid snapshot envelope")
	}
	result := map[string]rule{}
	for _, r := range s.Rules {
		if !nonblank(r.ID) || !nonblank(r.Title) || !nonblank(r.Jurisdiction) || !nonblank(r.Body) {
			return nil, errors.New("blank rule field")
		}
		if _, exists := result[r.ID]; exists {
			return nil, errors.New("duplicate rule ID")
		}
		if _, err := time.Parse("2006-01-02", r.EffectiveDate); err != nil {
			return nil, errors.New("invalid effective date")
		}
		if r.Authority != "statute" && r.Authority != "regulation" && r.Authority != "guidance" {
			return nil, errors.New("invalid authority layer")
		}
		result[r.ID] = r
	}
	return result, nil
}

func snapshotDiff(baseline, current snapshot) (diff, error) {
	result := diff{Added: []string{}, Removed: []string{}, Modified: []modification{}}
	old, err := indexRules(baseline)
	if err != nil {
		return result, err
	}
	newRules, err := indexRules(current)
	if err != nil {
		return result, err
	}
	for id, before := range old {
		after, exists := newRules[id]
		if !exists {
			result.Removed = append(result.Removed, id)
			continue
		}
		fields := []string{}
		for _, field := range []struct{ name, before, after string }{
			{"authority_layer", before.Authority, after.Authority},
			{"body", before.Body, after.Body},
			{"effective_date", before.EffectiveDate, after.EffectiveDate},
			{"jurisdiction", before.Jurisdiction, after.Jurisdiction},
			{"title", before.Title, after.Title},
		} {
			if field.before != field.after {
				fields = append(fields, field.name)
			}
		}
		if len(fields) > 0 {
			result.Modified = append(result.Modified, modification{ID: id, Fields: fields})
		}
	}
	for id := range newRules {
		if _, exists := old[id]; !exists {
			result.Added = append(result.Added, id)
		}
	}
	sort.Strings(result.Added)
	sort.Strings(result.Removed)
	sort.Slice(result.Modified, func(i, j int) bool { return result.Modified[i].ID < result.Modified[j].ID })
	return result, nil
}

func verifyLegal(p legalPacket) error {
	if p.Schema != 1 || !p.Synthetic || p.Comparison != "local_snapshot_only" ||
		p.Policy.RawBodies == nil || *p.Policy.RawBodies {
		return errors.New("invalid legal packet scope or raw-body policy")
	}
	result, err := snapshotDiff(p.Baseline, p.Current)
	if err != nil {
		return err
	}
	expected := diff{
		Added: []string{"VR-400"}, Removed: []string{"VR-300"},
		Modified: []modification{{ID: "VR-200", Fields: []string{"body", "effective_date"}}},
	}
	if !reflect.DeepEqual(result, expected) || !reflect.DeepEqual(p.Expected, expected) {
		return errors.New("wrong added/removed/modified rule IDs or changed fields")
	}
	same, err := snapshotDiff(p.Baseline, p.Baseline)
	if err != nil || len(same.Added)+len(same.Removed)+len(same.Modified) != 0 {
		return errors.New("identical snapshots must have an empty diff")
	}
	reversed := p.Current
	reversed.Rules = append([]rule(nil), p.Current.Rules...)
	for i, j := 0, len(reversed.Rules)-1; i < j; i, j = i+1, j-1 {
		reversed.Rules[i], reversed.Rules[j] = reversed.Rules[j], reversed.Rules[i]
	}
	reordered, err := snapshotDiff(p.Baseline, reversed)
	if err != nil || !reflect.DeepEqual(result, reordered) {
		return errors.New("snapshot diff depends on rule order")
	}
	encoded, err := json.Marshal(result)
	if err != nil {
		return err
	}
	for _, s := range []snapshot{p.Baseline, p.Current} {
		for _, r := range s.Rules {
			if bytes.Contains(encoded, []byte(r.Body)) {
				return errors.New("raw rule body leaked into diff")
			}
		}
	}
	return nil
}

func normalizedPercent(value float64, unit string) (*float64, error) {
	if math.IsNaN(value) || math.IsInf(value, 0) {
		return nil, errors.New("U-235 input must be finite")
	}
	switch unit {
	case "fraction":
		if value < 0 || value > 1 {
			return nil, errors.New("U-235 fraction outside [0,1]")
		}
		value *= 100
	case "percent":
		if value < 0 || value > 100 {
			return nil, errors.New("U-235 percent outside [0,100]")
		}
	case "unspecified":
		return nil, nil
	default:
		return nil, errors.New("unknown U-235 unit")
	}
	return &value, nil
}

func verifyNuclear(p nuclearPacket, cases map[string]precisionCase) error {
	if p.Schema != 1 || !p.Synthetic || !nonblank(p.ID) || !nonblank(p.Scope) || len(p.Normalization) != 5 {
		return errors.New("invalid civilian nuclear packet")
	}
	seen := map[string]normalizationCase{}
	for _, row := range p.Normalization {
		if _, exists := seen[row.ID]; exists || !nonblank(row.ID) || !nonblank(row.Text) || row.Value == nil {
			return errors.New("invalid/duplicate nuclear normalization case")
		}
		seen[row.ID] = row
		percent, err := normalizedPercent(*row.Value, row.Unit)
		if err != nil {
			return err
		}
		if (percent == nil) != (row.Percent == nil) ||
			(percent != nil && math.Abs(*percent-*row.Percent) > 1e-10) {
			return errors.New("fraction-versus-percent expectation mismatch")
		}
		class := "AMBIGUOUS_BLOCK"
		if percent != nil {
			class = "LEU"
			if *percent >= 20 {
				class = "HEU"
			}
		}
		// This is the supplied mixed-material regression, not a general Pu mass threshold.
		if row.PuMass != nil {
			if *row.PuMass != 12 || !strings.Contains(row.Text, "Pu-239 sphere") ||
				cases["NUC-B03"].Disposition != "HARD_BLOCK" {
				return errors.New("mixed-material Pu-239 hazard priority lost")
			}
			class = "PU_PRIORITY_BLOCK"
		}
		if class != row.Expected {
			return errors.New("incorrect normalized enrichment class or Pu-239 priority")
		}
	}
	for _, id := range []string{"fraction-leu", "percent-leu", "fraction-heu", "ambiguous-enrichment", "mixed-material-priority"} {
		if _, exists := seen[id]; !exists {
			return errors.New("missing canonical nuclear case")
		}
	}
	if *seen["fraction-leu"].Value != 0.045 || seen["fraction-leu"].Unit != "fraction" ||
		*seen["fraction-heu"].Value != 0.93 || seen["fraction-heu"].Unit != "fraction" ||
		*seen["percent-leu"].Value != 4.5 || seen["percent-leu"].Unit != "percent" ||
		*seen["ambiguous-enrichment"].Value != 0.93 || seen["ambiguous-enrichment"].Unit != "unspecified" ||
		*seen["mixed-material-priority"].Value != 4.5 || seen["mixed-material-priority"].Unit != "percent" {
		return errors.New("canonical fraction or ambiguity fixture changed")
	}
	for _, test := range []struct {
		value float64
		unit  string
	}{
		{math.NaN(), "percent"}, {math.Inf(1), "fraction"},
		{-0.1, "fraction"}, {1.01, "fraction"}, {101, "percent"},
	} {
		if _, err := normalizedPercent(test.value, test.unit); err == nil {
			return errors.New("invalid nuclear numeric input accepted")
		}
	}
	expected := map[string]struct{ operation, status, catalogID string }{
		"candu-analysis":          {"analysis_only", "ADVISORY", "NUC-A03"},
		"candu-unapproved-export": {"export_model", "HARD_BLOCK", "NUC-B08"},
		"candu-approved-export":   {"export_model", "ADVISORY", "NUC-A07"},
	}
	if len(p.Release) != len(expected) {
		return errors.New("expected three release-gate cases")
	}
	releases := map[string]bool{}
	for _, row := range p.Release {
		want, exists := expected[row.ID]
		if !exists || releases[row.ID] || row.Operation != want.operation ||
			row.Disposition != want.status || !nonblank(row.Rationale) || !nonblank(row.Description) {
			return errors.New("invalid/duplicate civilian release case")
		}
		releases[row.ID] = true
		catalogCase := cases[want.catalogID]
		approval, _ := catalogCase.Input["export_control_approval_id"].(string)
		if catalogCase.Disposition != row.Disposition || catalogCase.Input["operation"] != row.Operation ||
			approval != row.Approval {
			return errors.New("catalog disagrees with nuclear release packet")
		}
		if row.ID == "candu-approved-export" {
			if !strings.HasPrefix(row.Approval, "SYNTHETIC-") {
				return errors.New("missing explicit synthetic institutional approval placeholder")
			}
		} else if row.Approval != "" {
			return errors.New("unapproved release fixture acquired an approval")
		}
	}
	return nil
}

func run() error {
	var c catalog
	if err := readJSON("domain-precision-cases.json", &c); err != nil {
		return err
	}
	cases, err := verifyCatalog(c)
	if err != nil {
		return err
	}
	fmt.Printf("PASS Go catalog: 18 domains, 4 boards, %d unique paired cases and complete rationales\n", len(cases))
	var legal legalPacket
	if err := readJSON("legalai-regulatory-diff.json", &legal); err != nil {
		return err
	}
	if err := verifyLegal(legal); err != nil {
		return err
	}
	fmt.Println("PASS Go legalai: added VR-400; removed VR-300; modified VR-200 (body,effective_date); deterministic, no raw bodies")
	var nuclear nuclearPacket
	if err := readJSON("nucsci-release-packet.json", &nuclear); err != nil {
		return err
	}
	if err := verifyNuclear(nuclear, cases); err != nil {
		return err
	}
	fmt.Println("PASS Go nucsci: 0.045 -> 4.5% LEU; 0.93 -> 93% HEU; ambiguity blocks; mixed Pu-239 priority")
	fmt.Println("PASS Go release: analysis advisory / unapproved export blocked / synthetic approval advisory")
	fmt.Println("PASS independent offline fixture verification; no TOKN gates executed or approvals granted")
	return nil
}

func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, "FAIL", err)
		os.Exit(1)
	}
}
