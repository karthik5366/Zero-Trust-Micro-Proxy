/* Pure transformations shared by the console and the offline Node tests. */
'use strict';
const Zeta = (() => {
  const prefix = 'spiffe://zetashield.local/ns/default/sa/';
  const full = value => value.startsWith('spiffe://') ? value : prefix + value;
  const short = value => value?.startsWith(prefix) ? value.slice(prefix.length) : value;
  const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  })[c]);
  const human = value => String(value || '').toLowerCase().replace(/_/g, ' ').replace(/^./, c => c.toUpperCase());
  const decision = value => ({
    ALLOW: 'Allowed', DENY: 'Denied', SHADOW_DENY: 'Learning pass', RATE_LIMITED: 'Rate limited',
    TLS_REJECT: 'TLS rejected', CONTROL_DENY: 'Admin denied', UNREVOKED: 'Restored'
  })[value] || human(value);
  function tone(event) {
    if (!event) return '';
    if (['DENY', 'RATE_LIMITED', 'TLS_REJECT', 'CONTROL_DENY', 'REVOKED'].includes(event.decision)) return 'bad';
    if (event.decision === 'ALLOW') return 'good';
    return event.method === 'CONTROL' ? 'info' : 'warn';
  }
  const isRequest = event => event.method !== 'CONTROL' && event.method !== 'TLS_HANDSHAKE';
  const isWorkload = event => isRequest(event) && event.identity && !['unverified', 'none'].includes(event.identity);
  function normalizeRule(r) {
    return { identity: r.Identity ?? r.identity, methods: r.Methods ?? r.methods ?? [],
      path_prefix: r.PathPrefix ?? r.path_prefix, rate: r.RateLimit ?? r.rate_limit ?? 0 };
  }
  function merge(current, incoming) {
    const byIndex = new Map(current.map(e => [e.index, e]));
    for (const event of incoming || []) {
      if (Number.isSafeInteger(event?.index) && event.index > 0) byIndex.set(event.index, event);
    }
    return [...byIndex.values()].sort((a, b) => b.index - a.index).slice(0, 500);
  }
  function select(events, decision, text) {
    const needle = text.toLowerCase().trim();
    return events.filter(e => (!decision || (decision === 'CONTROL' ? e.method === 'CONTROL' : e.decision === decision)) &&
      (!needle || Object.values(e).some(field => String(field).toLowerCase().includes(needle))));
  }
  function summary(metrics, events) {
    const blocked = metrics.deny + metrics.tls_reject + metrics.rate_limited;
    const total = metrics.allow + metrics.shadow_deny + metrics.error + blocked;
    const durations = events.filter(isRequest).filter(e => Number.isFinite(e.duration_us))
      .slice(0, 100).map(e => e.duration_us).sort((a, b) => a - b);
    const median = durations.length ? durations[Math.ceil(durations.length / 2) - 1] : null;
    return { total, blocked, median, sampled: durations.length };
  }
  function identities(status, events, certs) {
    const revoked = new Set((status.revoked_identities || []).map(full));
    const fixed = new Set((status.static_revoked_identities || []).map(full));
    const emergency = new Set((status.emergency_revoked_identities || []).map(full));
    const rules = (status.rules || []).map(normalizeRule);
    const found = new Map();
    const ensure = id => {
      const key = full(id);
      if (!found.has(key)) found.set(key, { id: key, label: short(key), rules: 0,
        revoked: revoked.has(key), fixed: fixed.has(key), emergency: emergency.has(key) });
      return found.get(key);
    };
    for (const item of events) {
      if (isWorkload(item)) {
        const row = ensure(item.identity);
        if (!row.last) row.last = item;
      }
    }
    for (const rule of rules) ensure(rule.identity).rules++;
    for (const id of revoked) ensure(id);
    for (const cert of certs || []) ensure(cert.spiffe_id);
    return [...found.values()];
  }
  function routes(status, events) {
    const entries = Object.entries(status.routes || {}).map(([path, target]) => ({path, target}));
    for (const event of events) {
      if (!isRequest(event) || !event.target_backend || event.target_backend === 'none') continue;
      const candidates = entries.filter(route => route.target === event.target_backend && event.path.startsWith(route.path));
      const route = candidates.sort((a, b) => b.path.length - a.path.length)[0];
      if (route && !route.last) route.last = event;
    }
    return entries.sort((a, b) => (b.last?.index || 0) - (a.last?.index || 0) || a.path.localeCompare(b.path));
  }
  function caAddress(port, hint) {
    if (hint && /^\d{1,5}$/.test(hint) && +hint > 0 && +hint < 65536) return 'http://127.0.0.1:' + hint;
    return /^(?:\d)?8444$/.test(port) ? 'http://127.0.0.1:' + (+port + 1) : '';
  }
  function enrollCommand(service, address) {
    if (!/^[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}$/.test(service)) throw Error('Use a simple workload name with letters, digits, dashes or underscores.');
    if (!/^https?:\/\/(?:127\.0\.0\.1|localhost):[1-9]\d{0,4}$/.test(address) || +address.split(':').pop() > 65535) {
      throw Error('Enter the local or SSH-forwarded CA address including port, such as http://127.0.0.1:18445.');
    }
    return 'python control-plane/enroll.py --ca-url ' + address + ' --token - --out ./workloads --name ' + service;
  }
  return { full, short, esc, human, decision, tone, isRequest, normalizeRule, merge, select,
    summary, identities, routes, caAddress, enrollCommand };
})();
if (typeof module !== 'undefined') module.exports = Zeta;
