import { useState } from 'react'

const API = 'http://127.0.0.1:8000'

// read "Name: 70, Other Name: 30" into a lowercase-name lookup, for display only
function parseRatios(text) {
  const found = {}
  for (const match of text.matchAll(/\s*([^:]+?)\s*:\s*(\d+(?:\.\d+)?)\s*%?\s*(?:,|$)/g)) {
    found[match[1].toLowerCase()] = Number(match[2])
  }
  return found
}

// one group per ingredient, in the order the backend returned them
function groupByIngredient(components) {
  const groups = []
  for (const item of components) {
    const name = item.source_ingredient ?? item.name
    let group = groups.find((g) => g.name === name)
    if (!group) {
      group = { name, rows: [], notFound: false }
      groups.push(group)
    }
    if (item.status === 'not found') {
      group.notFound = true
    } else {
      group.rows.push(item)
    }
  }
  return groups
}

function missingMessage(groups, missing) {
  const notFound = groups.filter((g) => g.notFound).map((g) => g.name)
  const noRatio = missing.filter((name) => !notFound.includes(name))
  const parts = []
  if (notFound.length > 0) parts.push(`Not found: ${notFound.join(', ')}.`)
  if (noRatio.length > 0) parts.push(`No ratio given for: ${noRatio.join(', ')}.`)
  parts.push('A blended HLB needs every ingredient, with a ratio for each.')
  return parts.join(' ')
}

function App() {
  const [inciName, setInciName] = useState('')
  const [ratios, setRatios] = useState('')
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setLoading(true)
    setError('')
    try {
      const params = new URLSearchParams({ inci_name: inciName.trim(), ratios })
      const response = await fetch(`${API}/summary?${params}`)
      if (!response.ok) {
        const body = await response.json().catch(() => null)
        throw new Error(typeof body?.detail === 'string' ? body.detail : 'Something went wrong.')
      }
      setResult({ data: await response.json(), ratios: parseRatios(ratios) })
    } catch (err) {
      setResult(null)
      setError(
        err instanceof TypeError
          ? "Couldn't reach the calculator. Check that the backend is running."
          : err.message
      )
    } finally {
      setLoading(false)
    }
  }

  const data = result?.data
  const groups = data ? groupByIngredient(data.components) : []
  const hasBlend = data && data.blended_hlb !== null

  return (
    <div className="page">
      <div className="band band-1" aria-hidden="true" />
      <div className="band band-2" aria-hidden="true" />
      <div className="streak streak-1" aria-hidden="true" />
      <div className="streak streak-2" aria-hidden="true" />
      <div className="streak streak-3" aria-hidden="true" />

      <main className="content">
        <h1>Formulation Stability Calculator</h1>
        <p className="intro">
          Enter an emulsifier's INCI name. For a blend, add each ingredient's percentage.
        </p>

        <form className="glass form" onSubmit={handleSubmit}>
          <span className="glint glint-a" aria-hidden="true" />
          <span className="glint glint-b" aria-hidden="true" />

          <div className="field">
            <label htmlFor="inci">INCI name</label>
            <input
              id="inci"
              type="text"
              value={inciName}
              onChange={(e) => setInciName(e.target.value)}
              required
            />
          </div>

          <div className="field">
            <label htmlFor="ratios">Ratios (optional)</label>
            <input
              id="ratios"
              type="text"
              value={ratios}
              onChange={(e) => setRatios(e.target.value)}
            />
            <span className="hint">
              Name: percent, separated by commas. Leave empty for a single ingredient.
            </span>
          </div>

          <button className="calculate" type="submit" disabled={loading}>
            {loading ? 'Calculating...' : 'Calculate'}
          </button>
        </form>

        <div aria-live="polite">
          {error && (
            <section className="glass results">
              <p className="note alert">{error}</p>
            </section>
          )}

          {data && (
            <section className="glass results">
              <span className="glint glint-c" aria-hidden="true" />
              <span className="glint glint-d" aria-hidden="true" />

              <div className="label">Blended HLB</div>
              <div className="blend-value">
                {hasBlend ? data.blended_hlb.toFixed(1) : 'Not available'}
              </div>
              {hasBlend ? (
                <p className="note">
                  {groups.length > 1
                    ? 'Every ingredient was found. The blend is weighted by moles, using your ratios.'
                    : "Calculated from the ingredient's structure."}
                </p>
              ) : (
                <p className="note alert">{missingMessage(groups, data.missing)}</p>
              )}

              {groups.map((group) => {
                const ratio = result.ratios[group.name.toLowerCase()]
                return (
                  <div className="group" key={group.name}>
                    <div className="group-head">
                      <h2>{group.name}</h2>
                      {groups.length > 1 && ratio !== undefined && (
                        <span className="ratio">{ratio}% of the blend</span>
                      )}
                    </div>

                    {group.notFound ? (
                      <p className="alert">
                        No structure found, so this ingredient's HLB can't be calculated.
                      </p>
                    ) : (
                      <div className="table-wrap">
                        <table>
                          <thead>
                            <tr>
                              <th scope="col">Molecular weight<span>g/mol</span></th>
                              <th scope="col">Functional groups</th>
                              <th scope="col">Group weight<span>g/mol</span></th>
                              <th scope="col">Polar mass<span>%</span></th>
                              <th scope="col">HLB</th>
                            </tr>
                          </thead>
                          <tbody>
                            {group.rows.map((row, index) => (
                              <tr key={index}>
                                <td>{row['Molecular Weight:'].toFixed(1)}</td>
                                <td>
                                  {row['Functional Groups:'].map((g) => g.display_name).join(', ') || 'None'}
                                </td>
                                <td>{row['Summed Functional Group Weight:'].toFixed(1)}</td>
                                <td>{row['% Polar Mass:'].toFixed(1)}</td>
                                <td className="hlb">{row['HLB Score:'].toFixed(1)}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                )
              })}
            </section>
          )}
        </div>
      </main>
    </div>
  )
}

export default App