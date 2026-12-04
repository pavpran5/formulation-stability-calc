import { useRef, useState } from 'react'

const API = 'http://127.0.0.1:8000'
const MAX_ROWS = 20
const CAS_FORMAT = /^\d{2,7}-\d{2}-\d$/

// the app picks the type: a CAS-shaped value is "cas", anything else is "inci".
// (the backend checks the CAS check digit)
function typeOf(text) {
  return CAS_FORMAT.test(text) ? 'cas' : 'inci'
}

// "A (and) B", "A(AND)B": one piece per component, trimmed, empty pieces dropped.
// Same rule as the backend, which rejects "(and)" with or without spaces.
function splitOnAnd(text) {
  return text.split(/\(and\)/i).map((piece) => piece.trim()).filter((piece) => piece !== '')
}

// an empty blend box is null; anything else is sent as typed. NaN is never sent.
function blendValue(text) {
  if (text.trim() === '') return null
  const number = Number(text)
  return Number.isFinite(number) ? number : null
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

// a formula like "C18H38O" with subscript digits (the charge, if any, stays as it is)
function formulaText(formula) {
  if (!formula) return '—'
  const [, body, charge = ''] = formula.match(/^(.*?)([+-]\d*)?$/)
  return body.replace(/\d/g, (digit) => '₀₁₂₃₄₅₆₇₈₉'[digit]) + charge
}

// why there is no blended number, in plain words
function reasonMessage(missing, missingBlend, single) {
  const parts = []
  if (missing.length > 0) parts.push(`Not found: ${missing.join(', ')}.`)
  if (missingBlend.length > 0) parts.push(`Needs a blend amount: ${missingBlend.join(', ')}.`)
  // the blend sentence makes no sense for one ingredient
  if (!single) parts.push('A blended HLB needs every ingredient to be found, with a blend amount for each.')
  return parts.join(' ')
}

// a 422 body -> messages for the form and for single rows (row numbers start at 1)
function readValidationErrors(detail) {
  const form = []
  const byRow = {}
  for (const item of detail) {
    const message = String(item.msg).replace(/^Value error, /, '')
    const loc = item.loc ?? []
    if (loc[0] === 'body' && loc[1] === 'ingredients' && typeof loc[2] === 'number') {
      const row = loc[2] + 1
      byRow[row] = [...(byRow[row] ?? []), message]
    } else {
      form.push(message)
    }
  }
  return { form, byRow }
}

function App() {
  const nextId = useRef(1)
  const [rows, setRows] = useState([])
  const [result, setResult] = useState(null)
  const [formErrors, setFormErrors] = useState([])
  const [rowErrors, setRowErrors] = useState({})
  const [notice, setNotice] = useState('')
  const [loading, setLoading] = useState(false)
  // ingredients whose calculation details the user has hidden (shown by default)
  const [hiddenDetails, setHiddenDetails] = useState({})

  function newRow(text = '', focus = false) {
    return { id: nextId.current++, text, blend: '', focus }
  }

  function clearErrors() {
    setFormErrors([])
    setRowErrors({})
    setNotice('')
  }

  function addRow() {
    if (rows.length >= MAX_ROWS) return
    clearErrors()
    setRows([...rows, newRow('', true)])
  }

  function removeRow(id) {
    clearErrors()
    setRows(rows.filter((row) => row.id !== id))
  }

  function changeBlend(id, blend) {
    setRows(rows.map((row) => (row.id === id ? { ...row, blend } : row)))
  }

  // typing or pasting "(and)" splits the text into one row per component
  function changeText(id, text) {
    if (!/\(and\)/i.test(text)) {
      setRows(rows.map((row) => (row.id === id ? { ...row, text } : row)))
      return
    }
    const pieces = splitOnAnd(text)
    const index = rows.findIndex((row) => row.id === id)
    const room = MAX_ROWS - (rows.length - 1)
    const kept = pieces.slice(0, Math.max(room, 0))
    clearErrors()
    if (kept.length < pieces.length) {
      setNotice(`Only ${MAX_ROWS} ingredients are allowed, so the rest were left out.`)
    }
    const updated = [...rows]
    // the first piece stays in this row (keeping its blend); the others follow it
    updated.splice(
      index,
      1,
      { ...rows[index], text: kept[0] ?? '' },
      ...kept.slice(1).map((piece) => newRow(piece)),
    )
    setRows(updated)
  }

  async function handleSubmit(event) {
    event.preventDefault()
    clearErrors()

    // blank rows are removed first, so screen row N is ingredient N in the request
    const filled = rows.filter((row) => row.text.trim() !== '')
    if (filled.length === 0) {
      setRows([])
      setResult(null)
      setFormErrors(['Add at least one ingredient first.'])
      return
    }
    setRows(filled)

    // a single ingredient has no blend box, so it is sent without one
    const ingredients = filled.map((row) => ({
      type: typeOf(row.text.trim()),
      value: row.text.trim(),
      blend: filled.length >= 2 ? blendValue(row.blend) : null,
    }))

    setLoading(true)
    setResult(null)
    setHiddenDetails({})
    try {
      const response = await fetch(`${API}/summary`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ingredients }),
      })
      const body = await response.json()
      if (response.ok) {
        setResult(body)
      } else if (response.status === 422 && Array.isArray(body.detail)) {
        const { form, byRow } = readValidationErrors(body.detail)
        setFormErrors(form)
        setRowErrors(byRow)
      } else {
        setFormErrors(['Something went wrong. Please try again.'])
      }
    } catch {
      // the server is down, or it did not answer with JSON
      setFormErrors(['Could not reach the server.'])
    } finally {
      setLoading(false)
    }
  }

  const groups = result ? groupByIngredient(result.components) : []
  const hasBlend = result && typeof result.blended_hlb === 'number'
  const several = result && result.ingredients.length > 1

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
          Add each ingredient by INCI name or CAS number. For a blend, give each one a blend amount.
        </p>

        <form className="glass form" onSubmit={handleSubmit}>
          <span className="glint glint-a" aria-hidden="true" />
          <span className="glint glint-b" aria-hidden="true" />

          <div aria-live="polite">
            {formErrors.map((message, index) => (
              <p className="note alert" key={index}>{message}</p>
            ))}
            {notice && <p className="note">{notice}</p>}
          </div>

          {rows.length > 0 && (
            <div className="rows">
              {rows.map((row, index) => (
                <div key={row.id}>
                  <div className="row">
                    <span className="row-num">{index + 1}</span>
                    <div className="field row-text">
                      <input
                        type="text"
                        aria-label={`Ingredient ${index + 1}`}
                        value={row.text}
                        onChange={(e) => changeText(row.id, e.target.value)}
                        autoFocus={row.focus}
                      />
                    </div>
                    {rows.length >= 2 && (
                      <div className="field row-blend">
                        <input
                          type="number"
                          aria-label={`Blend amount for ingredient ${index + 1}`}
                          placeholder="Blend"
                          value={row.blend}
                          onChange={(e) => changeBlend(row.id, e.target.value)}
                        />
                      </div>
                    )}
                    <button
                      className="remove"
                      type="button"
                      aria-label={`Remove ingredient ${index + 1}`}
                      onClick={() => removeRow(row.id)}
                    >
                      ×
                    </button>
                  </div>
                  {(rowErrors[index + 1] ?? []).map((message, i) => (
                    <p className="row-error alert" key={i}>{message}</p>
                  ))}
                </div>
              ))}
              {rows.length >= 2 && (
                <span className="hint">
                  Blend amounts are relative weights. They do not need to add up to 100.
                </span>
              )}
            </div>
          )}

          <button className="pill" type="button" onClick={addRow} disabled={rows.length >= MAX_ROWS}>
            + new
          </button>

          <button className="calculate" type="submit" disabled={loading}>
            {loading ? 'Calculating...' : 'Calculate'}
          </button>
        </form>

        <div aria-live="polite">
          {result && (
            <section className="glass results">
              <span className="glint glint-c" aria-hidden="true" />
              <span className="glint glint-d" aria-hidden="true" />

              {/* the big number is only for blends; one ingredient's HLB is its line in the list below */}
              {several && (
                <>
                  <div className="label">Blended HLB</div>
                  <div className="blend-value">
                    {hasBlend ? result.blended_hlb.toFixed(1) : 'Not available'}
                  </div>
                  {hasBlend ? (
                    <p className="note">
                      Every ingredient was found. The blend is weighted by moles, using your blend amounts.
                    </p>
                  ) : (
                    <p className="note alert">{reasonMessage(result.missing, result.missing_blend ?? [], false)}</p>
                  )}
                </>
              )}
              {!several && !hasBlend && (
                <p className="note alert">{reasonMessage(result.missing, result.missing_blend ?? [], true)}</p>
              )}

              <ul className="ingredient-list">
                {result.ingredients.map((item, index) => {
                  const group = groups.find((g) => g.name === item.value)
                  const shown = group && !group.notFound
                  const hidden = hiddenDetails[item.value] === true
                  return (
                    <li key={index}>
                      <div className="ingredient-row">
                        <span className="ingredient-name">{item.value}</span>
                        <span className="ingredient-figures">
                          {item.status === 'resolved' ? (
                            <span className="ingredient-hlb">HLB {item.hlb.toFixed(1)}</span>
                          ) : (
                            <span className="alert">not found</span>
                          )}
                          {several && item.blend != null && (
                            <span className="blend-tag">
                              <span className="blend-label">blend</span> {item.blend}
                            </span>
                          )}
                        </span>
                      </div>

                      {shown && (
                        <div className="details">
                          <button
                            className="details-toggle"
                            type="button"
                            aria-expanded={!hidden}
                            onClick={() => setHiddenDetails({ ...hiddenDetails, [item.value]: !hidden })}
                          >
                            {hidden ? 'Show calculation details' : 'Hide calculation details'}
                          </button>
                          {!hidden && (
                            <>
                              {group.rows.length >= 2 && (
                                <p className="note mixture-note">
                                  This ingredient is a mixture. Each molecule is scored separately and combined into the ingredient HLB shown above.
                                </p>
                              )}
                              <div className="table-wrap">
                                <table>
                                  <thead>
                                    <tr>
                                      <th scope="col">Molecule</th>
                                      <th scope="col">Molecular weight<span>g/mol</span></th>
                                      <th scope="col">Functional groups</th>
                                      <th scope="col">Group weight<span>g/mol</span></th>
                                      <th scope="col">Polar mass<span>%</span></th>
                                      <th scope="col">HLB</th>
                                    </tr>
                                  </thead>
                                  <tbody>
                                    {group.rows.map((row, rowIndex) => (
                                      <tr key={rowIndex}>
                                        <td className="formula">{formulaText(row['Formula:'])}</td>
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
                            </>
                          )}
                        </div>
                      )}
                    </li>
                  )
                })}
              </ul>
            </section>
          )}
        </div>
      </main>
    </div>
  )
}

export default App
