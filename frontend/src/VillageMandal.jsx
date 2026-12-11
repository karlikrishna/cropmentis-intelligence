import { useEffect, useMemo, useState } from 'react'
import { MapContainer, TileLayer, GeoJSON, ZoomControl } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import {
  MapPin, ClipboardList, CheckCircle2, Clock3,
  Upload, RefreshCw, FileText, ShieldCheck
} from 'lucide-react'

const API = 'https://cropmentis-intelligence.onrender.com/api'
const STATUSES = [
  'Pending Review',
  'Under Verification',
  'Verified',
  'Escalated'
]

const panel = {
  background: 'rgba(255,255,255,0.035)',
  border: '1px solid rgba(148,163,184,0.18)',
  borderRadius: 12,
  padding: 16
}

const field = {
  width: '100%',
  padding: 11,
  marginTop: 7,
  borderRadius: 8,
  border: '1px solid rgba(148,163,184,0.3)',
  background: '#111827',
  color: 'inherit',
  boxSizing: 'border-box'
}

export default function VillageMandal() {
  const [cases, setCases] = useState([])
  const [assignments, setAssignments] = useState([])
  const [selectedId, setSelectedId] = useState('')
  const [details, setDetails] = useState(null)
  const [officer, setOfficer] = useState('')
  const [status, setStatus] = useState('Pending Review')
  const [remarks, setRemarks] = useState('')
  const [evidenceNote, setEvidenceNote] = useState('')
  const [fieldVerified, setFieldVerified] = useState(false)
  const [observedCrop, setObservedCrop] = useState('')
  const [inspectedArea, setInspectedArea] = useState('')
  const [inspectionDate, setInspectionDate] = useState(new Date().toISOString().slice(0, 10))
  const [latitude, setLatitude] = useState('')
  const [longitude, setLongitude] = useState('')
  const [locationAccuracy, setLocationAccuracy] = useState('')
  const [inspectionRemarks, setInspectionRemarks] = useState('')
  const [visitConfirmed, setVisitConfirmed] = useState(false)
  const [capturingGps, setCapturingGps] = useState(false)
  const [savingInspection, setSavingInspection] = useState(false)
  const [file, setFile] = useState(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [geojson, setGeojson] = useState(null)
  const [mapError, setMapError] = useState('')

  async function loadParcelMap() {
    try {
      setMapError('')
      const response = await fetch(`${API}/parcels`)
      if (!response.ok) throw new Error('Unable to load GIS parcels')
      const data = await response.json()
      setGeojson(data)
    } catch (err) {
      setMapError(err.message || 'GIS map could not be loaded')
    }
  }

  function escapePopup(value) {
    return String(value ?? '').replace(/[&<>"']/g, character => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#039;'
    }[character]))
  }

  function parcelStyle(feature) {
    const properties = feature?.properties || {}
    const hasCropRecord =
      (properties.crop_groups || []).length > 0 ||
      (properties.subdivision_records || []).length > 0 ||
      Boolean(properties.candidate_dominant_crop)

    return {
      color: hasCropRecord ? '#F8FAFC' : '#94A3B8',
      weight: 1,
      fillColor: hasCropRecord
        ? (properties.crop_map_color || '#22C55E')
        : '#64748B',
      fillOpacity: hasCropRecord ? 0.72 : 0.42
    }
  }

  function parcelPopup(feature, layer) {
    const properties = feature?.properties || {}
    const cropGroups = properties.crop_groups || []
    const subdivisions = properties.subdivision_records || []

    const cropHtml = cropGroups.length
      ? cropGroups.map(group =>
          `<li>${escapePopup(group.crop || 'Crop not specified')} — ${escapePopup(group.subdivision_count ?? 0)} subdivisions</li>`
        ).join('')
      : '<li>No linked crop record</li>'

    const subdivisionHtml = subdivisions.length
      ? subdivisions.slice(0, 12).map(item =>
          `<li><strong>${escapePopup(item.sub_survey_number || 'Subdivision')}</strong>: ` +
          `${escapePopup(item.recorded_crop || 'Crop not recorded')} · ` +
          `${escapePopup(item.crop_variety || 'Variety not specified')} · ` +
          `${escapePopup(item.season || 'Season not specified')} ${escapePopup(item.financial_year || '')}</li>`
        ).join('')
      : '<li>No subdivision records available</li>'

    layer.bindPopup(`
      <div style="min-width:220px;max-width:300px">
        <strong>Survey number: ${escapePopup(properties.parcel_number || properties.feature_id || 'Not available')}</strong>
        <p>Village: ${escapePopup(properties.village || 'Not available')}</p>
        <p>Mandal: ${escapePopup(properties.mandal || 'Not available')}</p>
        <p>District: ${escapePopup(properties.district || 'Not available')}</p>
        <strong>Linked crop records</strong>
        <ul>${cropHtml}</ul>
        <strong>Subdivision records</strong>
        <ul>${subdivisionHtml}</ul>
        <small>Crop records are linked to the available parent survey geometry. This popup does not independently confirm subdivision boundaries or field conditions.</small>
      </div>
    `)
  }

  const activeAssignments = useMemo(
    () => assignments.filter(item =>
      ['Assigned', 'In Progress'].includes(item.assignment_status)
    ),
    [assignments]
  )

  const assignedCases = useMemo(() => {
    return activeAssignments.map(assignment => ({
      ...assignment,
      caseData: cases.find(item => item.case_id === assignment.case_id)
    })).filter(item => item.caseData)
  }, [activeAssignments, cases])

  const selected = assignedCases.find(
    item => item.case_id === selectedId
  )

  const caseUrl = id =>
    `${API}/exceptions/${encodeURIComponent(id)}`

  async function loadData() {
    setLoading(true)
    setError('')

    try {
      const [caseResponse, assignmentResponse] = await Promise.all([
        fetch(`${API}/exceptions`),
        fetch(`${API}/district/assignments`)
      ])

      if (!caseResponse.ok || !assignmentResponse.ok) {
        throw new Error('Unable to load assigned field cases')
      }

      const caseData = await caseResponse.json()
      const assignmentData = await assignmentResponse.json()

      setCases(caseData.cases || [])
      setAssignments(assignmentData.assignments || [])

      const valid = (assignmentData.assignments || []).filter(item =>
        ['Assigned', 'In Progress'].includes(item.assignment_status)
      )

      setSelectedId(current =>
        valid.some(item => item.case_id === current)
          ? current
          : valid[0]?.case_id || ''
      )
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  async function loadDetails(caseId) {
    if (!caseId) {
      setDetails(null)
      return
    }

    try {
      const response = await fetch(`${caseUrl(caseId)}/details`)
      if (!response.ok) throw new Error('Unable to load case details')

      const result = await response.json()
      setDetails(result)

      const update = result.update
      setStatus(update?.status || 'Pending Review')
      setOfficer(update?.officer_name || selected?.officer_name || '')
      setRemarks(update?.officer_remarks || '')
      setEvidenceNote(update?.evidence_note || '')
      setFieldVerified(Boolean(update?.field_verified))
    } catch (err) {
      setError(err.message)
    }
  }

  useEffect(() => {
    loadData()
    loadParcelMap()
  }, [])

  useEffect(() => {
    if (selectedId) loadDetails(selectedId)
    else setDetails(null)
  }, [selectedId])

  async function saveVerification(event) {
    event.preventDefault()
    setError('')
    setMessage('')

    if (!selectedId || !officer.trim()) {
      setError('Officer name is required.')
      return
    }

    if (fieldVerified && status !== 'Verified') {
      setError('Select Verified before marking field verification complete.')
      return
    }

    const form = new FormData()
    form.append('status', status)
    form.append('officer_name', officer.trim())
    form.append('officer_remarks', remarks)
    form.append('evidence_note', evidenceNote)
    form.append('field_verified', String(fieldVerified))

    setSaving(true)
    try {
      const response = await fetch(`${caseUrl(selectedId)}/update`, {
        method: 'PUT',
        body: form
      })
      const result = await response.json()

      if (!response.ok) {
        throw new Error(result.detail || 'Verification update failed')
      }

      setMessage('Field verification update saved successfully.')
      await loadDetails(selectedId)
      await loadData()
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  function captureGPS() {
    setError('')
    setMessage('')

    if (!navigator.geolocation) {
      setError('GPS location is not supported by this browser.')
      return
    }

    setCapturingGps(true)

    navigator.geolocation.getCurrentPosition(
      position => {
        setLatitude(String(position.coords.latitude))
        setLongitude(String(position.coords.longitude))
        setLocationAccuracy(String(position.coords.accuracy))
        setCapturingGps(false)
        setMessage('GPS location captured successfully.')
      },
      err => {
        setCapturingGps(false)
        setError(`GPS capture failed: ${err.message}`)
      },
      { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 }
    )
  }

  async function saveInspection(event) {
    event.preventDefault()
    setError('')
    setMessage('')

    if (!selectedId || !officer.trim() || !observedCrop.trim()) {
      setError('Select a case and enter the officer name and observed crop.')
      return
    }

    if (inspectedArea === '' || Number(inspectedArea) < 0) {
      setError('Enter a valid inspected area in guntas.')
      return
    }

    if (!latitude || !longitude) {
      setError('Capture GPS location before submitting the inspection.')
      return
    }

    if (!visitConfirmed) {
      setError('Please confirm that the physical field visit was completed.')
      return
    }

    const form = new FormData()
    form.append('officer_name', officer.trim())
    form.append('observed_crop', observedCrop.trim())
    form.append('inspected_area_guntas', inspectedArea)
    form.append('inspection_date', inspectionDate)
    form.append('latitude', latitude)
    form.append('longitude', longitude)
    form.append('location_accuracy_m', locationAccuracy)
    form.append('remarks', inspectionRemarks)
    form.append('field_visit_confirmed', 'true')

    setSavingInspection(true)

    try {
      const response = await fetch(`${caseUrl(selectedId)}/inspection`, {
        method: 'POST',
        body: form
      })

      const result = await response.json()

      if (!response.ok) {
        throw new Error(result.detail || 'Inspection submission failed')
      }

      setMessage('Field inspection recorded successfully.')
      setObservedCrop('')
      setInspectedArea('')
      setInspectionRemarks('')
      setVisitConfirmed(false)

      await loadDetails(selectedId)
    } catch (err) {
      setError(err.message)
    } finally {
      setSavingInspection(false)
    }
  }

  async function uploadEvidence(event) {
    event.preventDefault()
    setError('')
    setMessage('')

    if (!file || !selectedId) {
      setError('Select a PDF, JPG or PNG file first.')
      return
    }

    const form = new FormData()
    form.append('file', file)
    form.append('uploaded_by', officer.trim() || 'Field Officer')

    setUploading(true)
    try {
      const response = await fetch(`${caseUrl(selectedId)}/evidence`, {
        method: 'POST',
        body: form
      })
      const result = await response.json()

      if (!response.ok) {
        throw new Error(result.detail || 'Evidence upload failed')
      }

      setMessage(`Evidence uploaded: ${result.filename}`)
      setFile(null)
      event.target.reset()
      await loadDetails(selectedId)
    } catch (err) {
      setError(err.message)
    } finally {
      setUploading(false)
    }
  }

  const verifiedCount = assignedCases.filter(
    item => item.caseData?.field_verified
  ).length

  if (loading) {
    return <div style={panel}>Loading village assignments...</div>
  }

  return (
    <section style={{ padding: 4 }}>
      <div style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: 12
      }}>
        <div>
          <div style={{ color: '#4ade80', fontSize: 11, fontWeight: 800 }}>
            FIELD OPERATIONS · MAHABUBNAGAR
          </div>
          <h2 style={{ margin: '8px 0' }}>Village / Mandal Dashboard</h2>
          <p style={{ color: '#94a3b8', margin: 0 }}>
            Kaukuntla village · Devarkadara Mandal
          </p>
        </div>
        <button onClick={loadData} style={{ ...field, width: 'auto', cursor: 'pointer' }}>
          <RefreshCw size={14} /> Refresh data
        </button>
      </div>

      {error && <div style={{ ...panel, color: '#fca5a5', marginTop: 15 }}>{error}</div>}
      {message && <div style={{ ...panel, color: '#4ade80', marginTop: 15 }}>{message}</div>}

      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit,minmax(145px,1fr))',
        gap: 12,
        marginTop: 20
      }}>
        {[
          [ClipboardList, 'Assigned cases', assignedCases.length],
          [Clock3, 'In progress', assignedCases.filter(x => x.assignment_status === 'In Progress').length],
          [CheckCircle2, 'Field verified', verifiedCount],
          [MapPin, 'Pilot village', 'Kaukuntla']
        ].map(([Icon, label, value]) => (
          <div key={label} style={panel}>
            <Icon size={19} color="#4ade80" />
            <h2 style={{ margin: '10px 0 3px' }}>{value}</h2>
            <small style={{ color: '#94a3b8' }}>{label}</small>
          </div>
        ))}
      </div>

      <div style={{ ...panel, marginTop: 18 }}>
        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: 10
        }}>
          <div>
            <h3 style={{ margin: '0 0 5px' }}>Kaukuntla GIS parcel map</h3>
            <p style={{ color: '#94a3b8', fontSize: 12, margin: 0 }}>
              Satellite imagery with linked government crop records
            </p>
          </div>
          <button
            type="button"
            onClick={loadParcelMap}
            style={{ ...field, width: 'auto', cursor: 'pointer' }}
          >
            <RefreshCw size={14} /> Refresh map
          </button>
        </div>

        {mapError && (
          <p style={{ color: '#fca5a5', marginTop: 12 }}>{mapError}</p>
        )}

        <div style={{
          height: 440,
          marginTop: 14,
          borderRadius: 10,
          overflow: 'hidden',
          border: '1px solid rgba(148,163,184,0.25)'
        }}>
          <MapContainer
            center={[16.514, 77.851]}
            zoom={14}
            scrollWheelZoom={true}
            zoomControl={false}
            style={{ height: '100%', width: '100%', background: '#111827' }}
          >
            <ZoomControl position="topright" />
            <TileLayer
              attribution="Tiles &copy; Esri"
              url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
            />
            {geojson && (
              <GeoJSON
                key={geojson.features?.length || 'parcel-map'}
                data={geojson}
                style={parcelStyle}
                onEachFeature={parcelPopup}
              />
            )}
          </MapContainer>
        </div>

        <div style={{
          display: 'flex',
          flexWrap: 'wrap',
          gap: 18,
          marginTop: 13,
          fontSize: 12,
          color: '#cbd5e1'
        }}>
          <span><span style={{ color: '#22C55E' }}>●</span> Linked crop record</span>
          <span><span style={{ color: '#94A3B8' }}>●</span> No linked crop record</span>
          <span>
            GIS features: {geojson?.features?.length ?? 'Loading...'}
          </span>
        </div>
        <p style={{ color: '#94a3b8', fontSize: 11, marginBottom: 0 }}>
          Note: the map displays the features returned by the parcels API.
          Crop records are linked to parent survey geometry; subdivision-level
          GIS boundaries and field verification are not implied.
        </p>
      </div>

      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit,minmax(280px,1fr))',
        gap: 16,
        marginTop: 18
      }}>
        <div style={panel}>
          <h3>My assigned cases</h3>
          {assignedCases.length === 0 ? (
            <p style={{ color: '#94a3b8' }}>
              No active cases assigned to this village dashboard.
            </p>
          ) : assignedCases.map(item => (
            <button
              key={item.id}
              onClick={() => setSelectedId(item.case_id)}
              style={{
                ...field,
                textAlign: 'left',
                color: '#FFFFFF',
                cursor: 'pointer',
                borderColor: selectedId === item.case_id ? '#4ade80' : 'rgba(148,163,184,0.3)'
              }}
            >
              <strong>{item.case_id}</strong>
              <div style={{ marginTop: 5, fontSize: 12 }}>
                {item.officer_name} · {item.assignment_status}
              </div>
              <div style={{ color: '#94a3b8', fontSize: 11, marginTop: 4 }}>
                {item.caseData?.issue}
              </div>
            </button>
          ))}
        </div>

        <div style={panel}>
          <h3>Government record comparison</h3>
          {!selected ? (
            <p style={{ color: '#94a3b8' }}>Select an assigned case to inspect its records.</p>
          ) : (
            <>
              <p><strong>Survey:</strong> {selected.caseData.parent_survey}</p>
              <p><strong>Subdivision:</strong> {selected.caseData.subdivision}</p>
              <p><strong>Season:</strong> {selected.caseData.season} {selected.caseData.financial_year}</p>
              <p><strong>Review issue:</strong> {selected.caseData.issue}</p>
              <p><strong>Recorded land:</strong> {selected.caseData.land_extent_guntas} guntas</p>
              <p><strong>Crop-sown diagnostic:</strong> {selected.caseData.crop_sown_guntas_diagnostic} guntas</p>
              <div style={{ marginTop: 12 }}>
                <strong>Source crop entries</strong>
                {(selected.caseData.source_rows || []).map((row, index) => (
                  <div key={row.source_row_id || index} style={{
                    borderTop: '1px solid rgba(148,163,184,0.15)',
                    padding: '9px 0',
                    fontSize: 13
                  }}>
                    {row.crop || 'No crop name'} · {row.no_crop || 'Crop entry'}
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      </div>

      {selected && (
        <>
          <form onSubmit={saveVerification} style={{ ...panel, marginTop: 16 }}>
            <h3><ShieldCheck size={17} /> Field verification form</h3>

            <label>
              Assigned officer
              <input style={field} value={officer} onChange={e => setOfficer(e.target.value)} required />
            </label>

            <label style={{ display: 'block', marginTop: 13 }}>
              Verification status
              <select
                style={field}
                value={status}
                onChange={e => {
                  setStatus(e.target.value)
                  if (e.target.value !== 'Verified') setFieldVerified(false)
                }}
              >
                {STATUSES.map(value => <option key={value}>{value}</option>)}
              </select>
            </label>

            <label style={{ display: 'block', marginTop: 13 }}>
              Field observations / actual crop and area
              <textarea
                style={{ ...field, minHeight: 95 }}
                value={remarks}
                onChange={e => setRemarks(e.target.value)}
                placeholder="Record what was observed during the field visit. Include crop and measured area where available."
              />
            </label>

            <label style={{ display: 'block', marginTop: 13 }}>
              Evidence notes
              <textarea
                style={{ ...field, minHeight: 65 }}
                value={evidenceNote}
                onChange={e => setEvidenceNote(e.target.value)}
                placeholder="Describe photographs or supporting documents."
              />
            </label>

            <label style={{ display: 'flex', gap: 9, alignItems: 'center', marginTop: 14 }}>
              <input
                type="checkbox"
                checked={fieldVerified}
                disabled={status !== 'Verified'}
                onChange={e => setFieldVerified(e.target.checked)}
              />
              Field verification physically completed
            </label>

            <button disabled={saving} style={{
              ...field,
              background: '#166534',
              border: 0,
              fontWeight: 700,
              cursor: 'pointer',
              marginTop: 15
            }}>
              {saving ? 'Saving...' : 'Submit field verification'}
            </button>
          </form>

          <form onSubmit={uploadEvidence} style={{ ...panel, marginTop: 16 }}>
            <h3><Upload size={17} /> Field evidence upload</h3>
            <p style={{ color: '#94a3b8', fontSize: 12 }}>
              PDF, JPG or PNG · Maximum 10 MB
            </p>
            <input
              type="file"
              accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
              onChange={e => setFile(e.target.files?.[0] || null)}
              style={field}
            />
            <button disabled={uploading || !file} style={{
              ...field,
              background: '#1d4ed8',
              border: 0,
              fontWeight: 700,
              cursor: 'pointer'
            }}>
              {uploading ? 'Uploading...' : 'Upload evidence'}
            </button>
          </form>

          <div style={{ ...panel, marginTop: 16 }}>
            <h3>Evidence and audit history</h3>
            {details?.evidence?.length ? details.evidence.map(item => (
              <div key={item.id} style={{
                padding: 10,
                borderBottom: '1px solid rgba(148,163,184,0.15)'
              }}>
                <FileText size={15} /> {item.filename}
                <a
                  href={`${caseUrl(selectedId)}/evidence/${item.id}/download`}
                  target="_blank"
                  rel="noreferrer"
                  style={{ marginLeft: 12 }}
                >
                  Download
                </a>
              </div>
            )) : <p style={{ color: '#94a3b8' }}>No evidence uploaded yet.</p>}

            <h4>Audit history</h4>
            {details?.audit_history?.length ? details.audit_history.map(item => (
              <div key={item.id} style={{
                padding: 9,
                borderTop: '1px solid rgba(148,163,184,0.15)'
              }}>
                <strong>{item.action}</strong>
                <p style={{ fontSize: 12 }}>{item.details}</p>
                <small style={{ color: '#94a3b8' }}>
                  {item.updated_by} · {item.created_at}
                </small>
              </div>
            )) : <p style={{ color: '#94a3b8' }}>No audit history available.</p>}
          </div>
        </>
      )}

      <p style={{ color: '#94a3b8', fontSize: 11, marginTop: 16 }}>
        Government source records are preserved. Assignment progress alone does not establish field verification. Only recorded officer observations and evidence support verification.
      </p>
    </section>
  )
}
