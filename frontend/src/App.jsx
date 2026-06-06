import { useEffect, useMemo, useState } from 'react'
import {
  Activity,
  BarChart3,
  BriefcaseBusiness,
  Building2,
  Check,
  ExternalLink,
  FileText,
  Globe2,
  HeartPulse,
  LineChart,
  Newspaper,
  Play,
  RefreshCw,
  Send,
  Sparkles,
  Stethoscope,
  Wand2,
  X,
  Zap,
} from 'lucide-react'
import './App.css'

const API_BASE = 'http://127.0.0.1:8000'

const AUDIENCE_ICONS = {
  CTO: Building2,
  Investor: BriefcaseBusiness,
  Clinical: Stethoscope,
  Founder: Sparkles,
}

const SOURCE_LABELS = {
  in_production: 'In Production',
  implementation: 'Implementation',
  reimbursement: 'Reimbursement',
  evidence: 'Evidence',
  clinical_trials: 'Clinical Trials',
  fda: 'FDA',
  funding: 'Funding',
  who: 'WHO',
  arxiv: 'Research',
}

function formatSource(source) {
  const value = String(source || 'unknown').toLowerCase()
  return SOURCE_LABELS[value] || value.replaceAll('_', ' ')
}

async function api(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  })
  if (!response.ok) throw new Error(`API request failed: ${path}`)
  return response.json()
}

function formatPercent(value) {
  const numeric = Number(value || 0)
  const pct = numeric > 1 ? numeric : numeric * 100
  return pct ? `${pct.toFixed(0)}%` : 'N/A'
}

function renderMarkdown(markdown) {
  const escaped = String(markdown || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')

  return escaped
    .replace(/^### (.*)$/gm, '<h3>$1</h3>')
    .replace(/^## (.*)$/gm, '<h2>$1</h2>')
    .replace(/^# (.*)$/gm, '<h1>$1</h1>')
    .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
    .replace(/\[(.*?)\]\((https?:\/\/.*?)\)/g, '<a href="$2" target="_blank" rel="noreferrer">$1</a>')
    .replace(/^\- (.*)$/gm, '<li>$1</li>')
    .replace(/\n/g, '<br />')
}

function MetricCard({ title, value, subtitle, icon: Icon }) {
  return (
    <div className="metric-card">
      <div className="metric-top">
        <span>{title}</span>
        <Icon size={18} />
      </div>
      <strong>{value}</strong>
      <p>{subtitle}</p>
    </div>
  )
}

function SignalCard({ signal, onKeep, onDrop }) {
  return (
    <article className="signal-card">
      <div className="signal-top">
        <span>{formatSource(signal.source)}</span>
        <strong>{formatPercent(signal.quality_score)}</strong>
      </div>
      <h4>{signal.title}</h4>
      <p>{signal.why_it_matters || signal.summary}</p>
      <div className="tag-row">
        {(signal.impact_tags || []).map((tag) => <span key={tag}>{tag}</span>)}
      </div>
      <div className="signal-actions">
        <button onClick={() => onKeep(signal)}><Check size={15} /> Keep</button>
        <button onClick={() => onDrop(signal)}><X size={15} /> Drop</button>
        {signal.url && <a href={signal.url} target="_blank" rel="noreferrer">Source <ExternalLink size={14} /></a>}
      </div>
    </article>
  )
}

function StoryBeat({ beat, index }) {
  return (
    <article className="story-beat">
      <div className="beat-number">{index + 1}</div>
      <div>
        <span>{beat.label}</span>
        <h4>{beat.title}</h4>
        <p>{beat.angle}</p>
        <small>{beat.source}</small>
      </div>
    </article>
  )
}

function AudienceTakeaways({ takeaways }) {
  return (
    <section className="audience-grid" id="audience">
      {Object.entries(takeaways || {}).map(([audience, items]) => {
        const Icon = AUDIENCE_ICONS[audience] || Sparkles
        return (
          <article className="audience-card" key={audience}>
            <div className="audience-head">
              <span><Icon size={18} /></span>
              <h3>{audience}</h3>
            </div>
            {items.map((item) => <p key={item}>{item}</p>)}
          </article>
        )
      })}
    </section>
  )
}

function MeaningCard({ title, body }) {
  return (
    <article className="meaning-card">
      <span>{title}</span>
      <p>{body}</p>
    </article>
  )
}

function ChecklistCard({ title, icon: Icon, items, tone }) {
  return (
    <article className={`checklist-card ${tone || ''}`}>
      <div className="checklist-head">
        <Icon size={19} />
        <h3>{title}</h3>
      </div>
      {items.map((item) => <p key={typeof item === 'string' ? item : item.prediction}>{typeof item === 'string' ? item : item.prediction}</p>)}
    </article>
  )
}

function WatchNext({ items }) {
  return (
    <div className="watch-grid">
      {(items || []).map((item) => (
        <article className="watch-card" key={item.trigger}>
          <span>{item.horizon}</span>
          <h4>{item.trigger}</h4>
          <p>{item.prediction}</p>
        </article>
      ))}
    </div>
  )
}

function App() {
  const [overview, setOverview] = useState(null)
  const [dailyBrief, setDailyBrief] = useState(null)
  const [draftText, setDraftText] = useState('')
  const [pipelineStatus, setPipelineStatus] = useState({ state: 'idle', message: '' })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [statusMessage, setStatusMessage] = useState('')
  const [viewMode, setViewMode] = useState('preview')

  async function loadApp() {
    setError('')
    try {
      const [overviewData, briefData, pipelineData] = await Promise.all([
        api('/api/overview'),
        api('/api/daily-brief'),
        api('/api/pipeline/status'),
      ])
      setOverview(overviewData)
      setDailyBrief(briefData)
      setDraftText(briefData.markdown || '')
      setPipelineStatus(pipelineData)
    } catch {
      setError('Could not connect to Accio API. Start FastAPI on port 8000, then refresh.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadApp()
  }, [])

  useEffect(() => {
    if (pipelineStatus.state !== 'running') return undefined
    const timer = setInterval(async () => {
      try {
        const status = await api('/api/pipeline/status')
        setPipelineStatus(status)
        if (status.state !== 'running') loadApp()
      } catch {
        clearInterval(timer)
      }
    }, 2500)
    return () => clearInterval(timer)
  }, [pipelineStatus.state])

  const sourceMix = useMemo(() => {
    const counts = dailyBrief?.source_mix || overview?.source_counts || {}
    return Object.entries(counts).map(([source, count]) => `${formatSource(source)} ${count}`).join(' · ')
  }, [dailyBrief, overview])

  async function startPipeline() {
    setStatusMessage('')
    try {
      const status = await api('/api/pipeline/run', {
        method: 'POST',
        body: JSON.stringify({ issue_type: 'weekly_brief' }),
      })
      setPipelineStatus(status)
    } catch {
      setStatusMessage('Pipeline could not be started. Check API keys and backend logs.')
    }
  }

  async function reviewSignal(signal, status) {
    if (!signal?.id) return
    await api(`/api/signals/${encodeURIComponent(signal.id)}/review`, {
      method: 'PATCH',
      body: JSON.stringify({ status, reviewer_notes: 'Daily healthcare brief review' }),
    })
    setStatusMessage(status === 'accepted' ? 'Signal kept for today’s brief.' : 'Signal dropped from review.')
  }

  function simplifyDailyBrief() {
    if (!dailyBrief) return
    const sharp = [
      '# Accio Daily Healthcare AI Brief',
      '',
      '## 1. Today’s Shift',
      dailyBrief.today_shift,
      '',
      '## 2. The Signals',
      ...(dailyBrief.signals || []).slice(0, 5).flatMap((signal, index) => [
        '',
        `### ${index + 1}. ${signal.title}`,
        `- **Story angle:** ${(dailyBrief.narrative_beats || [])[index]?.angle || 'This points to a larger healthcare AI shift.'}`,
        `- **Why it matters:** ${signal.why_it_matters}`,
        `- **Source:** ${formatSource(signal.source)} | **Confidence:** ${formatPercent(signal.quality_score)}`,
      ]),
      '',
      '## 3. Why It Matters',
      ...Object.entries(dailyBrief.why_it_matters || {}).map(([key, value]) => `- **${key}:** ${value}`),
      '',
      '## 4. Hype Check',
      ...(dailyBrief.hype_check || []).map((item) => `- ${item}`),
      '',
      '## 5. Reality Check',
      ...(dailyBrief.reality_check || []).map((item) => `- ${item}`),
      '',
      '## 6. Watch Next',
      ...(dailyBrief.watch_next || []).map((item) => `- **${item.trigger} (${item.horizon}):** ${item.prediction}`),
      '',
      '## 7. Reader Lens',
      ...Object.entries(dailyBrief.audience_takeaways || {}).flatMap(([audience, items]) => [
        '',
        `### ${audience}`,
        ...items.map((item) => `- ${item}`),
      ]),
    ].join('\n')
    setDraftText(sharp)
    setStatusMessage('Daily brief converted to the seven-part Accio format.')
  }

  function prepareDistribution() {
    setStatusMessage('Daily brief is ready for Beehiiv, LinkedIn, and X adaptation.')
  }

  return (
    <main className="daily-shell">
      <aside className="daily-sidebar">
        <div className="brand">
          <div className="brand-mark"><Wand2 size={24} /></div>
          <div>
            <h1>Accio</h1>
            <p>Automated healthcare AI brief</p>
          </div>
        </div>
        <nav>
          <a href="#today">Today</a>
          <a href="#signals">Signals</a>
          <a href="#tracks">Tracks</a>
          <a href="#audience">Takeaways</a>
          <a href="#editor">Editor</a>
        </nav>
      </aside>

      <section className="daily-content">
        <header className="daily-hero" id="today">
          <div>
            <p className="eyebrow">Daily Healthcare AI Newsletter</p>
            <h2>{dailyBrief?.hook || 'After the AI headline.'}</h2>
            <p>
              Evidence, workflow, payment, outcomes. Daily.
            </p>
          </div>
          <div className="hero-actions">
            <button className="secondary-button" onClick={loadApp}><RefreshCw size={16} /> Refresh</button>
            <button className="primary-button" onClick={startPipeline} disabled={pipelineStatus.state === 'running'}>
              <Play size={16} /> {pipelineStatus.state === 'running' ? 'Running' : 'Run Daily Brief'}
            </button>
          </div>
        </header>

        {loading && <div className="notice">Loading daily healthcare brief...</div>}
        {error && <div className="error">{error}</div>}
        {statusMessage && <div className="notice">{statusMessage}</div>}

        {!loading && !error && dailyBrief && (
          <>
            <section className="metrics-grid">
              <MetricCard title="Healthcare Signals" value={overview?.signals_ranked || dailyBrief.signals?.length || 0} subtitle="Ranked from today’s source pool" icon={Activity} />
              <MetricCard title="Source Mix" value={sourceMix || 'None'} subtitle="Outcome, implementation, payment, evidence, regulation" icon={BarChart3} />
              <MetricCard title="Confidence" value={formatPercent(overview?.avg_confidence)} subtitle="Latest verified issue" icon={LineChart} />
              <MetricCard title="Brief Type" value="Daily" subtitle="Automated healthcare update" icon={Globe2} />
            </section>

            <section className="story-strip">
              <div className="story-hook">
                <p className="eyebrow">1. Today’s Shift</p>
                <h3>{dailyBrief.today_shift}</h3>
                <p>{dailyBrief.why_now}</p>
              </div>
              <div className="story-beats">
                {(dailyBrief.narrative_beats || []).slice(0, 5).map((beat, index) => (
                  <StoryBeat key={`${beat.label}-${beat.title}`} beat={beat} index={index} />
                ))}
              </div>
            </section>

            <section className="signals-section" id="signals">
              <div className="section-heading">
                <div>
                  <p className="eyebrow">2. The Signals</p>
                  <h3>3-5 healthcare AI signals worth knowing</h3>
                </div>
                <span>{Math.min(dailyBrief.signals?.length || 0, 5)} selected</span>
              </div>
              <div className="signals-grid">
                {(dailyBrief.signals || []).slice(0, 5).map((signal) => (
                  <SignalCard
                    key={signal.id || signal.title}
                    signal={signal}
                    onKeep={(item) => reviewSignal(item, 'accepted')}
                    onDrop={(item) => reviewSignal(item, 'rejected')}
                  />
                ))}
              </div>
            </section>

            <section className="meaning-section">
              <div className="section-heading">
                <div>
                  <p className="eyebrow">3. Why It Matters</p>
                  <h3>Translate the news into healthcare meaning</h3>
                </div>
              </div>
              <div className="meaning-grid">
                {Object.entries(dailyBrief.why_it_matters || {}).map(([title, body]) => (
                  <MeaningCard key={title} title={title} body={body} />
                ))}
              </div>
            </section>

            <section className="truth-grid">
              <ChecklistCard title="4. Hype Check" icon={Zap} items={dailyBrief.hype_check || []} tone="hype" />
              <ChecklistCard title="5. Reality Check" icon={Check} items={dailyBrief.reality_check || []} tone="reality" />
            </section>

            <section className="watch-section">
              <div className="section-heading">
                <div>
                  <p className="eyebrow">6. Watch Next</p>
                  <h3>Predictions and follow-up triggers</h3>
                </div>
              </div>
              <WatchNext items={dailyBrief.watch_next || []} />
            </section>

            <section className="workspace">
              <article className="brief-panel" id="editor">
                <div className="panel-header">
                  <div>
                    <p className="eyebrow">Newsletter Draft</p>
                    <h3>{dailyBrief.title}</h3>
                  </div>
                  <div className="view-toggle">
                    <button className={viewMode === 'preview' ? 'active' : ''} onClick={() => setViewMode('preview')}>Preview</button>
                    <button className={viewMode === 'edit' ? 'active' : ''} onClick={() => setViewMode('edit')}>Edit</button>
                  </div>
                </div>

                {viewMode === 'preview' ? (
                  <div className="premium-preview" dangerouslySetInnerHTML={{ __html: renderMarkdown(draftText) }} />
                ) : (
                  <textarea className="role-editor" value={draftText} onChange={(event) => setDraftText(event.target.value)} />
                )}

                <div className="brief-actions">
                  <button className="primary-button" onClick={simplifyDailyBrief}><FileText size={16} /> Simplify</button>
                  <button className="secondary-button" onClick={prepareDistribution}><Send size={16} /> Distribution Kit</button>
                </div>
              </article>

              <aside className="world-panel" id="tracks">
                <p className="eyebrow">What Accio Covers</p>
                <h3>The differentiated intelligence tracks</h3>
                <p>Accio is designed to cover the healthcare AI story after the announcement: what worked, how it was integrated, whether it can be paid for, and what the evidence says.</p>
                <div className="track-list">
                  {(dailyBrief.intelligence_tracks || []).map((track) => (
                    <article className={track.active ? 'track-card active' : 'track-card'} key={track.source}>
                      <div>
                        <strong>{track.label}</strong>
                        <span>{track.count || 0}</span>
                      </div>
                      <p>{track.description}</p>
                    </article>
                  ))}
                </div>
                <div className="coverage-list">
                  <span>Today’s Shift</span>
                  <span>Signals</span>
                  <span>Why It Matters</span>
                  <span>Hype Check</span>
                  <span>Reality Check</span>
                  <span>Watch Next</span>
                  <span>Reader Lens</span>
                </div>
              </aside>
            </section>

            <section className="takeaway-section">
              <div className="section-heading">
                <div>
                  <p className="eyebrow">After the Healthcare Story</p>
                  <h3>7. Reader Lens</h3>
                </div>
              </div>
              <AudienceTakeaways takeaways={dailyBrief.audience_takeaways} />
            </section>

            <section className="quality-strip">
              <Newspaper size={20} />
              <div>
                <h3>Product direction</h3>
                <p>Accio is now centered on the healthcare AI story after the headline: evidence, implementation, reimbursement, production outcomes, and role-specific meaning at the end.</p>
              </div>
              <HeartPulse size={20} />
            </section>
          </>
        )}
      </section>
    </main>
  )
}

export default App
