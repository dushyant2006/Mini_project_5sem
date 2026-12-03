import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import axios from 'axios'
import { useAuth } from './AuthContext'
import { getErrorMessage } from './services/api'

const api = axios.create({
  baseURL: '/api/v2',
  timeout: 180000,
})

export default function UpdateManager({ scanId }) {
  const navigate = useNavigate()
  const auth = useAuth()
  const multiUser = auth?.multi_user === true

  const [data, setData] = useState(null)
  const [adminToken, setAdminToken] = useState('')
  const [authorization, setAuthorization] = useState(null)
  const [checkingAccess, setCheckingAccess] = useState(false)
  const [selected, setSelected] = useState([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const endpoint = `/scans/${scanId}/updates`

  const authorizationEndpoint = `/scans/${scanId}/authorization`
  const authorized =
    authorization?.authorized === true &&
    (multiUser || adminToken.length >= 32)

  const adminConfig = multiUser ? {} : {
    headers: {
      'X-CodeDrift-Admin': adminToken,
    },
  }

  const batch = data?.update_batch
  const updates = data?.updates || []

  const locked = Boolean(
    batch && batch.status !== 'closed'
  )

  useEffect(() => {
    let active = true

    api.get(endpoint)
      .then(response => {
        if (active) setData(response.data)
      })
      .catch(error => {
        if (active) setError(getErrorMessage(error))
      })

    return () => {
      active = false
    }
  }, [endpoint])

  useEffect(() => {
    if (!batch?.rescan_id) return

    navigate(`/app/scans/${batch.rescan_id}`)
  }, [batch?.rescan_id, navigate])

  useEffect(() => {
    if (
      !authorized ||
      !batch ||
      batch.rescan_id ||
      !['pending_merge', 'merged'].includes(batch.status)
    ) return

    let active = true
    let timer

    const poll = async () => {
      try {
        const response = await api.post(
          `${endpoint}/refresh`, {}, adminConfig
        )

        if (!active) return

        setData(previous => ({
          ...previous,
          update_batch: response.data,
        }))

        setError('')

        if (
          !response.data.rescan_id &&
          response.data.status !== 'closed'
        ) {
          timer = setTimeout(poll, 15000)
        }
      } catch (error) {
        if (active) {
          setError(getErrorMessage(error))
          timer = setTimeout(poll, 30000)
        }
      }
    }

    timer = setTimeout(poll, 10000)

    return () => {
      active = false
      clearTimeout(timer)
    }
  }, [endpoint, batch?.status, batch?.rescan_id, authorized, adminToken])

  const checkAuthorization = async () => {
    setCheckingAccess(true)
    setAuthorization(null)
    setSelected([])

    try {
      const response = await api.get(authorizationEndpoint, adminConfig)
      setAuthorization(response.data)
    } catch (error) {
      setAuthorization({
        authorized: false,
        message: getErrorMessage(error),
      })
    } finally {
      setCheckingAccess(false)
    }
  }

  useEffect(() => {
    setAuthorization(null)
    setSelected([])

    if (multiUser) {
      checkAuthorization()
    }
  }, [authorizationEndpoint, multiUser])

  const toggle = id => {
    setSelected(previous =>
      previous.includes(id)
        ? previous.filter(item => item !== id)
        : [...previous, id]
    )
  }

  const selectAll = () => {
    setSelected(
      selected.length === updates.length
        ? []
        : updates.map(item => item.id)
    )
  }

  const approve = async () => {
    if (!authorized || !selected.length || busy || locked) return

    const confirmed = window.confirm(
      `Create a GitHub pull request for ${selected.length} dependency updates? Review and test the changes before merging.`
    )

    if (!confirmed) return

    setBusy(true)
    setError('')
    setMessage('')

    try {
      const response = await api.post(
        `${endpoint}/approve`,
        { update_ids: selected }, adminConfig
      )

      setData(previous => ({
        ...previous,
        update_batch: response.data,
      }))

      setSelected([])
      setMessage('Pull request created successfully.')
    } catch (error) {
      setError(getErrorMessage(error))
    } finally {
      setBusy(false)
    }
  }

  const refresh = async () => {
    if (!authorized) return
    setBusy(true)
    setError('')

    try {
      const response = await api.post(
        `${endpoint}/refresh`, {}, adminConfig
      )

      setData(previous => ({
        ...previous,
        update_batch: response.data,
      }))
    } catch (error) {
      setError(getErrorMessage(error))
    } finally {
      setBusy(false)
    }
  }

  if (!data) {
    return (
      <section className="panel">
        <p className={error ? 'error' : 'muted'}>
          {error || 'Loading available updates...'}
        </p>
      </section>
    )
  }

  return (
    <>
      <div className="metrics-grid three">
        <div className="metric">
          <div className="metric-label">
            Available updates
          </div>
          <strong>{data.total_available}</strong>
          <p>Confirmed newer releases</p>
        </div>

        <div className="metric">
          <div className="metric-label">
            Supported updates
          </div>
          <strong>{data.supported_updates}</strong>
          <p>Eligible for automated remediation</p>
        </div>

        <div className="metric">
          <div className="metric-label">
            Pending merge
          </div>
          <strong>
            {batch?.status === 'pending_merge'
              ? batch.updates_count
              : 0}
          </strong>
          <p>Awaiting GitHub approval</p>
        </div>
      </div>

      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>GitHub repository authorization</h2>
            <p className="muted">
              Repository-specific access through CodeDrift Guard.
            </p>
          </div>

          <span className={`badge ${
            authorized ? 'success' : 'neutral'
          }`}>
            {authorized ? 'Authorized' : 'Read-only'}
          </span>
        </div>

        <p>
          {authorization?.message ||
            (multiUser
              ? 'Verify your GitHub repository permissions to enable updates.'
              : 'Enter the administrator token to unlock repository updates.')}
        </p>

        <div className="actions">
          {!multiUser && (
          <input
            type="password"
            aria-label="Administrator token"
            placeholder="Administrator token"
            autoComplete="off"
            disabled={busy || checkingAccess}
            value={adminToken}
            onChange={event => {
              setAdminToken(event.target.value)
              setAuthorization(null)
              setSelected([])
            }}
            style={{
              padding: '10px',
              border: '1px solid #ccc',
              borderRadius: '6px',
              minWidth: '240px',
            }}
          />
          )}

          {!authorized && authorization?.installation_url && (
            <a
              href={authorization.installation_url}
              target="_blank"
              rel="noreferrer"
              className="button primary"
            >
              Install CodeDrift Guard
            </a>
          )}

          <button
            className="button secondary"
            disabled={checkingAccess || busy || (!multiUser && adminToken.length < 32)}
            onClick={checkAuthorization}
          >
            {checkingAccess
              ? 'Checking access...'
              : 'Refresh permissions'}
          </button>
        </div>

        {!authorized && (
          <p className="muted">
            Public repository analysis remains available.
            Automated updates require installation by an
            authorized repository administrator.
          </p>
        )}
      </section>

      {error && (
        <div className="error">{error}</div>
      )}

      {message && (
        <div className="notice">{message}</div>
      )}

      {batch && (
        <section className="panel">
          <div className="panel-heading">
            <h2>Update pull request</h2>

            <span className="badge neutral">
              {batch.status.replaceAll('_', ' ')}
            </span>
          </div>

          <dl className="details">
            <dt>Pull request</dt>
            <dd>#{batch.pull_request_number}</dd>

            <dt>Branch</dt>
            <dd>{batch.branch}</dd>

            <dt>Selected updates</dt>
            <dd>{batch.updates_count}</dd>

            <dt>Target branch</dt>
            <dd>{batch.base_branch}</dd>
          </dl>

          <div className="actions">
            <a
              href={batch.pull_request_url}
              target="_blank"
              rel="noreferrer"
              className="button primary"
            >
              Open GitHub pull request
            </a>

            <button
              className="button secondary"
              disabled={busy || !authorized}
              onClick={refresh}
            >
              Check merge status
            </button>
          </div>

          <p className="muted">
            Review and test the pull request on GitHub.
            After merging, CodeDrift will automatically
            start a fresh repository scan while this tab
            remains open.
          </p>
        </section>
      )}

      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Manage dependency updates</h2>
            <p className="muted">
              Select packages to include in a pull request.
            </p>
          </div>

          <button
            className="button primary"
            disabled={
              busy ||
              locked ||
              !authorized ||
              !selected.length ||
              selected.length > 100
            }
            onClick={approve}
          >
            {busy
              ? 'Processing...'
              : `Accept updates (${selected.length})`}
          </button>
        </div>

        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>
                  <input
                    type="checkbox"
                    aria-label="Select all updates"
                    checked={
                      updates.length > 0 &&
                      selected.length === updates.length
                    }
                    disabled={locked || busy || !authorized}
                    onChange={selectAll}
                  />
                </th>
                <th>Package</th>
                <th>Current version</th>
                <th>Latest version</th>
                <th>Risk</th>
                <th>Breaking changes</th>
                <th>Manifest</th>
              </tr>
            </thead>

            <tbody>
              {updates.map(item => (
                <tr key={item.id}>
                  <td>
                    <input
                      type="checkbox"
                      aria-label={`Select ${item.name}`}
                      checked={selected.includes(item.id)}
                      disabled={locked || busy || !authorized}
                      onChange={() => toggle(item.id)}
                    />
                  </td>

                  <td><strong>{item.name}</strong></td>
                  <td>{item.old_version}</td>
                  <td>{item.new_version}</td>

                  <td>
                    <span className={`badge ${
                      ['HIGH', 'CRITICAL'].includes(
                        item.risk_level
                      ) ? 'danger' : 'neutral'
                    }`}>
                      {item.risk_level}
                    </span>
                  </td>

                  <td>{item.breaking_count ?? 'Unknown'}</td>
                  <td><code>{item.source}</code></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {!updates.length && (
          <div className="empty">
            <h3>No supported updates available</h3>
            <p>
              Automated remediation supports eligible npm updates and
              exact Python versions in requirements.txt.
            </p>
          </div>
        )}
      </section>

      {(data.unsupported_updates || []).length > 0 && (
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Manual updates required</h2>
              <p className="muted">
                These updates were detected but cannot
                currently be automated.
              </p>
            </div>
            <span className="badge neutral">
              {data.unsupported_updates.length} updates
            </span>
          </div>

          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Package</th>
                  <th>Ecosystem</th>
                  <th>Current</th>
                  <th>Latest</th>
                  <th>Manifest</th>
                  <th>Reason</th>
                </tr>
              </thead>
              <tbody>
                {data.unsupported_updates.map(item => (
                  <tr key={item.id}>
                    <td><strong>{item.name}</strong></td>
                    <td>{item.ecosystem}</td>
                    <td>{item.old_version}</td>
                    <td>{item.new_version}</td>
                    <td><code>{item.source}</code></td>
                    <td>{item.reason}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <div className="notice">
        Updates are applied through GitHub pull requests.
        Original scan results remain unchanged.
        A fresh scan verifies the updated dependency
        versions and vulnerabilities.
      </div>
    </>
  )
}