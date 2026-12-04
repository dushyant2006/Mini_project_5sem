import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { useRef, useEffect as useScrollEffect } from 'react'
import { useState } from 'react'
import { generateAIRemediation, getErrorMessage } from './services/api'

export default function AIAssistant({ scanId, dependencies }) {

  const guidanceRef = useRef(null)

  const [selected, setSelected] = useState(null)
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useScrollEffect(() => {
    if (loading || result || error) {
      guidanceRef.current?.scrollIntoView({
        behavior: 'smooth',
        block: 'start',
      })
    }
  }, [loading, result, error])

  const packages = dependencies
    .map((dependency, index) => ({ dependency, index }))
    .filter(({ dependency }) =>
      dependency.comparison_status === 'update_available' ||
      dependency.security_status === 'vulnerable'
    )

  const generate = async (index) => {
    setSelected(index)
    setLoading(true)
    setResult(null)
    setError('')

    try {
      const response = await generateAIRemediation(scanId, index)
      setResult(response)
    } catch (err) {
      setError(getErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="ai-assistant">
      <h2>AI Remediation</h2>
      <p>Select a dependency to generate migration guidance.</p>

      <div className="ai-controls">
        {packages.map(({ dependency, index }) => (
          <button
            key={index}
            disabled={loading}
            onClick={() => generate(index)}
            style={{
              padding: '16px',
              textAlign: 'left',
              border: '1px solid #d8ddd7',
              borderRadius: '6px',
              background: selected === index ? '#e4eee7' : '#fff',
              color: '#26352c',
              cursor: loading ? 'wait' : 'pointer',
              width: '100%'
            }}
          >
            <strong>{dependency.name}</strong>
            <p>
              {dependency.baseline_version || 'Unknown'}
              {' -> '}
              {dependency.latest_release || 'Unknown'}
            </p>
          </button>
        ))}

        {!packages.length && (
          <p>No eligible dependencies found.</p>
        )}
      </div>

      <div
        ref={guidanceRef}
        className="ai-scroll-anchor"
      />

      {loading && <p>Analyzing dependency with Gemini...</p>}
      {error && <p role="alert">{error}</p>}

      {result && (
        <div className="ai-result">
          <h3>{result.package} - Migration Guidance</h3>
          <div className="ai-guidance">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {result.guidance || ''}
          </ReactMarkdown>
</div>
          {result.truncated && <p>Response was truncated.</p>}
        </div>
      )}

      <small>
        Selected scan findings are sent to Gemini.
        AI suggestions require developer review.
      </small>
    </div>
  )
}
