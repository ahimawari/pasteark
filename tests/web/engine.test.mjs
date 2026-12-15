/* PasteArk web engine tests (Node, no browser).
   Extracts the pure detection engine verbatim from web/index.html between
   its markers, so the shipped single file is what gets tested.
   Run: node tests/web/engine.test.mjs */
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const html = fs.readFileSync(path.join(ROOT, 'web', 'index.html'), 'utf8');
const m = html.match(/\/\* ===== PasteArk detection engine[\s\S]*?\/\* ===== end detection engine ===== \*\//);
if (!m) { console.error('engine markers not found in web/index.html'); process.exit(1); }
const api = new Function(m[0] +
  ';return {regexHits,redactText,validateModelSpan,alignTokens,KINDS,kindLabel};')();
const { redactText, validateModelSpan, alignTokens } = api;

let pass = 0, fail = 0;
const ok = (name, cond, extra = '') => {
  if (cond) { pass++; } else { fail++; console.log('FAIL -', name, extra); }
};
const eq = (name, a, b) => ok(name, a === b, `got ${JSON.stringify(a)} want ${JSON.stringify(b)}`);

/* --- shared battery (regex layer; model cases run in browser.test.mjs) --- */
const cases = JSON.parse(fs.readFileSync(
  path.join(ROOT, 'tests', 'battery_cases.json'), 'utf8'));
let misses = 0, fps = 0;
for (const c of cases) {
  if (c.model) continue;
  const r = redactText(c.text, { lang: 'zh' });
  if (c.expect === 'HIT') {
    const hit = r.clean !== c.text && (!c.kind || r.hits.some(h => h.kind === c.kind));
    if (!hit) misses++;
    ok(`battery HIT ${c.id}`, hit, `kinds=${r.hits.map(h => h.kind)} out=${r.clean}`);
    for (const s of c.notContain || [])
      ok(`battery ${c.id} does not leak`, !r.clean.includes(s), r.clean);
  } else {
    if (r.clean !== c.text) fps++;
    eq(`battery FP-clean ${c.id}`, r.clean, c.text);
  }
}
console.log(`battery regex-only: misses=${misses} fp=${fps} (model cases skipped)`);

/* --- mask modes --- */
eq('partial phone', redactText('电话 13812345678', { lang: 'zh' }).clean,
   '电话 138****5678');
eq('full phone zh', redactText('电话 13812345678', { lang: 'zh', mode: 'full' }).clean,
   '电话 [手机号]');
eq('full phone en', redactText('call 13812345678', { lang: 'en', mode: 'full' }).clean,
   'call [Phone]');
eq('full custom replacement',
   redactText('电话 13812345678', { lang: 'zh', mode: 'full', customReplacement: '[{kind}]' }).clean,
   '电话 [手机号]');
eq('full custom replacement fixed',
   redactText('电话 13812345678', { lang: 'zh', mode: 'full', customReplacement: '***' }).clean,
   '电话 ***');

/* anon mapping with stubbed model hits (exact spec sentence) */
{
  const text = '张三把李四的电话发给王五，李四说明天再联系张三。';
  const mh = [[0,2],[3,5],[10,12],[13,15],[21,23]]
    .map(([start,end]) => ({ kind: 'person', start, end }));
  eq('anon person mapping zh',
     redactText(text, { lang: 'zh', mode: 'anon', modelHits: mh }).clean,
     '[人物A]把[人物B]的电话发给[人物C]，[人物B]说明天再联系[人物A]。');
  const en = 'Jane called Bob, then Jane left. Call 13812345678 or 13912345678, again 13812345678.';
  const r = redactText(en, { lang: 'en', mode: 'anon',
    modelHits: [{kind:'person',start:0,end:4},{kind:'person',start:12,end:15},{kind:'person',start:22,end:26}] });
  eq('anon person+phone mapping en', r.clean,
     '[Person A] called [Person B], then [Person A] left. Call [Phone 1] or [Phone 2], again [Phone 1].');
  /* same phone with +86 prefix is the same entity */
  const r2 = redactText('13812345678 和 +86 13812345678', { lang: 'zh', mode: 'anon' });
  eq('anon phone normalization', r2.clean, '[电话1] 和 [电话1]');
}

/* entity propagation: model tags first 李四 only, repeat still masked */
{
  const text = '张三把李四的电话发给王五，李四说明天再联系张三。';
  const mh = [[0,2],[3,5],[10,12],[21,23]]
    .map(([start,end]) => ({ kind: 'person', start, end }));
  eq('person repeat propagation',
     redactText(text, { lang: 'zh', mode: 'anon', modelHits: mh }).clean,
     '[人物A]把[人物B]的电话发给[人物C]，[人物B]说明天再联系[人物A]。');
}

/* --- manual ops / custom / ignore / categories (pipeline level) --- */
{
  const text = '电话 13812345678 代号 BlueFalcon';
  let r = redactText(text, { lang: 'zh', customWords: ['BlueFalcon'] });
  ok('custom word masked', !r.clean.includes('BlueFalcon'), r.clean);
  r = redactText(text, { lang: 'zh', ignoreList: ['13812345678'] });
  ok('ignore exact string', r.clean.includes('13812345678'), r.clean);
  r = redactText(text, { lang: 'zh', disabledKinds: ['mobile'] });
  ok('category off', r.clean.includes('13812345678'), r.clean);
  r = redactText(text, { lang: 'zh',
    manual: { unmaskedSpans: [{ start: 3, end: 14 }] } });
  ok('unmask span suppresses duplicates', r.clean.includes('13812345678'), r.clean);
  r = redactText(text, { lang: 'zh',
    manual: { manualSpans: [{ id: 'm1', start: 18, end: 28, kind: 'manual' }] } });
  ok('manual span masked', !r.clean.includes('BlueFalcon'), r.clean);
  const key = '3:14:mobile:regex';
  r = redactText(text, { lang: 'zh', mode: 'partial',
    manual: { modeOverride: { [key]: 'full' } } });
  ok('per-span mode override', r.clean.includes('[手机号]'), r.clean);
  r = redactText(text, { lang: 'zh',
    manual: { kindOverride: { [key]: 'account' }, modeOverride: { [key]: 'full' } } });
  ok('per-span kind override', r.clean.includes('[账号]'), r.clean);
}

/* --- model span validation (aligner hardening) --- */
eq('date fragment dropped',
   validateModelSpan('2026 年 12 月 15 日', { kind: 'date', start: 0, end: 2 }), null);
eq('plain calendar date dropped',
   validateModelSpan('会议 2026年12月15日 举行', { kind: 'date', start: 3, end: 13 }), null);
ok('birth date kept',
   validateModelSpan('出生日期 1990年3月7日', { kind: 'date', start: 5, end: 14 }) !== null);
eq('partial IP dropped',
   validateModelSpan('mysql://root:x@192.168.1.10/app', { kind: 'ip', start: 16, end: 18 }), null);
ok('full IP kept',
   validateModelSpan('ip 192.168.1.10 ok', { kind: 'ip', start: 3, end: 15 }) !== null);
eq('flight code dropped',
   validateModelSpan('航班 CA183 明天', { kind: 'address', start: 3, end: 8 }), null);
eq('person with digits dropped',
   validateModelSpan('用户 abc123 登录', { kind: 'person', start: 3, end: 9 }), null);
{
  const v = validateModelSpan('token=abc123def456 end',
    { kind: 'secret', start: 8, end: 12 });
  ok('secret fragment expanded to token', v && v.start === 6 && v.end === 18,
     JSON.stringify(v));
}
{
  const v = validateModelSpan('电话 13812345678', { kind: 'usphone', start: 3, end: 14 });
  eq('model CN phone reclassified mobile', v && v.kind, 'mobile');
}

/* --- aligner --- */
{
  const a = alignTokens('Hello world', ['Hello', '##world']);
  ok('align exact+wordpiece', a[0].ok && a[1].ok && a[1].start === 6, JSON.stringify(a));
  const b = alignTokens('Hello world', ['Hello', 'xyz']);
  ok('align failure flagged, not faked', b[1].ok === false, JSON.stringify(b));
  const c = alignTokens('北京市朝阳区', ['▁', '北京市', '朝', '阳', '区']);
  ok('align empty ▁ token ok', c.every(x => x.ok), JSON.stringify(c));
}

/* QA regressions: custom word overlapping a structured hit expands to the
   union (remainder never exposed); URL userinfo is not an email. */
{
  const r = redactText('电话 13812345678', { lang: 'zh', customWords: ['381234'] });
  eq('custom word inside phone masks whole phone', r.clean, '电话 [自定义 已脱敏]');
  const c = redactText('postgres://dbuser@db.example.com/app', { lang: 'zh' });
  eq('url userinfo not email', c.clean, 'postgres://dbuser@db.example.com/app');
  const e = redactText('邮箱 test@example.com', { lang: 'zh' });
  ok('real email still masked', !e.clean.includes('test@example.com'), e.clean);
}

console.log(`\nengine: ${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
