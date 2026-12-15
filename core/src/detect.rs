use super::Span;
use fancy_regex::Regex;
use std::sync::LazyLock;

struct Rule {
    kind: &'static str,
    group: usize,
    regex: Regex,
}
static RULES: LazyLock<Vec<Rule>> = LazyLock::new(|| {
    include_str!("../rules.tsv")
        .lines()
        .map(|row| {
            let mut fields = row.splitn(3, '\t');
            let kind = fields.next().unwrap();
            let group = fields.next().unwrap().parse().unwrap();
            let regex = Regex::new(fields.next().unwrap()).expect("invalid bundled detection rule");
            Rule { kind, group, regex }
        })
        .collect()
});

pub fn normalize(s: &str) -> String {
    s.chars()
        .map(|c| {
            if ('！'..='～').contains(&c) {
                char::from_u32(c as u32 - 0xfee0).unwrap()
            } else {
                c
            }
        })
        .collect()
}
pub fn digits(s: &str) -> String {
    s.chars().filter(char::is_ascii_digit).collect()
}
fn id_ok(s: &str) -> bool {
    let s = s.replace(' ', "").to_ascii_uppercase();
    if s.len() != 18 || !s.is_ascii() {
        return false;
    }
    let n = |a, b| s[a..b].parse::<usize>().unwrap_or(0);
    if !(1900..=2099).contains(&n(6, 10))
        || !(1..=12).contains(&n(10, 12))
        || !(1..=31).contains(&n(12, 14))
    {
        return false;
    }
    let sum: usize = s
        .bytes()
        .zip([7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2])
        .map(|(c, w)| (c - b'0') as usize * w)
        .sum();
    b"10X98765432"[sum % 11] == s.as_bytes()[17]
}
fn luhn(s: &str) -> bool {
    let d = digits(s);
    (15..=19).contains(&d.len())
        && d.bytes()
            .rev()
            .enumerate()
            .map(|(i, b)| {
                let n = (b - b'0') as usize * (1 + i % 2);
                n / 10 + n % 10
            })
            .sum::<usize>()
            % 10
            == 0
}
pub(super) static PLACE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)^(?:x+|\*+|\.+|your[_-].*|<[^>]*>|\$\{[^}]*\}|\{\{[^}]*\}\}|null|undefined|none|true|false|example.*|placeholder|changeme|redacted)$").unwrap()
});
static VERSION: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"(?i)(?:^|[\s(=:])(?:v|ver\.?|version|版本)\s*$").unwrap());
static ORDER: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"(?i)(?:订单号|运单号|订单编号|order id)[ :#]*$").unwrap());
fn valid(k: &str, v: &str, before: &str) -> bool {
    let digit = || v.bytes().any(|b| b.is_ascii_digit());
    if matches!(
        k,
        "secret" | "password" | "cookie" | "wechat" | "urlparam" | "account"
    ) && PLACE.is_match(v).unwrap_or(false)
    {
        return false;
    }
    match k {
        "id" => id_ok(v),
        "bank" => luhn(v),
        "email" => !before
            .rsplit_once("://")
            .is_some_and(|(_, a)| !a.contains(['/', ' ', '\n', '\t'])),
        "ip" if v.contains('.') => {
            v.parse::<std::net::Ipv4Addr>().is_ok() && !VERSION.is_match(before).unwrap_or(false)
        }
        "ip" => v.contains("::") || v.matches(':').count() >= 5,
        "mac" => v.bytes().any(|b| b.is_ascii_alphabetic()),
        "intlphone" if v.starts_with('+') => {
            let d = digits(v);
            (8..=15).contains(&d.len()) && !d.starts_with("86") && !d.starts_with('1')
        }
        "otp" => {
            digit() && (4..=8).contains(&v.chars().filter(char::is_ascii_alphanumeric).count())
        }
        "pickup" => digit() && v.replace('-', "").len() >= 4,
        "password" => ![
            "must",
            "should",
            "is",
            "the",
            "required",
            "reset",
            "change",
            "changed",
            "field",
            "policy",
            "expired",
            "incorrect",
            "wrong",
            "empty",
            "不能为空",
            "错误",
            "重置",
        ]
        .contains(&v.to_lowercase().as_str()),
        "urlparam" => v.len() >= 3,
        "person" => !["金额", "时间", "地址", "手机", "电话", "王者", "邮箱"].contains(&v),
        _ => true,
    }
}
pub fn scan(text: &str) -> Result<Vec<Span>, ()> {
    let view = normalize(text);
    // Translate normalized byte offsets to original UTF-8 boundaries in O(n).
    let mut index = vec![0; view.len() + 1];
    for ((n, _), (o, _)) in view.char_indices().zip(text.char_indices()) {
        index[n] = o
    }
    index[view.len()] = text.len();
    let mut spans = Vec::new();
    for r in RULES.iter() {
        for c in r.regex.captures_iter(&view) {
            let c = c.map_err(|_| ())?;
            let first = c.get(r.group.min(1)).ok_or(())?.start();
            let end = c.get(r.group).ok_or(())?.end();
            let (mut first, mut end) = (first, end);
            if r.kind == "address" {
                let raw = &view[first..end];
                if let Some((i, _)) = raw.match_indices([',', ';', '。']).find(|(i, sep)| {
                    let next = raw[i + sep.len()..].trim_start();
                    [
                        "手机",
                        "电话",
                        "联系",
                        "姓名",
                        "邮箱",
                        "验证码",
                        "收件人",
                        "身份证",
                    ]
                    .iter()
                    .any(|v| next.starts_with(v))
                }) {
                    end = first + i;
                }
                for marker in ["住在", "地址", "寄到", "送至"] {
                    if let Some((_, tail)) = view[first..end].split_once(marker) {
                        if tail.chars().count() >= 4 {
                            first = end - tail.len();
                            break;
                        }
                    }
                }
                if first >= end {
                    continue;
                }
            }
            let prefix = &view[..first];
            let before = &prefix[prefix.floor_char_boundary(first.saturating_sub(128))..];
            let v = &view[first..end];
            if r.kind == "cookie" && before.to_lowercase().ends_with("token_count=") {
                continue;
            }
            if !valid(r.kind, v, before) {
                continue;
            }
            let kind = if matches!(r.kind, "mobile" | "id" | "bank")
                && ORDER.is_match(before).map_err(|_| ())?
            {
                "order"
            } else {
                r.kind
            };
            spans.push(Span::new(index[first], index[end], kind, "regex"));
            if spans.len() > 50000 {
                return Err(());
            }
        }
    }
    Ok(spans)
}
