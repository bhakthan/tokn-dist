//! Independent numerical cross-check for the Solstice scientific walkthrough.
//!
//! Re-derives, with the standard library only, the log-domain BAR root,
//! Zwanzig exponential averages, BAR analytical SEM, Student-t 95% interval
//! for replicas, and the O3 site calendar-day EPA top-10 RRF. Every value is
//! compared with the expected receipt within 1e-9.
//!
//! Build (from the walkthrough root):
//!   rustc -O scripts/check_fep_and_rrf.rs -o work/check_fep_and_rrf.exe
//! Run (from the walkthrough root):
//!   work\check_fep_and_rrf.exe

use std::collections::HashMap;
use std::fs;
use std::process::ExitCode;

const TOL: f64 = 1e-9;
const T_CRITICAL_TOOL: f64 = 4.303;
const O3_DESIGN_VALUE_PPB: f64 = 70.0;
const O3_EXPECTED_RRF: f64 = 0.5;
const O3_EXPECTED_FUTURE_DV: f64 = 35.0;
const O3_EXPECTED_PAIRS: usize = 20;
const O3_THRESHOLD_PPB: f64 = 60.0;
const O3_TOP_DAYS: usize = 10;
const O3_MIN_DAYS: usize = 5;

#[derive(Debug, Clone)]
enum Json {
    Null,
    Bool(bool),
    Num(f64),
    Str(String),
    Arr(Vec<Json>),
    Obj(Vec<(String, Json)>),
}

impl Json {
    fn get(&self, key: &str) -> Option<&Json> {
        match self {
            Json::Obj(items) => items.iter().find(|(k, _)| k == key).map(|(_, v)| v),
            _ => None,
        }
    }
    fn num(&self) -> Option<f64> {
        match self {
            Json::Num(x) => Some(*x),
            _ => None,
        }
    }
    fn boolean(&self) -> Option<bool> {
        match self {
            Json::Bool(b) => Some(*b),
            _ => None,
        }
    }
    fn text(&self) -> Option<&str> {
        match self {
            Json::Str(s) => Some(s.as_str()),
            _ => None,
        }
    }
    fn array(&self) -> Option<&Vec<Json>> {
        match self {
            Json::Arr(items) => Some(items),
            _ => None,
        }
    }
    fn number_list(&self) -> Option<Vec<f64>> {
        self.array()?.iter().map(|v| v.num()).collect()
    }
}

struct Parser<'a> {
    bytes: &'a [u8],
    pos: usize,
}

impl<'a> Parser<'a> {
    fn new(text: &'a str) -> Self {
        Parser { bytes: text.as_bytes(), pos: 0 }
    }

    fn skip_ws(&mut self) {
        while self.pos < self.bytes.len() && matches!(self.bytes[self.pos], b' ' | b'\t' | b'\n' | b'\r') {
            self.pos += 1;
        }
    }

    fn peek(&self) -> Option<u8> {
        self.bytes.get(self.pos).copied()
    }

    fn expect(&mut self, wanted: u8) -> Result<(), String> {
        self.skip_ws();
        if self.peek() == Some(wanted) {
            self.pos += 1;
            Ok(())
        } else {
            Err(format!("expected '{}' at byte {}", wanted as char, self.pos))
        }
    }

    fn parse_document(&mut self) -> Result<Json, String> {
        let value = self.value()?;
        self.skip_ws();
        if self.pos == self.bytes.len() {
            Ok(value)
        } else {
            Err(format!("trailing content at byte {}", self.pos))
        }
    }

    fn value(&mut self) -> Result<Json, String> {
        self.skip_ws();
        match self.peek() {
            Some(b'{') => self.object(),
            Some(b'[') => self.array(),
            Some(b'"') => Ok(Json::Str(self.string()?)),
            Some(b't') => self.literal("true", Json::Bool(true)),
            Some(b'f') => self.literal("false", Json::Bool(false)),
            Some(b'n') => self.literal("null", Json::Null),
            Some(c) if c == b'-' || c.is_ascii_digit() => self.number(),
            Some(c) => Err(format!("unexpected '{}' at byte {}", c as char, self.pos)),
            None => Err("unexpected end of JSON".to_string()),
        }
    }

    fn literal(&mut self, word: &str, value: Json) -> Result<Json, String> {
        if self.bytes[self.pos..].starts_with(word.as_bytes()) {
            self.pos += word.len();
            Ok(value)
        } else {
            Err(format!("bad literal at byte {}", self.pos))
        }
    }

    fn number(&mut self) -> Result<Json, String> {
        let start = self.pos;
        while self.pos < self.bytes.len()
            && matches!(self.bytes[self.pos], b'0'..=b'9' | b'-' | b'+' | b'.' | b'e' | b'E')
        {
            self.pos += 1;
        }
        let text = std::str::from_utf8(&self.bytes[start..self.pos]).map_err(|e| e.to_string())?;
        text.parse::<f64>()
            .map(Json::Num)
            .map_err(|_| format!("bad number '{}'", text))
    }

    fn string(&mut self) -> Result<String, String> {
        self.expect(b'"')?;
        let mut out: Vec<u8> = Vec::new();
        loop {
            let c = self.peek().ok_or("unterminated string")?;
            self.pos += 1;
            match c {
                b'"' => return String::from_utf8(out).map_err(|e| e.to_string()),
                b'\\' => {
                    let escaped = self.peek().ok_or("bad escape")?;
                    self.pos += 1;
                    out.push(match escaped {
                        b'n' => b'\n',
                        b't' => b'\t',
                        b'r' => b'\r',
                        other => other,
                    });
                }
                other => out.push(other),
            }
        }
    }

    fn array(&mut self) -> Result<Json, String> {
        self.expect(b'[')?;
        let mut items = Vec::new();
        self.skip_ws();
        if self.peek() == Some(b']') {
            self.pos += 1;
            return Ok(Json::Arr(items));
        }
        loop {
            items.push(self.value()?);
            self.skip_ws();
            match self.peek() {
                Some(b',') => self.pos += 1,
                Some(b']') => {
                    self.pos += 1;
                    return Ok(Json::Arr(items));
                }
                _ => return Err(format!("bad array at byte {}", self.pos)),
            }
        }
    }

    fn object(&mut self) -> Result<Json, String> {
        self.expect(b'{')?;
        let mut items = Vec::new();
        self.skip_ws();
        if self.peek() == Some(b'}') {
            self.pos += 1;
            return Ok(Json::Obj(items));
        }
        loop {
            self.skip_ws();
            let key = self.string()?;
            self.expect(b':')?;
            let value = self.value()?;
            items.push((key, value));
            self.skip_ws();
            match self.peek() {
                Some(b',') => self.pos += 1,
                Some(b'}') => {
                    self.pos += 1;
                    return Ok(Json::Obj(items));
                }
                _ => return Err(format!("bad object at byte {}", self.pos)),
            }
        }
    }
}

fn softplus(x: f64) -> f64 {
    x.max(0.0) + (-x.abs()).exp().ln_1p()
}

fn logsumexp(values: &[f64]) -> f64 {
    let top = values.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
    top + values.iter().map(|v| (v - top).exp()).sum::<f64>().ln()
}

fn fermi_minus(x: f64) -> f64 {
    if x >= 0.0 {
        let e = (-x).exp();
        e / (1.0 + e)
    } else {
        1.0 / (1.0 + x.exp())
    }
}

struct Bar {
    ddg: f64,
    zwanzig_forward: f64,
    zwanzig_reverse: f64,
    hysteresis: f64,
    sem: f64,
    overlap: bool,
}

fn bar(forward: &[f64], reverse: &[f64], temperature_k: f64, gas_kcal: f64) -> Bar {
    let rt = gas_kcal * temperature_k;
    let beta = 1.0 / rt;
    let m = (forward.len() as f64 / reverse.len() as f64).ln();

    let neg_f: Vec<f64> = forward.iter().map(|w| -beta * w).collect();
    let neg_r: Vec<f64> = reverse.iter().map(|w| -beta * w).collect();
    let zwanzig_forward = -rt * (logsumexp(&neg_f) - (forward.len() as f64).ln());
    let zwanzig_reverse = rt * (logsumexp(&neg_r) - (reverse.len() as f64).ln());

    let residual = |c: f64| -> f64 {
        let left: Vec<f64> = forward.iter().map(|w| -softplus(beta * (w - c) + m)).collect();
        let right: Vec<f64> = reverse.iter().map(|w| -softplus(beta * (w + c) - m)).collect();
        logsumexp(&left) - logsumexp(&right)
    };

    let f_min = forward.iter().cloned().fold(f64::INFINITY, f64::min);
    let r_min = reverse.iter().map(|w| -w).fold(f64::INFINITY, f64::min);
    let f_max = forward.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
    let r_max = reverse.iter().map(|w| -w).fold(f64::NEG_INFINITY, f64::max);
    let mut lo = f_min.min(r_min) - 10.0;
    let mut hi = f_max.max(r_max) + 10.0;
    for _ in 0..300 {
        let mid = 0.5 * (lo + hi);
        if residual(mid) < 0.0 {
            lo = mid;
        } else {
            hi = mid;
        }
        if hi - lo < 1e-13 {
            break;
        }
    }
    let ddg = 0.5 * (lo + hi);

    let mut information = 0.0;
    for w in forward {
        let f = fermi_minus(beta * (w - ddg) + m);
        information += f * (1.0 - f);
    }
    for w in reverse {
        let f = fermi_minus(beta * (w + ddg) - m);
        information += f * (1.0 - f);
    }

    let mut overlap = false;
    let mut sem = rt.max(1.0);
    if information > 1e-12 {
        let n_total = (forward.len() + reverse.len()) as f64;
        let n_pair = (forward.len() * reverse.len()) as f64;
        let variance = rt * rt * (1.0 / information - n_total / n_pair);
        if variance > 1e-12 * rt * rt {
            overlap = true;
            sem = variance.sqrt();
        }
    }
    Bar {
        ddg,
        zwanzig_forward,
        zwanzig_reverse,
        hysteresis: (zwanzig_forward - zwanzig_reverse).abs(),
        sem,
        overlap,
    }
}

fn close(name: &str, got: f64, want: f64) -> Result<(), String> {
    if (got - want).abs() <= TOL {
        Ok(())
    } else {
        Err(format!("{}: computed {:.15} vs expected {:.15}", name, got, want))
    }
}

fn check_bar_cases(doc: &Json, gas: f64, temperature: f64) -> Result<usize, String> {
    let cases = doc.get("cases").and_then(|c| c.array()).ok_or("kinase: no cases array")?;
    let mut count = 0;
    for case in cases {
        let id = case.get("id").and_then(|v| v.text()).ok_or("case without id")?;
        let expected = case.get("expected");
        if let (Some(fw), Some(rw)) = (
            case.get("forward_work_kcalmol").and_then(|v| v.number_list()),
            case.get("reverse_work_kcalmol").and_then(|v| v.number_list()),
        ) {
            let result = bar(&fw, &rw, temperature, gas);
            if let Some(e) = expected {
                let pairs = [
                    ("ddg_kcalmol", result.ddg),
                    ("ddg_forward_zwanzig_kcalmol", result.zwanzig_forward),
                    ("ddg_reverse_zwanzig_kcalmol", result.zwanzig_reverse),
                    ("hysteresis_kcalmol", result.hysteresis),
                    ("sem_kcalmol", result.sem),
                ];
                for (key, got) in pairs {
                    if let Some(want) = e.get(key).and_then(|v| v.num()) {
                        close(&format!("{} {}", id, key), got, want)?;
                    }
                }
                if let Some(placeholder) = e.get("sem_kcalmol_placeholder").and_then(|v| v.num()) {
                    close(&format!("{} placeholder", id), result.sem, placeholder)?;
                    if result.overlap {
                        return Err(format!("{}: placeholder SEM reported as overlap-qualified", id));
                    }
                }
                if let Some(want) = e.get("overlap_sufficient").and_then(|v| v.boolean()) {
                    if result.overlap != want {
                        return Err(format!("{}: overlap {} vs expected {}", id, result.overlap, want));
                    }
                }
            }
            println!(
                "PASS [rust-bar] {}: ddg {:.12} kcal/mol, overlap {}, hysteresis {:.6}",
                id, result.ddg, result.overlap, result.hysteresis
            );
            count += 1;
        } else if let Some(replicas) = case.get("replica_ddg_kcalmol").and_then(|v| v.number_list()) {
            let n = replicas.len() as f64;
            let mean = replicas.iter().sum::<f64>() / n;
            let mut sem = 0.0;
            if replicas.len() > 1 {
                let sample_var = replicas.iter().map(|v| (v - mean).powi(2)).sum::<f64>() / (n - 1.0);
                sem = sample_var.sqrt() / n.sqrt();
                if let Some(e) = expected {
                    if let Some(want) = e.get("ci95_half_width_kcalmol").and_then(|v| v.num()) {
                        close(&format!("{} CI", id), T_CRITICAL_TOOL * sem, want)?;
                    }
                }
            }
            if let Some(e) = expected {
                if let Some(want) = e.get("ddg_kcalmol").and_then(|v| v.num()) {
                    close(&format!("{} ddg", id), mean, want)?;
                }
                if let Some(want) = e.get("sem_kcalmol").and_then(|v| v.num()) {
                    close(&format!("{} SEM", id), sem, want)?;
                }
                if let (Some(rev), Some(want)) = (
                    case.get("reverse_replica_ddg_kcalmol").and_then(|v| v.number_list()),
                    e.get("hysteresis_kcalmol").and_then(|v| v.num()),
                ) {
                    let reverse_mean = rev.iter().sum::<f64>() / rev.len() as f64;
                    close(&format!("{} hysteresis", id), (mean + reverse_mean).abs(), want)?;
                }
            }
            println!("PASS [rust-replica] {}: mean {:.6}, SEM {:.10}, n={}", id, mean, sem, replicas.len());
            count += 1;
        }
    }
    Ok(count)
}

fn check_student_t() -> Result<(), String> {
    let exact = (722.0_f64 / 39.0).sqrt();
    if (exact - T_CRITICAL_TOOL).abs() >= 1e-3 {
        return Err(format!("Student-t table {} differs from exact {:.9}", T_CRITICAL_TOOL, exact));
    }
    println!(
        "PASS [rust-t] t(0.975,df=2) exact {:.9} vs tool table {} (|d| {:.1e})",
        exact,
        T_CRITICAL_TOOL,
        (exact - T_CRITICAL_TOOL).abs()
    );
    Ok(())
}

fn load_o3_daily_max_ppb(path: &str) -> Result<HashMap<(String, String), f64>, String> {
    let text = fs::read_to_string(path).map_err(|e| format!("cannot read {}: {}", path, e))?;
    let mut lines = text.lines();
    let header = lines.next().ok_or_else(|| format!("{} is empty", path))?;
    if header.trim() != "site_id,timestamp,species,unit,value" {
        return Err(format!("{}: unexpected header {:?}", path, header));
    }
    let mut maxima: HashMap<(String, String), f64> = HashMap::new();
    for (line_no, line) in lines.enumerate() {
        if line.trim().is_empty() {
            continue;
        }
        let fields: Vec<&str> = line.split(',').collect();
        if fields.len() != 5 {
            return Err(format!("{}:{}: expected 5 fields", path, line_no + 2));
        }
        let ts = fields[1];
        if ts.len() != 20 || !ts.ends_with('Z') || ts.as_bytes()[10] != b'T' {
            return Err(format!("{}:{}: timestamp {} is not RFC 3339 UTC", path, line_no + 2, ts));
        }
        if fields[2] != "O3" {
            return Err(format!("{}:{}: species {} is not O3", path, line_no + 2, fields[2]));
        }
        let raw: f64 = fields[4]
            .parse()
            .map_err(|_| format!("{}:{}: bad value {}", path, line_no + 2, fields[4]))?;
        let value_ppb = match fields[3] {
            "ppm" => raw * 1000.0,
            "ppb" => raw,
            other => return Err(format!("{}:{}: unit {} not ppm/ppb", path, line_no + 2, other)),
        };
        let key = (fields[0].to_string(), ts[..10].to_string());
        let entry = maxima.entry(key).or_insert(f64::NEG_INFINITY);
        if value_ppb > *entry {
            *entry = value_ppb;
        }
    }
    Ok(maxima)
}

fn check_o3_rrf() -> Result<(), String> {
    let base = load_o3_daily_max_ppb("data/atmchem-o3-base.csv")?;
    let future = load_o3_daily_max_ppb("data/atmchem-o3-future.csv")?;
    if base.len() != future.len() || base.keys().any(|k| !future.contains_key(k)) {
        return Err("O3 base and future calendar-day keys are not aligned".to_string());
    }
    let mut sites: Vec<String> = base.keys().map(|(s, _)| s.clone()).collect();
    sites.sort();
    sites.dedup();
    let mut sum_base = 0.0;
    let mut sum_future = 0.0;
    let mut pairs = 0usize;
    for site in &sites {
        let mut rows: Vec<(String, f64, f64)> = base
            .iter()
            .filter(|((s, _), v)| s == site && **v >= O3_THRESHOLD_PPB)
            .map(|((_, day), b)| (day.clone(), *b, future[&(site.clone(), day.clone())]))
            .collect();
        if rows.len() < O3_MIN_DAYS {
            return Err(format!("site {} has {} qualifying days", site, rows.len()));
        }
        rows.sort_by(|a, b| b.1.partial_cmp(&a.1).unwrap().then_with(|| a.0.cmp(&b.0)));
        for (_, b, f) in rows.iter().take(O3_TOP_DAYS) {
            sum_base += b;
            sum_future += f;
            pairs += 1;
        }
    }
    let rrf = sum_future / sum_base;
    let future_dv = O3_DESIGN_VALUE_PPB * rrf;
    if pairs != O3_EXPECTED_PAIRS {
        return Err(format!("O3 pairs {} vs expected {}", pairs, O3_EXPECTED_PAIRS));
    }
    close("O3 pooled RRF", rrf, O3_EXPECTED_RRF)?;
    close("O3 FutureDV ppb", future_dv, O3_EXPECTED_FUTURE_DV)?;
    println!(
        "PASS [rust-o3] calendar-day max, ppm->ppb, EPA top-10: {} pairs, RRF {:.12}, FutureDV {:.12} ppb",
        pairs, rrf, future_dv
    );
    Ok(())
}

fn run() -> Result<(), String> {
    let text = fs::read_to_string("data/kinase-fep-work.json").map_err(|e| {
        format!(
            "cannot read data/kinase-fep-work.json ({}). Run from examples/scientific-local-compute-uplift",
            e
        )
    })?;
    let doc = Parser::new(&text).parse_document()?;
    let gas = doc
        .get("gas_constant_kcal_mol_k")
        .and_then(|v| v.num())
        .ok_or("missing gas_constant_kcal_mol_k")?;
    let temperature = doc.get("temperature_k").and_then(|v| v.num()).ok_or("missing temperature_k")?;
    let count = check_bar_cases(&doc, gas, temperature)?;
    if count != 5 {
        return Err(format!("expected 5 kinase receipts, found {}", count));
    }
    check_student_t()?;
    check_o3_rrf()?;
    Ok(())
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => {
            println!("ALL CHECKS PASSED");
            ExitCode::SUCCESS
        }
        Err(message) => {
            eprintln!("FAIL: {}", message);
            ExitCode::from(1)
        }
    }
}
