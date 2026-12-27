import Keycloak from 'keycloak-js'

export const identity = new Keycloak({
  url: new URL('/auth', location.origin).href,
  realm: 'medrestore',
  clientId: 'medrestore-web',
})

export type ModelId = 'gaussian' | 'autoencoder' | 'dncnn' | 'unet'
export type Status = 'QUEUED' | 'RUNNING' | 'SUCCEEDED' | 'FAILED'
export type Model = {
  modelId: ModelId
  modelVersion: string
  available: boolean
  reason: string | null
  experimentId: string
}
export type ImageRecord = {
  imageId: string
  contentPath: string
  width: number
  height: number
}
export type Job = {
  status: Status
  createdAt: string
  failure?: { message: string; retryable: boolean }
}
export type Prediction = Job & {
  restorationId: string
  imageId: string
  modelId: ModelId
  modelVersion: string
  canonicalInputImageId: string | null
  restoredImageId: string | null
  inferenceMs: number | null
}
export type Metric = { mse: number; psnrDb: number | null; psnrInfinite: boolean; ssim: number }
export type Observation = Job & {
  observationId: string
  canonicalInputImageId: string
  canonicalReferenceImageId: string | null
  noisyMetrics?: Metric
  noisyErrorMapImageId?: string
  metricsStatus: 'PENDING' | 'AVAILABLE' | 'UNAVAILABLE_NO_REFERENCE' | 'FAILED'
  items: Array<{
    restorationId: string
    modelId: ModelId
    modelVersion: string
    restoredImageId: string
    inferenceMs: number
    metrics?: Metric
    errorMapImageId?: string
  }>
}
export type Page<T> = { items: T[]; nextCursor: string | null }

function retryAfter(response: Response): number {
  const header = response.headers.get('Retry-After')
  if (!header) return 0
  const seconds = Number(header)
  return Number.isFinite(seconds) ? Math.max(0, seconds * 1000) : Math.max(0, Date.parse(header) - Date.now()) || 0
}

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    detail: string,
    public readonly correlation?: string,
    public readonly retryDelay = 0,
  ) {
    super(detail)
  }
}

export async function request(path: string, options: RequestInit = {}): Promise<Response> {
  const url = new URL(path, location.origin)
  if (url.origin !== location.origin || !url.pathname.startsWith('/api/')) {
    throw new Error('The API returned an invalid resource path.')
  }
  try {
    await identity.updateToken(20)
  } catch {
    throw new ApiError(401, 'Your session expired. Sign in again.')
  }
  const headers = new Headers(options.headers)
  headers.set('Authorization', 'Bearer ' + identity.token)
  const response = await fetch(url, { ...options, headers, cache: 'no-store', redirect: 'error' })
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}))
    throw new ApiError(response.status, problem.detail || 'The service could not complete your request.',
      problem.correlationId, retryAfter(response))
  }
  return response
}

export async function json<T>(path: string, options?: RequestInit): Promise<T> {
  return (await request(path, options)).json()
}

export async function idempotent<T>(path: string, payload: object | FormData, key: string): Promise<T> {
  const multipart = payload instanceof FormData
  const headers: Record<string, string> = { 'Idempotency-Key': key, Accept: 'application/json' }
  if (!multipart) headers['Content-Type'] = 'application/json'
  return json<T>(path, { method: 'POST', headers, body: multipart ? payload : JSON.stringify(payload) })
}

const statusDelays = [2000, 3000, 5000]

export async function poll<T extends Job>(
  path: string,
  signal: AbortSignal,
  update: (job: T) => void,
  eager: boolean,
): Promise<void> {
  const deadline = performance.now() + 180_000
  let delay = eager ? 0 : 2000
  let step = 0
  let failures = 0
  while (!signal.aborted && performance.now() < deadline) {
    await sleep(Math.min(delay, Math.max(0, deadline - performance.now())), signal)
    if (signal.aborted || performance.now() >= deadline) break
    try {
      const response = await request(path, { signal })
      const job = await response.json() as T
      if (signal.aborted) return
      update(job)
      if (job.status === 'SUCCEEDED' || job.status === 'FAILED') return
      failures = 0
      delay = Math.max(retryAfter(response), statusDelays[Math.min(step++, 2)] * (0.8 + Math.random() * 0.4))
    } catch (error) {
      if (signal.aborted) return
      if ((error instanceof ApiError && error.status !== 429 && error.status < 500) || ++failures > 3) throw error
      delay = Math.max(2500, error instanceof ApiError ? error.retryDelay : 0)
    }
  }
  if (!signal.aborted) throw new Error('Still pending. Check the job in History.')
}

function sleep(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise(resolve => {
    if (signal.aborted) return resolve()
    const timeout = window.setTimeout(done, ms)
    function done() {
      window.clearTimeout(timeout)
      signal.removeEventListener('abort', done)
      resolve()
    }
    signal.addEventListener('abort', done, { once: true })
  })
}

export function terminal(job: Job): boolean {
  return job.status === 'SUCCEEDED' || job.status === 'FAILED'
}

export function fixture(version: string): boolean {
  return version.includes('-fixture-')
}

export const modelNames: Record<ModelId, string> = {
  gaussian: 'Gaussian filter', autoencoder: 'Autoencoder', dncnn: 'DnCNN-lite', unet: 'U-Net-lite',
}
