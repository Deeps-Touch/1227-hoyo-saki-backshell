const http=require('http'),fs=require('fs'),path=require('path');
const root=path.resolve('atlas/site');
http.createServer((req,res)=>{
 const url=new URL(req.url,'http://127.0.0.1');
 let f=path.resolve(root,'.'+decodeURIComponent(url.pathname));if(f===root||f.startsWith(root+path.sep)){if(f.endsWith(path.sep)||f===root)f=path.join(f,'index.html');
 if(fs.existsSync(f)&&fs.statSync(f).isFile()){
 const n=fs.statSync(f).size,m=req.headers.range?.match(/^bytes=(\d+)-(\d*)/);const start=m?+m[1]:0,end=m&&m[2]?Math.min(n-1,+m[2]):n-1;
 const headers={'Content-Type':({'.html':'text/html; charset=utf-8','.css':'text/css','.js':'text/javascript','.mp4':'video/mp4','.json':'application/json','.webp':'image/webp','.svg':'image/svg+xml'})[path.extname(f)]||'application/octet-stream','Content-Length':end-start+1,'Accept-Ranges':'bytes'};
 if(m)headers['Content-Range']='bytes '+start+'-'+end+'/'+n;
 res.writeHead(m?206:200,headers);const p=fs.createReadStream(f,{start,end});p.pipe(res);res.on('close',()=>p.destroy());return}}
 res.writeHead(404);res.end();
}).listen(19287,'127.0.0.1')
