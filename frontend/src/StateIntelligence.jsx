import { useEffect, useState } from 'react'
import { MapContainer, TileLayer, GeoJSON, ZoomControl } from 'react-leaflet'

const API = 'https://cropmentis-intelligence.onrender.com/api'

export default function StateIntelligence() {
  const [overview, setOverview] = useState({})
  const [verification, setVerification] = useState({})
  const [cases, setCases] = useState([])
  const [assignments, setAssignments] = useState([])
  const [details, setDetails] = useState([])
  const [geojson, setGeojson] = useState(null)
  const [selectedCrop, setSelectedCrop] = useState('All crops')
  const [selectedSeason, setSelectedSeason] = useState('All seasons')
  const [selectedYear, setSelectedYear] = useState('All years')
  const [selectedParcel, setSelectedParcel] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  async function refresh() {
    setLoading(true)
    setError('')
    try {
      const endpoints = ['overview', 'verification', 'exceptions', 'district/assignments']
      const responses = await Promise.all(endpoints.map(x => fetch(`${API}/${x}`)))
      if (responses.some(x => !x.ok)) throw new Error('Dashboard API request failed')

      const [o, v, c, a] = await Promise.all(responses.map(x => x.json()))
      setOverview(o)
      setVerification(v)
      setCases(c.cases || [])
      setAssignments(a.assignments || [])

      const records = await Promise.all((c.cases || []).map(async item => {
        const response = await fetch(
          `${API}/exceptions/${encodeURIComponent(item.case_id)}/details`
        )
        return response.ok ? response.json() : null
      }))
      setDetails(records.filter(Boolean))

      // Reuse the same cadastral parcel API as the existing GIS dashboard.
      try {
        const mapResponse = await fetch(`${API}/parcels`)
        if (mapResponse.ok) {
          setGeojson(await mapResponse.json())
        }
      } catch (mapError) {
        console.warn('Pilot map could not be loaded:', mapError)
      }
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { refresh() }, [])

  const active = assignments.filter(x =>
    ['Assigned', 'In Progress'].includes(x.assignment_status)
  )
  const verified = cases.filter(x => x.field_verified).length
  const evidence = details.flatMap(x =>
    (x.evidence || []).map(item => ({ ...item, caseId: x.case_id }))
  )
  const audit = details.flatMap(x =>
    (x.audit_history || []).map(item => ({ ...item, caseId: x.case_id }))
  ).sort((a, b) => new Date(b.created_at) - new Date(a.created_at))

  const allFeatures = geojson?.features || []

  const allSubdivisionRows = allFeatures.flatMap(feature =>
    (feature.properties?.subdivision_records || []).map(row => ({
      ...row,
      parentSurvey: feature.properties?.parcel_number,
      featureId: feature.properties?.feature_id
    }))
  )

  const cropOptions = [...new Set(
    allSubdivisionRows.map(row => row.recorded_crop).filter(Boolean)
  )].sort()

  const seasonOptions = [...new Set(
    allSubdivisionRows.map(row => row.season).filter(Boolean)
  )].sort()

  const yearOptions = [...new Set(
    allSubdivisionRows.map(row => String(row.financial_year)).filter(Boolean)
  )].sort()

  const filteredFeatures = allFeatures.filter(feature => {
    const rows = feature.properties?.subdivision_records || []

    return rows.some(row => {
      const cropMatch = selectedCrop === 'All crops' ||
        row.recorded_crop === selectedCrop
      const seasonMatch = selectedSeason === 'All seasons' ||
        row.season === selectedSeason
      const yearMatch = selectedYear === 'All years' ||
        String(row.financial_year) === selectedYear

      return cropMatch && seasonMatch && yearMatch
    })
  })

  const selectedRows = selectedParcel
    ? (selectedParcel.subdivision_records || []).filter(row =>
        (selectedCrop === 'All crops' || row.recorded_crop === selectedCrop) &&
        (selectedSeason === 'All seasons' || row.season === selectedSeason) &&
        (selectedYear === 'All years' || String(row.financial_year) === selectedYear)
      )
    : []


  const selectedParcelCases = selectedParcel
    ? cases.filter(item =>
        String(item.case_id || '').split('/')[0] ===
        String(selectedParcel.parcel_number)
      )
    : []

  const selectedParcelVerified = selectedParcelCases.some(item =>
    item.field_verified === true ||
    item.field_verified === 1 ||
    item.field_verified === '1'
  )

  const verificationStatus = selectedParcelVerified
    ? 'Field verified'
    : selectedParcelCases.length > 0
      ? 'Review / verification pending'
      : 'No linked exception case'


  const satelliteEvidence = selectedParcel?.satellite_evidence || {
    available: false,
    quality_control_status: 'No matching satellite record'
  }

  const governmentRecordLinked =
    Number(selectedParcel?.workbook_record_count || 0) > 0


  const panel = {
    background: '#172554',
    color: '#F8FAFC',
    border: '1px solid #475569',
    borderRadius: 12,
    padding: 18
  }

  const metric = (label, value) => (
    <div style={panel}>
      <div style={{ color: '#E2E8F0', fontSize: 13 }}>{label}</div>
      <h2 style={{ marginBottom: 0 }}>
        {Number(value || 0).toLocaleString('en-IN')}
      </h2>
    </div>
  )

  return (
    <div style={{ padding: 8 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap' }}>
        <div>
          <p style={{ color: '#4ade80', fontWeight: 700 }}>TELANGANA · STATE MONITORING</p>
          <h2>State Intelligence Dashboard</h2>
          <p style={{ color: '#CBD5E1' }}>Cropmentis government data and field operations</p>
        </div>
        <button
          onClick={refresh}
          disabled={loading}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 9,
            padding: '11px 17px',
            borderRadius: 9,
            border: '1px solid rgba(74,222,128,0.35)',
            background: 'linear-gradient(135deg,#14532d,#166534)',
            color: '#f0fdf4',
            fontWeight: 700,
            fontSize: 13,
            cursor: loading ? 'wait' : 'pointer',
            boxShadow: '0 5px 18px rgba(0,0,0,0.2)',
            opacity: loading ? 0.7 : 1
          }}
        >
          {loading ? 'Loading...' : '↻ Refresh intelligence'}
        </button>
      </div>

      {error && <p style={{ color: '#fca5a5' }}>{error}</p>}

      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit,minmax(155px,1fr))',
        gap: 12,
        marginTop: 20
      }}>
        {metric('Government records', overview.government_records)}
        {metric('GIS features', overview.gis_features)}
        {metric('Crop identity missing', overview.crop_missing_rows)}
        {metric('Satellite pending', overview.satellite_pending_rows)}
        {metric('Review cases', cases.length)}
        {metric('Active assignments', active.length)}
      </div>

      <div style={{
        display: 'grid',
        gridTemplateColumns: 'repeat(auto-fit,minmax(240px,1fr))',
        gap: 14,
        marginTop: 18
      }}>
        <section style={panel}>
          <h3>Field verification</h3>
          <h2>{verified} / {cases.length}</h2>
          <p style={{ color: '#CBD5E1' }}>Cases explicitly marked field verified</p>
        </section>

        <section style={panel}>
          <h3>Assignment progress</h3>
          <h2>{active.length}</h2>
          <p>In progress: {assignments.filter(x => x.assignment_status === 'In Progress').length}</p>
          <p style={{ color: '#CBD5E1' }}>Assignment status is separate from field verification.</p>
        </section>

        <section style={panel}>
          <h3>Evidence register</h3>
          <h2>{evidence.length}</h2>
          <p style={{ color: '#CBD5E1' }}>Uploaded evidence files across exception cases</p>
        </section>
      </div>

      <section style={{ ...panel, marginTop: 18 }}>
        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: 10,
          marginBottom: 14
        }}>
          <div>
            <h3 style={{ marginBottom: 5 }}>Geographic Intelligence · Kaukuntla</h3>
            <p style={{ color: '#CBD5E1', fontSize: 12, margin: 0 }}>
              Devarkadara Mandal · Mahabubnagar · Telangana · Pilot coverage
            </p>
          </div>
          <span style={{
            color: '#86efac',
            border: '1px solid #166534',
            background: '#052e16',
            padding: '6px 10px',
            borderRadius: 20,
            fontSize: 11
          }}>
            {geojson?.features?.length || 0} mapped features
          </span>
        </div>

        <div style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit,minmax(180px,1fr))',
          gap: 12,
          marginBottom: 14
        }}>
          {[
            {
              label: 'Crop',
              value: selectedCrop,
              setter: setSelectedCrop,
              options: ['All crops', ...cropOptions]
            },
            {
              label: 'Season',
              value: selectedSeason,
              setter: setSelectedSeason,
              options: ['All seasons', ...seasonOptions]
            },
            {
              label: 'Financial year',
              value: selectedYear,
              setter: setSelectedYear,
              options: ['All years', ...yearOptions]
            }
          ].map(filter => (
            <label key={filter.label} style={{
              display: 'flex',
              flexDirection: 'column',
              gap: 6,
              color: '#cbd5e1',
              fontSize: 12
            }}>
              {filter.label}
              <select
                value={filter.value}
                onChange={event => {
                  filter.setter(event.target.value)
                  setSelectedParcel(null)
                }}
                style={{
                  background: '#0f172a',
                  color: '#f8fafc',
                  border: '1px solid #475569',
                  borderRadius: 8,
                  padding: '10px',
                  width: '100%'
                }}
              >
                {filter.options.map(option => (
                  <option key={option} value={option}>{option}</option>
                ))}
              </select>
            </label>
          ))}
        </div>

        <div style={{
          display: 'flex',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 8,
          marginBottom: 10,
          fontSize: 12,
          color: '#cbd5e1'
        }}>
          <span>Matching parent surveys: <strong>{filteredFeatures.length}</strong></span>
          <span>Matching subdivision records: <strong>{allSubdivisionRows.filter(row =>
            (selectedCrop === 'All crops' || row.recorded_crop === selectedCrop) &&
            (selectedSeason === 'All seasons' || row.season === selectedSeason) &&
            (selectedYear === 'All years' || String(row.financial_year) === selectedYear)
          ).length}</strong></span>
          <button
            onClick={() => {
              setSelectedCrop('All crops')
              setSelectedSeason('All seasons')
              setSelectedYear('All years')
              setSelectedParcel(null)
            }}
            style={{
              background: '#334155',
              color: '#f8fafc',
              border: '1px solid #475569',
              padding: '6px 10px',
              borderRadius: 7,
              cursor: 'pointer'
            }}
          >
            Reset filters
          </button>
        </div>

        <div style={{
          height: 430,
          width: '100%',
          borderRadius: 10,
          overflow: 'hidden',
          border: '1px solid #334155'
        }}>
          <MapContainer
            center={[16.514, 77.851]}
            zoom={14}
            scrollWheelZoom
            zoomControl={false}
            style={{ height: '100%', width: '100%' }}
          >
            <TileLayer
              attribution="Tiles © Esri"
              url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
            />
            <ZoomControl position="bottomright" />
            {filteredFeatures.length > 0 && (
              <GeoJSON
                key={`${selectedCrop}-${selectedSeason}-${selectedYear}-${filteredFeatures.length}`}
                data={{ ...geojson, features: filteredFeatures }}
                style={feature => {
                  const properties = feature?.properties || {}
                  const hasCropRecord =
                    (properties.crop_groups || []).length > 0 ||
                    (properties.subdivision_records || []).length > 0 ||
                    Boolean(properties.candidate_dominant_crop)

                  const color = hasCropRecord
                    ? properties.crop_map_color || '#64748B'
                    : '#64748B'
                  return {
                    color,
                    weight: 1.2,
                    fillColor: color,
                    fillOpacity: 0.42
                  }
                }}
                onEachFeature={(feature, layer) => {
                  const properties = feature?.properties || {}
                  const survey = String(properties.parcel_number || 'Unknown')
                    .replace(/[&<>"']/g, '')
                  const crops = (properties.crop_groups || [])
                    .map(group => group.crop)
                    .filter(Boolean)
                    .join(', ')
                  layer.bindPopup(
                    `<b>Parent Survey ${survey}</b><br/>Recorded crop: ${crops || 'No linked crop record'}`
                  )
                  layer.on('click', () => setSelectedParcel(properties))
                }}
              />
            )}
          </MapContainer>
        </div>

        {selectedParcel && (
          <div style={{
            marginTop: 16,
            padding: 16,
            border: '1px solid #475569',
            borderRadius: 10,
            background: '#0f172a'
          }}>
            <div style={{
              display: 'flex',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: 10
            }}>
              <div>
                <h3 style={{ margin: '0 0 5px' }}>
                  Parent Survey {selectedParcel.parcel_number}
                </h3>
                <p style={{ margin: 0, color: '#CBD5E1', fontSize: 12 }}>
                  {selectedParcel.village} · {selectedParcel.mandal} · {selectedParcel.district}
                </p>
              </div>
              <button
                onClick={() => setSelectedParcel(null)}
                style={{
                  background: '#334155',
                  color: 'white',
                  border: '1px solid #475569',
                  padding: '7px 12px',
                  borderRadius: 7,
                  cursor: 'pointer'
                }}
              >
                Close details
              </button>
            </div>

            <div style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit,minmax(130px,1fr))',
              gap: 10,
              margin: '14px 0'
            }}>
              <div>
                <strong>{selectedParcel.subdivision_count || 0}</strong>
                <p style={{ color: '#CBD5E1', fontSize: 11 }}>Unique subdivisions</p>
              </div>
              <div>
                <strong>{selectedParcel.workbook_record_count || 0}</strong>
                <p style={{ color: '#CBD5E1', fontSize: 11 }}>Workbook records</p>
              </div>
              <div>
                <strong>{selectedParcel.candidate_dominant_crop || 'Unclassified'}</strong>
                <p style={{ color: '#CBD5E1', fontSize: 11 }}>Candidate dominant crop</p>
              </div>
            </div>

            <h4>Subdivision records matching filters</h4>

            {selectedRows.length ? (
              <div style={{ overflowX: 'auto' }}>
                <table style={{
                  width: '100%',
                  borderCollapse: 'collapse',
                  fontSize: 12,
                  textAlign: 'left'
                }}>
                  <thead>
                    <tr style={{ color: '#CBD5E1' }}>
                      {['Subdivision', 'Recorded crop', 'Variety', 'Season', 'Year', 'Survey extent', 'Crop sown'].map(label => (
                        <th key={label} style={{
                          padding: 9,
                          borderBottom: '1px solid #475569'
                        }}>{label}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {selectedRows.map((row, index) => (
                      <tr key={`${row.sub_survey_number}-${index}`}>
                        <td style={{ padding: 9 }}>{row.sub_survey_number}</td>
                        <td style={{ padding: 9 }}>{row.recorded_crop || 'Unknown / unverified'}</td>
                        <td style={{ padding: 9 }}>{row.crop_variety || '—'}</td>
                        <td style={{ padding: 9 }}>{row.season || '—'}</td>
                        <td style={{ padding: 9 }}>{row.financial_year || '—'}</td>
                        <td style={{ padding: 9 }}>
                          {row.survey_guntas ?? '—'} guntas
                        </td>
                        <td style={{ padding: 9 }}>
                          {row.crop_sown_guntas ?? '—'} guntas
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p style={{ color: '#fbbf24', fontSize: 12 }}>
                No subdivision records match the current filters for this survey.
                Reset the filters to view all linked records.
              </p>
            )}

            <p style={{ color: '#CBD5E1', fontSize: 11, marginBottom: 0 }}>
              Source: government workbook records. Individual subdivision boundaries
              are not independently mapped or verified.
            </p>

            
            <div style={{
              marginTop: 16,
              padding: 18,
              borderRadius: 12,
              border: '1px solid #334155',
              background: '#0f172a'
            }}>
              <p style={{
                color: '#38bdf8',
                fontSize: 12,
                fontWeight: 700,
                marginTop: 0
              }}>
                PARCEL EVIDENCE TRACKER
              </p>

              {/* STAGE 1: GOVERNMENT RECORDS */}
              <div style={{ marginBottom: 18 }}>
                <h4 style={{ color: '#e2e8f0' }}>
                  01 · Government record linkage
                </h4>
                <p style={{
                  color: governmentRecordLinked ? '#4ade80' : '#fbbf24',
                  fontWeight: 700
                }}>
                  {governmentRecordLinked
                    ? 'Government records linked'
                    : 'No linked government records'}
                </p>
                <p style={{ color: '#CBD5E1', fontSize: 12 }}>
                  Workbook records: {selectedParcel.workbook_record_count || 0}
                  {' · '}
                  Subdivisions: {selectedParcel.subdivision_count || 0}
                </p>
              </div>

              {/* STAGE 2: SATELLITE EVIDENCE */}
              <div style={{
                marginBottom: 18,
                paddingTop: 14,
                borderTop: '1px solid #334155'
              }}>
                <h4 style={{ color: '#e2e8f0' }}>
                  02 · Satellite intelligence
                </h4>

                <p style={{
                  color: satelliteEvidence.available ? '#4ade80' : '#fbbf24',
                  fontWeight: 700
                }}>
                  {satelliteEvidence.available
                    ? 'Satellite evidence available'
                    : 'No matching satellite record'}
                </p>

                {satelliteEvidence.available ? (
                  <>
                    <div style={{
                      display: 'grid',
                      gridTemplateColumns: 'repeat(auto-fit,minmax(130px,1fr))',
                      gap: 10
                    }}>
                      <div>
                        <p style={{ color: '#CBD5E1', fontSize: 11 }}>
                          December mean NDVI
                        </p>
                        <strong>
                          {Number(satelliteEvidence.dec_mean_ndvi).toFixed(4)}
                        </strong>
                      </div>

                      <div>
                        <p style={{ color: '#CBD5E1', fontSize: 11 }}>
                          February mean NDVI
                        </p>
                        <strong>
                          {Number(satelliteEvidence.feb_mean_ndvi).toFixed(4)}
                        </strong>
                      </div>

                      <div>
                        <p style={{ color: '#CBD5E1', fontSize: 11 }}>
                          Mean NDVI change
                        </p>
                        <strong>
                          {Number(satelliteEvidence.mean_ndvi_change).toFixed(4)}
                        </strong>
                      </div>

                      <div>
                        <p style={{ color: '#CBD5E1', fontSize: 11 }}>
                          December coverage
                        </p>
                        <strong>
                          {Number(satelliteEvidence.dec_coverage_pct).toFixed(2)}%
                        </strong>
                      </div>

                      <div>
                        <p style={{ color: '#CBD5E1', fontSize: 11 }}>
                          February coverage
                        </p>
                        <strong>
                          {Number(satelliteEvidence.feb_coverage_pct).toFixed(2)}%
                        </strong>
                      </div>
                    </div>

                    <p style={{ color: '#4ade80', fontSize: 12 }}>
                      QC: {satelliteEvidence.quality_control_status || 'Not available'}
                    </p>

                    <p style={{ color: '#cbd5e1', fontSize: 12 }}>
                      {satelliteEvidence.vegetation_signal_status || 'Vegetation signal not classified'}
                    </p>

                    <p style={{ color: '#CBD5E1', fontSize: 11 }}>
                      {satelliteEvidence.interpretation_note || 'NDVI indicates vegetation signal and does not independently confirm crop identity or crop health.'}
                    </p>
                  </>
                ) : (
                  <p style={{ color: '#CBD5E1', fontSize: 12 }}>
                    No matching parcel-level NDVI comparison is available.
                  </p>
                )}
              </div>

              {/* STAGE 3: FIELD VERIFICATION */}
              <div style={{
                paddingTop: 14,
                borderTop: '1px solid #334155'
              }}>
                <h4 style={{ color: '#e2e8f0' }}>
                  03 · Physical field verification
                </h4>

                <p style={{
                  color: selectedParcelVerified ? '#4ade80' : '#fbbf24',
                  fontWeight: 700
                }}>
                  {verificationStatus}
                </p>

                <p style={{ color: '#cbd5e1', fontSize: 13 }}>
                  Linked exception cases: {selectedParcelCases.length}
                </p>

                <p style={{ color: '#CBD5E1', fontSize: 11 }}>
                  Satellite observations and uploaded documents do not
                  independently establish physical field verification.
                  Only an explicit field verification record is counted.
                </p>
              </div>
            </div>

          </div>
        )}

        <div style={{
          display: 'flex',
          flexWrap: 'wrap',
          gap: 14,
          marginTop: 12,
          color: '#cbd5e1',
          fontSize: 11
        }}>
          <span>🟢 Linked crop / candidate</span>
          <span>⚪ No linked crop</span>
          <span>Satellite basemap · Cadastral reference geometry</span>
        </div>

        <p style={{ color: '#CBD5E1', fontSize: 11, marginTop: 12 }}>
          Parcel outlines represent the available parent cadastral geometry.
          They do not establish independently verified subdivision boundaries
          or confirmed crop classification.
        </p>
      </section>

      <section style={{ ...panel, marginTop: 18 }}>
        <h3>Data quality monitoring</h3>
        {(verification.issues || []).map(item => (
          <div key={item.issue} style={{ padding: 10, borderTop: '1px solid #334155' }}>
            <strong>{item.issue}</strong>
            <p>{Number(item.affected_rows || 0).toLocaleString('en-IN')} affected rows · {item.affected_parents} parent surveys</p>
          </div>
        ))}
      </section>

      <section style={{ ...panel, marginTop: 18 }}>
        <h3>District and village assignment register</h3>
        {assignments.map(item => (
          <div key={item.id} style={{ padding: 10, borderTop: '1px solid #334155' }}>
            <strong>{item.case_id} · Assignment #{item.id}</strong>
            <p>{item.officer_name} · {item.village}, {item.mandal}</p>
            <small style={{ color: '#4ade80' }}>{item.assignment_status}</small>
          </div>
        ))}
        {!assignments.length && <p>No assignments found.</p>}
      </section>

      <section style={{ ...panel, marginTop: 18 }}>
        <h3>Evidence submission register</h3>
        {evidence.map(item => (
          <div key={item.id} style={{ padding: 10, borderTop: '1px solid #334155' }}>
            <strong>{item.filename}</strong>
            <p>Case {item.caseId} · {item.uploaded_by}</p>
            <small style={{ color: '#CBD5E1' }}>{item.uploaded_at}</small>
          </div>
        ))}
        {!evidence.length && <p>No evidence files recorded.</p>}
      </section>

      <section style={{ ...panel, marginTop: 18 }}>
        <h3>Recent audit activity</h3>
        {audit.slice(0, 15).map(item => (
          <div key={item.id} style={{ padding: 10, borderTop: '1px solid #334155' }}>
            <strong>{item.action}</strong>
            <p>{item.details}</p>
            <small style={{ color: '#CBD5E1' }}>
              {item.caseId} · {item.updated_by} · {item.created_at}
            </small>
          </div>
        ))}
        {!audit.length && <p>No audit activity recorded.</p>}
      </section>

      <p style={{ color: '#CBD5E1', fontSize: 12, marginTop: 18 }}>
        Current data reflects the Kaukuntla pilot dataset, not all Telangana districts.
        Review flags are not confirmed errors. Uploaded files do not establish field verification.
      </p>
    </div>
  )
}
