// Places one call via the local bridge, follows it, auto-approves the model's hangup request, saves transcript.
import fs from 'node:fs';
const { BRIDGE_URL, BRIDGE_API_KEY, NUM, INSTR, STYLE, VOICE, MAXMIN, CALLS_DIR,
        TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, CALLER_NAME } = process.env;
const caller = CALLER_NAME || 'the account holder';
const H = { 'content-type': 'application/json', authorization: `Bearer ${BRIDGE_API_KEY}` };
const api = async (p, o = {}) => { const r = await fetch(BRIDGE_URL + p, { ...o, headers: H }); return { status: r.status, body: await r.json().catch(() => ({})) }; };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const LANG_RULES = `LANGUAGE: The person you call speaks Hebrew. Speak natural, polite, modern Israeli Hebrew from the first word, unless they switch to another language. Keep sentences short. Numbers, dates and times spoken in Hebrew the way Israelis say them. Disclose at the start, in Hebrew, that you are an AI assistant calling on behalf of ${caller}. Never claim to be human. Do not agree to payments, commitments or share personal/ID/credit-card details that are not explicitly in the goal; if asked for something not covered, say you will have ${caller} get back to them. When the goal is done or it is a dead end, say a brief goodbye in Hebrew and emit [[HANGUP_REQUESTED]].`;
const goal = LANG_RULES + '\n\n' + fs.readFileSync(INSTR, 'utf8');
const body = { to: NUM, goal, style: STYLE || 'custom' };
if (VOICE) body.voice = VOICE;

const placed = await api('/call', { method: 'POST', body: JSON.stringify(body) });
if (!placed.body.ok) { console.error('call failed:', placed.status, JSON.stringify(placed.body)); process.exit(1); }
const sid = placed.body.callSid;
console.error(`[call] placed sid=${sid}`);

const twilioStatus = async () => {
  if (!TWILIO_ACCOUNT_SID) return null;
  const r = await fetch(`https://api.twilio.com/2010-04-01/Accounts/${TWILIO_ACCOUNT_SID}/Calls/${sid}.json`,
    { headers: { authorization: 'Basic ' + Buffer.from(`${TWILIO_ACCOUNT_SID}:${TWILIO_AUTH_TOKEN}`).toString('base64') } });
  const j = await r.json().catch(() => ({})); return j.status || null;
};

const start = Date.now(); let last = { lines: [] }, hung = false, final = null;
while (true) {
  await sleep(3000);
  const t = await api('/transcript?callSid=' + sid);
  if (t.status === 200) last = t.body;
  if (last.hangupRequested && !hung) { hung = true; await sleep(2500); await api('/hangup', { method: 'POST', body: JSON.stringify({ callSid: sid }) }); console.error('[call] hangup (requested by agent)'); }
  if (Date.now() - start > MAXMIN * 60000 && !hung) { hung = true; await api('/hangup', { method: 'POST', body: JSON.stringify({ callSid: sid }) }); console.error('[call] hangup (max duration)'); }
  const st = await twilioStatus();
  if (st && ['completed', 'busy', 'failed', 'no-answer', 'canceled'].includes(st)) { final = st; break; }
  if (!st && t.status === 404) break;
  if (Date.now() - start > (Number(MAXMIN) + 3) * 60000) { final = 'timeout'; break; }
}
const t = await api('/transcript?callSid=' + sid); if (t.status === 200) last = t.body;
const stamp = new Date().toISOString().replace(/[:.]/g, '-');
const base = `${CALLS_DIR}/${stamp}_${NUM.slice(-4)}`;
const txt = (last.lines || []).map((l) => `${new Date(l.ts).toLocaleTimeString('he-IL', { timeZone: 'Asia/Jerusalem' })} ${l.role === 'agent' ? 'agent' : 'callee'}: ${l.text}`).join('\n');
fs.writeFileSync(base + '.json', JSON.stringify({ callSid: sid, status: final, lines: last.lines }, null, 2), { mode: 0o600 });
fs.writeFileSync(base + '.txt', txt + '\n', { mode: 0o600 });
console.log(JSON.stringify({ callSid: sid, status: final, transcriptFile: base + '.txt', lines: (last.lines || []).length }));
