import { createRoot } from 'react-dom/client'
import { identity } from './api'
import { Shell, Workspace } from './workspace'
import './styles.css'

const root = createRoot(document.getElementById('root')!)
root.render(<Shell><p className="status-loading" role="status">Opening workspace…</p></Shell>)
identity.init({ onLoad: 'login-required', pkceMethod: 'S256', checkLoginIframe: false })
  .then(() => root.render(<Workspace />))
  .catch(() => root.render(<Shell><section className="card login">
    <h1>MedRestore Smart</h1>
    <p role="alert">Sign-in is unavailable. Wait for Keycloak to start, then reload.</p>
    <button onClick={() => location.reload()}>Reload</button>
  </section></Shell>))
