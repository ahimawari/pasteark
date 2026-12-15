// ONNX host. Labels, decoding, policies and package hashes come from Rust.
function byteOffsets(text,tokens){
  const chars=new TextEncoder().encode(text);
  const map=new Map();let extra=256;
  for(let i=0;i<256;i++)map.set(String.fromCharCode(i>=33&&i<=126||i>=161&&i<=172||i>=174?i:extra++),i);
  let cursor=0;
  const units=[];
  for(let i=0;i<text.length;){
    const point=text.codePointAt(i),n=point>65535?2:1;
    const length=point<128?1:point<2048?2:point<=65535?3:4;
    for(let j=0;j<length;j++)units.push([i,i+n]);
    i+=n;
  }
  const offsets=tokens.map(token=>{
    const start=cursor;
    for(const c of token)if(map.get(c)!==chars[cursor++])throw Error("Token mismatch");
    return [units[start][0],units[cursor-1][1]];
  });
  if(cursor!==chars.length)throw Error("Truncated tokens");
  return offsets;
}

async function scanLocal(core,engine,text){
  const {ort,session,tok,m}=engine;
  const pad=+(m.id==="astrlink-guard");
  const enc=tok.encode(text,{add_special_tokens:false});
  const ids=enc.ids;
  const offsets=pad?alignTokens(text,enc.tokens).map(a=>{
    if(!a.ok)throw Error("Cannot align tokens");
    return [a.start,a.end];
  }):byteOffsets(text,enc.tokens);
  if(!ids.length&&text.trim())throw Error("No tokens");
  const spans=[];
  for(let start=0;start<ids.length;start+=m.stride){
    const chunk=ids.slice(start,start+m.window);
    const input=pad?[0,...chunk,2]:chunk;
    const feeds={};
    for(const name of session.inputNames){
      const values=name==="input_ids"?input:input.map(()=>name==="attention_mask"?1:0);
      feeds[name]=new ort.Tensor("int64",BigInt64Array.from(values,BigInt),[1,input.length]);
    }
    const out=await session.run(feeds);
    const tensor=out[session.outputNames[0]],width=m.labels.length;
    if(tensor.dims.join(",")!==[1,input.length,width].join(","))throw Error("Wrong logits shape");
    const logits=Array.from(tensor.data.subarray(pad*width,(pad+chunk.length)*width));
    spans.push(...core({op:"decode",model:m.id,offsets:offsets.slice(start,start+chunk.length),logits}));
    if(start+chunk.length>=ids.length)break;
  }
  return core({op:"validate",text,spans});
}

function modelURL(m,name){
  const sub=m.id==="privacy-filter"&&name.includes(".onnx")?"onnx/":m.prefix;
  return "https://huggingface.co/"+m.repo+"/resolve/"+m.revision+"/"+sub+name;
}
async function fetchVerified(m,name,progress){
  const url=modelURL(m,name);
  let cache;
  try{cache=await caches.open("pasteark-"+m.id+"-v2")}catch{}
  const hit=await cache?.match(url);
  const res=hit||await fetch(url,{credentials:"omit",referrerPolicy:"no-referrer"});
  if(!res.ok)throw Error("Model download failed");
  let data;
  if(progress&&!hit&&res.body){
    const total=+res.headers.get("content-length")||(m.id==="privacy-filter"?917120144:37124608);
    const bytes=new Uint8Array(total);
    let pos=0;
    const reader=res.body.getReader();
    for(;;){
      const {done,value}=await reader.read();
      if(done)break;
      bytes.set(value,pos);pos+=value.length;
      progress(Math.min(99,Math.round(pos*100/total)));
    }
    data=bytes.buffer;
  }else data=await res.arrayBuffer();
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",data)),b=>b.toString(16).padStart(2,"0")).join("");
  if(hash!==m.files[name]){
    if(cache)await cache.delete(url);
    throw Error("Corrupt model");
  }
  if(!hit&&cache)try{await cache.put(url,new Response(data))}catch{}
  return data;
}

async function openLocalModel(m,progress,initializing){
  const [ort,{Tokenizer}]=await Promise.all([
    import("https://cdn.jsdelivr.net/npm/onnxruntime-web@1.31.1/dist/ort.wasm.min.mjs"),
    import("https://cdn.jsdelivr.net/npm/@huggingface/tokenizers@0.2.0/dist/tokenizers.min.mjs")
  ]);
  ort.env.wasm.wasmPaths="https://cdn.jsdelivr.net/npm/onnxruntime-web@1.31.1/dist/";
  ort.env.wasm.numThreads=1;
  const readJSON=async name=>JSON.parse(new TextDecoder().decode(await fetchVerified(m,name)));
  const tok=new Tokenizer(await readJSON("tokenizer.json"),await readJSON("tokenizer_config.json"));
  const graph=await fetchVerified(m,m.graph);
  const path=m.graph+"_data";
  const data=await fetchVerified(m,path,progress);
  initializing();
  const session=await ort.InferenceSession.create(new Uint8Array(graph),{
    executionProviders:["wasm"],externalData:[{path,data:new Uint8Array(data)}]
  });
  return {ort,session,tok,m};
}

function alignTokens(text,tokens){
  const norm=s=>s.normalize("NFKC").toLowerCase();
  const out=[]; let pos=0;
  for(const tok of tokens){
    let surface=tok.replace(/▁/g," ").replace(/^##/,"");
    if(surface.startsWith(" ")) surface=surface.slice(1);
    if(!surface){ out.push({start:pos,end:pos,ok:true}); continue; }
    while(pos<text.length && /\s/u.test(text[pos])) pos++;
    if(surface==="[UNK]"||surface==="<unk>"){
      const end=Math.min(pos+(text.codePointAt(pos)>65535?2:1),text.length);
      out.push({start:pos,end,ok:end>pos}); pos=end; continue;
    }
    let found=null;
    const target=norm(surface);
    for(const len of new Set([surface.length,surface.length+1,surface.length-1,target.length,surface.length-2,surface.length+2,1])){
      if(len<1) continue;
      for(let i=pos;i<text.length&&i<pos+9;i++){
        if(i+len>text.length) continue;
        if(norm(text.slice(i,i+len))===target){ found=[i,i+len]; break; }
      }
      if(found) break;
    }
    if(!found){ out.push({start:pos,end:pos,ok:false}); continue; }
    const gap=text.slice(pos,found[0]);
    const ok=!/[\p{L}\p{N}]/u.test(gap);
    out.push({start:found[0],end:found[1],ok});
    pos=found[1];
  }
  return out;
}
