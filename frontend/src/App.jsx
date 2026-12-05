import { useEffect, useState, useCallback, useRef } from 'react'
import { get, post, patch, put, del } from './api.js'

const useHash = () => { const [h, setH] = useState(location.hash.slice(1) || '/'); useEffect(() => { const f = () => setH(location.hash.slice(1) || '/'); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f) }, []); return h }
const tone = (s) => ({ COMPLETED: 'ok', ACCEPTED: 'ok', READY: 'ok', GENERATING: 'acc', VALIDATING: 'acc', DOWNLOADING: 'acc', FAILED: 'bad', WAITING_FOR_CREDITS: 'warn', WAITING_FOR_PROVIDER: 'warn', MANUAL_ACTION_REQUIRED: 'warn', RETRYING: 'warn' }[s] || '')
const Pill = ({ s, children }) => <span className={'pill ' + tone(s)}>{children || s}</span>
const fmt = (n) => (n == null ? 'unknown' : Number(n).toFixed(1))

function fmtTime(at) {
  if (!at) return ''
  const hasZone = /(Z|[+-]\d\d:?\d\d)$/.test(at)
  const d = new Date(hasZone ? at : at + 'Z')
  return isNaN(d.getTime()) ? '' : d.toLocaleTimeString()
}

function useAsync(fn, deps) {
  const [st, setSt] = useState({ data: null, err: null, loading: true })
  const run = useCallback(() => fn().then((data) => setSt({ data, err: null, loading: false })).catch((err) => setSt((s) => ({ ...s, err, loading: false }))), deps)
  useEffect(() => { run() }, [run])
  return [st, run]
}

// The film's look. Empty value = the app picks (its default style). The list comes from the server catalog.
function StylePicker({ value, onChange }) {
  const [st] = useAsync(() => get('/styles'), [])
  const styles = st.data?.styles || []
  const cats = [...new Set(styles.map((s) => s.category))]
  return <>
    <label>Style</label>
    <select value={value} onChange={(e) => onChange(e.target.value)} disabled={st.loading}>
      <option value="">{st.loading ? 'Loading styles…' : 'Auto — let the app choose'}</option>
      {cats.map((c) => <optgroup key={c} label={c}>{styles.filter((s) => s.category === c).map((s) => <option key={s.slug} value={s.slug}>{s.en} · {s.cn}</option>)}</optgroup>)}
    </select>
  </>
}

// The narration voice. "Auto" lets the app pick one to match the film's style; "basic" is the robotic
// eSpeak fallback. The neural voices come from GET /voices.
function VoicePicker({ value, onChange }) {
  const [st] = useAsync(() => get('/voices'), [])
  const vs = st.data?.voices || []
  const accents = [...new Set(vs.map((v) => v.accent))]
  return <select value={value} onChange={(e) => onChange(e.target.value)} disabled={st.loading}
    title="Offline neural voice (Kokoro). Auto matches the film style; Basic is a robotic fallback.">
    <option value="">{st.loading ? 'Loading voices…' : 'Voice: Auto — match the style'}</option>
    {accents.map((a) => <optgroup key={a} label={a}>{vs.filter((v) => v.accent === a).map((v) => <option key={v.id} value={v.id}>{v.name} · {v.gender} · {v.feel}</option>)}</optgroup>)}
    <option value="basic">Basic (robotic) — no download</option>
  </select>
}

// Word-by-word caption timing using the user's own speech-to-text key. Any one connected engine is enough.
function AlignCaptions({ pid, onDone }) {
  const [st] = useAsync(() => get('/stt/providers'), [])
  const [pid2, setPid2] = useState(''), [busy, setBusy] = useState(false), [msg, setMsg] = useState(''), [err, setErr] = useState('')
  const conn = (st.data?.providers || []).filter((p) => (st.data?.connected || []).includes(p.id) && p.file_stt)
  if (st.loading) return <span className="mut">Checking caption engines…</span>
  if (!conn.length) return <span className="mut">Connect a speech-to-text key in <a href="#/providers">Providers</a> to time the captions word by word.</span>
  const go = async () => { setBusy(true); setErr(''); setMsg(''); try { const r = await post(`/projects/${pid}/narration/align`, { provider_id: pid2 }); setMsg(`Aligned ${r.words} words across ${r.aligned_segments} lines with ${r.provider}`); onDone && onDone() } catch (x) { setErr(x.message) } finally { setBusy(false) } }
  return <span className="row" style={{ gap: 6, alignItems: 'center' }}>
    <select value={pid2} onChange={(e) => setPid2(e.target.value)}><option value="">Caption engine: Auto ({conn[0].id})</option>{conn.map((p) => <option key={p.id} value={p.id}>{p.id}</option>)}</select>
    <button style={{ background: 'var(--panel2)' }} onClick={go} disabled={busy}>{busy ? 'Aligning…' : 'Align captions to voice'}</button>
    {msg && <span className="mut">{msg}</span>}{err && <span className="err">{err}</span>}
  </span>
}

// The speech-to-text engines and their keys. Kept beside the video-provider keys but parameterized, because
// these keys only ever time captions.
function SttKeys({ onSaved }) {
  const [st, reload] = useAsync(() => get('/stt/providers'), [])
  const [lang, setLang] = useState(''), [vals, setVals] = useState({}), [busy, setBusy] = useState(false), [msg, setMsg] = useState(''), [err, setErr] = useState('')
  if (st.loading) return <p className="mut">Loading…</p>
  if (st.err) return <div className="err">{st.err.message}</div>
  const { providers, connected } = st.data
  const saveOne = async (pid) => { const key = (vals[pid] || '').trim(); if (!key) return; setBusy(true); setErr(''); setMsg(''); try { await post(`/stt/providers/${pid}/connect`, { api_key: key, language: lang }); setVals({ ...vals, [pid]: '' }); setMsg(`${pid} key saved`); reload(); onSaved && onSaved() } catch (x) { setErr(x.message) } finally { setBusy(false) } }
  return <div className="card">
    <div className="row"><b className="sp">Word-level captions (speech-to-text)</b><span className="mut">{connected.length ? `${connected.length} connected` : 'none connected'}</span></div>
    <p className="mut" style={{ fontSize: 12 }}>Optional, bring your own key. Connect one engine to time the captions to the voice word by word (and drive the karaoke highlight). Only the project's own narration audio is sent, the remote copy is deleted right after, and the result is cached, so a run stays cheap. With none connected, captions still land on the voice at line level.</p>
    <label>Language (optional, e.g. en-IN)</label><input value={lang} onChange={(e) => setLang(e.target.value)} placeholder="provider default" style={{ maxWidth: 220 }} />
    {providers.map((p) => <div key={p.id} className="row" style={{ alignItems: 'center', gap: 8, marginTop: 6 }}>
      <span className="sp" style={{ minWidth: 250 }}>{p.name}{connected.includes(p.id) && <Pill s="ok">connected</Pill>}{!p.file_stt && <Pill s="warn">no file input</Pill>}</span>
      <input type="password" autoComplete="off" placeholder={connected.includes(p.id) ? 'replace key' : 'paste key'} value={vals[p.id] || ''} onChange={(e) => setVals({ ...vals, [p.id]: e.target.value })} />
      <button className="sec" onClick={() => saveOne(p.id)} disabled={busy || !vals[p.id]}>Save</button>
      {p.key_url && <a href={p.key_url} target="_blank" rel="noreferrer">Get a key</a>}
      {connected.includes(p.id) && <button className="dng" onClick={async () => { await del(`/stt/providers/${p.id}`); reload() }}>Remove</button>}
    </div>)}
    {msg && <div className="mut" style={{ marginTop: 8 }}>{msg}</div>}{err && <div className="err" style={{ marginTop: 8 }}>{err}</div>}
  </div>
}

function Auth({ onAuth }) {
  const [mode, setMode] = useState('login'), [f, setF] = useState({ email: '', password: '', name: '' }), [err, setErr] = useState('')
  const go = async (e) => { e.preventDefault(); setErr(''); try { await post('/auth/' + mode, f); onAuth() } catch (x) { setErr(x.message) } }
  return <div className="auth"><div className="brand" style={{ fontSize: 28 }}>VGOH</div>
    <p className="mut">AI Video Generation Harness. Bring your own provider keys. Your keys, credits and projects stay private to your account; when a provider runs out of credit the project is handed to the next connected provider with the scene context. This handoff is tested with simulated providers; it has not yet been verified across two real providers.</p>
    <form className="card" onSubmit={go}>
      <h2>{mode === 'login' ? 'Sign in' : 'Create account'}</h2>
      {mode === 'register' && <><label>Name</label><input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /></>}
      <label>Email</label><input type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
      <label>Password</label><input type="password" required minLength={8} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />
      {err && <div className="err">{err}</div>}
      <div className="row" style={{ marginTop: 14 }}><button>{mode === 'login' ? 'Sign in' : 'Create account'}</button>
        <a href="#" onClick={(e) => { e.preventDefault(); setMode(mode === 'login' ? 'register' : 'login') }}>{mode === 'login' ? 'Need an account?' : 'Have an account?'}</a></div>
    </form></div>
}

function Dashboard() {
  const [d] = useAsync(() => Promise.all([get('/dashboard'), get('/projects')]), [])
  const [prompt, setPrompt] = useState(''), [style, setStyle] = useState(''), [busy, setBusy] = useState(false), [err, setErr] = useState('')
  if (d.loading) return <p className="mut">Loading…</p>
  if (d.err) return <div className="err">{d.err.message}</div>
  const [, projects] = d.data
  const makeVideo = async (e) => {
    e.preventDefault(); setBusy(true); setErr('')
    try {
      const p = await post('/stories', { prompt, target_duration: 32, aspect_ratio: '16:9', resolution: '720p', style })
      location.hash = '/p/' + p.id
    } catch (x) { setErr(x.message); setBusy(false) }
  }
  return <>
    <div className="hero">
      <form onSubmit={makeVideo}>
        <textarea className="hero-input" rows={3} required minLength={3} autoFocus value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder="Describe your idea…" />
        <div className="row" style={{ marginTop: 14, alignItems: 'flex-end', gap: 12 }}>
          <div style={{ flex: 1, maxWidth: 320 }}><StylePicker value={style} onChange={setStyle} /></div>
          <button className="hero-btn" disabled={busy}>{busy ? 'Starting…' : 'Generate'}</button>
        </div>
        {err && <div className="err">{err}</div>}
      </form>
    </div>
    {projects.length > 0 && <>
      <h2 style={{ marginTop: 28 }}>Your videos</h2>
      <div className="grid">{projects.map((p) => <a key={p.id} href={'#/p/' + p.id} className="card" style={{ color: 'inherit' }}>
        <div className="row"><h3 className="sp">{p.title}</h3><Pill s={p.status} /></div>
        <div className="mut">{[p.aspect_ratio, p.resolution, p.target_duration + 's'].filter(Boolean).join(' · ')}</div>
        <div className="bar" style={{ marginTop: 10 }}><i style={{ width: Math.min(100, 100 * (p.accepted_duration || 0) / p.target_duration) + '%' }} /></div>
        <div className="mut" style={{ marginTop: 4 }}>{fmt(p.accepted_duration)}s of {p.target_duration}s accepted</div></a>)}</div>
    </>}
  </>
}

function NewProject() {
  const [f, setF] = useState({ title: '', concept: '', script: '', target_duration: 32, aspect_ratio: '9:16', resolution: '1080p', fps: 30, visual_style: 'soft colorful 3D educational animation', mode: 'free_only', require_storyboard_approval: true })
  const [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.type === 'number' ? Number(e.target.value) : e.target.type === 'checkbox' ? e.target.checked : e.target.value })
  const go = async (e) => { e.preventDefault(); setBusy(true); setErr('')
    try { const p = await post('/projects', f); let llm = null; try { const pv = await get('/providers'); const c = pv.connections.find((x) => x.provider_id === 'llm_openai_compat'); if (c) llm = { model: (c.config || {}).model || 'default' } } catch (_) { /* heuristic planner */ } await post(`/projects/${p.id}/plan`, llm ? { llm } : {}); location.hash = '/p/' + p.id } catch (x) { setErr(x.message); setBusy(false) } }
  return <form onSubmit={go}><h1>New video</h1>
    <div className="card"><label>Title</label><input required value={f.title} onChange={set('title')} />
      <label>Concept / brief</label><textarea value={f.concept} onChange={set('concept')} placeholder="What is the video about? Who is it for?" />
      <label>Script or narration (optional, used for scene timing and subtitles)</label><textarea value={f.script} onChange={set('script')} /></div>
    <div className="card"><div className="grid">
      <div><label>Duration (seconds)</label><input type="number" min={2} max={600} value={f.target_duration} onChange={set('target_duration')} /></div>
      <div><label>Aspect ratio</label><select value={f.aspect_ratio} onChange={set('aspect_ratio')}><option>9:16</option><option>16:9</option><option>1:1</option></select></div>
      <div><label>Resolution</label><select value={f.resolution} onChange={set('resolution')}><option>1080p</option><option>720p</option></select></div>
      <div><label>FPS</label><input type="number" min={12} max={60} value={f.fps} onChange={set('fps')} /></div></div>
      <StylePicker value={f.style} onChange={(v) => setF({ ...f, style: v })} />
      <label>Spend mode</label><select value={f.mode} onChange={set('mode')}><option value="free_only">Free credits only (no paid usage)</option></select>
      <label className="row"><input type="checkbox" style={{ width: 'auto' }} checked={f.require_storyboard_approval} onChange={set('require_storyboard_approval')} /> Review the storyboard before generating</label></div>
    {err && <div className="err">{err}</div>}<button disabled={busy}>{busy ? 'Planning…' : 'Create and plan storyboard'}</button></form>
}

function Console({ pid }) {
  const [ev, setEv] = useState([]), ref = useRef()
  useEffect(() => { setEv([]); const es = new EventSource(`/api/v1/projects/${pid}/events`); es.onmessage = (m) => setEv((x) => [...x, JSON.parse(m.data)].slice(-400)); return () => es.close() }, [pid])
  useEffect(() => { if (ref.current) ref.current.scrollTop = ref.current.scrollHeight }, [ev])
  return <div className="console" ref={ref}>{ev.map((e) => <div key={e.id} className={/fail|error|exhaust|timeout/.test(e.kind) ? 'bad' : /handoff|provider_selected|recover/.test(e.kind) ? 'warn' : ''}>
    <span className="t">{fmtTime(e.at)}</span> <span className="k">{e.kind}</span> {e.message}</div>)}{!ev.length && <span className="t">waiting for events…</span>}</div>
}

function Process({ p, scenes, pid }) {
  // The inside process, live: what the harness is doing while it runs in the background.
  const accepted = scenes.filter((s) => s.status === 'ACCEPTED').length
  const current = scenes.find((s) => s.status !== 'ACCEPTED')
  const steps = [
    { label: 'Idea received', done: true },
    { label: 'Story planned', done: scenes.length > 0 },
    { label: `Generating scenes (${accepted}/${scenes.length} accepted)`, done: accepted === scenes.length && scenes.length > 0,
      now: ['GENERATING', 'SELECTING_PROVIDER', 'DOWNLOADING', 'VALIDATING', 'RETRYING', 'SWITCHING_PROVIDER'].includes(p.status),
      detail: current ? `scene ${current.idx + 1}: ${current.status.toLowerCase().replace(/_/g, ' ')}${current.note ? ' — ' + current.note : ''}` : '' },
    { label: 'Composing final video', done: p.status === 'COMPLETED', now: ['COMPOSING', 'FINAL_VALIDATION'].includes(p.status) },
    { label: 'Ready to download', done: p.status === 'COMPLETED' },
  ]
  return <div className="card">
    <h2>Making your video…</h2>
    <div className="bar" style={{ margin: '10px 0 14px' }}><i style={{ width: Math.min(100, 100 * (p.accepted_duration || 0) / p.target_duration) + '%' }} /></div>
    {steps.map((s, i) => <div key={i} className={'step' + (s.done ? ' done' : s.now ? ' now' : '')}>
      <span className="dot">{s.done ? '✓' : i + 1}</span>
      <span><b>{s.label}</b>{s.detail && <div className="mut" style={{ fontSize: 12 }}>{s.detail}</div>}</span>
    </div>)}
    <h3 style={{ marginTop: 14 }}>Live process</h3>
    <Console pid={pid} />
  </div>
}


function Project({ pid }) {
  const [st, reload] = useAsync(() => Promise.all([get('/projects/' + pid), get(`/projects/${pid}/scenes`), get(`/projects/${pid}/timeline`), get(`/projects/${pid}/handoffs`), get(`/projects/${pid}/manual-tasks`)]), [pid])
  const [tab, setTab] = useState('board'), [err, setErr] = useState(''), [exp, setExp] = useState(null), [msg, setMsg] = useState('')
  const [voice, setVoice] = useState(''), [burnCaptions, setBurnCaptions] = useState(false), [karaoke, setKaraoke] = useState(false)
  useEffect(() => { const t = setInterval(reload, 3000); return () => clearInterval(t) }, [reload])
  // A finished export shows on the Export tab without pressing Export again.
  useEffect(() => { if (st.data && !exp) { const done = (st.data[0].exports || []).find((e) => e.status === 'DONE'); if (done) setExp(done) } }, [st.data, exp])
  const act = async (fn) => { setErr(''); try { await fn(); reload() } catch (x) { setErr(x.message) } }
  const addVoice = () => act(async () => { const r = await post(`/projects/${pid}/narration/synthesize`, { voice, speed: 0.98 });
    setMsg(r.engine === 'kokoro' ? `Voiced ${r.segments} segments with the neural voice (${r.voice}${r.timed_segments ? `, ${r.timed_segments} timed to the voice` : ''})` : `Voiced ${r.segments} segments with the basic voice`) })
  const doExport = () => act(async () => { const e = await post(`/projects/${pid}/export`, { burn_subtitles: burnCaptions, captions_karaoke: karaoke }); const poll = async () => { const x = await get('/exports/' + e.id); setExp(x); if (!['DONE', 'FAILED'].includes(x.status)) setTimeout(poll, 1500) }; poll() })
  if (st.loading) return <p className="mut">Loading…</p>
  if (st.err) return <div className="err">{st.err.message}</div>
  const [p, scenes, tl, handoffs, manual] = st.data
  const running = ['GENERATING', 'SELECTING_PROVIDER', 'DOWNLOADING', 'VALIDATING', 'COMPOSING'].includes(p.status)
  const colors = { ACCEPTED: '#1f6b52', GENERATING: '#14617a', FAILED: '#6b2a2a', RETRYING: '#6b5513' }
  return <>
    <div className="row"><h1 className="sp">{p.title}</h1><Pill s={p.status} /></div>
    <p className="mut">{p.aspect_ratio} · {p.resolution || p.canonical_state?.resolution || '720p'} · {p.fps}fps · {p.target_duration}s · {fmt(p.accepted_duration)}s accepted</p>
    <div className="row" style={{ marginBottom: 12 }}>
      {['STORYBOARD_READY', 'AWAITING_USER_APPROVAL'].includes(p.status) && <button onClick={() => act(() => post(`/projects/${pid}/approve`))}>Approve storyboard</button>}
      {['STORYBOARD_READY', 'READY', 'APPROVED'].includes(p.status) && <button onClick={() => act(() => post(`/projects/${pid}/generate`))}>Generate</button>}
      {running && <button className="sec" onClick={() => act(() => post(`/projects/${pid}/pause`))}>Pause</button>}
      {p.status === 'PAUSED' && <button onClick={() => act(() => post(`/projects/${pid}/resume`))}>Resume</button>}
      {['WAITING_FOR_CREDITS', 'WAITING_FOR_PROVIDER', 'FAILED'].includes(p.status) && <button onClick={() => act(() => post(`/projects/${pid}/resume`))}>Retry now</button>}
      {!['COMPLETED', 'CANCELLED'].includes(p.status) && <button className="dng" onClick={() => confirm('Cancel this project?') && act(() => post(`/projects/${pid}/cancel`))}>Cancel</button>}
      {tl.accepted >= tl.total - 0.05 && <button onClick={doExport}>Export final video</button>}</div>
    <div className="card"><div className="row" style={{ gap: 12, flexWrap: 'wrap', alignItems: 'center' }}>
      <VoicePicker value={voice} onChange={setVoice} />
      <button style={{ background: 'var(--panel2)' }} onClick={addVoice}>Add voice</button>
      <AlignCaptions pid={pid} onDone={reload} />
      <label className="row" style={{ gap: 6 }}><input type="checkbox" style={{ width: 'auto' }} checked={burnCaptions} onChange={(e) => setBurnCaptions(e.target.checked)} /> Burn captions</label>
      <label className="row" style={{ gap: 6 }}><input type="checkbox" style={{ width: 'auto' }} checked={karaoke} onChange={(e) => setKaraoke(e.target.checked)} disabled={!burnCaptions} /> Highlight spoken words <span className="mut">(word-by-word after you align captions)</span></label>
      <span className="mut">Captions match the film style; the neural voice already times each line to the speech, and a connected caption engine refines it to the word.</span>
    </div></div>
    {['WAITING_FOR_CREDITS', 'WAITING_FOR_PROVIDER'].includes(p.status) && <div className="banner">Waiting: no eligible provider has credit. Connect another provider in <a href="#/providers">Providers</a>; generation continues from the same scene automatically.</div>}
    {err && <div className="err">{err}</div>}{msg && <div className="card" style={{ borderColor: "var(--ok, #3a7)" }}>{msg}</div>}
    {(running || ['RETRYING', 'SWITCHING_PROVIDER', 'WAITING_FOR_CREDITS', 'WAITING_FOR_PROVIDER', 'FINAL_VALIDATION'].includes(p.status)) && p.status !== 'MANUAL_ACTION_REQUIRED'
      ? <Process p={p} scenes={scenes} pid={pid} />
      : <><div className="tabs">{['board', 'timeline', 'console', 'handoffs', 'manual', 'export'].map((t) => <a key={t} href="#" className={tab === t ? 'on' : ''} onClick={(e) => { e.preventDefault(); setTab(t) }}>{{ board: 'Storyboard', timeline: 'Timeline', console: 'Live console', handoffs: 'Handoffs', manual: 'Manual tasks (' + manual.length + ')', export: 'Export' }[t]}</a>)}</div>
    {tab === 'board' && <div className="grid">{scenes.map((s) => <SceneCard key={s.id} s={s} p={p} act={act} />)}</div>}
    {tab === 'timeline' && <div className="card"><div className="tl">{tl.scenes.map((s) => <div key={s.scene_id} title={s.title} style={{ flex: s.duration, background: colors[s.status] || 'var(--panel2)' }}>{s.idx + 1}{s.provider ? ' · ' + s.provider : ''}</div>)}</div>
      <table style={{ marginTop: 12 }}><thead><tr><th>#</th><th>Start</th><th>Dur</th><th>Status</th><th>Provider</th><th>QA</th></tr></thead><tbody>{tl.scenes.map((s) => <tr key={s.scene_id}><td>{s.idx + 1}</td><td>{fmt(s.start)}s</td><td>{fmt(s.duration)}s</td><td><Pill s={s.status} /></td><td>{s.provider || '-'}</td><td>{s.overall ?? '-'}</td></tr>)}</tbody></table></div>}
    {tab === 'console' && <Console pid={pid} />}
    {tab === 'handoffs' && <div>{handoffs.map((h) => <div className="card" key={h.id}><div className="row"><b>{h.from || 'start'} → {h.to}</b><Pill>{h.reason}</Pill></div>
      <details><summary className="mut">Context package carried to the next provider</summary><pre style={{ whiteSpace: 'pre-wrap', fontSize: 12 }}>{JSON.stringify(h.package, null, 2)}</pre></details></div>)}{!handoffs.length && <p className="mut">No handoffs yet.</p>}</div>}
    {tab === 'manual' && <div>{manual.map((m, i) => <div className="card" key={i}><pre style={{ whiteSpace: 'pre-wrap' }}>{JSON.stringify(m, null, 2)}</pre></div>)}{!manual.length && <p className="mut">No manual tasks.</p>}</div>}
    {tab === 'export' && <div className="card">{!exp ? <p className="mut">Finish all scenes, then press Export final video.</p> : <><Pill s={exp.status} />
      {exp.status === 'DONE' && <><video controls src={`/api/v1/exports/${exp.id}/files/video`} /><div className="row" style={{ marginTop: 10 }}>
        <a className="btn" href={`/api/v1/exports/${exp.id}/files/video`} download>Download MP4</a>
        {['subtitles', 'captions', 'report', 'storyboard'].map((k) => <a key={k} className="btn" style={{ background: 'var(--panel2)' }} href={`/api/v1/exports/${exp.id}/files/${k}`}>{k}</a>)}</div></>}
      {['QUEUED', 'RUNNING'].includes(exp.status) && <p className="mut">Composing…</p>}
      {exp.status === 'FAILED' && <div className="err">{exp.error}</div>}</>}</div>}</>}
  </>
}

function SceneCard({ s, p, act }) {
  const [edit, setEdit] = useState(false), [pr, setPr] = useState(s.prompt || ''), [dur, setDur] = useState(s.duration)
  const acc = s.candidates?.find((c) => c.id === s.accepted_artifact_id)
  const mock = acc && /^mock/.test(acc.provider || '')
  const short = (s.title || '').length > 48 ? s.title.slice(0, 46) + '…' : s.title
  return <div className="card scene"><div className="row"><b className="sp" title={s.title}>{s.idx + 1}. {short}</b><Pill s={s.status} /></div>
    <div className="mut">{fmt(s.duration)}s{acc ? ' · ' + acc.provider : ''}{mock ? ' · MOCK (simulated, not AI)' : ''}{s.retries ? ' · retries ' + s.retries : ''}</div>
    {acc && <video controls preload="metadata" playsInline poster={'/api/v1/media/' + acc.id + '?frame=first'} src={'/api/v1/media/' + acc.id} style={{ marginTop: 8 }} />}
    {acc?.quality && <div className="mut" style={{ marginTop: 4 }} title="OpenCV sharpness, motion, resolution and continuity heuristics. Not a human review and no character-identity match was tested.">Heuristic QA {acc.quality.overall}{mock ? ' (mock demo)' : ''} · no identity check</div>}
    {s.last_error && <div className="err">{s.last_error}</div>}
    {!edit ? <details><summary className="mut">Prompt details</summary><p style={{ fontSize: 13 }}>{s.prompt}</p></details> : <><textarea value={pr} onChange={(e) => setPr(e.target.value)} /><label>Duration</label><input type="number" value={dur} onChange={(e) => setDur(Number(e.target.value))} /></>}
    <div className="row">{!edit ? <button className="sec" onClick={() => setEdit(true)}>Edit</button> : <button onClick={() => act(async () => { await patch('/scenes/' + s.id, { prompt: pr, duration: dur }); setEdit(false) })}>Save</button>}
      <button className="sec" onClick={() => act(() => post(`/scenes/${s.id}/regenerate`))}>Regenerate</button></div></div>
}

function BulkKeys({ onSaved }) {
  const [st, reload] = useAsync(() => get('/keys'), [])
  const [vals, setVals] = useState({}), [busy, setBusy] = useState(false), [msg, setMsg] = useState(''), [err, setErr] = useState('')
  if (st.loading) return <p className="mut">Loading…</p>
  if (st.err) return <div className="err">{st.err.message}</div>
  const { providers, configured_count } = st.data
  const savable = providers.filter((p) => p.requires_key)
  const save = async () => {
    const keys = {}
    for (const [pid, v] of Object.entries(vals)) if (v) keys[pid] = v
    if (!Object.keys(keys).length) { setMsg('nothing to save'); return }
    setBusy(true); setErr(''); setMsg('')
    try {
      const r = await put('/keys/bulk', { keys })
      setMsg(`saved ${r.stored.length} key(s)` + (r.failed.length ? `, ${r.failed.length} failed` : ''))
      if (r.failed.length) setErr(r.failed.map((x) => `${x.provider_id}: ${x.error}`).join('; '))
      setVals({}); reload(); onSaved && onSaved()
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }
  return <div className="card">
    <div className="row"><b className="sp">Enter keys for several providers at once</b><span className="mut">{configured_count} of {providers.length} providers have keys</span></div>
    <p className="mut" style={{ fontSize: 12 }}>Paste a key for any provider and save them all in one go. Keys are encrypted on the server and never sent back to the browser.</p>
    {savable.map((p) => <div key={p.provider_id} className="row" style={{ alignItems: 'center', gap: 8, marginTop: 6 }}>
      <span className="sp" style={{ minWidth: 220 }}>{p.name}{p.is_mock && <Pill s="warn">MOCK</Pill>}{p.has_key && <Pill s="ok">configured</Pill>}</span>
      <input type="password" autoComplete="off" placeholder={p.has_key ? 'replace key' : 'paste key'} value={vals[p.provider_id] || ''} onChange={(e) => setVals({ ...vals, [p.provider_id]: e.target.value })} />
    </div>)}
    <div className="row" style={{ marginTop: 12 }}><button onClick={save} disabled={busy}>{busy ? 'Saving…' : 'Save all entered keys'}</button>{msg && <span className="mut">{msg}</span>}</div>
    {err && <div className="err">{err}</div>}
  </div>
}


function Providers() {
  const [st, reload] = useAsync(() => get('/providers'), [])
  const [sel, setSel] = useState(null), [f, setF] = useState({ label: 'default', secret: '', balance: '' }), [err, setErr] = useState(''), [led, setLed] = useState(null)
  if (st.loading) return <p className="mut">Loading…</p>
  if (st.err) return <div className="err">{st.err.message}</div>
  const { catalog, connections } = st.data
  const connect = async (e) => { e.preventDefault(); setErr(''); try { await post(`/providers/${sel.id}/connect`, { label: f.label, secret: f.secret || null, balance: f.balance === '' ? null : Number(f.balance), config: sel.id === 'llm_openai_compat' ? { base_url: f.base_url || '', model: f.model || 'default' } : sel.is_mock && f.init !== '' && f.init != null ? { initial_credits: Number(f.init) } : (sel.id === 'replicate' && f.free ? { free_trial_only: true } : {}) }); setSel(null); setF({ label: 'default', secret: '', balance: '' }); reload() } catch (x) { setErr(x.message) } }
  return <><h1>Providers</h1>
    <div className="note">Keys are encrypted on the server and never sent back to the browser. Credits are tracked per connection; a balance is only trusted when the provider reports it, otherwise it is marked as entered by you.</div>
    <h2>Your connections</h2>
    {connections.map((c) => <div className="card" key={c.id}><div className="row"><b className="sp">{c.provider_id} / {c.label}</b><span className="mut">{c.secret_hint}</span>
      <button className="sec" onClick={async () => setLed({ id: c.id, rows: await get(`/credentials/${c.id}/ledger`) })}>Ledger</button><button className="dng" onClick={async () => { await del('/credentials/' + c.id); reload() }}>Remove</button></div>
      {c.pools.map((q) => <div key={q.id} className="mut">{fmt(q.available)} {q.unit} available ({q.balance_source}, confidence {q.confidence}) {q.exhausted && <Pill s="WAITING_FOR_CREDITS">exhausted</Pill>} {q.is_paid && <Pill s="warn">paid</Pill>}</div>)}</div>)}
    {!connections.length && <p className="mut">None yet.</p>}
    {led && <div className="card"><h3>Ledger</h3><table><tbody>{led.rows.map((r, i) => <tr key={i}><td>{r.kind || r.entry_type}</td><td>{r.amount}</td><td className="mut">{r.note || r.reason || ''}</td></tr>)}</tbody></table></div>}
    <h2 style={{ marginTop: 18 }}>API keys</h2>
    <BulkKeys onSaved={reload} />
    <h2 style={{ marginTop: 18 }}>Word-level captions</h2>
    <SttKeys onSaved={reload} />
    <h2 style={{ marginTop: 18 }}>Catalog</h2>
    {sel && <form className="card" onSubmit={connect}><h3>Connect {sel.name}</h3>
      <label>Label</label><input value={f.label} onChange={(e) => setF({ ...f, label: e.target.value })} />
      <label>{sel.id === 'hf_space_ltx' ? 'Hugging Face token (optional: leave empty for the small anonymous allowance, or paste a free-account token to use your own)' : 'API key (stored encrypted, server side)'}</label><input type="password" autoComplete="off" value={f.secret} onChange={(e) => setF({ ...f, secret: e.target.value })} />
      {sel.id === 'llm_openai_compat' && <><label>Endpoint base URL (OpenAI-compatible, e.g. https://host/v1)</label><input value={f.base_url || ''} onChange={(e) => setF({ ...f, base_url: e.target.value })} /><label>Model name</label><input value={f.model || ''} onChange={(e) => setF({ ...f, model: e.target.value })} /></>}
      {sel.id === 'replicate' && <label style={{ display: 'flex', gap: 8, alignItems: 'center' }}><input type="checkbox" style={{ width: 'auto' }} checked={!!f.free} onChange={(e) => setF({ ...f, free: e.target.checked })} />Free-trial mode (operator-verified accounts only; the server rejects it for everyone else, who connect as a paid pool that stays blocked until paid spend is approved)</label>}
      <label>{sel.id === 'hf_space_ltx' ? 'Run budget: how many free clips you allow (required). The real free GPU allowance is small and not readable; the Space refuses calls when it is used up.' : 'Credit balance, if the provider does not report one (optional)'}</label><input type="number" step="any" value={f.balance} onChange={(e) => setF({ ...f, balance: e.target.value })} />
      {sel.is_mock && <><label>MOCK provider: simulated credits (testing only, no real video is generated by mock providers)</label><input type="number" step="any" value={f.init ?? ''} onChange={(e) => setF({ ...f, init: e.target.value })} /></>}
      {err && <div className="err">{err}</div>}<div className="row" style={{ marginTop: 12 }}><button>Verify and connect</button><button type="button" className="sec" onClick={() => setSel(null)}>Cancel</button></div></form>}
    <div className="grid">{catalog.filter((g) => g.category !== 'transcription').map((g) => <div className="card" key={g.id}><div className="row"><b className="sp">{g.name}</b>{g.is_mock && <Pill s="warn">MOCK</Pill>}<Pill s={g.implemented ? 'ok' : ''}>{g.implemented ? 'adapter ready' : 'not implemented'}</Pill></div>
      <div className="mut">{g.category} · {g.verification}</div><p style={{ fontSize: 12 }} className="mut">{g.notes}</p>
      <div className="row">{g.implemented && <button className="sec" onClick={() => { setSel(g); setErr('') }}>Connect</button>}{g.key_url && <a href={g.key_url} target="_blank" rel="noreferrer">Get a key</a>}{g.docs_url && <a href={g.docs_url} target="_blank" rel="noreferrer">Docs</a>}<a href="#/help">How to get a free key</a></div></div>)}</div></>
}

function Characters() {
  const [st, reload] = useAsync(() => get('/characters'), [])
  const [f, setF] = useState({ name: '', description: '', style: '' }), [err, setErr] = useState('')
  const add = async (e) => { e.preventDefault(); setErr(''); try { await post('/characters', f); setF({ name: '', description: '', style: '' }); reload() } catch (x) { setErr(x.message) } }
  const upload = async (c, file) => { const r = await fetch(`/api/v1/characters/${c.id}/references?kind=front&filename=${encodeURIComponent(file.name)}`, { method: 'PUT', headers: { 'X-VGOH': '1' }, body: file, credentials: 'same-origin' }); if (!r.ok) setErr('upload failed'); reload() }
  return <><h1>Character studio</h1><p className="mut">Characters keep the same look across scenes and providers.</p>
    <form className="card" onSubmit={add}><label>Name</label><input required value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
      <label>Appearance (be specific: colors, clothing, shapes)</label><textarea value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} />{err && <div className="err">{err}</div>}<div style={{ marginTop: 10 }}><button>Add character</button></div></form>
    <div className="grid">{(st.data || []).map((c) => <div className="card" key={c.id}><b>{c.name}</b><p className="mut">{c.description}</p><input type="file" accept="image/*" onChange={(e) => e.target.files[0] && upload(c, e.target.files[0])} />
      <button className="dng" style={{ marginTop: 8 }} onClick={async () => { await del('/characters/' + c.id); reload() }}>Delete</button></div>)}</div></>
}

function Coverage() {
  return <><h1>About</h1><div className="card"><p className="mut">Free narration voice: eSpeak NG (GPL-3.0), robotic, runs on the server. See THIRD_PARTY_NOTICES.md in the repository for the license and source.</p><p>VGOH coordinates several AI video providers. It plans the storyboard, picks a provider per scene, tracks each connection's credits, validates every clip, and when a provider runs out it continues on the next one with the style, characters, last frame and narration carried over.</p>
    <p className="mut">Current status is documented in the project repository under docs/. Mock providers exist only to test the workflow and are always labeled MOCK. No generated result in this app is faked.</p></div></>
}


const FREE_PROVIDERS = [
  {
    name: 'Hugging Face Space — LTX-Video (FREE, no key needed)',
    what: 'Real AI video, free, no account, no key. The app connects it automatically — nothing to do. Optional: a free Hugging Face account token gives the Space its own daily GPU allowance instead of the shared anonymous one.',
    steps: [
      'Sign up free at huggingface.co (email confirmation).',
      'Go to Settings → Access Tokens → New token. Name it anything, type "Read".',
      'Copy the token (starts with hf_).',
      'In this app: Providers → find "Free: Hugging Face Space" → Connect → paste the token → set a run budget (how many free clips per day you allow).',
    ],
    link: 'https://huggingface.co/settings/tokens', linkLabel: 'huggingface.co/settings/tokens',
  },
  {
    name: 'Replicate (free key; free-trial runs for verified accounts)',
    what: 'Creating the key is free. Some accounts get limited free "Try for Free" runs of minimax/video-01 (real 6s 720p clips); the allowance is not published. Otherwise each run is $0.50 and the app blocks paid use unless you approve a budget.',
    steps: [
      'Sign up at replicate.com (free, no card needed for an account).',
      'Go to Account → API tokens → Create token.',
      'Copy the token (starts with r8_).',
      'In this app: Providers → "API keys" panel or the Replicate card → paste the key.',
      'Free-trial mode must be enabled by the site operator; everyone else connects as a paid pool that stays blocked until a per-project budget is approved.',
    ],
    link: 'https://replicate.com/account/api-tokens', linkLabel: 'replicate.com/account/api-tokens',
  },
  {
    name: 'Manual route — free web apps + import (always free, unlimited)',
    what: 'The app writes the full scene brief for you (prompt, style, characters, continuity). You generate the clip in any free web app and import it back — the clip goes through the same quality checks as any provider.',
    steps: [
      'Free web apps with daily allowances: Google Flow (labs.google/flow — 50 free credits/day ≈ 5 Lite 720p videos), plus the free tiers of the Kling, Luma and Pika consumer apps.',
      'In this app: open your project → Manual tasks tab → copy the scene prompt (the brief carries the full story context).',
      'Generate the clip in the web app at the aspect ratio your project uses, and download it.',
      'In this app: Manual tasks → Import → choose the downloaded file. Repeat per scene.',
    ],
    link: 'https://labs.google/flow', linkLabel: 'labs.google/flow (Google Flow)',
  },
]

const NOT_FREE = [
  'fal.ai — no free API tier; occasional free credits apply to their playground only, not the API.',
  'Pollinations — every video model was flagged paid_only on 2026-11-27. Keys now come from https://enter.pollinations.ai/ (the old auth page is retired).',
  'Google Gemini API — no free tier for video; the Veo API models were shut down on 2026-10-22.',
  'Hugging Face Inference Providers — free accounts include no credits; PRO is $2/month.',
  'Runway, Luma, Kling, Pika APIs — no free tier listed on their pricing pages.',
]

function Help() {
  return <>
    <h1>Help: free providers and how to get keys</h1>
    <div className="card">
      <h2>Where to enter keys</h2>
      <p className="mut">Providers page → <a href="#/providers">API keys panel</a>. Paste one or several keys and press "Save all entered keys". Keys are encrypted on the server and never sent back to the browser.</p>
    </div>
    <h2 style={{ marginTop: 18 }}>Free providers</h2>
    {FREE_PROVIDERS.map((p) => <div className="card" key={p.name}>
      <h3>{p.name}</h3>
      <p className="mut">{p.what}</p>
      <ol style={{ margin: '8px 0', paddingLeft: 20 }}>{p.steps.map((s, i) => <li key={i} style={{ marginBottom: 6 }}>{s}</li>)}</ol>
      <a href={p.link} target="_blank" rel="noreferrer">Get it here: {p.linkLabel}</a>
    </div>)}
    <h2 style={{ marginTop: 18 }}>Not free (verified 2026-11-28 — don&apos;t waste time)</h2>
    <div className="card"><ul style={{ margin: 0, paddingLeft: 20 }}>{NOT_FREE.map((n) => <li key={n} style={{ marginBottom: 6 }}>{n}</li>)}</ul></div>
  </>
}

function Waking() {
  const [slow, setSlow] = useState(false)
  useEffect(() => { const t = setTimeout(() => setSlow(true), 3000); return () => clearTimeout(t) }, [])
  return <div className="mut" style={{ padding: 20 }} role="status">
    <p>Loading…</p>
    {slow && <p>The server may be waking up. It sleeps when idle on the free plan, so the first load can take a little while. This page will continue by itself.</p>}
  </div>
}

export default function App() {
  const h = useHash(), [user, setUser] = useState(undefined)
  const load = () => get('/auth/me').then(setUser).catch(() => setUser(null))
  useEffect(() => { load() }, [])
  if (user === undefined) return <Waking />
  if (!user) return <Auth onAuth={load} />
  const m = h.match(/^\/p\/(.+)$/)
  const nav = [['/', 'Dashboard'], ['/new', 'New video'], ['/characters', 'Characters'], ['/providers', 'Providers'], ['/help', 'Help & keys'], ['/about', 'About']]
  return <div className="shell"><aside className="side"><div className="brand">VGOH</div><nav className="nav">{nav.map(([p, l]) => <a key={p} href={'#' + p} className={h === p ? 'on' : ''}>{l}</a>)}</nav>
    <div className="mut" style={{ marginTop: 20, fontSize: 12 }}>{user.email}<br /><a href="#" onClick={async (e) => { e.preventDefault(); await post('/auth/logout'); setUser(null) }}>Sign out</a></div></aside>
    <main className="main">{m ? <Project pid={m[1]} key={m[1]} /> : h === '/new' ? <NewProject /> : h === '/providers' ? <Providers /> : h === '/characters' ? <Characters /> : h === '/help' ? <Help /> : h === '/about' ? <Coverage /> : <Dashboard />}</main></div>
}
