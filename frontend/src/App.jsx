import AIAssistant from './AIAssistant'
import UpdateManager from './UpdateManager'
import { AuthContext } from './AuthContext'
import { getCurrentUser, logoutUser } from './services/api'
import DependencyGraph from './DependencyGraph'

import { useEffect, useState } from 'react'

import {
  BrowserRouter,
  Routes,
  Route,
  Link,
  NavLink,
  useNavigate,
  useParams,
} from 'react-router-dom'

import {
  FiGitBranch,
  FiGithub,
  FiGrid,
  FiPlus,
  FiClock,
  FiShield,
  FiCode,
  FiBox,
  FiActivity,
  FiArrowRight,
  FiArrowUpRight,
  FiDownload,
  FiRefreshCw,
  FiTrash2,
  FiSearch,
  FiMenu,
  FiX,
} from 'react-icons/fi'

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'

import {
  checkHealth,
  startScan,
  getScan,
  getScans,
  deleteScan,
  cancelScan,
  getErrorMessage,
} from './services/api'

import './App.css'


function Logo() {
  return (
    <Link to="/" className="logo">
      <span className="logo-mark">
        <FiGitBranch />
      </span>
      CodeDrift<span className="accent">.</span>
    </Link>
  )
}


function Badge({ value }) {
  const label = String(value ?? 'unknown')
  const lower = label.toLowerCase()

  const danger = [
    'blocked', 'vulnerable', 'critical',
    'high', 'failed',
  ]

  const success = [
    'completed', 'passed', 'healthy',
    'up_to_date', 'no_known_vulnerabilities',
  ]

  const style = danger.includes(lower)
    ? 'danger'
    : success.includes(lower)
      ? 'success'
      : 'neutral'

  return (
    <span className={`badge ${style}`}>
      {label.replaceAll('_', ' ')}
    </span>
  )
}


function Metric({ label, value, icon: Icon, description }) {
  return (
    <div className="metric">
      <div className="metric-label">
        {label}
        <Icon />
      </div>
      <strong>{value ?? '—'}</strong>
      <p>{description}</p>
    </div>
  )
}


function Empty({ title, description }) {
  return (
    <div className="empty">
      <FiBox size={30} />
      <h3>{title}</h3>
      <p>{description}</p>
    </div>
  )
}


function Heading({ title, description, children }) {
  return (
    <div className="page-heading">
      <div>
        <span className="eyebrow">CODEDRIFT WORKSPACE</span>
        <h1>{title}</h1>
        <p>{description}</p>
      </div>
      {children}
    </div>
  )
}


function Landing() {
  const features = [
    [
      FiBox,
      'Dependency intelligence',
      'Discover dependencies and identify available updates.',
    ],
    [
      FiShield,
      'Security analysis',
      'Identify known vulnerabilities using OSV advisories.',
    ],
    [
      FiCode,
      'Breaking change detection',
      'Compare Python package APIs using AST analysis.',
    ],
    [
      FiActivity,
      'Downstream impact',
      'Identify application code affected by API changes.',
    ],
    [
      FiGitBranch,
      'CI/CD policy guard',
      'Evaluate findings against configurable policies.',
    ],
    [
      FiClock,
      'Scan history',
      'Review previous scans and export analysis reports.',
    ],
  ]

  return (
    <div className="landing">
      <header className="landing-nav">
        <Logo />

        <nav>
          <a href="#features">Features</a>

          <Link to="/app/history">Scan history</Link>

          <Link to="/app" className="button primary">
            Open dashboard <FiArrowUpRight />
          </Link>
        </nav>
      </header>

      <section className="hero">
        <span className="eyebrow">
          DEPENDENCY INTELLIGENCE FOR DEVELOPERS
        </span>

        <h1>
          Upgrade dependencies.
          <br />
          <span className="accent">
            Understand the impact.
          </span>
        </h1>

        <p>
          Detect breaking API changes, identify known
          vulnerabilities and understand how dependency
          upgrades could affect your application.
        </p>

        <div className="hero-actions">
          <Link to="/app/new" className="button primary">
            Analyze a repository <FiArrowRight />
          </Link>

          <a href="#features" className="button secondary">
            Explore features
          </a>
        </div>

        <div className="pipeline">
          {[
            ['01', 'Discover', 'Repository and manifests'],
            ['02', 'Analyze', 'Versions and API changes'],
            ['03', 'Assess', 'Security and code impact'],
            ['04', 'Report', 'Evidence and findings'],
          ].map(([number, title, text]) => (
            <article key={number}>
              <span className="accent">{number}</span>
              <h3>{title}</h3>
              <p>{text}</p>
            </article>
          ))}
        </div>
      </section>

      <section id="features" className="features-section">
        <span className="eyebrow">CAPABILITIES</span>

        <h2>Know what changes before you upgrade.</h2>

        <div className="feature-grid">
          {features.map(([Icon, title, text]) => (
            <article className="feature-card" key={title}>
              <Icon size={26} />
              <h3>{title}</h3>
              <p>{text}</p>
            </article>
          ))}
        </div>
      </section>

      <footer className="landing-footer">
        <Logo />
        <p>Dependency analysis and upgrade intelligence.</p>
      </footer>
    </div>
  )
}


function Layout({ children }) {
  const [auth, setAuth] = useState(null)
  const [authError, setAuthError] = useState('')
  const [signingOut, setSigningOut] = useState(false)

  useEffect(() => {
    let active = true

    const refreshAuth = async () => {
      try {
        const result = await getCurrentUser()

        if (active) {
          setAuth(result)
          setAuthError('')
        }
      } catch (error) {
        if (active) setAuthError(getErrorMessage(error))
      }
    }

    refreshAuth()

    const timer = setInterval(refreshAuth, 30000)

    return () => {
      active = false
      clearInterval(timer)
    }
  }, [])

  const signOut = async () => {
    setSigningOut(true)

    try {
      await logoutUser()
      window.location.assign('/')
    } catch (error) {
      setAuthError(getErrorMessage(error))
      setSigningOut(false)
    }
  }

  const [health, setHealth] = useState('checking')
  const [open, setOpen] = useState(false)

  useEffect(() => {
    let active = true

    const refresh = async () => {
      try {
        await checkHealth()
        if (active) setHealth('healthy')
      } catch {
        if (active) setHealth('offline')
      }
    }

    refresh()

    const timer = setInterval(refresh, 30000)

    return () => {
      active = false
      clearInterval(timer)
    }
  }, [])

  if (!auth || (auth.multi_user && !auth.authenticated)) {
    return (
      <div className="auth-page">
        <section className="auth-card">
          <Logo />

          <span className="sidebar-label">
            CODEDRIFT WORKSPACE
          </span>

          <h1>Sign in to CodeDrift</h1>

          <p className="muted">
            Connect your GitHub account to analyze repositories,
            manage dependency updates and create pull requests.
          </p>

          {authError && (
            <div className="error">{authError}</div>
          )}

          {!auth && !authError && (
            <p>Checking your session...</p>
          )}

          {authError && !auth && (
            <button
              className="button secondary"
              onClick={() => window.location.reload()}
            >
              Retry
            </button>
          )}

          {auth?.multi_user && (
            <a
              href="/api/v2/auth/github/login"
              className="button primary"
            >
              <FiGithub /> Continue with GitHub
            </a>
          )}

          <p className="muted">
            Public repository analysis and authorized
            repository updates.
          </p>

          <Link to="/">Back to website</Link>
        </section>
      </div>
    )
  }

  return (
    <div className="app-shell">
      {open && (
        <button
          className="overlay"
          aria-label="Close navigation"
          onClick={() => setOpen(false)}
        />
      )}

      <aside className={`sidebar ${open ? 'open' : ''}`}>
        <Logo />

        <span className="sidebar-label">WORKSPACE</span>

        <NavLink to="/app" end onClick={() => setOpen(false)}>
          <FiGrid /> Overview
        </NavLink>

        <NavLink to="/app/new" onClick={() => setOpen(false)}>
          <FiPlus /> New scan
        </NavLink>

        <NavLink to="/app/history" onClick={() => setOpen(false)}>
          <FiClock /> Scan history
        </NavLink>

        <div className="sidebar-bottom">

          {auth.multi_user && auth.user && (
            <div className="github-account">
              <div className="github-profile">
                <FiGithub />
                <div>
                  <strong>
                    {auth.user.name || auth.user.login}
                  </strong>
                  <small>@{auth.user.login}</small>
                </div>
              </div>

              <button
                className="button secondary"
                onClick={signOut}
                disabled={signingOut}
              >
                {signingOut ? 'Signing out...' : 'Sign out'}
              </button>

              {authError && (
                <small>{authError}</small>
              )}
            </div>
          )}

          <p>
            Backend <Badge value={health} />
          </p>

          <Link to="/">
            <FiArrowUpRight /> Back to website
          </Link>
        </div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <button
            className="icon-button mobile-menu"
            aria-label="Open navigation"
            onClick={() => setOpen(!open)}
          >
            <FiMenu />
          </button>

          <span>CodeDrift / Workspace</span>

          <Link to="/app/new" className="button primary">
            <FiPlus /> New scan
          </Link>
        </header>

        <main className="content">
          <AuthContext.Provider value={auth}>
            {children}
          </AuthContext.Provider>
        </main>
      </div>
    </div>
  )
}


function useHistory() {
  const [scans, setScans] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const refresh = async () => {
    setLoading(true)
    setError('')

    try {
      const result = await getScans()
      setScans(result.scans || [])
    } catch (error) {
      setError(getErrorMessage(error))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    refresh()
  }, [])

  return { scans, loading, error, refresh }
}


function HistoryTable({ scans, onDelete }) {
  if (!scans.length) {
    return (
      <Empty
        title="No scans found"
        description="Analyze a repository to get started."
      />
    )
  }

  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Repository</th>
            <th>Status</th>
            <th>Dependencies</th>
            <th>Created</th>
            <th>Actions</th>
          </tr>
        </thead>

        <tbody>
          {scans.map(scan => {
            const id = scan.id || scan.scan_id

            return (
              <tr key={id}>
                <td>
                  <Link
                    className="repository-link"
                    to={`/app/scans/${id}`}
                  >
                    <FiGithub />
                    {scan.repository_url
                      ?.replace('https://github.com/', '')
                      .replace(/\.git$/, '')}
                  </Link>
                </td>

                <td><Badge value={scan.status} /></td>

                <td>
                  {scan.summary?.dependency_count ?? '—'}
                </td>

                <td>
                  {scan.created_at
                    ? new Date(scan.created_at).toLocaleString()
                    : '—'}
                </td>

                <td>
                  <div className="actions">
                    <Link
                      to={`/app/scans/${id}`}
                      className="icon-button"
                      aria-label="Open scan"
                    >
                      <FiArrowUpRight />
                    </Link>

                    {onDelete && (
                      <button
                        className="icon-button"
                        aria-label="Delete scan"
                        disabled={
                          ['queued', 'running'].includes(scan.status)
                        }
                        onClick={() => onDelete(id)}
                      >
                        <FiTrash2 />
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}


function Dashboard() {
  const { scans, loading, error, refresh } = useHistory()

  return (
    <>
      <Heading
        title="Overview"
        description="Monitor your repository analysis activity."
      >
        <Link to="/app/new" className="button primary">
          <FiPlus /> Analyze repository
        </Link>
      </Heading>

      {error && <div className="error">{error}</div>}

      <div className="metrics-grid">
        <Metric
          label="Recent scans"
          value={loading || error ? null : scans.length}
          icon={FiBox}
          description="Latest 100 scans"
        />

        <Metric
          label="Completed"
          value={loading || error ? null : scans.filter(
            s => s.status === 'completed'
          ).length}
          icon={FiActivity}
          description="Finished repository scans"
        />

        <Metric
          label="Active"
          value={loading || error ? null : scans.filter(
            s => ['queued', 'running'].includes(s.status)
          ).length}
          icon={FiClock}
          description="Queued or running"
        />

        <Metric
          label="Failed"
          value={loading || error ? null : scans.filter(
            s => s.status === 'failed'
          ).length}
          icon={FiX}
          description="Scans requiring attention"
        />
      </div>

      <section className="panel">
        <div className="panel-heading">
          <h2>Recent activity</h2>

          <button
            className="button secondary"
            onClick={refresh}
          >
            <FiRefreshCw /> Refresh
          </button>
        </div>

        {loading
          ? <p>Loading scans...</p>
          : <HistoryTable scans={scans.slice(0, 8)} />}
      </section>
    </>
  )
}


function NewScan() {
  const navigate = useNavigate()

  const [url, setUrl] = useState('')
  const [limit, setLimit] = useState(5)
  const [scanMode, setScanMode] = useState('deep')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const submit = async event => {
    event.preventDefault()
    setError('')

    if (!/^https:\/\/github\.com\/[^/\s?#]+\/[^/\s?#]+\/?$/.test(url.trim())) {
      setError('Enter a valid public GitHub repository URL.')
      return
    }

    setLoading(true)

    try {
      const result = await startScan(
        url.trim(),
        scanMode === 'quick' ? 0 : Number(limit),
      )

      navigate(`/app/scans/${result.scan_id}`)
    } catch (error) {
      setError(getErrorMessage(error))
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      <Heading
        title="New scan"
        description="Analyze a public GitHub repository."
      />

      <section className="panel scan-form">
        <FiGithub size={32} className="accent" />

        <h2>Connect a repository</h2>

        <p className="muted">
          CodeDrift will inspect its dependency manifests
          and compare available package versions.
        </p>

        <form onSubmit={submit}>
          <label htmlFor="repository">
            GitHub repository URL
          </label>

          <input
            id="repository"
            type="url"
            placeholder="https://github.com/owner/repository"
            value={url}
            onChange={e => setUrl(e.target.value)}
            required
          />

          <label>Analysis mode</label>

          <div className="scan-mode-grid">
            <button
              type="button"
              className={`scan-mode ${scanMode === 'quick' ? 'selected' : ''}`}
              aria-pressed={scanMode === 'quick'}
              onClick={() => setScanMode('quick')}
            >
              <strong>Quick Scan</strong>
              <span>Dependencies, versions and vulnerabilities.</span>
              <small>Skips detailed API comparisons.</small>
            </button>

            <button
              type="button"
              className={`scan-mode ${scanMode === 'deep' ? 'selected' : ''}`}
              aria-pressed={scanMode === 'deep'}
              onClick={() => setScanMode('deep')}
            >
              <strong>Deep Scan</strong>
              <span>Full API comparison and impact analysis.</span>
              <small>Includes ML risk when available.</small>
            </button>
          </div>

          {scanMode === 'deep' && (
            <>
              <label htmlFor="limit">
                Maximum package comparisons
              </label>

              <select
                id="limit"
                value={limit}
                onChange={e => setLimit(e.target.value)}
              >
                <option value="3">3 comparisons</option>
                <option value="5">5 comparisons (recommended)</option>
                <option value="10">10 comparisons</option>
                <option value="20">20 comparisons</option>
              </select>

              <p className="muted">
                Higher limits may increase analysis time.
              </p>
            </>
          )}

          {error && <div className="error">{error}</div>}

          <button
            type="submit"
            className="button primary"
            disabled={loading}
          >
            {loading ? 'Submitting...' : 'Start analysis'}
            <FiArrowRight />
          </button>
        </form>
      </section>

      <div className="notice">
        Static analysis does not guarantee runtime compatibility.
      </div>
    </>
  )
}


function History() {
  const { scans, loading, error, refresh } = useHistory()

  const [search, setSearch] = useState('')
  const [deleteError, setDeleteError] = useState('')

  const remove = async id => {
    if (!window.confirm('Delete this scan permanently?')) {
      return
    }

    try {
      setDeleteError('')
      await deleteScan(id)
      await refresh()
    } catch (error) {
      setDeleteError(getErrorMessage(error))
    }
  }

  const filtered = scans.filter(scan =>
    scan.repository_url?.toLowerCase().includes(
      search.toLowerCase()
    )
  )

  return (
    <>
      <Heading
        title="Scan history"
        description="Review and manage previous repository scans."
      />

      <section className="panel">
        <div className="panel-heading">
          <div className="search">
            <FiSearch />
            <input
              aria-label="Search repositories"
              placeholder="Search repositories..."
              value={search}
              onChange={e => setSearch(e.target.value)}
            />
          </div>

          <button
            className="button secondary"
            onClick={refresh}
          >
            <FiRefreshCw /> Refresh
          </button>
        </div>

        {(error || deleteError) && (
          <div className="error">{error || deleteError}</div>
        )}

        {loading
          ? <p>Loading scans...</p>
          : <HistoryTable scans={filtered} onDelete={remove} />}
      </section>
    </>
  )
}


function Overview({ report }) {
  const data = [
    {
      name: 'Dependencies',
      count: report.dependency_count ?? 0,
    },
    {
      name: 'Updates',
      count: report.updates_found ?? 0,
    },
    {
      name: 'Vulnerable',
      count: report.vulnerable_dependencies ?? 0,
    },
    {
      name: 'Unresolved',
      count: report.unresolved_versions ?? 0,
    },
  ]

  return (
    <>
      <div className="metrics-grid">
        <Metric
          label="Dependencies"
          value={report.dependency_count}
          icon={FiBox}
          description="Discovered dependency entries"
        />

        <Metric
          label="Available updates"
          value={report.updates_found}
          icon={FiRefreshCw}
          description="Confirmed newer releases"
        />

        <Metric
          label="Vulnerable entries"
          value={report.vulnerable_dependencies}
          icon={FiShield}
          description="Known baseline vulnerabilities"
        />

        <Metric
          label="Breaking findings"
          value={report.api_analysis?.unique_breaking_findings}
          icon={FiCode}
          description="Potential upstream API breaks"
        />
      </div>

      <div className="overview-grid">
        <section className="panel">
          <h2>Dependency analysis</h2>

          <p className="muted">
            Categories may overlap.
          </p>

          <div className="chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data}>
                <CartesianGrid
                  strokeDasharray="3 3"
                  vertical={false}
                />
                <XAxis dataKey="name" fontSize={11} />
                <YAxis allowDecimals={false} fontSize={11} />
                <Tooltip />
                <Bar
                  dataKey="count"
                  fill="#38664e"
                  radius={[4, 4, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="panel">
          <h2>Repository details</h2>

          <dl className="details">
            <dt>Repository</dt>
            <dd>{report.repository}</dd>

            <dt>Languages</dt>
            <dd>{report.languages?.join(', ') || 'Unknown'}</dd>

            <dt>Ecosystems</dt>
            <dd>{report.ecosystems?.join(', ') || 'Unknown'}</dd>

            <dt>Manifests</dt>
            <dd>{report.manifests?.length ?? '—'}</dd>

            <dt>Unique CVEs</dt>
            <dd>{report.unique_cve_count ?? '—'}</dd>

            <dt>Completed comparisons</dt>
            <dd>
              {report.api_analysis?.unique_comparisons_completed ?? '—'}
            </dd>
          </dl>
        </section>
      </div>
    </>
  )
}


function Dependencies({ dependencies }) {
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('all')

  const filtered = dependencies.filter(item =>
    item.name?.toLowerCase().includes(search.toLowerCase())
    && (
      filter === 'all'
      || item.comparison_status === filter
    )
  )

  return (
    <section className="panel">
      <div className="panel-heading">
        <div className="search">
          <FiSearch />

          <input
            aria-label="Search packages"
            placeholder="Search packages..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />
        </div>

        <select
          aria-label="Filter dependencies"
          value={filter}
          onChange={e => setFilter(e.target.value)}
        >
          <option value="all">All dependencies</option>
          <option value="update_available">Updates available</option>
          <option value="up_to_date">Up to date</option>
          <option value="version_resolution_required">Unresolved</option>
        </select>
      </div>

      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Package</th>
              <th>Ecosystem</th>
              <th>Baseline</th>
              <th>Latest</th>
              <th>Status</th>
              <th>Security</th>
              <th>Candidate security</th>
              <th>Recommendation</th>
            </tr>
          </thead>

          <tbody>
            {filtered.map((item, index) => (
              <tr key={index}>
                <td><strong>{item.name}</strong></td>
                <td>{item.ecosystem}</td>
                <td>{item.baseline_version ?? 'Unresolved'}</td>
                <td>{item.latest_release ?? '—'}</td>
                <td><Badge value={item.comparison_status} /></td>
                <td><Badge value={item.security_status} /></td>
                <td><Badge value={item.candidate_security_status ?? "not_checked"} /></td>
                <td><Badge value={item.upgrade_recommendation ?? "not_checked"} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {!filtered.length && (
        <Empty
          title="No matching dependencies"
          description="Change your search or filter."
        />
      )}
    </section>
  )
}


function Security({ dependencies }) {
  const vulnerable = dependencies.filter(
    item => item.vulnerabilities?.length
  )

  if (!vulnerable.length) {
    return (
      <Empty
        title="No vulnerability findings returned"
        description="Unchecked dependencies may still contain vulnerabilities."
      />
    )
  }

  return vulnerable.map((item, index) => (
    <section className="panel" key={index}>
      <div className="panel-heading">
        <div>
          <h2>{item.name}</h2>
          <p>Baseline: {item.baseline_version}</p>
        </div>

        <Badge value="vulnerable" />
      </div>

      {item.vulnerabilities.map(vulnerability => (
        <article className="finding" key={vulnerability.id}>
          <h3>{vulnerability.id}</h3>

          <p>{vulnerability.summary || 'Security advisory'}</p>

          <p className="muted">
            CVEs: {vulnerability.cve_ids?.join(', ') || 'Not specified'}
          </p>

          <p className="muted">
            Reported fixed versions:
            {' '}
            {vulnerability.fixed_versions?.join(', ') || 'Not specified'}
          </p>

          <a
            className="text-link"
            href={`https://osv.dev/vulnerability/${encodeURIComponent(vulnerability.id)}`}
            target="_blank"
            rel="noreferrer"
          >
            View advisory <FiArrowUpRight />
          </a>
        </article>
      ))}
    </section>
  ))
}


function BreakingChanges({ dependencies }) {
  const completed = dependencies.filter(
    item => item.api_analysis_status === 'completed'
  )

  if (!completed.length) {
    return (
      <Empty
        title="No completed API comparisons"
        description="Package comparison results are unavailable."
      />
    )
  }

  return completed.map((item, index) => (
    <section className="panel" key={index}>
      <div className="panel-heading">
        <div>
          <h2>{item.name}</h2>
          <p>
            {item.baseline_version} → {item.latest_release}
          </p>
        </div>

        <span className="badge neutral">
          {item.api_breaking_count ?? 0} breaking findings
        </span>
      </div>

      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>API symbol</th>
              <th>Change</th>
              <th>Severity</th>
            </tr>
          </thead>

          <tbody>
            {(item.api_comparison?.changes || [])
              .filter(change => change.is_breaking)
              .map((change, i) => (
                <tr key={i}>
                  <td><code>{change.qualified_name}</code></td>
                  <td>{change.change_type?.replaceAll('_', ' ')}</td>
                  <td><Badge value={change.severity} /></td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>

      {!item.api_breaking_count && (
        <p className="muted">
          No breaking changes detected within the analyzed scope.
        </p>
      )}
    </section>
  ))
}


function Impact({ report }) {
  const impact = report.impact_analysis || {}

  const findings = (report.dependencies || []).flatMap(
    item => item.impact_report?.findings || []
  )

  return (
    <>
      <div className="metrics-grid three">
        <Metric
          label="Affected files"
          value={impact.affected_file_count}
          icon={FiCode}
          description="Detected application files"
        />

        <Metric
          label="Affected call sites"
          value={impact.affected_call_site_count}
          icon={FiActivity}
          description="Detected API usage locations"
        />

        <Metric
          label="Highest impact score"
          value={impact.highest_dependency_impact_score}
          icon={FiBox}
          description="Heuristic score, not probability"
        />
      </div>

      <div className="notice">
        {impact.coverage_limited
          ? 'Analysis coverage is limited. '
          : ''}
        Runtime compatibility has not been verified.
      </div>

      <section className="panel">
        <h2>Downstream findings</h2>

        {!findings.length ? (
          <Empty
            title="No affected usage detected"
            description="This does not establish upgrade safety."
          />
        ) : findings.map((finding, index) => (
          <article className="finding" key={index}>
            <div className="panel-heading">
              <h3>{finding.qualified_name}</h3>
              <Badge value={finding.severity} />
            </div>

            <p>{finding.file_path}:{finding.line}</p>
            <p>{finding.reason}</p>

            {finding.code_snippet && (
              <pre>{finding.code_snippet}</pre>
            )}
          </article>
        ))}
      </section>
    </>
  )
}


function MLRisk({ report }) {
  if (!report.ml_analysis) {
    return (
      <Empty
        title="ML predictions unavailable"
        description="The ML module is available through the CLI. API integration is pending."
      />
    )
  }

  return (
    <section className="panel">
      <h2>Machine learning predictions</h2>

      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>Package</th>
              <th>Risk score</th>
              <th>Risk level</th>
              <th>Source</th>
            </tr>
          </thead>

          <tbody>
            {(report.dependencies || []).map((item, index) => (
              <tr key={index}>
                <td>{item.name}</td>
                <td>{item.ml_prediction?.risk_score ?? '—'}</td>
                <td>
                  <Badge value={item.ml_prediction?.risk_level} />
                </td>
                <td>
                  {item.ml_prediction?.demo_only
                    ? 'Synthetic demonstration'
                    : item.ml_prediction?.dataset_source || 'Unavailable'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="muted">
        Model scores are not calibrated probabilities.
      </p>
    </section>
  )
}



function Policy({ report }) {
  const [filter, setFilter] = useState('ALL')
  const policy = report.policy_result

  if (!policy) {
    return (
      <Empty
        title="CI/CD policy report unavailable"
        description="Complete a repository analysis first."
      />
    )
  }

  const blocked = policy.blocking_violation_count || 0
  const warnings = policy.warning_count || 0
  const maximum = Math.max(blocked, warnings, 1)
  const decision = policy.decision
  const tone = decision.toLowerCase()

  const descriptions = {
    BLOCKED: 'Repository does not satisfy safety policies.',
    WARNING: 'Repository requires further review.',
    PASSED: 'No blocking policy violations detected.',
  }

  const ruleNames = {
    KNOWN_VULNERABILITY: 'Known security vulnerability',
    API_ANALYSIS_INCOMPLETE: 'Incomplete API analysis',
    IMPACT_ANALYSIS_INCOMPLETE: 'Limited impact analysis',
    RUNTIME_NOT_VERIFIED: 'Runtime compatibility unverified',
  }

  const findings = (policy.violations || []).filter(
    item => filter === 'ALL' || item.level === filter
  )

  return (
    <div className="ci-dashboard">
      <section className="panel ci-summary">
        <div className={`ci-status ${tone}`}>
          <FiShield size={38} />
          <div>
            <h2>{decision}</h2>
            <p>{descriptions[decision]}</p>
          </div>
        </div>

        <div className="ci-metrics">
          <div>
            <span>Blocking violations</span>
            <strong className="ci-red">{blocked}</strong>
          </div>

          <div>
            <span>Warnings</span>
            <strong className="ci-amber">{warnings}</strong>
          </div>

          <div>
            <span>Expected exit code</span>
            <strong>{policy.exit_code ?? 'Unavailable'}</strong>
          </div>
        </div>

        <div className="ci-bar-label">
          <span>Blocking violations</span>
          <strong>{blocked}</strong>
        </div>

        <div className="ci-track">
          <div
            className="ci-fill ci-fill-red"
            style={{ width: `${blocked / maximum * 100}%` }}
          />
        </div>

        <div className="ci-bar-label">
          <span>Warnings</span>
          <strong>{warnings}</strong>
        </div>

        <div className="ci-track">
          <div
            className="ci-fill ci-fill-amber"
            style={{ width: `${warnings / maximum * 100}%` }}
          />
        </div>

        <p className="ci-note">
          Static policy evaluation. Actual pipeline enforcement
          requires CI/CD integration.
        </p>
      </section>

      <section className="panel">
        <div className="panel-heading">
          <h2>Policy findings</h2>
          <span>{findings.length} findings</span>
        </div>

        <div className="ci-filters">
          {[
            ['ALL', 'All findings'],
            ['BLOCK', `Blocked (${blocked})`],
            ['WARNING', `Warnings (${warnings})`],
          ].map(([value, label]) => (
            <button
              key={value}
              className={filter === value ? 'active' : ''}
              onClick={() => setFilter(value)}
              aria-pressed={filter === value}
            >
              {label}
            </button>
          ))}
        </div>

        {!findings.length && (
          <p className="ci-note">No findings in this category.</p>
        )}

        {findings.map((item, index) => (
          <article className="ci-finding" key={index}>
            <FiShield
              size={22}
              className={
                item.level === 'BLOCK' ? 'ci-red' : 'ci-amber'
              }
            />

            <div className="ci-finding-content">
              <h3>{item.dependency || 'Repository'}</h3>
              <strong>
                {ruleNames[item.rule] ||
                  item.rule?.replaceAll('_', ' ')}
              </strong>
              <p>{item.message}</p>
            </div>

            <span className={
              item.level === 'BLOCK' ? 'ci-red' : 'ci-amber'
            }>
              {item.level}
            </span>
          </article>
        ))}
      </section>
    </div>
  )
}


function ScanDetails() {
  const { scanId } = useParams()

  const [scan, setScan] = useState(null)
  const [error, setError] = useState('')
  const [tab, setTab] = useState('Overview')
  const [cancelling, setCancelling] = useState(false)

  const requestCancel = async () => {
    setCancelling(true)
    try {
      await cancelScan(scanId)
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setCancelling(false)
    }
  }

  useEffect(() => {
    let active = true
    let timer

    setScan(null)
    setError('')
    setTab('Overview')

    const poll = async () => {
      try {
        const result = await getScan(scanId)

        if (!active) return

        setScan(result)
        setError('')

        if (['queued', 'running'].includes(result.status)) {
          timer = setTimeout(poll, 3000)
        }
      } catch (error) {
        if (active) {
          setError(getErrorMessage(error))
          timer = setTimeout(poll, 5000)
        }
      }
    }

    poll()

    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [scanId])

  const download = () => {
    const blob = new Blob(
      [JSON.stringify(scan.report, null, 2)],
      { type: 'application/json' }
    )

    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')

    anchor.href = url
    anchor.download = `codedrift-${scanId}.json`
    anchor.click()

    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }

  if (!scan) {
    return (
      <p className={error ? 'error' : 'muted'}>
        {error || 'Loading scan...'}
      </p>
    )
  }

  const report = scan.report || {}
  const dependencies = report.dependencies || []

  const tabs = [
    'Overview',
    'Dependencies',
    'Dependency Graph',
    'Security',
    'Breaking changes',
    'Impact analysis',
    'ML risk',
    'AI Assistant',
    'CI/CD',
    'Manage Updates',
  ]

  return (
    <>
      <Heading
        title={
          scan.repository_url
            ?.replace('https://github.com/', '')
            .replace(/\.git$/, '') || 'Repository scan'
        }
        description="Repository analysis results"
      >
        <Badge value={scan.status} />

        {scan.status === 'completed' && (
          <button
            className="button secondary"
            onClick={download}
          >
            <FiDownload /> Export JSON
          </button>
        )}
      </Heading>

      {error && <div className="error">{error}</div>}

      {['queued', 'running'].includes(scan.status) && (
        <section className="panel scanning">
          <div className="spinner" />

          <h2>{scan.progress?.message || 'Preparing analysis'}</h2>
          <p>{scan.max_comparisons === 0 ? 'Quick Scan' : 'Deep Scan'}</p>
          <progress className="scan-progress" aria-label="Current analysis stage"
            max={scan.progress?.total || 1}
            value={scan.progress?.total > 0 ? scan.progress.completed : undefined} />
          {scan.progress?.total > 0 && (
            <p>{scan.progress.completed} / {scan.progress.total} processed in this stage</p>
          )}

          <p>
            CodeDrift is inspecting dependencies.
            This may take several minutes.
          </p>

          <Badge value={scan.status} />

          <p className="muted">
            Status updates automatically.
          </p>

          <button
            className="button secondary"
            onClick={requestCancel}
            disabled={cancelling || scan.cancel_requested}
          >
            {scan.cancel_requested
              ? 'Cancellation requested'
              : 'Cancel scan'}
          </button>

          <p className="muted">
            {scan.cancel_requested
              ? 'Waiting for active operations to finish.'
              : ''}
          </p>
        </section>
      )}

      {scan.status === 'cancelled' && (
        <div className="notice">Scan cancelled.</div>
      )}

      {scan.status === 'failed' && (
        <div className="error">
          {scan.error || 'Repository analysis failed.'}
        </div>
      )}

      {scan.status === 'completed' && (
        <>
          {scan.max_comparisons === 0 && (
            <div className="notice">Quick Scan: detailed API, impact and ML analysis were not requested.</div>
          )}
          <nav className="tabs" aria-label="Analysis sections">
            {tabs.map(item => (
              <button
                key={item}
                className={tab === item ? 'active' : ''}
                aria-pressed={tab === item}
                onClick={() => setTab(item)}
              >
                {item}
              </button>
            ))}
          </nav>

          {tab === 'Overview' && (
            <Overview report={report} />
          )}

          {tab === 'Dependencies' && (
            <Dependencies dependencies={dependencies} />
          )}

          {tab === 'Dependency Graph' && (
            <DependencyGraph
              key={scanId}
              report={report}
              repositoryUrl={scan.repository_url}
            />
          )}

          {tab === 'Security' && (
            <Security dependencies={dependencies} />
          )}

          {tab === 'Breaking changes' && (
            <BreakingChanges dependencies={dependencies} />
          )}

          {tab === 'Impact analysis' && (
            <Impact report={report} />
          )}

          {tab === 'ML risk' && (
            <MLRisk report={report} />
          )}

          {tab === 'AI Assistant' && (
            <AIAssistant
              key={scanId}
              scanId={scanId}
              dependencies={dependencies}
            />
          )}

          {tab === 'CI/CD' && (
            <Policy report={report} />
          )}

          {tab === 'Manage Updates' && (
            <UpdateManager key={scanId} scanId={scanId} />
          )}
        </>
      )}
    </>
  )
}


function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Landing />} />

        <Route
          path="/app"
          element={<Layout><Dashboard /></Layout>}
        />

        <Route
          path="/app/new"
          element={<Layout><NewScan /></Layout>}
        />

        <Route
          path="/app/history"
          element={<Layout><History /></Layout>}
        />

        <Route
          path="/app/scans/:scanId"
          element={<Layout><ScanDetails /></Layout>}
        />

        <Route
          path="*"
          element={
            <div className="empty">
              <h1>Page not found</h1>
              <Link to="/" className="button primary">
                Return home
              </Link>
            </div>
          }
        />
      </Routes>
    </BrowserRouter>
  )
}

export default App
