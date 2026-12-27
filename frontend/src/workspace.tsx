import { useCallback, useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import {
  ApiError, fixture, idempotent, identity, json, modelNames, poll, request, terminal,
} from './api'
import type { ImageRecord, Job, Metric, Model, ModelId, Observation, Page, Prediction, Status } from './api'

type View = 'workspace' | 'history'
const labels: Record<Status, string> = {
  QUEUED: 'Queued', RUNNING: 'Processing', SUCCEEDED: 'Complete', FAILED: 'Failed',
}

export function Shell({ children, view, navigate }: {
  children: ReactNode; view?: View; navigate?: (view: View) => void
}) {
  return <>
    <header className="masthead"><div className="topbar">
      <div className="brand">
        <img className="brand-mark" src="/medrestore-mark.png" width={40} height={40} alt="" />
        <span>MedRestore <span className="brand-accent">Smart</span></span>
      </div>
      {navigate && <>
        <nav aria-label="Main navigation">
          <button aria-current={view === 'workspace' ? 'page' : undefined} onClick={() => navigate('workspace')}>Workspace</button>
          <button aria-current={view === 'history' ? 'page' : undefined} onClick={() => navigate('history')}>History</button>
        </nav>
        <button className="signout" onClick={() => void identity.logout({ redirectUri: location.origin + '/' })}>Sign out</button>
      </>}
    </div></header>
    <main>{children}</main>
  </>
}

function ErrorText({ error }: { error: unknown }) {
  if (!error) return null
  const message = error instanceof Error ? error.message : 'Something went wrong. Try again.'
  return <div className="message error" role="alert">{message}
    {error instanceof ApiError && error.correlation && <small>Request ID {error.correlation}</small>}
    {error instanceof ApiError && error.status === 401 && (
      <button className="subtle" onClick={() => void identity.login({ redirectUri: location.origin + '/' })}>Sign in</button>
    )}
  </div>
}

function StatusPill({ status }: { status: Status }) {
  return <span className={'status ' + status.toLowerCase()}>{labels[status]}</span>
}

function usePreview(file: File | null) {
  const [url, setUrl] = useState<string | null>(null)
  useEffect(() => {
    const object = file ? URL.createObjectURL(file) : null
    setUrl(object)
    return () => { if (object) URL.revokeObjectURL(object) }
  }, [file])
  return url
}

function Png({ id, label }: { id: string; label: string }) {
  const [url, setUrl] = useState<string>()
  const [error, setError] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    let object: string | undefined
    setUrl(undefined)
    setError(false)
    request('/api/images/' + encodeURIComponent(id) + '/content', {
      headers: { Accept: 'image/png' }, signal: controller.signal,
    }).then(response => response.blob()).then(blob => {
      if (controller.signal.aborted) return
      object = URL.createObjectURL(blob)
      setUrl(object)
    }).catch(() => { if (!controller.signal.aborted) setError(true) })
    return () => {
      controller.abort()
      if (object) URL.revokeObjectURL(object)
    }
  }, [id])
  return <figure className="image-tile">
    <div className="image-frame">{url ? <img src={url} alt={label} /> : <span>{error ? 'Image unavailable' : 'Loading…'}</span>}</div>
    <figcaption>{label}</figcaption>
  </figure>
}

function useWatcher<T extends Job>(
  path: string | null, running: boolean, apply: (next: T) => void,
) {
  const [visible, setVisible] = useState(!document.hidden)
  const [attempt, setAttempt] = useState(0)
  const [error, setError] = useState<unknown>(null)
  useEffect(() => {
    const changed = () => setVisible(!document.hidden)
    document.addEventListener('visibilitychange', changed)
    return () => document.removeEventListener('visibilitychange', changed)
  }, [])
  useEffect(() => {
    if (!visible || !path || !running) return
    const controller = new AbortController()
    setError(null)
    void poll<T>(path, controller.signal, apply, attempt > 0).catch(cause => {
      if (!controller.signal.aborted) setError(cause)
    })
    return () => controller.abort()
  }, [path, running, visible, attempt, apply])
  return { error, retry: () => setAttempt(value => value + 1) }
}

function PredictionCard({ job, update, showInput = false }: {
  job: Prediction; update: (next: Prediction) => void; showInput?: boolean
}) {
  const tracked = useWatcher('/api/predictions/' + job.restorationId, !terminal(job), update)
  return <article className="result-card">
    <div className="result-title"><h3>{modelNames[job.modelId]}</h3><StatusPill status={job.status} /></div>
    <p className="version">{job.modelVersion}{fixture(job.modelVersion) && <strong> · Fixture</strong>}</p>
    {job.failure && <p role="alert" className="message error">{job.failure.message}</p>}
    <ErrorText error={tracked.error} />
    {tracked.error != null && !terminal(job) && <button className="subtle" onClick={tracked.retry}>Check status</button>}
    {job.restoredImageId && <div className="image-grid">
      {showInput && job.canonicalInputImageId && <Png id={job.canonicalInputImageId} label="Canonical noisy input" />}
      <Png id={job.restoredImageId} label={modelNames[job.modelId] + ' restored output'} />
    </div>}
    {job.inferenceMs != null && <p className="latency">{job.inferenceMs.toFixed(2)} ms <span>compute time</span></p>}
  </article>
}

function MetricCells({ metric }: { metric: Metric }) {
  return <><td>{metric.psnrInfinite ? '∞' : (metric.psnrDb?.toFixed(2) ?? '—')}</td>
    <td>{metric.ssim.toFixed(4)}</td><td>{metric.mse.toExponential(3)}</td></>
}

function ObservationCard({ job, update }: { job: Observation; update: (next: Observation) => void }) {
  const tracked = useWatcher('/api/observations/' + job.observationId, !terminal(job), update)
  return <article className="card results comparison">
    <div className="result-title"><h2>Comparison</h2><StatusPill status={job.status} /></div>
    {job.items.some(item => fixture(item.modelVersion)) && <p className="notice">Fixture outputs and measurements for this demo.</p>}
    {job.failure && <p role="alert" className="message error">{job.failure.message}</p>}
    <ErrorText error={tracked.error} />
    {tracked.error != null && !terminal(job) && <button className="subtle" onClick={tracked.retry}>Check status</button>}
    {job.status === 'SUCCEEDED' && <>
      <div className="image-grid comparison-grid">
        <Png id={job.canonicalInputImageId} label="Canonical noisy input" />
        {job.items.map(item => <Png key={item.restorationId} id={item.restoredImageId} label={modelNames[item.modelId]} />)}
        {job.canonicalReferenceImageId && <Png id={job.canonicalReferenceImageId} label="Canonical clean reference" />}
      </div>
      {job.metricsStatus === 'UNAVAILABLE_NO_REFERENCE' && <p className="notice">PSNR, SSIM, MSE and error maps require a clean reference.</p>}
      <div className="table-wrap"><table>
        <caption>{job.noisyMetrics ? 'Image quality and latency' : 'Restoration latency'}</caption>
        <thead><tr><th scope="col">Image</th>{job.noisyMetrics &&
          <><th scope="col">PSNR (dB)</th><th scope="col">SSIM</th><th scope="col">MSE</th></>}
          <th scope="col">Compute (ms)</th></tr></thead>
        <tbody>
          {job.noisyMetrics && <tr><th scope="row">Noisy input</th><MetricCells metric={job.noisyMetrics} /><td>—</td></tr>}
          {job.items.map(item => <tr key={item.restorationId}><th scope="row">{modelNames[item.modelId]}</th>
            {item.metrics && <MetricCells metric={item.metrics} />}<td>{item.inferenceMs.toFixed(2)}</td></tr>)}
        </tbody>
      </table></div>
      {job.noisyErrorMapImageId && <>
        <h3>Absolute error maps</h3>
        <div className="image-grid comparison-grid">
          <Png id={job.noisyErrorMapImageId} label="Noisy input error" />
          {job.items.map(item => item.errorMapImageId &&
            <Png key={item.restorationId} id={item.errorMapImageId} label={modelNames[item.modelId] + ' error'} />)}
        </div>
      </>}
    </>}
  </article>
}

export function Workspace() {
  const [view, setView] = useState<View>('workspace')
  const [models, setModels] = useState<Model[]>([])
  const [catalogError, setCatalogError] = useState<unknown>(null)
  const [catalogLoading, setCatalogLoading] = useState(true)
  const [source, setSource] = useState<File | null>(null)
  const [reference, setReference] = useState<File | null>(null)
  const [aligned, setAligned] = useState(false)
  const [chosen, setChosen] = useState<ModelId[]>(['gaussian', 'autoencoder', 'dncnn', 'unet'])
  const [jobs, setJobs] = useState<Prediction[]>([])
  const [comparison, setComparison] = useState<Observation | null>(null)
  const [busy, setBusy] = useState(false)
  const [issue, setIssue] = useState<unknown>(null)
  const uploadCache = useRef(new WeakMap<File, ImageRecord>())
  const uploadKeys = useRef(new WeakMap<File, string>())
  const postKeys = useRef(new Map<string, string>())
  const sourcePreview = usePreview(source)
  const referencePreview = usePreview(reference)

  const readCatalog = useCallback(async (signal?: AbortSignal) => {
    setCatalogLoading(true)
    setCatalogError(null)
    try {
      const catalog = await json<{ items: Model[] }>('/api/models', { signal })
      if (!signal?.aborted) setModels(catalog.items)
    } catch (error) {
      if (!signal?.aborted) setCatalogError(error)
    } finally {
      if (!signal?.aborted) setCatalogLoading(false)
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    void readCatalog(controller.signal)
    return () => controller.abort()
  }, [readCatalog])

  const update = useCallback((next: Prediction) => {
    setJobs(current => current.some(job => job.restorationId === next.restorationId)
      ? current.map(job => job.restorationId === next.restorationId ? next : job) : [...current, next])
  }, [])

  function useSource(file: File | null) {
    setSource(file)
    setReference(null)
    setAligned(false)
    setJobs([])
    setComparison(null)
    setIssue(null)
  }

  async function sample() {
    setBusy(true)
    try {
      const files = await Promise.all(['noisy', 'reference'].map(async name => {
        const response = await fetch('/sample-' + name + '.png')
        if (!response.ok) throw new Error('Sample images are unavailable.')
        return new File([await response.blob()], 'sample-' + name + '.png', { type: 'image/png' })
      }))
      useSource(files[0])
      setReference(files[1])
    } catch (error) {
      setIssue(error)
    } finally {
      setBusy(false)
    }
  }

  async function upload(file: File) {
    const cached = uploadCache.current.get(file)
    if (cached) return cached
    if (file.size > 5 * 1024 * 1024) throw new Error('Choose an image no larger than 5 MiB.')
    const data = new FormData()
    data.append('file', file)
    const key = uploadKeys.current.get(file) ?? crypto.randomUUID()
    uploadKeys.current.set(file, key)
    const result = await idempotent<ImageRecord>('/api/data/import', data, key)
    uploadCache.current.set(file, result)
    return result
  }

  async function create<T>(path: string, payload: object) {
    const signature = path + JSON.stringify(payload)
    const key = postKeys.current.get(signature) ?? crypto.randomUUID()
    postKeys.current.set(signature, key)
    const result = await idempotent<T>(path, payload, key)
    postKeys.current.delete(signature)
    return result
  }

  const selected = models.filter(model => model.available && chosen.includes(model.modelId))
  const running = jobs.some(job => !terminal(job))
  const completed = jobs.filter(job => job.status === 'SUCCEEDED')
  const comparisonRunning = comparison !== null && !terminal(comparison)
  const hasFixture = models.some(model => fixture(model.modelVersion))

  async function restore() {
    if (!source || !selected.length) return
    setBusy(true)
    setIssue(null)
    setComparison(null)
    try {
      const { imageId } = await upload(source)
      for (const model of selected) {
        // Preserve successful submissions if accepting a later model fails.
        const existing = jobs.find(job => job.modelId === model.modelId && job.modelVersion === model.modelVersion)
        if (existing?.status === 'SUCCEEDED' || (existing && !terminal(existing))) continue
        const result = await create<Prediction>('/api/predictions', { imageId, modelId: model.modelId, modelVersion: model.modelVersion })
        setJobs(current => [...current.filter(job => job.modelId !== model.modelId), result])
      }
    } catch (error) {
      setIssue(error)
    } finally {
      setBusy(false)
    }
  }

  async function compare() {
    setBusy(true)
    setIssue(null)
    try {
      const referenceId = reference ? (await upload(reference)).imageId : null
      const comparisonJobs = completed.filter(job => chosen.includes(job.modelId))
      const observation = await create<Observation>('/api/comparisons', {
        restorationIds: comparisonJobs.map(job => job.restorationId),
        referenceImageId: referenceId,
        alignmentAsserted: reference !== null && aligned,
      })
      setComparison(observation)
    } catch (error) {
      setIssue(error)
    } finally {
      setBusy(false)
    }
  }

  const restoreEnabled = source && selected.some(model => !jobs.some(job =>
    job.modelId === model.modelId && job.modelVersion === model.modelVersion && job.status === 'SUCCEEDED'))
  const canonicalInputId = jobs.find(job => job.canonicalInputImageId)?.canonicalInputImageId
  const hasComparableResults = completed.some(job => chosen.includes(job.modelId))
  const compareEnabled = hasComparableResults && (!reference || aligned)

  function useSavedRestorations(saved: Prediction[]) {
    useSource(null)
    setJobs(saved)
    setChosen(saved.map(job => job.modelId))
    setView('workspace')
  }

  return <Shell navigate={setView} view={view}>
    {view === 'history' ? <History onUseRestorations={useSavedRestorations} workspaceBusy={busy} /> : <>
      <header className="hero">
        <div className="hero-copy">
          <h1>Restoration workspace</h1>
          <p>Restore a noisy image and compare the results side by side.</p>
        </div>
        <div className="hero-scan" aria-hidden="true"><span /><span /><span /></div>
      </header>
      {hasFixture && <p className="message fixture-note">
        <strong>Fixture mode</strong>
        <span>These deterministic demo outputs are for interface testing. Trained model bundles are required for neural model inference.</span>
      </p>}
      <div className="workspace-grid">
        <aside className="card controls" aria-label="Restoration settings">
          <div className="panel-heading"><h2>Restoration settings</h2></div>
          <section className="control">
            <div className="result-title"><h3>Noisy image</h3><button className="subtle" onClick={() => void sample()} disabled={busy}>Use sample pair</button></div>
            <label className="file-pick">
              {sourcePreview ? <img src={sourcePreview} alt="Noisy upload preview" /> : <span className="upload-icon" aria-hidden="true" />}
              <span>{source?.name || (canonicalInputId ? 'Saved restoration input' : 'Choose PNG or JPEG')}<small>Up to 5 MiB · 64–2048 px per side</small></span>
              <input type="file" accept="image/png,image/jpeg" disabled={busy} onChange={event => {
                useSource(event.target.files?.[0] ?? null)
                event.target.value = ''
              }} />
            </label>
          </section>
          <section className="control">
            <h3>Restoration models</h3>
            {catalogLoading && <p role="status">Loading models…</p>}
            <ErrorText error={catalogError} />
            {catalogError != null && <button className="subtle" onClick={() => void readCatalog()}>Reload models</button>}
            {models.map(model => <label key={model.modelVersion} className="model-option">
              <input type="checkbox" checked={chosen.includes(model.modelId) && model.available}
                disabled={!model.available || busy || running}
                onChange={event => setChosen(current => event.target.checked ? [...current, model.modelId] : current.filter(id => id !== model.modelId))} />
              <span><strong>{modelNames[model.modelId]}</strong><small>{model.available ? model.modelVersion : model.reason || 'Unavailable'}</small></span>
            </label>)}
            <button className="primary-action" disabled={busy || running || !restoreEnabled} onClick={() => void restore()}>Run restoration</button>
          </section>
          <section className="control">
            <h3>Clean reference <span className="optional">Optional</span></h3>
            <label className="file-pick compact">
              {referencePreview ? <img src={referencePreview} alt="Clean reference preview" /> : <span className="upload-icon" aria-hidden="true" />}
              <span>{reference?.name || 'Choose reference image'}</span>
              <input type="file" accept="image/png,image/jpeg" disabled={busy || (!source && !canonicalInputId)} onChange={event => {
                setReference(event.target.files?.[0] ?? null)
                event.target.value = ''
                setAligned(false)
              }} />
            </label>
            {reference && <div className="reference-options">
              <label><input type="checkbox" checked={aligned} onChange={event => setAligned(event.target.checked)} /> The reference is aligned with the noisy image.</label>
              <button className="subtle" disabled={busy} onClick={() => { setReference(null); setAligned(false) }}>Remove reference</button>
            </div>}

          </section>
        </aside>
        <section className="results-column" aria-label="Restoration results">
          <ErrorText error={issue} />
          <section className="card results">
            <div className="result-title">
              <h2>Restoration results</h2>
              {jobs.length > 0 && <button disabled={!compareEnabled || busy || running || comparisonRunning}
                onClick={() => void compare()}>Compare results</button>}
            </div>
            {hasComparableResults && !running && !comparisonRunning && (!comparison || (reference && !aligned)) &&
              <p className="notice">{reference && !aligned
                ? 'Confirm reference alignment to compare.'
                : 'Choose Compare results to save a comparison in History. Add a clean reference for quality metrics.'}</p>}
            {!jobs.length ? <div className="empty">
              <div className="empty-visual" aria-hidden="true">
                <span className="empty-frame empty-frame-back" />
                <span className="empty-frame empty-frame-front"><span /><span /><span /><span /></span>
              </div>
              <h3>{source && selected.length > 0 ? 'Ready to restore' : 'No results yet'}</h3>
              <p>{source ? 'Select an available model and run restoration.' : 'Choose an image or load the sample pair to get started.'}</p>
            </div> : <div className="job-grid">
              {canonicalInputId && <div className="canonical result-card">
                <h3>Input</h3>
                <p className="version">64 × 64 grayscale</p>
                <Png id={canonicalInputId} label="Canonical noisy input" />
              </div>}
              {jobs.map(job => <PredictionCard key={job.restorationId} job={job} update={update} />)}
            </div>}
          </section>
          {comparison && <ObservationCard job={comparison} update={setComparison} />}
        </section>
      </div>
    </>}
  </Shell>
}

function History({ onUseRestorations, workspaceBusy }: { onUseRestorations: (jobs: Prediction[]) => void; workspaceBusy: boolean }) {
  const [tab, setTab] = useState<'predictions' | 'observations'>('predictions')
  const [items, setItems] = useState<Array<Prediction | Observation>>([])
  const [cursor, setCursor] = useState<string | null>(null)
  const [selected, setSelected] = useState<Prediction | Observation | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<unknown>(null)
  const active = useRef<AbortController | null>(null)

  const read = useCallback(async (after?: string) => {
    active.current?.abort()
    const controller = new AbortController()
    active.current = controller
    setLoading(true)
    setError(null)
    try {
      const params = new URLSearchParams({ limit: '10' })
      if (after) params.set('cursor', after)
      const page = await json<Page<Prediction | Observation>>('/api/' + tab + '?' + params, { signal: controller.signal })
      if (!controller.signal.aborted) {
        setItems(current => after ? [...current, ...page.items] : page.items)
        setCursor(page.nextCursor)
      }
    } catch (cause) {
      if (!controller.signal.aborted) setError(cause)
    } finally {
      if (!controller.signal.aborted) setLoading(false)
    }
  }, [tab])

  useEffect(() => {
    setItems([])
    setCursor(null)
    setSelected(null)
    void read()
    return () => active.current?.abort()
  }, [read])

  const updateSelected = useCallback((next: Prediction | Observation) => {
    setSelected(next)
    setItems(current => current.map(item => jobId(item) === jobId(next) ? next : item))
  }, [])

  const selectedRestoration = selected && 'restorationId' in selected ? selected : null
  const matchingRestoration = selectedRestoration && items.find((job): job is Prediction =>
    'restorationId' in job && job.status === 'SUCCEEDED' && job.imageId === selectedRestoration.imageId
      && job.modelId !== selectedRestoration.modelId)

  return <><header className="hero hero-history"><div className="hero-copy"><h1>History</h1>
    <p>Reopen an earlier restoration or comparison.</p></div></header>
    <section className="card results">
      <div className="history-controls">
        <div className="tabs" role="group" aria-label="History type">
          <button aria-pressed={tab === 'predictions'} onClick={() => setTab('predictions')}>Restorations</button>
          <button aria-pressed={tab === 'observations'} onClick={() => setTab('observations')}>Comparisons</button>
        </div>
        <button className="subtle" disabled={loading} onClick={() => void read()}>Refresh</button>
      </div>
      <ErrorText error={error} />
      {loading && <p role="status">Loading history…</p>}
      {!items.length && !loading && !error && <p>No {tab === 'predictions' ? 'restorations' : 'comparisons'} yet.</p>}
      <ul className="history-list">{items.map(job => <li key={jobId(job)}>
        <button onClick={() => setSelected(job)} aria-pressed={selected && jobId(selected) === jobId(job) || undefined}>
          <span><strong>{'restorationId' in job ? modelNames[job.modelId] : job.items.map(item => modelNames[item.modelId]).join(' + ')}</strong>
            <small>{new Date(job.createdAt).toLocaleString()}</small></span>
          <StatusPill status={job.status} />
        </button>
      </li>)}</ul>
      {cursor && <button className="secondary-action" disabled={loading} onClick={() => void read(cursor)}>Load more</button>}
    </section>
    {selected && ('restorationId' in selected
      ? <section className="saved-restoration" aria-label="Saved restoration">
        <PredictionCard key={jobId(selected)} job={selected} update={updateSelected} showInput />
        {selected.status === 'SUCCEEDED' && <div className="saved-restoration-actions">
          <button disabled={workspaceBusy} onClick={() => onUseRestorations(matchingRestoration ? [selected, matchingRestoration] : [selected])}>
            {matchingRestoration ? 'Compare both models' : 'Use for comparison'}
          </button>
        </div>}
      </section>
      : <ObservationCard key={jobId(selected)} job={selected} update={updateSelected} />)}
  </>
}

function jobId(job: Prediction | Observation) {
  return 'restorationId' in job ? job.restorationId : job.observationId
}
