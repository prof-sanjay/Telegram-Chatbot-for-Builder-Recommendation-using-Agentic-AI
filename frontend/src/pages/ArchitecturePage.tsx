/**
 * Architecture overview page — designed for the "walk me through the system"
 * interview question. Five tabs: Overview → Data Flow → Scale-Up → Decisions → Q&A
 */

import { useState } from 'react'
import { cn } from '@/lib/utils'

type Tab = 'overview' | 'dataflow' | 'scaleup' | 'decisions' | 'qa'

// ── Component colour helpers ───────────────────────────────────────────────────

const BOX = {
  orange:  'border-orange-300 bg-orange-50',
  blue:    'border-blue-300  bg-blue-50',
  purple:  'border-purple-300 bg-purple-50',
  green:   'border-green-300  bg-green-50',
  slate:   'border-slate-300  bg-slate-50',
  amber:   'border-amber-300  bg-amber-50',
  red:     'border-red-300    bg-red-50',
}

const BADGE: Record<string, string> = {
  orange:  'bg-orange-100  text-orange-700',
  blue:    'bg-blue-100    text-blue-700',
  purple:  'bg-purple-100  text-purple-700',
  green:   'bg-green-100   text-green-700',
  slate:   'bg-slate-100   text-slate-700',
  amber:   'bg-amber-100   text-amber-700',
  red:     'bg-red-100     text-red-700',
}

type Color = keyof typeof BOX

interface Layer {
  title: string
  subtitle: string
  color: Color
  items: Array<{ name: string; desc: string }>
}

// ── Tab: Overview ──────────────────────────────────────────────────────────────

const LAYERS: Layer[] = [
  {
    title: 'Data Ingestion',
    subtitle: 'Playwright scrapers',
    color: 'orange',
    items: [
      { name: 'BrigadeScraper',   desc: 'React SPA — XHR intercept + DOM fallback' },
      { name: 'PrestigeScraper',  desc: 'Server-rendered pages + PDF brochures' },
      { name: 'BaseBuilderScraper', desc: 'Abstract adapter — add any builder in ~100 lines' },
      { name: 'Celery Beat',      desc: 'Daily cron scheduler via Redis broker' },
    ],
  },
  {
    title: 'Normaliser Pipeline',
    subtitle: 'Pydantic v2 + Claude Haiku',
    color: 'amber',
    items: [
      { name: 'FieldRules',    desc: '₹ / lakh / crore → absolute rupees; BHK canonicalisation' },
      { name: 'Deduplicator',  desc: 'pg_trgm fuzzy match — update vs insert decision' },
      { name: 'LLMEnricher',   desc: 'Claude Haiku fills missing locality / possession / type' },
      { name: 'DBWriter',      desc: 'Upsert project + units + amenities + price_history snapshot' },
    ],
  },
  {
    title: 'Storage',
    subtitle: 'PostgreSQL 16 + pgvector',
    color: 'blue',
    items: [
      { name: 'PostgreSQL 16',  desc: 'ACID transactions — projects, units, builders, amenities' },
      { name: 'pgvector HNSW',  desc: '1536-dim embeddings, approximate NN O(log n)' },
      { name: 'pg_trgm',        desc: 'Trigram similarity for project name fuzzy match' },
      { name: 'Redis',          desc: 'Celery broker + cache layer for hot queries' },
    ],
  },
  {
    title: 'AI Layer',
    subtitle: 'LangChain + LangGraph',
    color: 'purple',
    items: [
      { name: 'Intent Classifier', desc: 'Keyword rules → Claude Haiku fallback (2-stage)' },
      { name: 'Hybrid Retrieval',  desc: 'SQL filter + pgvector cosine + RRF k=60 fusion' },
      { name: 'LangGraph Agent',   desc: 'classify → retrieve → generate; streaming support' },
      { name: 'Claude / GPT-4o',   desc: 'Primary: claude-sonnet-4-6. Fallback: GPT-4o' },
    ],
  },
  {
    title: 'Backend API',
    subtitle: 'FastAPI + SQLAlchemy 2.0',
    color: 'green',
    items: [
      { name: 'REST endpoints',   desc: 'Projects, market scores, EMI calculator, ad copy' },
      { name: 'WebSocket /ws/chat', desc: 'Token-by-token streaming, auto-reconnect' },
      { name: 'SSE /chat/stream', desc: 'EventSource alternative for simpler clients' },
      { name: 'structlog',        desc: 'JSON structured logging, request IDs' },
    ],
  },
  {
    title: 'Frontend',
    subtitle: 'React 18 + Vite + Tailwind',
    color: 'slate',
    items: [
      { name: 'Chat UI',          desc: 'WebSocket streaming, markdown render, source chips' },
      { name: 'Property Grid',    desc: 'Filter + paginate; detail page with ad copy gen' },
      { name: 'Market Dashboard', desc: 'Score cards, bar chart, price trend, builder table' },
      { name: 'Loan Calculator',  desc: 'EMI + bank comparison + affordability check' },
    ],
  },
]

function OverviewTab() {
  return (
    <div className="space-y-8">
      {/* Stack grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
        {LAYERS.map(layer => (
          <div key={layer.title}
            className={cn('rounded-2xl border-2 p-5', BOX[layer.color])}>
            <div className="mb-3">
              <p className="font-bold text-slate-900 text-base">{layer.title}</p>
              <p className="text-xs text-slate-500 mt-0.5">{layer.subtitle}</p>
            </div>
            <ul className="space-y-2">
              {layer.items.map(item => (
                <li key={item.name}>
                  <span className={cn('text-xs font-semibold px-1.5 py-0.5 rounded mr-1.5', BADGE[layer.color])}>
                    {item.name}
                  </span>
                  <span className="text-xs text-slate-600">{item.desc}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      {/* Docker compose note */}
      <div className="bg-slate-900 text-green-400 rounded-2xl p-5 font-mono text-xs space-y-1">
        <p className="text-slate-400 mb-2"># Everything spins up with one command:</p>
        <p>$ make bootstrap</p>
        <p className="text-slate-500 mt-1 font-sans">
          Builds images → starts db + redis + backend + frontend → creates schema → seeds 9 demo projects
        </p>
      </div>
    </div>
  )
}

// ── Tab: Data Flow ─────────────────────────────────────────────────────────────

const PIPELINE_STEPS = [
  {
    phase: 'Ingestion',
    color: 'orange' as Color,
    steps: [
      { icon: '🌐', label: 'Playwright navigates builder website' },
      { icon: '📡', label: 'XHR interception for React SPAs; DOM scrape fallback' },
      { icon: '📦', label: 'RawProject dataclass populated (partial OK)' },
      { icon: '🔁', label: 'scrape_runs row created (status: running)' },
    ],
  },
  {
    phase: 'Normalisation',
    color: 'amber' as Color,
    steps: [
      { icon: '₹', label: 'Price: "1.5 Cr" / "150 Lakhs" → 15,000,000 (rupees)' },
      { icon: '📐', label: 'Area: sqm / sq.ft detection, carpet → SBA conversion' },
      { icon: '🛏', label: 'BHK: "3 Bedroom" / "3BHK" / "Three BHK" → 3' },
      { icon: '🔍', label: 'Dedup: pg_trgm similarity > 0.75 → update not insert' },
      { icon: '🤖', label: 'LLM Enricher: Claude Haiku fills missing fields only' },
    ],
  },
  {
    phase: 'Storage & Indexing',
    color: 'blue' as Color,
    steps: [
      { icon: '💾', label: 'Upsert project + units + amenities (atomic transaction)' },
      { icon: '📈', label: 'price_history snapshot — one row per unit_type per scrape' },
      { icon: '✂️', label: 'Chunker: 3 chunks per project (overview / units / amenities)' },
      { icon: '🧮', label: 'text-embedding-3-small: batch up to 20 chunks → 1536-dim vectors' },
      { icon: '📍', label: 'HNSW upsert into project_embeddings (idempotent)' },
    ],
  },
  {
    phase: 'Query (RAG)',
    color: 'purple' as Color,
    steps: [
      { icon: '🏷', label: 'Intent: keyword rules → Haiku fallback → comparison|search|market|direct' },
      { icon: '🔎', label: 'SQL: filter by BHK, price, locality, builder, status (dynamic WHERE)' },
      { icon: '🧭', label: 'Semantic: embed query → pgvector cosine → top-20 chunks' },
      { icon: '⚖️', label: 'RRF fusion: merge SQL rank + semantic rank (k=60, top-5 output)' },
      { icon: '📝', label: 'Context assembly → Claude sonnet-4-6 → streamed response' },
    ],
  },
]

function DataFlowTab() {
  return (
    <div className="space-y-6 max-w-3xl">
      {PIPELINE_STEPS.map((phase, pi) => (
        <div key={phase.phase}>
          <div className={cn('inline-flex items-center gap-2 px-3 py-1 rounded-full mb-3 text-sm font-semibold', BADGE[phase.color])}>
            <span>{pi + 1}</span>
            <span>{phase.phase}</span>
          </div>
          <div className={cn('rounded-2xl border-2 p-4', BOX[phase.color])}>
            <ol className="space-y-2">
              {phase.steps.map((s, i) => (
                <li key={i} className="flex items-start gap-3 text-sm">
                  <span className="w-6 shrink-0 text-center">{s.icon}</span>
                  <span className="text-slate-700">{s.label}</span>
                </li>
              ))}
            </ol>
          </div>
          {pi < PIPELINE_STEPS.length - 1 && (
            <div className="flex justify-center my-2 text-slate-400 text-xl">↓</div>
          )}
        </div>
      ))}
    </div>
  )
}

// ── Tab: Scale-Up ─────────────────────────────────────────────────────────────

const SCALE_CHANGES = [
  {
    component: 'Scrapers → Celery Workers',
    current:   'Single container, sequential scraping',
    scaled:    'K8s Deployment + KEDA HPA. Scale based on Celery queue depth. One worker per builder.',
    adds:      ['Kafka topic: scrape.raw', 'Worker auto-scales 1→20 pods'],
  },
  {
    component: 'Normaliser Pipeline',
    current:   'Synchronous, in-process with scraper',
    scaled:    'Dedicated Celery worker pool consuming scrape.raw topic. Retry on LLM rate-limit.',
    adds:      ['Dead-letter queue for failed records', 'S3 raw HTML archive'],
  },
  {
    component: 'PostgreSQL + pgvector',
    current:   'Single Neon/Docker instance',
    scaled:    'Aurora PostgreSQL (multi-AZ). pgvector on primary. Read replicas for RAG queries.',
    adds:      ['Point-in-time recovery', 'Connection pooling via PgBouncer'],
  },
  {
    component: 'Embedding Generation',
    current:   'Synchronous OpenAI call after each upsert',
    scaled:    'Async Celery task consuming normalise.done events. Batch 100 chunks per API call.',
    adds:      ['Kafka topic: embed.pending', 'Local fallback: sentence-transformers on CPU pod'],
  },
  {
    component: 'FastAPI Backend',
    current:   'Single uvicorn process',
    scaled:    'K8s Deployment, 3–10 replicas, HPA on CPU + WebSocket connection count.',
    adds:      ['Nginx ingress + WebSocket sticky sessions', 'Redis cache for hot queries (TTL 5min)'],
  },
  {
    component: 'LLM Calls',
    current:   'Direct API call per request',
    scaled:    'Semantic cache (Redis): hash(query_embedding) → cached response. ~40% cache hit expected.',
    adds:      ['Anthropic Batch API for non-streaming', 'Response streaming via SSE to CDN edge'],
  },
  {
    component: 'Frontend',
    current:   'nginx serve from Docker container',
    scaled:    'S3 + CloudFront CDN. Vite build → cache-busted assets. Edge caching globally.',
    adds:      ['WAF for bot protection', 'Real User Monitoring (Datadog/Sentry)'],
  },
  {
    component: 'Observability',
    current:   'structlog + Docker logs',
    scaled:    'OpenTelemetry traces → Jaeger. Prometheus metrics → Grafana. PagerDuty alerts.',
    adds:      ['Scraper success rate dashboard', 'RAG retrieval quality metrics'],
  },
]

function ScaleUpTab() {
  return (
    <div className="space-y-4 max-w-4xl">
      <div className="p-4 rounded-xl bg-blue-50 border border-blue-200 text-sm text-blue-800">
        <strong>Architecture principle:</strong> each layer is independently deployable.
        The scraper adapters, normaliser, embedding generation, and RAG agent are all
        stateless workers that communicate via Kafka topics. Swap any component without touching others.
      </div>

      <div className="space-y-3">
        {SCALE_CHANGES.map(item => (
          <div key={item.component}
            className="bg-white rounded-2xl border border-slate-200 p-5">
            <p className="font-semibold text-slate-900 mb-2">{item.component}</p>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
              <div>
                <p className="text-xs font-medium text-slate-400 mb-1 uppercase tracking-wide">Prototype</p>
                <p className="text-slate-600">{item.current}</p>
              </div>
              <div>
                <p className="text-xs font-medium text-green-600 mb-1 uppercase tracking-wide">Production</p>
                <p className="text-slate-700">{item.scaled}</p>
              </div>
            </div>
            <div className="flex flex-wrap gap-1.5 mt-3">
              {item.adds.map(a => (
                <span key={a}
                  className="text-xs bg-slate-100 text-slate-600 px-2 py-0.5 rounded-full">
                  + {a}
                </span>
              ))}
            </div>
          </div>
        ))}
      </div>

      {/* Tier 3 callout */}
      <div className="rounded-2xl border-2 border-dashed border-slate-300 p-5 space-y-2">
        <p className="font-semibold text-slate-600 text-sm">Tier 3 — Enterprise (architecture diagram only)</p>
        <div className="flex flex-wrap gap-2 text-xs">
          {[
            'Multi-region EKS (Mumbai + Singapore)',
            'Neptune graph: builder–project–buyer relationships',
            'Kafka Streams: real-time price momentum scoring',
            'MLOps feedback loop: query logs → fine-tune intent classifier',
            'Real Meta / Google Ads API integration',
            'RERA compliance scanner (scheduled LLM document review)',
            'Multi-city expansion (Mumbai, Hyderabad, Pune)',
          ].map(f => (
            <span key={f}
              className="bg-slate-100 text-slate-500 px-2.5 py-1 rounded-full">
              {f}
            </span>
          ))}
        </div>
      </div>
    </div>
  )
}

// ── Tab: Decisions ────────────────────────────────────────────────────────────

const DECISIONS = [
  {
    decision: 'PostgreSQL + pgvector instead of Pinecone / Weaviate',
    why: 'Property data is relational (projects → units → amenities). ACID transactions matter — price updates must be atomic. JOINs between vector similarity and SQL filters are native. pg_trgm for fuzzy name matching is built-in.',
    tradeoff: 'pgvector HNSW doesn\'t match Pinecone at 100M+ vectors. Acceptable: Bengaluru market has ~50K active listings.',
    alternative: 'Pinecone for pure vector search; keep Postgres for relational — but adds a sync layer and latency.',
  },
  {
    decision: 'LangGraph over a flat LangChain chain',
    why: 'Three distinct code paths: comparison (fetch exact projects), search (hybrid retrieval), market (aggregate query). A flat chain would be spaghetti conditionals. LangGraph\'s state machine makes routing explicit and testable.',
    tradeoff: 'More boilerplate than a simple chain. Acceptable: complexity is managed, each node is a pure function.',
    alternative: 'Simple if/else routing — faster to write, harder to extend.',
  },
  {
    decision: '2-stage intent classifier (keywords → LLM fallback)',
    why: '90% of queries match obvious patterns ("compare X vs Y", "3BHK under 1.5cr in Whitefield"). Keyword rules have zero latency and zero cost. LLM only fires for the ambiguous 10%.',
    tradeoff: 'Rules need maintenance as query patterns evolve.',
    alternative: 'Fine-tuned intent classifier model — more accurate, adds infra complexity and a training pipeline.',
  },
  {
    decision: 'Playwright over Scrapy / BeautifulSoup',
    why: 'Brigade Group is a React SPA — server-side HTML has no property data. Playwright runs the full JS execution. Per-builder adapter classes make adding new builders straightforward.',
    tradeoff: 'Playwright containers are ~700MB. Slower than HTTP scrapers. Acceptable at daily frequency.',
    alternative: 'BeautifulSoup for static sites (Prestige), Playwright only for SPAs — micro-optimisation not worth it at prototype scale.',
  },
  {
    decision: 'Reciprocal Rank Fusion (k=60) over learned reranker',
    why: 'No training data available for a learned reranker. RRF is a well-established heuristic that requires no training, degrades gracefully, and is trivially explainable to stakeholders.',
    tradeoff: 'Not as precise as a fine-tuned cross-encoder. Acceptable for this use case.',
    alternative: 'Cohere Rerank API — better quality, adds ~$0.001/query cost and latency.',
  },
  {
    decision: '3 chunks per project (overview / units / amenities)',
    why: 'A single large chunk loses relevance for specific queries ("show 3BHK pricing"). Splitting by semantic type allows the retriever to surface the right chunk. Overview handles general queries; units handles price/area questions; amenities handles lifestyle queries.',
    tradeoff: '3× more embeddings to generate and store. Acceptable: ~27 rows per scrape batch.',
    alternative: 'Recursive character splitting — simpler but splits mid-sentence, losing semantic coherence.',
  },
  {
    decision: 'Claude as primary LLM, GPT-4o as fallback',
    why: 'Claude has stronger instruction-following for structured outputs (JSON, tables) and produces more grounded answers with less hallucination on domain-specific prompts. GPT-4o fallback ensures 99.9% uptime.',
    tradeoff: 'Adds dependency management for two API keys.',
    alternative: 'GPT-4o only — simpler, but we lose Claude\'s superior structured output quality.',
  },
]

function DecisionsTab() {
  return (
    <div className="space-y-4 max-w-4xl">
      {DECISIONS.map((d, i) => (
        <div key={i} className="bg-white rounded-2xl border border-slate-200 p-5">
          <p className="font-semibold text-slate-900 mb-3">
            <span className="text-xs font-bold text-white bg-brand-800 w-5 h-5 rounded-full inline-flex items-center justify-center mr-2">
              {i + 1}
            </span>
            {d.decision}
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-sm">
            <div>
              <p className="text-xs font-semibold text-green-600 mb-1 uppercase tracking-wide">Why</p>
              <p className="text-slate-600 leading-relaxed">{d.why}</p>
            </div>
            <div>
              <p className="text-xs font-semibold text-amber-600 mb-1 uppercase tracking-wide">Trade-off</p>
              <p className="text-slate-600 leading-relaxed">{d.tradeoff}</p>
            </div>
            <div>
              <p className="text-xs font-semibold text-blue-600 mb-1 uppercase tracking-wide">Alternative Considered</p>
              <p className="text-slate-600 leading-relaxed">{d.alternative}</p>
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}

// ── Tab: Q&A ──────────────────────────────────────────────────────────────────

const QA = [
  {
    q: 'How would you scale this to 1,000 concurrent users?',
    a: `FastAPI + uvicorn is async — it handles I/O-bound concurrency well without spawning threads. At 1,000 users:

1. WebSocket connections: nginx handles ~50K concurrent WS connections per instance.
2. LLM calls are the bottleneck. Semantic cache in Redis (hash query embedding → cached response) gives ~40% hit rate for common queries.
3. SQL queries: add read replicas. pgvector similarity search is ~10ms at our data scale.
4. Scale backend pods horizontally (K8s HPA on WS connection count). Scraper workers scale independently.

Realistic capacity: one backend pod handles ~200 concurrent active chats. 5 pods cover 1,000 users with headroom.`,
  },
  {
    q: 'How do you prevent hallucination in property data?',
    a: `Several layers:

1. Retrieval-grounded: the LLM only sees actual DB records. We never ask it to recall or generate property facts.
2. For comparison queries: we fetch exact project records by name — no semantic recall involved.
3. Structured context: prices, RERA numbers, possession dates come from PostgreSQL directly into the prompt as formatted facts.
4. "Not found" handling: if retrieval returns 0 results, the agent explicitly says "this project is not in our database" rather than generating a plausible-sounding answer.
5. Citation chips: every response includes source links to the actual project records so users can verify.`,
  },
  {
    q: 'Why not use Pinecone or Weaviate instead of pgvector?',
    a: `The core insight: property data is relational. A project has towers → units → amenities → price_history. pgvector lets us do SQL filter first, then vector rerank in a single query. With Pinecone we'd need two roundtrips and a manual join.

pgvector HNSW reaches 95% recall at <5ms for our dataset size (~50K embedding vectors). This matches Pinecone performance.

We'd consider Pinecone if we scaled to 10M+ vectors or needed multi-tenant isolation per city. At Bengaluru scale, pgvector is the right tradeoff.`,
  },
  {
    q: 'How does the daily scraper stay resilient?',
    a: `1. scrape_runs table: every run logs status (running / success / failed / partial) + errors as JSONB. Ops can query "what failed and why" instantly.

2. Per-project isolation: one project throwing a 404 doesn't kill the batch. We continue and log the error.

3. Celery retry policy: 3 retries with exponential backoff (2s, 4s, 8s) for transient network errors.

4. Deduplication: scraper failures don't delete data. If Brigade's site is down, yesterday's data stays intact.

5. Anti-scraping resilience: random delays (0.5–2s between requests), user-agent rotation, Playwright stealth mode.`,
  },
  {
    q: 'Why LangGraph? Couldn\'t a simple if/else routing work?',
    a: `For the three current intents — yes, if/else would work. LangGraph pays off when:

1. You add a "clarification" node: agent asks "did you mean ready-to-move or under construction?" before retrieval.
2. You add a "follow-up" node: agent detects that the query is a follow-up to previous context.
3. You want to stream partial state (intent classified → user sees "searching for 3BHKs..." before results arrive).
4. Testing: each node is a pure function (state in → state out). Unit testable without mocking the whole pipeline.

The graph is 4 nodes today. If/else for 4 cases is fine. At 8 intents with conditional loops, the graph pays for itself.`,
  },
  {
    q: 'How would you add real Meta / Google Ads integration?',
    a: `This is Tier 3 (enterprise). The architecture is already wired:

1. Our ad copy generator (POST /api/ads/generate) produces structured JSON with headline, body, CTA.
2. A new CampaignService would consume this JSON and call Meta Marketing API to create a campaign.
3. Performance signals (impressions, CTR, leads) flow back via webhooks → stored in a campaigns table.
4. Feedback loop: high-performing copy patterns are reinforced in the LLM prompt via few-shot examples.

The prototype intentionally stubbed this with a UI that shows the generated copy — the interviewer can see the output quality without live API keys.`,
  },
  {
    q: 'What\'s your embedding strategy and how do you keep embeddings fresh?',
    a: `Chunking: 3 chunks per project (overview / units / amenities) based on semantic type, not arbitrary character splits. This ensures the retriever surfaces the right chunk for different query types.

Model: text-embedding-3-small (1536 dims). Best cost/quality tradeoff. ~$0.00002 per 1K tokens.

Freshness: re-embed on significant change detection:
  - Price change > 5%: re-embed units chunk
  - New unit type added: re-embed both overview and units chunks
  - Description change: re-embed overview chunk

The DBWriter compares incoming data with existing rows. If any embed-relevant field changed, it queues an embed.pending Celery task.

HNSW index: rebuild weekly with vacuumdb for optimal recall.`,
  },
  {
    q: 'How do you handle the RERA compliance angle?',
    a: `Current prototype:
- We store the RERA number scraped from the builder website.
- The RERA badge is shown on property cards and in the chat response when present.

Production extension (not built):
- Periodic RERA portal scraper to verify registration status independently.
- LLM document review job: download RERA certificate PDF → extract key details (approved layout, disclosed units, promised amenities) → flag discrepancies with advertised data.
- Compliance score as an additional dimension in the market intelligence model.

This is a significant differentiator — most portals just display whatever the builder claims.`,
  },
]

function QATab() {
  const [open, setOpen] = useState<number | null>(0)

  return (
    <div className="space-y-2 max-w-3xl">
      <p className="text-xs text-slate-500 mb-4">
        Prepared answers for common interview questions. Click to expand.
      </p>
      {QA.map((item, i) => (
        <div key={i}
          className="bg-white rounded-xl border border-slate-200 overflow-hidden">
          <button
            className="w-full flex items-center justify-between px-5 py-4 text-left"
            onClick={() => setOpen(open === i ? null : i)}
          >
            <span className="font-medium text-slate-900 text-sm pr-4">{item.q}</span>
            <span className="text-slate-400 shrink-0 text-lg">{open === i ? '−' : '+'}</span>
          </button>
          {open === i && (
            <div className="px-5 pb-5 border-t border-slate-100">
              <p className="text-sm text-slate-600 whitespace-pre-line leading-relaxed mt-4">
                {item.a}
              </p>
            </div>
          )}
        </div>
      ))}
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────

const TABS: Array<{ key: Tab; label: string; desc: string }> = [
  { key: 'overview',   label: 'Stack Overview', desc: 'All components, one view' },
  { key: 'dataflow',   label: 'Data Flow',       desc: 'Ingestion → RAG pipeline' },
  { key: 'scaleup',    label: 'Scale-Up',        desc: 'Prototype → production' },
  { key: 'decisions',  label: 'Decisions',       desc: '7 key tradeoffs explained' },
  { key: 'qa',         label: 'Interview Q&A',   desc: '8 prepared answers' },
]

export default function ArchitecturePage() {
  const [tab, setTab] = useState<Tab>('overview')

  return (
    <div className="h-full flex flex-col overflow-hidden">
      {/* Header */}
      <div className="px-6 pt-4 pb-0 border-b border-slate-200 bg-white shrink-0">
        <div className="mb-3">
          <h1 className="font-bold text-slate-900 text-lg">System Architecture</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            PropIntel · Indian Real Estate Intelligence Platform · Bengaluru
          </p>
        </div>
        <div className="flex gap-0 overflow-x-auto">
          {TABS.map(({ key, label }) => (
            <button key={key} onClick={() => setTab(key)}
              className={cn(
                'px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap transition-colors shrink-0',
                tab === key
                  ? 'border-brand-800 text-brand-800'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              )}>
              {label}
            </button>
          ))}
        </div>
      </div>

      {/* Content */}
      <div className="flex-1 overflow-y-auto px-6 py-6">
        {tab === 'overview'  && <OverviewTab />}
        {tab === 'dataflow'  && <DataFlowTab />}
        {tab === 'scaleup'   && <ScaleUpTab />}
        {tab === 'decisions' && <DecisionsTab />}
        {tab === 'qa'        && <QATab />}
      </div>
    </div>
  )
}
