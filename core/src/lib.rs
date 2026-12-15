//! Local-only engine. Public JSON offsets are UTF-16 units, internal spans use UTF-8.
mod detect;
mod ffi;
mod mask;
mod models;
use serde_json::{json, Value};
use std::{collections::BTreeSet, sync::LazyLock};
static KINDS: LazyLock<Value> =
    LazyLock::new(|| serde_json::from_str(include_str!("../kinds.json")).unwrap());
struct Span {
    a: usize,
    b: usize,
    kind: String,
    src: String,
    id: String,
}
impl Span {
    fn new(a: usize, b: usize, k: &str, src: &str) -> Self {
        Self {
            a,
            b,
            kind: k.to_string(),
            src: src.into(),
            id: String::new(),
        }
    }
    fn priority(&self) -> usize {
        match self.src.as_str() {
            "manual" => 100,
            "custom" => 90,
            "regex" => match self.kind.as_str() {
                "conn" => 80,
                "password" | "urlparam" | "cookie" | "order" => 70,
                "secret" | "otp" | "pickup" => 60,
                "person" | "address" => 5,
                _ => 40,
            },
            _ => 20,
        }
    }
}
fn items(v: &Value) -> &[Value] {
    v.as_array().map(Vec::as_slice).unwrap_or_default()
}
fn contains(v: &Value, k: &str) -> bool {
    items(v).iter().any(|s| s == k)
}
fn matches<'a>(text: &'a str, words: &'a Value) -> impl Iterator<Item = (usize, usize)> + 'a {
    items(words)
        .iter()
        .filter_map(Value::as_str)
        .filter(|s| !s.is_empty())
        .flat_map(move |w| text.match_indices(w).map(|(i, w)| (i, i + w.len())))
}
fn process(req: &Value) -> Result<Value, ()> {
    if matches!(req["op"].as_str(), Some("models" | "decode" | "validate")) {
        return models::run(req);
    }
    if req["op"] == "kinds" {
        return Ok(KINDS.clone());
    }
    let text = req["text"].as_str().ok_or(())?;
    if text.len() > 2_000_000 {
        return Err(());
    }
    if req["op"] == "restore" {
        return mask::restore(text, &req["aliases"]);
    }
    let opts = &req["opts"];
    let manual = &opts["manual"];
    let mut offsets = Vec::new();
    let mut units = 0;
    for (i, c) in text.char_indices() {
        offsets.push((i, units));
        units += c.len_utf16()
    }
    offsets.push((text.len(), units));
    let to_byte = |x: &Value| -> Result<usize, ()> {
        let n = usize::try_from(x.as_u64().ok_or(())?).map_err(|_| ())?;
        let index = offsets.binary_search_by_key(&n, |v| v.1).map_err(|_| ())?;
        Ok(offsets[index].0)
    };
    let to_units = |x: usize| offsets[offsets.partition_point(|v| v.0 < x)].1;
    let mut spans = detect::scan(text)?;
    let mut seen = BTreeSet::new();
    for h in items(&opts["modelHits"]) {
        let a = to_byte(&h["start"])?;
        let b = to_byte(&h["end"])?;
        let k = h["kind"].as_str().ok_or(())?;
        if a >= b || KINDS.get(k).is_none() {
            return Err(());
        }
        // A broad address prediction may include the subject and verb.
        // Split only if independent rules already cover both entities.
        let a = if k == "address" {
            text[a..b]
                .split_once("住在")
                .and_then(|(subject, addr)| {
                    let split = b - addr.len();
                    let covered = spans.iter().any(|s| {
                        s.kind == "person"
                            && s.a >= a
                            && s.b == a + subject.len()
                            && !text[a..s.a].chars().any(char::is_alphanumeric)
                    });
                    (covered
                        && spans
                            .iter()
                            .any(|s| s.kind == "address" && s.a == split && s.b >= b))
                    .then_some(split)
                })
                .unwrap_or(a)
        } else {
            a
        };
        spans.push(Span::new(a, b, k, "guard"));
        let entity = &text[a..b];
        if matches!(k, "person" | "address") && entity.chars().count() >= 2 && seen.insert(entity) {
            for (i, _) in text.match_indices(entity) {
                let j = i + entity.len();
                if i == a
                    || i > 0
                        && entity.as_bytes()[0].is_ascii_alphabetic()
                        && text.as_bytes()[i - 1].is_ascii_alphabetic()
                    || j < text.len()
                        && entity.as_bytes()[entity.len() - 1].is_ascii_alphabetic()
                        && text.as_bytes()[j].is_ascii_alphabetic()
                {
                    continue;
                }
                spans.push(Span::new(i, j, k, "guard"));
                if spans.len() > 50000 {
                    return Err(());
                }
            }
        }
    }
    for (a, b) in matches(text, &opts["customWords"]) {
        spans.push(Span::new(a, b, "custom", "custom"));
        if spans.len() > 50000 {
            return Err(());
        }
    }
    let ignored: Vec<_> = matches(text, &opts["ignoreList"]).take(50001).collect();
    let removed = items(&manual["unmaskedSpans"]);
    if ignored
        .len()
        .saturating_add(removed.len())
        .saturating_mul(spans.len())
        > 10_000_000
    {
        return Err(());
    }
    spans.retain(|s| {
        let (a, b) = (to_units(s.a), to_units(s.b));
        !contains(&opts["disabledKinds"], &s.kind)
            && !ignored.iter().any(|&(i, j)| s.a >= i && s.b <= j)
            && !contains(
                &manual["unmasked"],
                &format!("{a}:{b}:{}:{}", s.kind, s.src),
            )
            && !removed.iter().any(|v| {
                a < (v["end"].as_u64().unwrap_or(0) as usize)
                    && b > v["start"].as_u64().unwrap_or(u64::MAX) as usize
            })
    });
    for h in items(&manual["manualSpans"]) {
        let a = to_byte(&h["start"])?;
        let b = to_byte(&h["end"])?;
        if a >= b {
            return Err(());
        }
        let mut span = Span::new(a, b, h["kind"].as_str().unwrap_or("manual"), "manual");
        span.id = h["id"].as_str().unwrap_or("").into();
        spans.push(span)
    }
    // Preserve every overlapping byte. Never drop the exposed tail of a secret.
    spans.sort_by_key(|s| s.a);
    let mut merged: Vec<Span> = Vec::new();
    for mut s in spans {
        if let Some(prev) = merged.last_mut() {
            if prev.b > s.a {
                let (a, b) = (prev.a, prev.b.max(s.b));
                if s.priority() > prev.priority() {
                    std::mem::swap(prev, &mut s)
                }
                if (prev.a != a || prev.b != b) && !matches!(prev.src.as_str(), "custom" | "manual")
                {
                    prev.kind = "custom".into()
                }
                prev.a = a;
                prev.b = b;
                continue;
            }
        }
        merged.push(s)
    }
    let mut clean = String::new();
    let mut pos = 0;
    let mut hits = Vec::new();
    let mut table = mask::Table::default();
    let mut aliases = json!({});
    for s in merged {
        let (a, b) = (to_units(s.a), to_units(s.b));
        let key = if !s.id.is_empty() {
            s.id.clone()
        } else {
            format!("{a}:{b}:{}:{}", s.kind, s.src)
        };
        let kind = manual["kindOverride"][&key].as_str().unwrap_or(&s.kind);
        if KINDS.get(kind).is_none() {
            return Err(());
        }
        let mode = manual["modeOverride"][&key]
            .as_str()
            .or(opts["mode"].as_str())
            .unwrap_or("partial");
        let raw = &text[s.a..s.b];
        let masked = table.render(kind, raw, mode, opts);
        if mode == "anon" {
            mask::remember(&mut aliases, &masked, raw)
        }
        clean.push_str(&text[pos..s.a]);
        clean.push_str(&masked);
        pos = s.b;
        if clean.len() > 4_000_000 {
            return Err(());
        }
        hits.push(json!({"start":a,"end":b,"kind":kind,"origKind":s.kind,"src":s.src,"manualId":s.id,"masked":masked,"effectiveMode":mode}));
    }
    clean.push_str(&text[pos..]);
    Ok(json!({"clean":clean,"hits":hits,"aliases":aliases}))
}
pub fn request(bytes: &[u8]) -> Vec<u8> {
    serde_json::from_slice(bytes)
        .ok()
        .and_then(|v| process(&v).ok())
        .unwrap_or_else(|| json!({"error":"invalid input or detection limit"}))
        .to_string()
        .into_bytes()
}
