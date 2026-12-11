
import { useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle, Search, ClipboardList, Clock3,
  ChevronRight, FileText, ShieldCheck, Upload,
  Download, Save, RefreshCw
} from 'lucide-react'

const API = 'https://cropmentis-intelligence.onrender.com/api'

const STATUSES = [
  'Pending Review',
  'Under Verification',
  'Verified',
  'Escalated'
]

const panelStyle = {
  background: 'rgba(255,255,255,0.035)',
  border: '1px solid rgba(148,163,184,0.18)',
  borderRadius: '12px',
  padding: '16px',
  marginTop: '16px'
}

const fieldStyle = {
  width: '100%',
  padding: '11px',
  marginTop: '7px',
  borderRadius: '8px',
  border: '1px solid rgba(148,163,184,0.3)',
  background: '#111827',
  color: 'inherit',
  boxSizing: 'border-box'
}

export default function ExceptionCentre() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [selectedId, setSelectedId] = useState(null)
  const [details, setDetails] = useState(null)
  const [detailsLoading, setDetailsLoading] = useState(false)

  const [officerName, setOfficerName] = useState('')
  const [status, setStatus] = useState('Pending Review')
  const [remarks, setRemarks] = useState('')
  const [evidenceNote, setEvidenceNote] = useState('')
  const [fieldVerified, setFieldVerified] = useState(false)

  const [selectedFile, setSelectedFile] = useState(null)
  const [saving, setSaving] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [message, setMessage] = useState('')
  const [actionError, setActionError] = useState('')

  const selected = data?.cases?.find(
    item => item.case_id === selectedId
  )

  const cases = data?.cases ?? []

  const caseUrl = id =>
    `${API}/exceptions/${encodeURIComponent(id)}`

  async function loadCases() {
    setLoading(true)
    setError('')

    try {
      const response = await fetch(`${API}/exceptions`)
      if (!response.ok) throw new Error(`API error ${response.status}`)

      const result = await response.json()
      setData(result)

      setSelectedId(current =>
        result.cases?.some(item => item.case_id === current)
          ? current
          : result.cases?.[0]?.case_id ?? null
      )
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function loadDetails(caseId) {
    if (!caseId) return

    setDetailsLoading(true)
    setActionError('')

    try {
      const response = await fetch(`${caseUrl(caseId)}/details`)
      if (!response.ok) throw new Error(`Details API error ${response.status}`)

      const result = await response.json()
      setDetails(result)

      const update = result.update

      setStatus(update?.status || 'Pending Review')
      setOfficerName(update?.officer_name || '')
      setRemarks(update?.officer_remarks || '')
      setEvidenceNote(update?.evidence_note || '')
      setFieldVerified(Boolean(update?.field_verified))
    } catch (err) {
      setActionError(err.message)
      setDetails(null)
    } finally {
      setDetailsLoading(false)
    }
  }

  useEffect(() => {
    loadCases()
  }, [])

  useEffect(() => {
    if (selectedId) loadDetails(selectedId)
  }, [selectedId])

  const filtered = useMemo(() => {
    const term = search.trim().toLowerCase()
    if (!term) return cases

    return cases.filter(item =>
      [
        item.parent_survey,
        item.subdivision,
        item.issue,
        item.status,
        ...(item.source_rows || []).map(row => row.crop)
      ].join(' ').toLowerCase().includes(term)
    )
  }, [cases, search])

  const totalExcess = cases.reduce(
    (sum, item) => sum + Number(item.excess_guntas_diagnostic || 0),
    0
  )

  const currentStatus = details?.update?.status || selected?.status || 'Pending Review'

  async function saveUpdate(event) {
    event.preventDefault()
    setMessage('')
    setActionError('')

    if (!selectedId) return

    if (!officerName.trim()) {
      setActionError('Please enter the officer name.')
      return
    }

    if (fieldVerified && status !== 'Verified') {
      setActionError('Field verification can only be marked when status is Verified.')
      return
    }

    setSaving(true)

    try {
      const form = new FormData()
      form.append('status', status)
      form.append('officer_name', officerName)
      form.append('officer_remarks', remarks)
      form.append('evidence_note', evidenceNote)
      form.append('field_verified', String(fieldVerified))

      const response = await fetch(`${caseUrl(selectedId)}/update`, {
        method: 'PUT',
        body: form
      })

      const result = await response.json()
      if (!response.ok) {
        throw new Error(result.detail || `Save failed: ${response.status}`)
      }

      setMessage('Officer update saved successfully.')
      await loadDetails(selectedId)
      await loadCases()
    } catch (err) {
      setActionError(err.message)
    } finally {
      setSaving(false)
    }
  }

  async function uploadEvidence(event) {
    event.preventDefault()
    setMessage('')
    setActionError('')

    if (!selectedFile || !selectedId) {
      setActionError('Please select a PDF, JPG or PNG file.')
      return
    }

    const form = new FormData()
    form.append('file', selectedFile)
    form.append('uploaded_by', officerName.trim() || 'Cropmentis Officer')

    setUploading(true)

    try {
      const response = await fetch(`${caseUrl(selectedId)}/evidence`, {
        method: 'POST',
        body: form
      })

      const result = await response.json()
      if (!response.ok) {
        throw new Error(result.detail || `Upload failed: ${response.status}`)
      }

      setMessage(`Evidence uploaded: ${result.filename}`)
      setSelectedFile(null)
      event.target.reset()
      await loadDetails(selectedId)
    } catch (err) {
      setActionError(err.message)
    } finally {
      setUploading(false)
    }
  }

  return (
    <section className="exception-centre">
      <div className="exception-intro">
        <div>
          <div className="eyebrow">
            <ShieldCheck size={14} /> DATA QUALITY & ACCOUNTABILITY
          </div>
          <h2>Exception Management</h2>
          <p>
            Subdivision-level crop record conflicts and area discrepancies requiring review.
          </p>
        </div>
        <div className="exception-source-tag">
          <FileText size={14} /> CORRECTED AUDIT REGISTER
        </div>
      </div>

      {error && <div className="exception-error">Unable to load exceptions: {error}</div>}

      <div className="exception-stats">
        <div className="exception-stat">
          <span>Review cases</span>
          <strong>{loading ? '—' : cases.length}</strong>
          <small>Unique subdivisions flagged</small>
        </div>
        <div className="exception-stat">
          <span>Source rows</span>
          <strong>{loading ? '—' : data?.source_row_count ?? 0}</strong>
          <small>Original records retained</small>
        </div>
        <div className="exception-stat">
          <span>Pending review</span>
          <strong>
            {loading ? '—' : cases.filter(c =>
              (c.status || 'Pending Review') === 'Pending Review'
            ).length}
          </strong>
          <small>Not field verified</small>
        </div>
        <div className="exception-stat">
          <span>Diagnostic excess</span>
          <strong>{loading ? '—' : `${totalExcess.toLocaleString('en-IN')} guntas`}</strong>
          <small>Not a confirmed land error</small>
        </div>
      </div>

      <div className="exception-workspace">
        <div className="exception-list-panel">
          <div className="exception-list-heading">
            <div>
              <h3>Exception register</h3>
              <p>{filtered.length} cases · Kaukuntla pilot</p>
            </div>
            <div className="exception-search">
              <Search size={16} />
              <input
                value={search}
                onChange={event => setSearch(event.target.value)}
                placeholder="Search survey, crop or issue..."
              />
            </div>
          </div>

          {loading ? (
            <p className="exception-empty">Loading exception register...</p>
          ) : (
            <div className="exception-table-wrap">
              <table className="exception-table">
                <thead>
                  <tr>
                    <th>Subdivision</th>
                    <th>Issue</th>
                    <th>Area diagnostic</th>
                    <th>Status</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map(item => {
                    const savedStatus =
                      item.case_id === selectedId
                        ? currentStatus
                        : item.status || 'Pending Review'

                    return (
                      <tr
                        key={item.case_id}
                        className={selectedId === item.case_id ? 'selected-exception' : ''}
                        onClick={() => setSelectedId(item.case_id)}
                      >
                        <td>
                          <strong>{item.subdivision}</strong>
                          <small>Parent survey {item.parent_survey}</small>
                        </td>
                        <td>
                          <span className="exception-issue">{item.issue}</span>
                          <small>{item.source_row_count} source rows</small>
                        </td>
                        <td>
                          <strong>{item.land_extent_guntas} g</strong>
                          <small>{item.crop_sown_guntas_diagnostic} g diagnostic</small>
                        </td>
                        <td>
                          <span className="pending-pill">
                            <Clock3 size={12} /> {savedStatus}
                          </span>
                        </td>
                        <td><ChevronRight size={16} /></td>
                      </tr>
                    )
                  })}
                  {filtered.length === 0 && (
                    <tr>
                      <td colSpan="5" className="exception-empty">
                        No matching cases.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <aside className="exception-detail">
          {selected ? (
            <>
              <div className="detail-kicker">
                <ClipboardList size={15} /> CASE DETAILS
              </div>
              <h3>{selected.subdivision}</h3>
              <p className="detail-parent">
                Parent survey {selected.parent_survey} · {selected.season} {selected.financial_year}
              </p>

              <div className="detail-status">
                <Clock3 size={14} /> {currentStatus}
              </div>

              <div className="detail-area-grid">
                <div>
                  <small>Land extent</small>
                  <strong>{selected.land_extent_guntas} guntas</strong>
                </div>
                <div>
                  <small>Crop-sown diagnostic</small>
                  <strong>{selected.crop_sown_guntas_diagnostic} guntas</strong>
                </div>
              </div>

              <div className="detail-warning">
                <AlertTriangle size={17} />
                <span>
                  Diagnostic difference: {selected.excess_guntas_diagnostic} guntas.
                  This is a review flag, not a confirmed error.
                </span>
              </div>

              <h4>Original government source rows</h4>
              <div className="source-row-list">
                {selected.source_rows.map(row => (
                  <div className="source-row" key={row.source_row_id}>
                    <div>
                      <b>Row #{row.source_row_id}</b>
                      <span>{row.crop || 'No crop name'}</span>
                    </div>
                    <small>
                      {row.no_crop && row.no_crop !== '-' ? row.no_crop : 'Crop entry'}
                    </small>
                  </div>
                ))}
              </div>

              <div className="verification-note">
                <ShieldCheck size={16} />
                <span>
                  Field verification: {details?.update?.field_verified ? 'Marked verified' : 'Not completed'}
                </span>
              </div>

              <form onSubmit={saveUpdate} style={panelStyle}>
                <h4>Officer verification update</h4>

                <label>
                  Officer name
                  <input
                    style={fieldStyle}
                    value={officerName}
                    onChange={e => setOfficerName(e.target.value)}
                    placeholder="Enter officer name"
                    required
                  />
                </label>

                <label style={{ display: 'block', marginTop: '14px' }}>
                  Case status
                  <select
                    style={fieldStyle}
                    value={status}
                    onChange={e => {
                      setStatus(e.target.value)
                      if (e.target.value !== 'Verified') setFieldVerified(false)
                    }}
                  >
                    {STATUSES.map(value => (
                      <option key={value} value={value}>{value}</option>
                    ))}
                  </select>
                </label>

                <label style={{ display: 'block', marginTop: '14px' }}>
                  Officer remarks
                  <textarea
                    style={{ ...fieldStyle, minHeight: '95px', resize: 'vertical' }}
                    value={remarks}
                    onChange={e => setRemarks(e.target.value)}
                    placeholder="Enter observations or action taken..."
                  />
                </label>

                <label style={{ display: 'block', marginTop: '14px' }}>
                  Evidence notes
                  <textarea
                    style={{ ...fieldStyle, minHeight: '70px', resize: 'vertical' }}
                    value={evidenceNote}
                    onChange={e => setEvidenceNote(e.target.value)}
                    placeholder="Describe supporting documents or evidence..."
                  />
                </label>

                <label style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '9px',
                  marginTop: '15px'
                }}>
                  <input
                    type="checkbox"
                    checked={fieldVerified}
                    disabled={status !== 'Verified'}
                    onChange={e => setFieldVerified(e.target.checked)}
                  />
                  Field verification completed
                </label>

                <button
                  type="submit"
                  disabled={saving || detailsLoading}
                  style={{
                    ...fieldStyle,
                    cursor: 'pointer',
                    background: '#166534',
                    border: 'none',
                    fontWeight: 700
                  }}
                >
                  <Save size={15} style={{ verticalAlign: 'middle', marginRight: '7px' }} />
                  {saving ? 'Saving...' : 'Save officer update'}
                </button>
              </form>

              <form onSubmit={uploadEvidence} style={panelStyle}>
                <h4><Upload size={16} style={{ verticalAlign: 'middle' }} /> Upload case evidence</h4>
                <p style={{ fontSize: '12px', opacity: 0.75 }}>
                  PDF, JPG or PNG · Maximum 10 MB
                </p>

                <input
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
                  onChange={e => setSelectedFile(e.target.files?.[0] || null)}
                  style={{ ...fieldStyle, padding: '9px' }}
                />

                <button
                  type="submit"
                  disabled={uploading || !selectedFile}
                  style={{
                    ...fieldStyle,
                    cursor: 'pointer',
                    background: '#1D4ED8',
                    border: 'none',
                    fontWeight: 700
                  }}
                >
                  <Upload size={15} style={{ verticalAlign: 'middle', marginRight: '7px' }} />
                  {uploading ? 'Uploading...' : 'Upload evidence'}
                </button>
              </form>

              <div style={panelStyle}>
                <h4>Uploaded evidence</h4>
                {detailsLoading ? (
                  <p>Loading evidence...</p>
                ) : details?.evidence?.length ? (
                  details.evidence.map(item => (
                    <div
                      key={item.id}
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        gap: '10px',
                        padding: '10px 0',
                        borderBottom: '1px solid rgba(148,163,184,0.15)'
                      }}
                    >
                      <div style={{ minWidth: 0 }}>
                        <div style={{ overflowWrap: 'anywhere', fontSize: '13px' }}>
                          <FileText size={14} style={{ verticalAlign: 'middle', marginRight: '6px' }} />
                          {item.filename}
                        </div>
                        <small>{item.uploaded_by || 'Officer'} · {item.uploaded_at || ''}</small>
                      </div>
                      <a
                        href={`${caseUrl(selectedId)}/evidence/${item.id}/download`}
                        target="_blank"
                        rel="noreferrer"
                        title="Download evidence"
                      >
                        <Download size={17} />
                      </a>
                    </div>
                  ))
                ) : (
                  <p className="exception-empty">No evidence uploaded for this case.</p>
                )}
              </div>

              <div style={panelStyle}>
                <div style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center'
                }}>
                  <h4>Case audit history</h4>
                  <button
                    type="button"
                    onClick={() => loadDetails(selectedId)}
                    title="Refresh case details"
                    style={{
                      background: 'transparent',
                      border: 'none',
                      color: 'inherit',
                      cursor: 'pointer'
                    }}
                  >
                    <RefreshCw size={16} />
                  </button>
                </div>

                {details?.audit_history?.length ? (
                  details.audit_history.map(item => (
                    <div
                      key={item.id}
                      style={{
                        padding: '10px 0',
                        borderBottom: '1px solid rgba(148,163,184,0.15)'
                      }}
                    >
                      <strong>{item.action}</strong>
                      <p style={{ fontSize: '12px', margin: '5px 0' }}>
                        {item.details}
                      </p>
                      <small>
                        {item.updated_by || 'System'} · {item.created_at}
                      </small>
                    </div>
                  ))
                ) : (
                  <p className="exception-empty">No audit history available yet.</p>
                )}
              </div>

              {message && (
                <div style={{ ...panelStyle, color: '#4ade80' }}>
                  <ShieldCheck size={16} style={{ verticalAlign: 'middle', marginRight: '7px' }} />
                  {message}
                </div>
              )}

              {actionError && (
                <div className="exception-error" style={{ marginTop: '12px' }}>
                  {actionError}
                </div>
              )}

              <p className="detail-disclaimer">
                Original government records are preserved. A case is not independently
                field-verified merely because an officer update or document is uploaded.
              </p>
            </>
          ) : (
            <div className="exception-empty">
              Select an exception to inspect its source records.
            </div>
          )}
        </aside>
      </div>

      <div className="exception-footnote">
        {data?.notice || 'Automated review flags only. No case is treated as field verified.'}
      </div>
    </section>
  )
}
