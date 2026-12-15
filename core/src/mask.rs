use super::{
    detect::{digits, normalize},
    KINDS,
};
use fancy_regex::Regex;
use serde_json::{json, Value};
use std::collections::BTreeMap;
use std::sync::LazyLock;

fn take(v: &str, n: usize) -> String {
    v.chars().take(n).collect()
}
fn last(v: &str, n: usize) -> String {
    v.chars()
        .skip(v.chars().count().saturating_sub(n))
        .collect()
}
fn partial(kind: &str, v: &str, fallback: String) -> String {
    let d = digits(v);
    let end = last(&d, 4);
    match kind {
        "order" if d.len() >= 9 => format!("{}****{end}", take(&d, 3)),
        "mobile" if d.len() >= 11 => format!("{}****{end}", take(&last(&d, 11), 3)),
        "usphone" => format!("***-***-{end}"),
        "landline" => format!("{}-****{end}", take(&d, if d.len() >= 12 { 4 } else { 3 })),
        "intlphone" => format!(
            "{}****{end}",
            if v.starts_with('+') {
                format!("+{} ", take(&d, 3))
            } else {
                String::new()
            }
        ),
        "id" => format!("{}********{}", take(&v.replace(' ', ""), 6), last(v, 4)),
        "bank" => format!("{} **** **** {end}", take(&d, 4)),
        "ssn" => format!("***-**-{end}"),
        "plate" => format!("{}***{}", take(v, 2), last(v, 2)),
        "passport" => format!("{}****{end}", take(v, 1)),
        "email" => {
            if let Some((a, b)) = v.split_once('@') {
                format!(
                    "{}***@{b}",
                    if a.len() > 2 {
                        take(a, 2)
                    } else {
                        String::new()
                    }
                )
            } else {
                fallback
            }
        }
        "otp" => "****".into(),
        "pickup" => {
            let mut left = v.chars().filter(char::is_ascii_alphanumeric).count();
            v.chars()
                .map(|c| {
                    if c.is_ascii_alphanumeric() {
                        left -= 1;
                        if left >= 2 {
                            return '*';
                        }
                    }
                    c
                })
                .collect()
        }
        "wechat" if v.chars().count() > 5 => format!("{}***{}", take(v, 2), last(v, 2)),
        "qq" => format!("***{}", last(&d, 3)),
        "ip" if v.contains(':') => format!("{}:****", v.split(':').next().unwrap_or("")),
        "ip" => format!("{}.*.*", v.split('.').take(2).collect::<Vec<_>>().join(".")),
        "mac" => format!("{}:**:**:**", take(v, 5)),
        _ => fallback,
    }
}
fn code(mut n: usize) -> String {
    let mut out = String::new();
    while n > 0 {
        n -= 1;
        out.insert(0, (b'A' + (n % 26) as u8) as char);
        n /= 26
    }
    out
}
#[derive(Default)]
pub struct Table(BTreeMap<String, BTreeMap<String, usize>>);
impl Table {
    pub fn render(&mut self, kind: &str, raw: &str, mode: &str, opts: &Value) -> String {
        let zh = opts["lang"] == "zh";
        let meta = &KINDS[kind];
        let name = meta[if zh { "zh" } else { "en" }]
            .as_str()
            .unwrap_or("Private");
        let v = normalize(raw);
        match mode {
            "anon" => {
                let group = meta["anonGroup"].as_str().unwrap_or(kind);
                let key = match group {
                    "phone" => {
                        let d = digits(&v);
                        if d.len() == 13 && d.starts_with("86") {
                            d[2..].to_owned()
                        } else {
                            d
                        }
                    }
                    "bank" => digits(&v),
                    "email" | "id" => v.to_lowercase().replace(' ', ""),
                    _ => raw.to_string(),
                };
                let members = self.0.entry(group.into()).or_default();
                let next = members.len() + 1;
                let n = *members.entry(key).or_insert(next);
                let suffix = if meta["letters"] == true {
                    code(n)
                } else {
                    n.to_string()
                };
                let label = meta[if zh { "anonZh" } else { "anonEn" }]
                    .as_str()
                    .unwrap_or(name);
                format!("[{label}{}{suffix}]", if zh { "" } else { " " })
            }
            "full" => opts["customReplacement"]
                .as_str()
                .filter(|v| !v.is_empty())
                .map(|s| s.replace("{kind}", name))
                .unwrap_or_else(|| format!("[{name}]")),
            _ => partial(
                kind,
                &v,
                format!("[{name} {}]", if zh { "已脱敏" } else { "masked" }),
            ),
        }
    }
}
fn key(s: &str) -> String {
    normalize(s)
        .replace(['【', '】', '[', ']', '_', '*'], "")
        .split_whitespace()
        .collect::<String>()
        .to_lowercase()
}
static CODE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"\[[^\[\]\r\n]{1,64}\]|【[^【】\r\n]{1,64}】|［[^［］\r\n]{1,64}］").unwrap()
});
pub fn restore(text: &str, aliases: &Value) -> Result<Value, ()> {
    let mut out = String::new();
    let (mut pos, mut count, mut unknown) = (0, 0, 0);
    for m in CODE.find_iter(text) {
        let m = m.map_err(|_| ())?;
        let id = key(m.as_str());
        out.push_str(&text[pos..m.start()]);
        if let Some(value) = aliases[&id].as_str() {
            out.push_str(value);
            count += 1
        } else {
            out.push_str(m.as_str());
            unknown += 1
        }
        pos = m.end()
    }
    out.push_str(&text[pos..]);
    Ok(json!({"text":out,"count":count,"unknown":unknown}))
}
pub fn remember(map: &mut Value, alias: &str, original: &str) {
    let id = key(alias);
    if map.get(&id).is_some() && map[&id] != original {
        map[&id] = Value::Null
    } else {
        map[&id] = original.into()
    }
}
