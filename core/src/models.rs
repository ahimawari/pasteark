//! Model contracts, BIO / constrained BIOES decoding and span policy.
//! Runtimes only tokenize, execute ONNX and supply UTF-16 token offsets.
use super::detect::{digits, PLACE};
use fancy_regex::Regex;
use serde_json::{json, Value};
use std::sync::LazyLock;
static CATALOG: LazyLock<Value> = LazyLock::new(|| {
    let a: Value = serde_json::from_str(include_str!("../astrlink-guard.json")).unwrap();
    let b: Value = serde_json::from_str(include_str!("../privacy-filter.json")).unwrap();
    json!([a, b])
});

fn path(rows: &[Vec<f64>], bioes: bool) -> Vec<usize> {
    if !bioes {
        return rows
            .iter()
            .map(|r| {
                r.iter()
                    .enumerate()
                    .max_by(|a, b| a.1.total_cmp(b.1))
                    .unwrap()
                    .0
            })
            .collect();
    }
    // OpenAI default transition biases are zero. Index order: O, then B,I,E,S per class.
    let n = rows[0].len();
    let mut prev = vec![f64::NEG_INFINITY; n];
    prev[0] = 0.;
    let mut back = Vec::new();
    for row in rows {
        let mut from = vec![0; n];
        let mut next = vec![f64::NEG_INFINITY; n];
        for (i, &score) in prev.iter().enumerate() {
            for j in 0..n {
                let open = matches!(i % 4, 1 | 2);
                let inside = matches!(j % 4, 2 | 3);
                if open != inside || open && i / 4 != j / 4 {
                    continue;
                }
                if score + row[j] > next[j] {
                    next[j] = score + row[j];
                    from[j] = i
                }
            }
        }
        back.push(from);
        prev = next;
    }
    let mut k = (0..n)
        .filter(|i| matches!(i % 4, 0 | 3))
        .max_by(|&i, &j| prev[i].total_cmp(&prev[j]))
        .unwrap();
    let mut out = vec![0; rows.len()];
    for i in (0..rows.len()).rev() {
        out[i] = k;
        k = back[i][k]
    }
    out
}

fn kind(s: &str) -> &str {
    match s {
        "private_person" => "person",
        "private_address" => "address",
        "private_date" => "date",
        "private_email" | "email" => "email",
        "account" | "account_number" => "account",
        "common_secret" | "secret" => "secret",
        "private_phone" | "phone" => "usphone",
        "payment_card" => "bank",
        "ip_address" => "ip",
        "private_url" => "custom",
        _ => "",
    }
}

fn validate(text: &str, spans: &Value) -> Result<Value, ()> {
    let mut map = Vec::new();
    let mut units = 0;
    for (i, c) in text.char_indices() {
        map.push((units, i));
        units += c.len_utf16()
    }
    map.push((units, text.len()));
    let byte = |v: &Value| -> Result<usize, ()> {
        let n = v.as_u64().ok_or(())? as usize;
        Ok(map[map.binary_search_by_key(&n, |p| p.0).map_err(|_| ())?].1)
    };
    let unit = |i: usize| map[map.partition_point(|p| p.1 < i)].0;
    let mut out = Vec::new();
    static FLIGHT: LazyLock<Regex> =
        LazyLock::new(|| Regex::new(r"^[A-Z]{2}\d{3,4}[A-Z]?$").unwrap());
    static EMAIL: LazyLock<Regex> =
        LazyLock::new(|| Regex::new(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$").unwrap());
    static DATE: LazyLock<Regex> = LazyLock::new(|| {
        Regex::new(r"\d{4}\s*[-/年]\s*\d{1,2}\s*[-/月]\s*\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}")
            .unwrap()
    });
    for s in spans.as_array().ok_or(())? {
        let mut k = s["kind"].as_str().ok_or(())?;
        let mut a = byte(&s["start"])?;
        let mut b = byte(&s["end"])?;
        if a >= b {
            continue;
        }
        let trim = |c: char| c.is_whitespace() || "，。；：、,.!?'\"()[]{}<>《》“”‘’".contains(c);
        let raw = text[a..b].trim_matches(trim);
        if !raw.chars().any(char::is_alphanumeric) || FLIGHT.is_match(raw).map_err(|_| ())? {
            continue;
        }
        a += text[a..b].len() - text[a..b].trim_start_matches(trim).len();
        b = a + raw.len();
        let bytes = text.as_bytes();
        let mid = |i: usize| {
            i > 0
                && i < bytes.len()
                && bytes[i - 1].is_ascii_alphanumeric()
                && bytes[i].is_ascii_alphanumeric()
        };
        let len = raw.chars().count();
        match k {
            "ip" => {
                if raw.parse::<std::net::IpAddr>().is_err() || mid(a) || mid(b) {
                    continue;
                }
            }
            "email" => {
                if !EMAIL.is_match(raw).map_err(|_| ())? || mid(a) || mid(b) {
                    continue;
                }
            }
            "usphone" | "mobile" | "intlphone" => {
                let d = digits(raw);
                if !(7..=15).contains(&d.len())
                    || mid(a)
                    || mid(b)
                    || !raw
                        .chars()
                        .all(|c| c.is_ascii_digit() || "+ ().-".contains(c))
                {
                    continue;
                }
                k = if d.len() == 11 && d.starts_with('1') && d.as_bytes()[1] >= b'3'
                    || d.len() == 13 && d.starts_with("86")
                {
                    "mobile"
                } else if raw.starts_with('+') || d.starts_with("852") || d.starts_with("886") {
                    "intlphone"
                } else if raw.starts_with('0') && raw.contains(['-', ' ']) {
                    "landline"
                } else {
                    "usphone"
                };
            }
            "bank" => {
                if !(13..=19).contains(&digits(raw).len()) || mid(a) || mid(b) {
                    continue;
                }
            }
            "date" => {
                let ctx = text[text.ceil_char_boundary(a.saturating_sub(42))
                    ..text.floor_char_boundary((b + 24).min(text.len()))]
                    .to_lowercase();
                if !DATE.is_match(raw).map_err(|_| ())?
                    || !["生日", "出生", "dob", "date of birth", "born"]
                        .iter()
                        .any(|s| ctx.contains(s))
                {
                    continue;
                }
            }
            "person" => {
                if !(2..=40).contains(&len)
                    || raw.chars().any(|c| c.is_ascii_digit())
                    || matches!(
                        raw,
                        "微信"
                            | "支付宝"
                            | "银行"
                            | "中国"
                            | "北京"
                            | "上海"
                            | "先生"
                            | "女士"
                            | "老师"
                            | "客服"
                    )
                {
                    continue;
                }
            }
            "address" => {
                if !(4..=120).contains(&len)
                    || raw.chars().all(|c| c.is_ascii_digit())
                    || DATE.is_match(raw).map_err(|_| ())?
                {
                    continue;
                }
            }
            "secret" | "account" => {
                if PLACE.is_match(raw).map_err(|_| ())? {
                    continue;
                }
                let token = |c: u8| c.is_ascii_alphanumeric() || b"._~+/-".contains(&c);
                while a > 0 && token(bytes[a - 1]) {
                    a -= 1
                }
                while b < bytes.len() && token(bytes[b]) {
                    b += 1
                }
                for _ in 0..2 {
                    if bytes.get(b) == Some(&b'=') {
                        b += 1
                    }
                }
            }
            "custom" => (),
            _ => return Err(()),
        }
        out.push(json!({"start":unit(a),"end":unit(b),"kind":k,"src":"guard"}));
    }
    Ok(Value::Array(out))
}
pub fn run(req: &Value) -> Result<Value, ()> {
    if req["op"] == "models" {
        return Ok(CATALOG.clone());
    }
    if req["op"] == "validate" {
        return validate(req["text"].as_str().ok_or(())?, &req["spans"]);
    }
    let profile = CATALOG
        .as_array()
        .unwrap()
        .iter()
        .find(|m| m["id"] == req["model"])
        .ok_or(())?;
    let labels = profile["labels"].as_array().unwrap();
    let offsets = req["offsets"].as_array().ok_or(())?;
    let flat = req["logits"].as_array().ok_or(())?;
    if offsets.is_empty()
        || offsets.len() > profile["window"].as_u64().unwrap() as usize
        || flat.len() != offsets.len() * labels.len()
    {
        return Err(());
    }
    let rows: Vec<Vec<f64>> = flat
        .chunks(labels.len())
        .map(|r| r.iter().map(|x| x.as_f64().ok_or(())).collect())
        .collect::<Result<_, _>>()?;
    let best = path(&rows, profile["id"] == "privacy-filter");
    let mut spans = Vec::new();
    let mut i = 0;
    while i < best.len() {
        let label = labels[best[i]].as_str().ok_or(())?;
        if label == "O" {
            i += 1;
            continue;
        }
        let tag = &label[2..];
        let start = i;
        let mut score = 0.;
        loop {
            let r = &rows[i];
            let max = r.iter().copied().fold(f64::NEG_INFINITY, f64::max);
            score += (r[best[i]] - max).exp() / r.iter().map(|v| (v - max).exp()).sum::<f64>();
            i += 1;
            if i == best.len() {
                break;
            }
            let next = labels[best[i]].as_str().ok_or(())?;
            if !(next.starts_with("I-") || next.starts_with("E-")) || &next[2..] != tag {
                break;
            }
        }
        let k = kind(tag);
        if !k.is_empty() && score / (i - start) as f64 >= profile["threshold"].as_f64().unwrap() {
            spans.push(json!({"start":offsets[start][0],"end":offsets[i-1][1],"kind":k}))
        }
    }
    Ok(Value::Array(spans))
}
