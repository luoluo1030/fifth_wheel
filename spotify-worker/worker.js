// 伍輪 Spotify 正在聽：Cloudflare Worker（直接貼到 Cloudflare 後台）
// 需要的秘密變數：CLIENT_ID、CLIENT_SECRET、RT_LUO、RT_NOR（後兩個授權後才有）
// shortcut: refresh token 放在 Worker 秘密變數，不用 KV；Spotify 換發新 token 時要手動重貼一次
const WHO = { luo: '珞珞', nor: '諾琳' };
const SCOPE = 'user-read-currently-playing user-read-recently-played';
const cors = { 'Access-Control-Allow-Origin': '*', 'Content-Type': 'application/json; charset=utf-8' };

async function token(env, body) {
  const r = await fetch('https://accounts.spotify.com/api/token', {
    method: 'POST',
    headers: { Authorization: 'Basic ' + btoa(env.CLIENT_ID + ':' + env.CLIENT_SECRET), 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams(body),
  });
  return r.json();
}
const trk = t => t && { name: t.name, artist: (t.artists || []).map(a => a.name).join('、'), album: t.album?.name, img: t.album?.images?.[1]?.url || t.album?.images?.[0]?.url, url: t.external_urls?.spotify };

async function person(env, key) {
  const rt = env['RT_' + key.toUpperCase()];
  if (!rt) return { who: WHO[key], ok: false };
  const at = (await token(env, { grant_type: 'refresh_token', refresh_token: rt })).access_token;
  if (!at) return { who: WHO[key], ok: false };
  const h = { Authorization: 'Bearer ' + at };
  const [now, rec] = await Promise.all([
    fetch('https://api.spotify.com/v1/me/player/currently-playing', { headers: h }),
    fetch('https://api.spotify.com/v1/me/player/recently-played?limit=10', { headers: h }),
  ]);
  const n = now.status === 200 ? await now.json() : null;
  const r = rec.ok ? await rec.json() : { items: [] };
  return {
    who: WHO[key], ok: true,
    now: n && n.is_playing && n.currently_playing_type === 'track' ? trk(n.item) : null,
    recent: (r.items || []).map(i => ({ ...trk(i.track), at: i.played_at })),
  };
}

export default {
  async fetch(req, env, ctx) {
    const u = new URL(req.url);
    const cb = u.origin + '/callback';
    if (u.pathname === '/login') {
      const q = new URLSearchParams({ client_id: env.CLIENT_ID, response_type: 'code', redirect_uri: cb, scope: SCOPE, state: u.searchParams.get('who') || 'luo' });
      return Response.redirect('https://accounts.spotify.com/authorize?' + q, 302);
    }
    if (u.pathname === '/callback') {
      const j = await token(env, { grant_type: 'authorization_code', code: u.searchParams.get('code') || '', redirect_uri: cb });
      const k = 'RT_' + (u.searchParams.get('state') === 'nor' ? 'NOR' : 'LUO');
      const msg = j.refresh_token
        ? `授權成功！請把下面這串複製到 Cloudflare 的秘密變數 ${k}：\n\n${j.refresh_token}\n\n貼好之後這個頁面就可以關掉了。`
        : '授權失敗：' + JSON.stringify(j);
      return new Response(msg, { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
    }
    if (u.pathname === '/api') {
      const cache = caches.default, ck = new Request(u.origin + '/api');
      const hit = await cache.match(ck);
      if (hit) return hit;
      const data = { at: Date.now(), people: await Promise.all(Object.keys(WHO).map(k => person(env, k).catch(() => ({ who: WHO[k], ok: false })))) };
      const res = new Response(JSON.stringify(data), { headers: { ...cors, 'Cache-Control': 'max-age=30' } });
      ctx.waitUntil(cache.put(ck, res.clone()));
      return res;
    }
    return new Response('伍輪 Spotify 小後端運作中', { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
  },
};
