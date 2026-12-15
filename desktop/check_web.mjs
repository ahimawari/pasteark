// Run from desktop/ against the reviewed PasteArk source (trusted input only).
import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const html=fs.readFileSync('../index.html','utf8');
const engine=html.split('/* ===== PasteArk detection engine')[1].split('/* ===== end detection engine')[0];
const redact=vm.runInNewContext('/*'+engine+'\nredactText');
const clean=(s,modelHits=[])=>redact(s,{lang:'zh',mode:'anon',modelHits}).clean;
assert.equal(clean('验证码：483926，取件码：8-5-1234'),'验证码：[验证码1]，取件码：[取件码1]');
assert.equal(clean('手机：１３８１２３４５６７８'),'手机：[电话1]');
assert.equal(clean('张三把李四的电话给张三。',[{start:0,end:2,kind:'person'},{start:3,end:5,kind:'person'}]),'[人物A]把[人物B]的电话给[人物A]。');
assert(!clean('password=demo_only_123').includes('demo_only'));
assert(!clean('Authorization: Bearer demo_only_abcdef123456').includes('demo_only'));
console.log('Web checks passed. Order classification:',clean('订单号 13812345678'));

