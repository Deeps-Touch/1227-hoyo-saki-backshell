import fs from 'node:fs';import {gunzipSync} from 'node:zlib';
export function load(src='v8-back'){
 const z=gunzipSync(fs.readFileSync('atlas/site/print/models/'+src+'.bin')),h=new Uint32Array(z.buffer,z.byteOffset,4);
 return {P:new Float32Array(z.buffer,z.byteOffset+16,h[1]*3),I:new Uint32Array(z.buffer,z.byteOffset+16+12*h[1],3*h[2])}
}
