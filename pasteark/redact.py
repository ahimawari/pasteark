"""Compatibility API. Python indexes code points, the shared wire format uses UTF-16."""
from .native import invoke
from dataclasses import dataclass, asdict


@dataclass
class Finding:
    kind: str          # phone / id_card / otp / conn / guard:<label> / ...
    start: int         # char offset
    end: int
    text: str
    source: str = "regex"   # regex | guard | ark | custom | manual
    confidence: float = 1.0
    prio: int = 0      # merge priority bonus (see _dedupe)

    def to_dict(self):
        d = asdict(self)
        d.pop("text")  # never echo the original in reports
        d.pop("prio", None)
        return d


LEGACY = {"mobile":"phone", "usphone":"phone_us", "id":"id_card", "bank":"bank_card"}
MODEL = {"private_person":"person", "private_address":"address", "private_date":"date",
         "payment_card":"bank", "phone":"usphone", "ip_address":"ip", "common_secret":"secret",
         "name":"person", "location":"address", "email":"email", "account":"account",
         "person":"person", "address":"address"}


def redact(text, extra_findings=None, *, mode="partial", lang="zh"):
    units = [0]
    for c in text:
        units.append(units[-1] + (2 if ord(c)>65535 else 1))
    lookup = {u:i for i,u in enumerate(units)}
    extra = {}
    for f in extra_findings or []:
        if not 0 <= f.start < f.end <= len(text):
            raise ValueError("Invalid model span")
        extra[units[f.start],units[f.end]] = f
    spans = [dict(start=a,end=b,kind=MODEL.get(f.kind.split(":")[-1].lower(),"custom"))
             for (a,b),f in extra.items()]
    result = invoke(text=text, opts=dict(mode=mode,lang=lang,modelHits=spans))
    found = []
    for h in result["hits"]:
        a,b = h["start"],h["end"]
        i,j = lookup[a],lookup[b]
        original = extra.get((a,b)) if h["src"]=="guard" else None
        found.append(original or Finding(LEGACY.get(h["kind"],h["kind"]), i,j,
                                         text[i:j],source=h["src"]))
    return result["clean"],found


def find_regex(text):
    return redact(text)[1]
