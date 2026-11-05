if(identity.uuid!=='8d568d130b8828f8')throw Error('Wrong main board');
const bytes=new TextEncoder().encode('abc');
const sha256=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
if(sha256!=='ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')throw Error('SHA-256 known vector mismatch');
return {identity,sha256,readOnly:true};
