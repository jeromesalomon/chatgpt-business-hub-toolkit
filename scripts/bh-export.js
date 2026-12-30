// ChatGPT Business Hub export — read-only.
// Paste into the DevTools console of a chatgpt.com tab, logged in with the account that owns
// (or administers) the profile. Run it from https://chatgpt.com/business-hub/<profile_id>/insights
// to export that profile, or from https://chatgpt.com/business-hub to export every profile you can see.
//
// What it calls (only reads):
//   GET  /backend-api/chat/frontend/v1/business-profiles[?limit=50]          your profiles
//   GET  …/{id}/manager, …/manager/business-verification, …/website-crawl     profile state
//   POST …/{id}/insights, …/{id}/insights/discovery-topics                    the dashboard's read queries
//   GET  /backend-api/shopping/business-profiles/{id}/agent-builder/…         agent state and agent insights
// Nothing else, nothing outside chatgpt.com. No write endpoint is ever called.
//
// Options (set before pasting): window.BH_EXPORT_OPTIONS = {
//   download: true,        // save files to your Downloads folder
//   dailyTopics: true,     // one topics request per day (about 60 requests per profile)
//   breakdowns: true,      // platform / surface / country, local listings only
//   agent: true,           // agent configuration and agent insights, if an agent exists
//   delayMs: 350           // pause between requests
// }
(async () => {
  'use strict';
  if (window.__bhExportRunning) { console.warn('[bh-export] already running'); return; }
  window.__bhExportRunning = true;
  const opt = Object.assign({ download: true, dailyTopics: true, breakdowns: true, agent: true, delayMs: 350 }, window.BH_EXPORT_OPTIONS || {});
  const log = (...a) => console.log('[bh-export]', ...a);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const addDays = (d, n) => { const t = new Date(d + 'T00:00:00Z'); t.setUTCDate(t.getUTCDate() + n); return t.toISOString().slice(0, 10); };
  const today = new Date().toISOString().slice(0, 10);

  try {
    if (location.hostname !== 'chatgpt.com') throw new Error('Open chatgpt.com/business-hub first.');

    // ---- headers: the same ones the dashboard sends ----
    const session = await (await fetch('/api/auth/session', { credentials: 'include' })).json();
    if (!session || !session.accessToken) throw new Error('Not logged in to ChatGPT in this tab.');
    const did = (document.cookie.match(/(?:^|; )oai-did=([^;]+)/) || [])[1];
    const base = {
      Authorization: 'Bearer ' + session.accessToken,
      'Content-Type': 'application/json',
      originator: 'Codex Browser',
      'x-openai-web-frontend': 'codex_webview',
      'x-openai-codex-window-type': 'browser',
    };
    if (did) { base['oai-device-id'] = did; base['oai-did'] = did; }
    if (session.account && session.account.id) base['ChatGPT-Account-ID'] = session.account.id;
    // Business Hub routes need x-openai-use-sheep: 1; /shopping routes must not have it.
    const HUB = '/backend-api/chat/frontend/v1/business-profiles';
    const SHOP = '/backend-api/shopping/business-profiles';
    const calls = [];
    async function api(method, path, body) {
      const headers = Object.assign({}, base);
      if (path.startsWith(HUB)) headers['x-openai-use-sheep'] = '1';
      let status = 0, data = null;
      for (let attempt = 0; attempt < 2; attempt++) {
        try {
          const r = await fetch(path, { method, headers, body: body ? JSON.stringify(body) : undefined, credentials: 'include' });
          status = r.status;
          const text = await r.text();
          try { data = JSON.parse(text); } catch (e) { data = text.slice(0, 500); }
          if (status < 500) break;
        } catch (e) { data = String(e); }
        await sleep(1500);
      }
      calls.push({ method, path: path.replace(/\?.*$/, ''), status });
      if (calls.length % 10 === 0) log(calls.length, 'requests done, about 65 to 75 per profile…');
      await sleep(opt.delayMs);
      return { status, data };
    }

    // ---- which profiles ----
    const fromUrl = (location.pathname.match(/\/business-hub\/(bizprof_[A-Za-z0-9]+)/) || [])[1];
    let profiles = [];
    if (fromUrl) profiles = [fromUrl];
    else {
      const list = await api('GET', HUB + '?limit=50&include_pending_details=false');
      profiles = ((list.data && list.data.businesses) || []).map((b) => b.business_profile_id).filter(Boolean);
      if (!profiles.length) throw new Error('No profile found for this account.');
    }
    log('profiles:', profiles.length, '- this takes 2 to 4 minutes per profile, keep this tab open');

    const result = { tool: 'chatgpt-business-hub-toolkit/bh-export', version: '1.0.0', exported_at: new Date().toISOString(), profiles: [] };

    for (const pid of profiles) {
      log('profile', pid);
      const P = HUB + '/' + pid;
      const out = { business_profile_id: pid };

      // ---- profile state ----
      const manager = await api('GET', P + '/manager?consistency=relaxed-v1&projection=dashboard&include_pending_creation=true');
      if (manager.status !== 200) { out.error = { step: 'manager', status: manager.status, data: manager.data }; result.profiles.push(out); continue; }
      const m = manager.data;
      out.profile = m.profile ? {
        display_name: m.profile.display_name, profile_type: m.profile.profile_type, relationship: m.profile.relationship,
        scope: m.profile.scope, website_url: m.profile.website_url, entity_lookup_id: m.profile.entity_lookup_id,
      } : null;
      out.website_domain_verified = m.website_domain_verified;
      out.fields = (m.fields || []).map((f) => ({ field_key: f.field_key, section: f.section, preview_value: f.preview_value }));
      const ver = await api('GET', P + '/manager/business-verification');
      out.business_verification = ver.status === 200 ? { status: ver.data.status, can_verify: ver.data.can_verify } : { http_status: ver.status };
      const crawl = await api('GET', P + '/website-crawl');
      out.website_crawl = crawl.status === 200 ? crawl.data : { http_status: crawl.status };

      // ---- insights: every day the API still holds, 28 days per request ----
      const first = await api('POST', P + '/insights', { start_date: addDays(today, -28), end_date: today, compare_previous: true, latest_available: true });
      if (first.status !== 200) { out.insights_error = { status: first.status, data: first.data }; result.profiles.push(out); continue; }
      const md = first.data.metadata || {};
      out.insights = {
        analytics_scope: first.data.analytics_scope, identity: first.data.identity, entity_lookup_id: first.data.entity_lookup_id,
        latest_window: { start_date: first.data.start_date, end_date: first.data.end_date, summary: first.data.summary },
        metadata: md, days: {},
      };
      const start = md.available_start_date, end = md.available_end_date_exclusive;
      if (start && end) {
        for (let s = start; s < end; s = addDays(s, 28)) {
          const e = addDays(s, 28) < end ? addDays(s, 28) : end;
          const r = await api('POST', P + '/insights', { start_date: s, end_date: e, compare_previous: false, latest_available: false });
          for (const t of (r.data && r.data.timeseries) || []) out.insights.days[t.date] = t.metrics;
        }
      }

      // ---- breakdowns: local listings only ----
      if (opt.breakdowns && first.data.analytics_scope === 'local' && start && end) {
        out.breakdowns = {};
        for (const dim of ['platform', 'surface', 'country']) {
          out.breakdowns[dim] = [];
          for (let s = start; s < end; s = addDays(s, 28)) {
            const e = addDays(s, 28) < end ? addDays(s, 28) : end;
            const r = await api('POST', P + '/insights', { start_date: s, end_date: e, compare_previous: false, latest_available: false, breakdown: dim });
            out.breakdowns[dim].push({ start_date: s, end_date: e, status: r.status, breakdown: r.data && r.data.breakdown });
          }
        }
      }

      // ---- discovery topics ----
      const tw = await api('POST', P + '/insights/discovery-topics', { start_date: addDays(today, -28), end_date: today, compare_previous: true, latest_available: true });
      out.topics = { latest_window: tw.status === 200 ? tw.data : { http_status: tw.status, data: tw.data }, days: {} };
      const tmd = (tw.data && tw.data.metadata) || {};
      if (opt.dailyTopics && tmd.available_start_date && tmd.available_end_date_exclusive) {
        for (let d = tmd.available_start_date; d < tmd.available_end_date_exclusive; d = addDays(d, 1)) {
          const r = await api('POST', P + '/insights/discovery-topics', { start_date: d, end_date: addDays(d, 1), compare_previous: false, latest_available: false });
          const x = r.data || {};
          if (r.status === 200 && x.status !== 'unavailable') {
            out.topics.days[d] = { status: x.status, total: x.total_mention_count, matched: x.matched_mention_count, other: x.other_mention_count, unmatched: x.unmatched_mention_count, topics: x.topics || [] };
          }
        }
      }

      // ---- agent ----
      if (opt.agent) {
        const A = SHOP + '/' + pid + '/agent-builder';
        const target = await api('GET', A + '/insights/target');
        const aid = target.status === 200 && target.data && target.data.business_agent_id;
        out.agent = { target_status: target.status };
        if (target.status === 403) out.agent.note = (target.data && target.data.detail && target.data.detail.code) || 'forbidden';
        if (aid) {
          const conf = await api('GET', A + '/v2?include_preparation=true');
          if (conf.status === 200) {
            const c = conf.data;
            out.agent.config = { status: c.status, published: c.published, isSuspended: c.isSuspended, revision: c.revision, eligibility: c.eligibility,
              name: c.draft && c.draft.name, description: c.draft && c.draft.description, conversationStarters: c.draft && c.draft.conversationStarters,
              instructions_chars: c.draft && c.draft.instructions ? c.draft.instructions.length : null };
          }
          const q = '&business_agent_id=' + encodeURIComponent(aid);
          const ins = await api('GET', A + '/insights?start_date=' + addDays(today, -28) + '&end_date=' + today + q);
          out.agent.insights_28d = ins.data;
          const qual = await api('GET', A + '/insights/quality?start_date=' + addDays(today, -28) + '&end_date=' + today + q);
          out.agent.quality_28d = { status: qual.status, data: qual.data };
          out.agent.intents = {};
          for (const w of [1, 7, 14, 30]) {
            const r = await api('GET', A + '/insights/intents?window_days=' + w + q);
            out.agent.intents[w] = { status: r.status, data: r.data };
          }
          const imp = await api('GET', A + '/insights/improvements?window_days=7' + q);
          out.agent.improvements = { status: imp.status, data: imp.data };
        }
      }
      result.profiles.push(out);
    }
    result.calls = calls;

    // ---- CSV ----
    const esc = (v) => (v == null ? '' : /[",\n]/.test(String(v)) ? '"' + String(v).replace(/"/g, '""') + '"' : String(v));
    const csvDaily = [], csvTopics = [], csvBreak = [];
    csvTopics.push(['profile', 'date', 'topic_id', 'topic', 'mentions'].join(','));
    csvBreak.push(['profile', 'dimension', 'start_date', 'end_date', 'value', 'metric', 'event_count', 'status', 'unavailable_reason'].join(','));
    const metricNames = [...new Set(result.profiles.flatMap((p) => Object.values((p.insights && p.insights.days) || {}).flatMap((ms) => ms.map((x) => x.metric))))];
    csvDaily.push(['profile', 'date', ...metricNames.flatMap((mn) => [mn, mn + '_status']), 'topics_status', 'topics_total', 'topics_matched', 'topics_other', 'topics_unmatched'].join(','));
    for (const p of result.profiles) {
      const label = (p.insights && p.insights.identity && p.insights.identity.reporting_website_label) || (p.profile && p.profile.display_name) || p.business_profile_id;
      const days = (p.insights && p.insights.days) || {}, tdays = (p.topics && p.topics.days) || {};
      for (const d of [...new Set([...Object.keys(days), ...Object.keys(tdays)])].sort()) {
        const ms = days[d] || [], t = tdays[d];
        csvDaily.push([label, d, ...metricNames.flatMap((mn) => { const x = ms.find((y) => y.metric === mn); return x ? [x.event_count, x.unavailable_reason || x.status] : ['', '']; }),
          t ? t.status : '', t ? t.total : '', t ? t.matched : '', t ? t.other : '', t ? t.unmatched : ''].map(esc).join(','));
        for (const k of (t && t.topics) || []) csvTopics.push([label, d, k.semantic_cluster_id, k.semantic_cluster_label, k.mention_count].map(esc).join(','));
      }
      for (const [dim, chunks] of Object.entries(p.breakdowns || {})) {
        for (const ch of chunks) for (const row of ch.breakdown || []) {
          const value = row.value != null ? row.value : row.key != null ? row.key : row.dimension_value != null ? row.dimension_value : JSON.stringify(row).slice(0, 80);
          for (const mx of row.metrics || row.summary || []) csvBreak.push([label, dim, ch.start_date, ch.end_date, value, mx.metric, mx.event_count, mx.status, mx.unavailable_reason].map(esc).join(','));
        }
      }
    }
    result.csv = { daily: csvDaily.join('\n') + '\n', topics: csvTopics.join('\n') + '\n', breakdowns: csvBreak.join('\n') + '\n' };
    window.__bhExport = result;

    if (opt.download) {
      const save = (name, text, type) => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([text], { type })); a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 3000); };
      const stamp = today;
      const { csv, ...json } = result;
      save('business-hub-export-' + stamp + '.json', JSON.stringify(json, null, 2), 'application/json'); await sleep(500);
      save('business-hub-daily-' + stamp + '.csv', csv.daily, 'text/csv'); await sleep(500);
      save('business-hub-topics-' + stamp + '.csv', csv.topics, 'text/csv');
      if (csvBreak.length > 1) { await sleep(500); save('business-hub-breakdowns-' + stamp + '.csv', csv.breakdowns, 'text/csv'); }
    }
    log('done:', result.profiles.length, 'profile(s),', calls.length, 'requests. Result in window.__bhExport');
  } catch (err) {
    console.error('[bh-export]', err.message || err);
    window.__bhExportError = String(err.message || err);
  } finally {
    window.__bhExportRunning = false;
  }
})();
