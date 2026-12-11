import { useEffect, useMemo, useState } from 'react'
import {
  Users, ClipboardList, Clock3, CheckCircle2,
  AlertTriangle, UserPlus, RefreshCw
} from 'lucide-react'

const API = '/api'

export default function DistrictAdmin() {
  const [cases, setCases] = useState([])
  const [assignments, setAssignments] = useState([])
  const [selectedCase, setSelectedCase] = useState('')
  const [officer, setOfficer] = useState('')
  const [designation, setDesignation] = useState('Agriculture Extension Officer')
  const [assignedBy, setAssignedBy] = useState('District Administrator Demo')
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const [statusDrafts, setStatusDrafts] = useState({})
  const [reassignTarget, setReassignTarget] = useState(null)
  const [replacementOfficer, setReplacementOfficer] = useState('')
  const [replacementDesignation, setReplacementDesignation] = useState('Agriculture Extension Officer')


  async function loadData() {
    setLoading(true)
    setError('')
    try {
      const [caseResponse, assignmentResponse] = await Promise.all([
        fetch(`${API}/exceptions`),
        fetch(`${API}/district/assignments`)
      ])

      if (!caseResponse.ok || !assignmentResponse.ok) {
        throw new Error('Unable to load district data')
      }

      const caseData = await caseResponse.json()
      const assignmentData = await assignmentResponse.json()

      const caseList = caseData.cases || caseData.exceptions || []
      setCases(caseList)
      setAssignments(assignmentData.assignments || [])

      if (!selectedCase && caseList.length) {
        setSelectedCase(
          caseList[0].case_id ||
          caseList[0].subdivision_key ||
          ''
        )
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  const assignedCases = useMemo(
    () => new Set(assignments.map(item => item.case_id)),
    [assignments]
  )

  async function submitAssignment(event) {
    event.preventDefault()
    if (!selectedCase || !officer.trim() || !assignedBy.trim()) return

    setSaving(true)
    setMessage('')
    setError('')

    try {
      const body = new FormData()
      body.append('case_id', selectedCase)
      body.append('officer_name', officer.trim())
      body.append('designation', designation)
      body.append('village', 'Kaukuntla')
      body.append('mandal', 'Devarkadara')
      body.append('assigned_by', assignedBy.trim())

      const response = await fetch(`${API}/district/assignments`, {
        method: 'POST',
        body
      })

      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Assignment failed')

      setMessage(`Assignment created for ${result.case_id}`)
      setOfficer('')
      await loadData()
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }


  async function updateAssignmentStatus(item) {
    const status = statusDrafts[item.id] || item.assignment_status
    const body = new FormData()
    body.append('status', status)
    body.append('updated_by', assignedBy.trim() || 'District Administrator')

    try {
      setSaving(true)
      setError('')
      setMessage('')
      const response = await fetch(
        `${API}/district/assignments/${item.id}/status`,
        { method: 'PATCH', body }
      )
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Status update failed')
      setMessage(`Assignment #${item.id} updated to ${status}.`)
      await loadData()
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  async function submitReassignment(event, item) {
    event.preventDefault()
    if (!replacementOfficer.trim() || !assignedBy.trim()) return

    const body = new FormData()
    body.append('officer_name', replacementOfficer.trim())
    body.append('designation', replacementDesignation)
    body.append('assigned_by', assignedBy.trim())

    try {
      setSaving(true)
      setError('')
      setMessage('')
      const response = await fetch(
        `${API}/district/assignments/${item.id}/reassign`,
        { method: 'POST', body }
      )
      const result = await response.json()
      if (!response.ok) throw new Error(result.detail || 'Reassignment failed')

      setMessage(`Officer reassigned successfully. New assignment #${result.new_assignment_id}.`)
      setReassignTarget(null)
      setReplacementOfficer('')
      await loadData()
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  const styles = {
    panel: {
      background: 'rgba(255,255,255,0.035)',
      border: '1px solid rgba(148,163,184,0.18)',
      borderRadius: 14,
      padding: 18
    },
    input: {
      width: '100%',
      padding: 11,
      marginTop: 7,
      borderRadius: 8,
      border: '1px solid rgba(148,163,184,0.3)',
      background: '#111827',
      color: 'inherit',
      boxSizing: 'border-box'
    },
    button: {
      padding: '11px 16px',
      borderRadius: 8,
      border: 0,
      background: '#168b68',
      color: 'white',
      cursor: 'pointer',
      fontWeight: 700
    }
  }

  return (
    <div style={{ color: 'inherit' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 16, flexWrap: 'wrap', alignItems: 'center', marginBottom: 22 }}>
        <div>
          <div style={{ color: '#34d399', fontSize: 12, fontWeight: 800, letterSpacing: 1.5 }}>
            DISTRICT OPERATIONS · MAHABUBNAGAR
          </div>
          <h1 style={{ margin: '8px 0' }}>District Administration</h1>
          <p style={{ color: '#94a3b8', margin: 0 }}>
            Officer assignments and village verification monitoring · Kaukuntla pilot
          </p>
        </div>
        <button style={styles.button} onClick={loadData}>
          <RefreshCw size={15} style={{ verticalAlign: 'middle', marginRight: 7 }} />
          Refresh data
        </button>
      </div>

      {error && <div role="alert" style={{ ...styles.panel, borderColor: '#ef4444', marginBottom: 16, color: '#fca5a5' }}>{error}</div>}
      {message && <div role="status" style={{ ...styles.panel, borderColor: '#10b981', marginBottom: 16, color: '#6ee7b7' }}>{message}</div>}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(175px,1fr))', gap: 14, marginBottom: 20 }}>
        {[
          [ClipboardList, cases.length, 'Review cases'],
          [Users, assignments.length, 'Assignments created'],
          [Clock3, cases.filter(item => !assignedCases.has(item.case_id || item.subdivision_key)).length, 'Cases not assigned'],
          [CheckCircle2, 0, 'Field verified']
        ].map(([Icon, value, label]) => (
          <div key={label} style={styles.panel}>
            <Icon size={21} color="#34d399" />
            <div style={{ fontSize: 29, fontWeight: 800, marginTop: 10 }}>{loading ? '—' : value}</div>
            <div style={{ color: '#94a3b8', fontSize: 13 }}>{label}</div>
          </div>
        ))}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(300px,1fr))', gap: 18 }}>
        <section style={styles.panel}>
          <h3 style={{ marginTop: 0 }}><UserPlus size={18} style={{ verticalAlign: 'middle', marginRight: 8 }} />Assign field officer</h3>
          <form onSubmit={submitAssignment}>
            <label>Subdivision case</label>
            <select required value={selectedCase} onChange={e => setSelectedCase(e.target.value)} style={styles.input}>
              <option value="">Select a case</option>
              {cases.map(item => {
                const id = item.case_id || item.subdivision_key
                return id ? <option key={id} value={id}>{id} · Survey {item.parent_survey || item.survey_number || '—'}</option> : null
              })}
            </select>

            <label style={{ display: 'block', marginTop: 15 }}>Officer name</label>
            <input required value={officer} onChange={e => setOfficer(e.target.value)} placeholder="Enter officer name" style={styles.input} />

            <label style={{ display: 'block', marginTop: 15 }}>Designation</label>
            <select value={designation} onChange={e => setDesignation(e.target.value)} style={styles.input}>
              <option>Agriculture Extension Officer</option>
              <option>Agriculture Officer</option>
              <option>Village Agriculture Assistant</option>
              <option>Field Verification Officer</option>
            </select>

            <label style={{ display: 'block', marginTop: 15 }}>Assigned by</label>
            <input required value={assignedBy} onChange={e => setAssignedBy(e.target.value)} style={styles.input} />

            <div style={{ color: '#94a3b8', fontSize: 12, margin: '14px 0' }}>
              Pilot location: Kaukuntla village · Devarkadara Mandal
            </div>

            <button type="submit" disabled={saving || loading || !cases.length} style={{ ...styles.button, width: '100%', opacity: saving ? 0.6 : 1 }}>
              {saving ? 'Creating assignment…' : 'Create officer assignment'}
            </button>
          </form>
        </section>

        <section style={styles.panel}>
          <h3 style={{ marginTop: 0 }}>Assignment register</h3>
          {loading ? <p>Loading assignments…</p> :
            assignments.length === 0 ? (
              <p style={{ color: '#94a3b8' }}>No assignments found.</p>
            ) : (
              <div style={{ display: 'grid', gap: 10 }}>
                {assignments.map(item => (
                  <div key={item.id} style={{ padding: 14, borderRadius: 9, background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(148,163,184,0.15)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 10 }}>
                      <strong>{item.case_id} · #{item.id}</strong>
                      <span style={{ color: item.assignment_status === 'Completed' ? '#6ee7b7' : item.assignment_status === 'Reassigned' || item.assignment_status === 'Cancelled' ? '#94a3b8' : '#fbbf24', fontSize: 12, fontWeight: 700 }}>
                        {item.assignment_status}
                      </span>
                    </div>
                    <div style={{ marginTop: 7 }}>{item.officer_name}</div>
                    <div style={{ color: '#94a3b8', fontSize: 12 }}>{item.designation} · {item.village}, {item.mandal}</div>
                    <div style={{ color: '#64748b', fontSize: 11, marginTop: 6 }}>Assigned by {item.assigned_by}</div>

                    {!['Completed', 'Cancelled', 'Reassigned'].includes(item.assignment_status) && (
                      <div style={{ marginTop: 13, paddingTop: 12, borderTop: '1px solid rgba(148,163,184,0.15)' }}>
                        <label style={{ fontSize: 12, color: '#94a3b8' }}>Assignment status</label>
                        <select
                          value={statusDrafts[item.id] || item.assignment_status}
                          onChange={e => setStatusDrafts(prev => ({ ...prev, [item.id]: e.target.value }))}
                          style={styles.input}
                        >
                          <option>Assigned</option>
                          <option>In Progress</option>
                          <option>Completed</option>
                          <option>Cancelled</option>
                        </select>
                        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 9 }}>
                          <button type="button" disabled={saving} style={styles.button} onClick={() => updateAssignmentStatus(item)}>
                            Save status
                          </button>
                          <button type="button" disabled={saving} style={{ ...styles.button, background: '#2563a8' }} onClick={() => {
                            setReassignTarget(reassignTarget === item.id ? null : item.id)
                            setReplacementOfficer('')
                          }}>
                            Reassign officer
                          </button>
                        </div>

                        {reassignTarget === item.id && (
                          <form onSubmit={e => submitReassignment(e, item)} style={{ marginTop: 12, padding: 12, borderRadius: 8, background: 'rgba(37,99,168,0.12)' }}>
                            <label>Replacement officer</label>
                            <input required value={replacementOfficer} onChange={e => setReplacementOfficer(e.target.value)} placeholder="Enter new officer name" style={styles.input} />
                            <label style={{ display: 'block', marginTop: 10 }}>Designation</label>
                            <select value={replacementDesignation} onChange={e => setReplacementDesignation(e.target.value)} style={styles.input}>
                              <option>Agriculture Extension Officer</option>
                              <option>Agriculture Officer</option>
                              <option>Village Agriculture Assistant</option>
                              <option>Field Verification Officer</option>
                            </select>
                            <button type="submit" disabled={saving} style={{ ...styles.button, width: '100%', marginTop: 12 }}>
                              {saving ? 'Reassigning…' : 'Confirm reassignment'}
                            </button>
                          </form>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )
          }
        </section>
      </div>

      <section style={{ ...styles.panel, marginTop: 18 }}>
        <h3 style={{ marginTop: 0 }}>Village exception monitoring</h3>
        {loading ? <p>Loading cases…</p> : cases.length === 0 ? (
          <p style={{ color: '#94a3b8' }}>No cases returned by the exception register.</p>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
              <thead>
                <tr style={{ color: '#94a3b8', textAlign: 'left' }}>
                  <th style={{ padding: 10 }}>Subdivision</th>
                  <th style={{ padding: 10 }}>Survey</th>
                  <th style={{ padding: 10 }}>Issue</th>
                  <th style={{ padding: 10 }}>Assignment</th>
                </tr>
              </thead>
              <tbody>
                {cases.map((item, index) => {
                  const id = item.case_id || item.subdivision_key
                  const assigned = assignments.filter(a => a.case_id === id)
                  return (
                    <tr key={id || index} style={{ borderTop: '1px solid rgba(148,163,184,0.15)' }}>
                      <td style={{ padding: 10 }}>{id || '—'}</td>
                      <td style={{ padding: 10 }}>{item.parent_survey || item.survey_number || '—'}</td>
                      <td style={{ padding: 10 }}>{item.issue || item.category || 'Review required'}</td>
                      <td style={{ padding: 10, color: assigned.length ? '#6ee7b7' : '#fbbf24' }}>
                        {assigned.length ? assigned[0].officer_name : 'Not assigned'}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
