import { useMemo, useState } from 'react'
import {
  FiGithub,
  FiFileText,
  FiBox,
  FiArrowRight,
  FiSearch,
  FiChevronLeft,
  FiChevronRight,
} from 'react-icons/fi'

const PAGE_SIZE = 24

function format(value) {
  return String(value ?? 'unknown').replaceAll('_', ' ')
}

function securityClass(item) {
  if (
    item.security_status === 'vulnerable' ||
    item.candidate_security_status === 'vulnerable'
  ) return 'vulnerable'

  if (
    item.comparison_status === 'update_available' ||
    ['HIGH', 'CRITICAL'].includes(item.risk_level)
  ) return 'review'

  if (
    item.security_status === 'no_known_vulnerabilities'
  ) return 'checked'

  return 'unknown'
}

export default function DependencyGraph({
  report,
  repositoryUrl,
}) {
  const [search, setSearch] = useState('')
  const [ecosystem, setEcosystem] = useState('all')
  const [security, setSecurity] = useState('all')
  const [manifest, setManifest] = useState('all')
  const [selected, setSelected] = useState(null)
  const [page, setPage] = useState(0)

  const dependencies = useMemo(
    () => (report.dependencies || []).map(
      (item, index) => ({ ...item, graphId: index })
    ),
    [report.dependencies]
  )

  const ecosystems = [...new Set(
    dependencies.map(item => item.ecosystem || 'unknown')
  )].sort()

  const manifests = [...new Set(
    dependencies.map(item => item.source || 'Unknown manifest')
  )].sort()

  const filtered = dependencies.filter(item => {
    const query = search.trim().toLowerCase()

    return (
      (
        String(item.name || '').toLowerCase().includes(query) ||
        String(item.source || '').toLowerCase().includes(query)
      ) &&
      (
        ecosystem === 'all' ||
        (item.ecosystem || 'unknown') === ecosystem
      ) &&
      (
        manifest === 'all' ||
        (item.source || 'Unknown manifest') === manifest
      ) &&
      (
        security === 'all' ||
        securityClass(item) === security
      )
    )
  })

  const totalPages = Math.max(
    1,
    Math.ceil(filtered.length / PAGE_SIZE)
  )

  const currentPage = Math.min(page, totalPages - 1)

  const visible = filtered.slice(
    currentPage * PAGE_SIZE,
    (currentPage + 1) * PAGE_SIZE
  )

  const groups = new Map()

  for (const item of visible) {
    const name = item.source || 'Unknown manifest'

    if (!groups.has(name)) groups.set(name, [])

    groups.get(name).push(item)
  }

  const active = filtered.find(
    item => item.graphId === selected
  )

  const repository = repositoryUrl
    ?.replace('https://github.com/', '')
    .replace(/\\.git$/, '') ||
    report.repository ||
    'Repository'

  const changeFilter = (setter, value) => {
    setter(value)
    setPage(0)
    setSelected(null)
  }

  const details = active ? [
    ['Package', active.name],
    ['Ecosystem', active.ecosystem],
    ['Manifest', active.source],
    ['Dependency group', active.group],
    ['Declared constraint', active.constraint],
    ['Baseline version', active.baseline_version],
    ['Latest release', active.latest_release],
    ['Version status', active.comparison_status],
    ['Baseline security', active.security_status],
    ['Candidate security', active.candidate_security_status],
    ['Recommendation', active.upgrade_recommendation],
    ['API analysis', active.api_analysis_status],
    ['Breaking findings', active.api_breaking_count],
    ['Impact score', active.impact_score],
    ['Risk level', active.risk_level],
    ['ML risk score', active.ml_prediction?.risk_score],
  ] : []

  return (
    <section className="panel dependency-graph">
      <div className="panel-heading">
        <div>
          <h2>Dependency graph</h2>
          <p>Explore repository dependency relationships.</p>
        </div>
        <span className="badge neutral">
          {dependencies.length} declarations
        </span>
      </div>

      <div className="dg-metrics">
        <article>
          <span>Manifest sources</span>
          <strong>{manifests.length}</strong>
        </article>
        <article>
          <span>Ecosystems</span>
          <strong>{ecosystems.length}</strong>
        </article>
        <article>
          <span>Updates available</span>
          <strong>
            {dependencies.filter(
              item => item.comparison_status === 'update_available'
            ).length}
          </strong>
        </article>
        <article>
          <span>Vulnerable baselines</span>
          <strong>
            {dependencies.filter(
              item => item.security_status === 'vulnerable'
            ).length}
          </strong>
        </article>
      </div>

      <div className="dg-toolbar">
        <div className="search">
          <FiSearch />
          <input
            aria-label="Search dependency graph"
            placeholder="Search package or manifest"
            value={search}
            onChange={e => changeFilter(setSearch, e.target.value)}
          />
        </div>

        <select
          aria-label="Filter by ecosystem"
          value={ecosystem}
          onChange={e => changeFilter(setEcosystem, e.target.value)}
        >
          <option value="all">All ecosystems</option>
          {ecosystems.map(value => (
            <option key={value} value={value}>{value}</option>
          ))}
        </select>

        <select
          aria-label="Filter by manifest"
          value={manifest}
          onChange={e => changeFilter(setManifest, e.target.value)}
        >
          <option value="all">All manifests</option>
          {manifests.map(value => (
            <option key={value} value={value}>{value}</option>
          ))}
        </select>

        <select
          aria-label="Filter by graph status"
          value={security}
          onChange={e => changeFilter(setSecurity, e.target.value)}
        >
          <option value="all">All statuses</option>
          <option value="vulnerable">Vulnerable</option>
          <option value="review">Review required</option>
          <option value="checked">Checked</option>
          <option value="unknown">Unknown</option>
        </select>
      </div>

      <div className="dg-legend">
        <span><i className="vulnerable" /> Known vulnerability</span>
        <span><i className="review" /> Review required</span>
        <span><i className="checked" /> No known baseline vulnerabilities</span>
        <span><i className="unknown" /> Unverified</span>
      </div>

      <div className="dg-layout">
        <div className="dg-canvas">
          <div className="dg-root">
            <FiGithub size={22} />
            <strong>{repository}</strong>
            <small>Repository</small>
          </div>

          {!visible.length ? (
            <div className="empty">
              <h3>No matching dependencies</h3>
              <p>Change your search or filters.</p>
            </div>
          ) : (
            <div className="dg-branches">
              {[...groups.entries()].map(([name, items]) => (
                <div className="dg-branch" key={name}>
                  <div className="dg-manifest">
                    <FiFileText />
                    <strong title={name}>{name}</strong>
                    <small>{items.length} visible declarations</small>
                  </div>

                  <div className="dg-packages">
                    {items.map(item => (
                      <button
                        type="button"
                        key={item.graphId}
                        aria-pressed={selected === item.graphId}
                        onClick={() => setSelected(item.graphId)}
                        className={
                          'dg-package ' + securityClass(item) +
                          (selected === item.graphId ? ' selected' : '')
                        }
                      >
                        <span className="dg-package-title">
                          <FiBox />
                          <strong>{item.name}</strong>
                        </span>

                        <small>
                          {item.ecosystem} / {item.group || 'unknown'}
                        </small>

                        <span className="dg-version">
                          {item.baseline_version ?? 'Unresolved'}

                          {item.comparison_status === 'update_available' && (
                            <>
                              <FiArrowRight />
                              {item.latest_release}
                            </>
                          )}
                        </span>
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <aside className="dg-inspector">
          <h3>Dependency details</h3>

          {active ? (
            <dl>
              {details.map(([label, value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{format(value)}</dd>
                </div>
              ))}
            </dl>
          ) : (
            <div className="dg-placeholder">
              <FiBox size={28} />
              <p>Select a package to inspect its analysis.</p>
            </div>
          )}
        </aside>
      </div>

      <div className="dg-pagination">
        <p className="muted">
          Showing {visible.length} of {filtered.length} matching declarations
        </p>

        <div>
          <button
            className="icon-button"
            aria-label="Previous graph page"
            disabled={currentPage === 0}
            onClick={() => {
              setPage(currentPage - 1)
              setSelected(null)
            }}
          >
            <FiChevronLeft />
          </button>

          <span>{currentPage + 1} / {totalPages}</span>

          <button
            className="icon-button"
            aria-label="Next graph page"
            disabled={currentPage >= totalPages - 1}
            onClick={() => {
              setPage(currentPage + 1)
              setSelected(null)
            }}
          >
            <FiChevronRight />
          </button>
        </div>
      </div>

      <p className="muted dg-note">
        This graph represents direct manifest declarations.
        Transitive dependency relationships and runtime
        compatibility are not established by this view.
      </p>
    </section>
  )
}
