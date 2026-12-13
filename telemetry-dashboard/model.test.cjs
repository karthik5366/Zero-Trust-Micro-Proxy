// Run with node --test telemetry-dashboard/model.test.cjs, independent of the gateway.
const test = require('node:test');
const assert = require('node:assert/strict');
const Z = require('./model.js');

test('coalesces events by record index and bounds the retained window', () => {
  const rows=Array.from({length:502},(_,i)=>({index:i+1}));
  const items=Z.merge(rows,[{index:502,decision:'ALLOW'}, {type:'connected'}]);
  assert.equal(items.length,500);
  assert.equal(items[0].decision,'ALLOW');
  assert.equal(items.at(-1).index,3);
  assert.deepEqual(Z.merge([],null),[]);
});
test('counts only traffic and computes latency from HTTP observations', () => {
  const counts={total:13,allow:2,deny:1,rate_limited:2,tls_reject:3,shadow_deny:1,error:1};
  const events=[{method:'TLS_HANDSHAKE',duration_us:0},{method:'CONTROL',duration_us:10},
    ...[1241,121,133].map(duration_us=>({method:'GET',duration_us}))];
  assert.deepEqual(Z.summary(counts,events),{total:10,blocked:6,median:133,sampled:3});
  assert.equal(Z.summary(counts,[]).median,null);
});
test('registry, policy, emergency revocation and new callers all populate the workload list', () => {
  const status={rules:[{Identity:Z.full('reader')},{identity:'reader'}],
    revoked_identities:['paused','fixed'],emergency_revoked_identities:['paused'],static_revoked_identities:['fixed']};
  const events=[{identity:'unverified',method:'TLS_HANDSHAKE'},{identity:'control-plane-admin',method:'CONTROL'},
    {identity:Z.full('new-caller'),method:'GET',decision:'DENY'},{identity:'reader',method:'GET'}];
  const rows=Z.identities(status,events,[{spiffe_id:Z.full('enrolled')}]);
  assert.deepEqual(rows.map(row=>row.label),['new-caller','reader','paused','fixed','enrolled']);
  assert.equal(rows[1].rules,2);
  assert.equal(rows[2].emergency,true);
  assert.equal(rows[3].fixed,true);
  assert.equal(rows[4].rules,0);
  assert.equal(Z.short('spiffe://another/sa/reader'),'spiffe://another/sa/reader');
});
test('denied requests without an upstream do not light up a backend', () => {
  const routes={'/api/':'http://a','/api/v1/':'http://a','/docs/':'http://b'};
  const events=[{index:9,method:'GET',path:'/docs/',target_backend:'none',decision:'DENY'},
    {index:8,method:'GET',path:'/api/v1/x',target_backend:'http://a',decision:'ALLOW'}];
  const rows=Z.routes({routes},events);
  assert.equal(rows[0].path,'/api/v1/');
  assert.equal(rows[0].last.index,8);
  assert.equal(rows[1].last,undefined);
  assert.equal(rows[2].last,undefined);
});
test('searches all record fields and distinguishes control and learning events', () => {
  const rows=[{index:2,method:'CONTROL',decision:'REVOKED'},{index:1,method:'GET',decision:'SHADOW_DENY',entry_hash:'abc123'}];
  assert.equal(Z.select(rows,'CONTROL','').length,1);
  assert.equal(Z.select(rows,'SHADOW_DENY','BC12')[0].index,1);
  assert.equal(Z.tone(rows[1]),'warn');
  assert.equal(Z.select(rows,'DENY','abc').length,0);
  assert.equal(Z.esc('<a href="x">&'), '&lt;a href=&quot;x&quot;&gt;&amp;');
});
test('enrollment command uses explicit loopback CA, a hidden token prompt and safe arguments', () => {
  assert.equal(Z.caAddress('18444'),'http://127.0.0.1:18445');
  assert.equal(Z.caAddress('28444','40444'),'http://127.0.0.1:40444');
  assert.equal(Z.caAddress('31488'),'');
  assert.equal(Z.enrollCommand('new-reader',Z.caAddress('8444')),
    'python control-plane/enroll.py --ca-url http://127.0.0.1:8445 --token - --out ./workloads --name new-reader');
  assert.throws(()=>Z.enrollCommand('bad service',Z.caAddress('8444')));
  assert.throws(()=>Z.enrollCommand('service','http://other:8445'));
  assert.throws(()=>Z.enrollCommand('service','http://localhost:99999'));
});
