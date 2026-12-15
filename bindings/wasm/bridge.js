// One synchronous JSON call per operation after asynchronous WASM startup.
function bindCore(wasm) {
  const encode = new TextEncoder(), decode = new TextDecoder("utf-8",{fatal:true});
  return request => {
    const input = encode.encode(JSON.stringify(request));
    const p = wasm.pa_alloc(input.length);
    if (!p) throw new RangeError("Request too large");
    let out=0, size=0;
    try {
      new Uint8Array(wasm.memory.buffer,p,input.length).set(input);
      out = wasm.pa_run(p,input.length);
      if (!out) throw new Error("No response from PasteArk Core");
      size = new DataView(wasm.memory.buffer).getUint32(out,true);
      const response = JSON.parse(decode.decode(new Uint8Array(wasm.memory.buffer,out+4,size)));
      if (response.error) throw new Error(response.error);
      return response;
    } finally {
      input.fill(0);
      wasm.pa_free(p,input.length);
      if (out) wasm.pa_free(out,size+4);
    }
  };
}
async function loadPasteArk(){
  const response=await fetch("./bindings/wasm/pasteark.wasm.gz",{cache:"no-cache"});
  if (!response.ok) throw new Error("Cannot load local engine");
  let bytes=await response.arrayBuffer();
  if(new Uint8Array(bytes)[0]===31){
    const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    bytes=await new Response(stream).arrayBuffer();
  }
  const {instance}=await WebAssembly.instantiate(bytes);
  return bindCore(instance.exports);
}
