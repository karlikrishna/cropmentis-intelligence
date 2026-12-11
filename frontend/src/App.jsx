
import { useEffect, useState } from 'react'
import {
  LayoutDashboard, Map, Sprout, Satellite, ClipboardCheck,
  Layers3, Search, Bell, ChevronDown, Activity, MapPinned,
  AlertTriangle, CheckCircle2, RefreshCw, Globe2, Menu,
  Wheat, ArrowUpRight, ShieldCheck, Database, Leaf
} from 'lucide-react'

import {
  MapContainer, TileLayer, GeoJSON, ZoomControl
} from 'react-leaflet'

import 'leaflet/dist/leaflet.css'
import './App.css'
import ExceptionCentre from './ExceptionCentre'
import DistrictAdmin from './DistrictAdmin'
import VillageMandal from './VillageMandal'
import StateIntelligence from './StateIntelligence'

const API = 'https://cropmentis-intelligence.onrender.com/api'


const navigation = [
  { name: 'Overview', icon: LayoutDashboard },
  { name: 'Ground Intelligence', icon: Sprout },
  { name: 'GIS Intelligence', icon: Map },
  { name: 'Satellite Intelligence', icon: Satellite },
  { name: 'Verification Centre', icon: ClipboardCheck },
]

const roles = [
  'State Intelligence',
  'District Administration',
  'Village / Mandal',
  'Farmer View',
]

function StatCard({ icon: Icon, label, value, detail, color }) {
  return (
    <div className="stat-card">
      <div className="stat-top">
        <div className={`stat-icon ${color}`}><Icon size={21} /></div>
        <ArrowUpRight size={17} className="muted" />
      </div>
      <div className="stat-value">{value ?? '—'}</div>
      <div className="stat-label">{label}</div>
      <div className="stat-detail">{detail}</div>
    </div>
  )
}

function MapPanel({ geojson, loading, onSelectParent }) {
  const styleFeature = (feature) => {
    const p = feature?.properties || {};
    const color = p.crop_map_color || (
      p.candidate_assignment ? '#22C55E' : '#64748B'
    );

    return {
      color,
      weight: 1.2,
      fillColor: color,
      fillOpacity: 0.42,
    };
  };

  const escapeHtml = (value) =>
    String(value ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');

  const onEachFeature = (feature, layer) => {
    const p = feature.properties || {};
    const groups = p.crop_groups || [];
    const subdivisions = p.subdivision_records || [];
    const cropNames = groups.map((group) => group.crop).filter(Boolean);
    const cropSummary = cropNames.length
      ? cropNames.map(escapeHtml).join(', ')
      : 'No linked crop record';

    layer.bindPopup(`
      <div style="font-family:Arial;min-width:190px;max-width:250px">
        <b>Parent Survey ${escapeHtml(p.parcel_number ?? 'Unknown')}</b>
        <hr/>
        <b>Recorded crop:</b> ${cropSummary}<br/>
        <small>${p.subdivision_count ?? subdivisions.length} unique subdivisions · ${p.workbook_record_count ?? subdivisions.length} workbook rows</small>
        <hr/>
        <small>Select this parcel to view its detailed subdivision records below the map.</small>
      </div>
    `);

    layer.on('click', () => {
      if (onSelectParent) onSelectParent(p);
    });
  };

  return (
    <div className="map-panel">
      <div className="map-heading">
        <div>
          <div className="section-title">Kaukuntla cadastral intelligence</div>
          <div className="section-subtitle">Mahabubnagar · Telangana · Prototype area</div>
        </div>
        <span className="live-tag"><span /> GIS CONNECTED</span>
      </div>

      <div className="map-container">
        <MapContainer
          center={[16.514, 77.851]}
          zoom={14}
          scrollWheelZoom
          zoomControl={false}
          className="crop-map"
        >
          <TileLayer
            attribution="Tiles © Esri"
            url="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
          />
          <ZoomControl position="bottomright" />
          {geojson?.features?.length > 0 && (
            <GeoJSON
              key={geojson.features.length}
              data={geojson}
              style={styleFeature}
              onEachFeature={onEachFeature}
            />
          )}
        </MapContainer>

        <div className="map-overlay">
          <div className="map-legend">
            <b>CROP INTELLIGENCE</b>
            <span><i style={{ background: '#22C55E' }} /> Paddy</span>
            <span><i style={{ background: '#FACC15' }} /> Maize</span>
            <span><i style={{ background: '#A855F7' }} /> Blackgram</span>
            <span><i style={{ background: '#F97316' }} /> Mango</span>
            <span><i style={{ background: '#06B6D4' }} /> Jowar</span>
            <span><i style={{ background: '#D97706' }} /> Groundnut</span>
            <span><i style={{ background: '#3B82F6' }} /> Mixed crop</span>
            <span><i style={{ background: '#64748B' }} /> No linked crop</span>
          </div>
        </div>
      </div>

      <div className="map-footer">
        <span><MapPinned size={14} /> 850 source GIS features</span>
        <span><ShieldCheck size={14} /> Cadastral geometry reference</span>
        {loading && <span>Loading map data...</span>}
      </div>
    </div>
  );
}

function displayValue(...values) {
  const value = values.find((item) =>
    item !== null && item !== undefined && String(item).trim() !== ''
  );
  return value === undefined ? '—' : String(value);
}

function areaText(acres, guntas) {
  const a = Number(acres);
  const g = Number(guntas);
  if (!Number.isFinite(a) && !Number.isFinite(g)) return '—';
  return `${Number.isFinite(a) ? a : 0} acres ${Number.isFinite(g) ? g : 0} guntas`;
}

function SubdivisionPanel({ features, selectedParent, onSelectParent }) {
  const [searchTerm, setSearchTerm] = useState('');

  const parcelNumber = selectedParent?.parcel_number;
  const subdivisions = selectedParent?.subdivision_records || [];
  const filteredSubdivisions = subdivisions.filter((record) => {
    const haystack = [
      record.sub_survey_number,
      record.recorded_crop,
      record.candidate_crop,
      record.crop_variety,
      record.crop_type,
      record.season,
      record.FinYear,
    ].join(' ').toLowerCase();
    return haystack.includes(searchTerm.toLowerCase());
  });

  const parentOptions = (features || []).filter((feature) =>
    (feature?.properties?.subdivision_records || []).length > 0
  );

  const recordedCrops = [...new Set(
    subdivisions
      .map((record) => displayValue(record.recorded_crop, record.candidate_crop))
      .filter((crop) => crop !== '—')
  )];

  // Use backend reconciliation: survey area is counted once per unique
  // subdivision; crop-sown area is summed from source crop rows and flagged
  // when those entries exceed the unique survey area.
  const areaReconciliation = selectedParent?.area_reconciliation || {};
  const totalSurveyArea = areaReconciliation.survey_area || null;
  const totalCropSownArea = areaReconciliation.crop_sown_area || null;

  return (
    <section className="chart-panel subdivision-intelligence-panel" style={{
      gridColumn: '1 / -1',
      marginTop: '20px',
      padding: '22px',
      overflow: 'hidden'
    }}>
      <div style={{
        display: 'flex', justifyContent: 'space-between',
        alignItems: 'flex-start', gap: '16px', flexWrap: 'wrap'
      }}>
        <div>
          <div className="section-title">Subdivision Intelligence</div>
          <div className="section-subtitle">
            Individual government workbook records linked to the selected parent survey
          </div>
        </div>
        <div style={{ minWidth: '220px' }}>
          <label htmlFor="parent-survey-select" style={{
            display: 'block', fontSize: '12px', marginBottom: '6px',
            color: 'var(--muted, #94a3b8)'
          }}>Select parent survey</label>
          <select
            id="parent-survey-select"
            value={parcelNumber ?? ''}
            onChange={(event) => {
              const feature = parentOptions.find(
                (item) => String(item.properties.parcel_number) === event.target.value
              );
              if (feature) onSelectParent(feature.properties);
            }}
            style={{
              width: '100%', padding: '10px 12px', borderRadius: '9px',
              border: '1px solid rgba(148,163,184,.3)',
              background: '#111827', color: '#e5e7eb'
            }}
          >
            {parentOptions.length === 0 && <option value="">No linked surveys</option>}
            {parentOptions.map((feature, index) => (
              <option
                key={`${feature.properties.parcel_number}-${index}`}
                value={feature.properties.parcel_number}
              >
                Survey {feature.properties.parcel_number}
              </option>
            ))}
          </select>
        </div>
      </div>

      {selectedParent ? (
        <>
          <div style={{
            display: 'flex', gap: '12px', flexWrap: 'wrap',
            margin: '18px 0'
          }}>
            <div className="stat-card" style={{ minWidth: '140px', flex: '1' }}>
              <div className="stat-value">{selectedParent?.subdivision_count ?? subdivisions.length}</div>
              <div className="stat-label">Unique subdivisions</div>
            </div>
            <div className="stat-card" style={{ minWidth: '140px', flex: '1' }}>
              <div className="stat-value">{displayValue(selectedParent?.workbook_record_count)}</div>
              <div className="stat-label">Workbook records</div>
            </div>
            <div className="stat-card" style={{ minWidth: '140px', flex: '1' }}>
              <div className="stat-value" style={{ fontSize: '20px' }}>
                {recordedCrops.length ? recordedCrops.join(', ') : 'Unrecorded'}
              </div>
              <div className="stat-label">Recorded crop(s)</div>
            </div>
            <div className="stat-card" style={{ minWidth: '180px', flex: '1' }}>
              <div className="stat-value" style={{ fontSize: '20px' }}>
                {totalSurveyArea?.display || '—'}
              </div>
              <div className="stat-label">Total survey area</div>
              <div className="stat-detail">Each unique subdivision counted once · 40 guntas per acre</div>
            </div>
            <div className="stat-card" style={{ minWidth: '180px', flex: '1' }}>
              <div className="stat-value" style={{ fontSize: '20px' }}>
                {totalCropSownArea?.display || '—'}
              </div>
              <div className="stat-label">Total crop-sown area</div>
              <div className="stat-detail">Sum of individual crop-sown entries</div>
            </div>
          </div>

          {areaReconciliation.status && (
            <div style={{
              margin: '0 0 14px', padding: '12px 14px', borderRadius: '10px',
              border: `1px solid ${areaReconciliation.crop_sown_exceeds_survey_area || (areaReconciliation.conflicting_survey_area_subdivisions || []).length ? 'rgba(245,158,11,.55)' : 'rgba(34,197,94,.35)'}`,
              background: areaReconciliation.crop_sown_exceeds_survey_area || (areaReconciliation.conflicting_survey_area_subdivisions || []).length ? 'rgba(245,158,11,.10)' : 'rgba(34,197,94,.08)',
              color: 'var(--text, #e5e7eb)', fontSize: '12px', lineHeight: 1.6
            }}>
              <b>Area reconciliation: {areaReconciliation.status}</b>
              <div>
                {areaReconciliation.duplicate_survey_area_rows_deduplicated || 0} repeated survey-area rows deduplicated.
                {' '}{areaReconciliation.crop_sown_source_rows_summed || 0} crop-sown source rows included.
              </div>
              {(areaReconciliation.conflicting_survey_area_subdivisions || []).length > 0 && (
                <div>Conflicting survey-area references: {areaReconciliation.conflicting_survey_area_subdivisions.join(', ')}</div>
              )}
            </div>
          )}

          <div style={{
            display: 'flex', justifyContent: 'space-between',
            alignItems: 'center', gap: '12px', flexWrap: 'wrap',
            marginBottom: '12px'
          }}>
            <div>
              <b>Parent Survey {parcelNumber}</b>
              <div className="section-subtitle">
                {selectedParent?.village || 'Kaukuntla'} · {selectedParent?.subdivision_count ?? subdivisions.length} unique subdivisions · {subdivisions.length} workbook rows
              </div>
            </div>
            <input
              type="search"
              value={searchTerm}
              onChange={(event) => setSearchTerm(event.target.value)}
              placeholder="Search subdivision or crop..."
              aria-label="Search subdivision records"
              style={{
                minWidth: '240px', maxWidth: '100%', padding: '10px 12px',
                borderRadius: '9px', border: '1px solid rgba(148,163,184,.3)',
                background: '#111827', color: '#e5e7eb'
              }}
            />
          </div>

          <div style={{ overflowX: 'auto', border: '1px solid rgba(148,163,184,.2)', borderRadius: '10px' }}>
            <table style={{
              width: '100%', borderCollapse: 'collapse',
              minWidth: '1050px', fontSize: '13px'
            }}>
              <thead>
                <tr style={{ background: 'rgba(148,163,184,.10)', textAlign: 'left' }}>
                  {[
                    'Subdivision', 'Recorded crop', 'Variety', 'Crop type',
                    'Survey area', 'Crop-sown area', 'Season / year', 'Record status'
                  ].map((heading) => (
                    <th key={heading} style={{
                      padding: '13px 12px', whiteSpace: 'nowrap',
                      borderBottom: '1px solid rgba(148,163,184,.2)'
                    }}>{heading}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {filteredSubdivisions.map((record, index) => (
                  <tr key={`${record.sub_survey_number || 'sub'}-${index}`}>
                    <td style={{ padding: '12px', fontWeight: 700, whiteSpace: 'nowrap' }}>
                      {displayValue(record.sub_survey_number)}
                    </td>
                    <td style={{ padding: '12px' }}>
                      {displayValue(record.recorded_crop, record.candidate_crop)}
                    </td>
                    <td style={{ padding: '12px' }}>
                      {displayValue(record.crop_variety, record.CropVarietyName)}
                    </td>
                    <td style={{ padding: '12px' }}>
                      {displayValue(record.crop_type, record.CropType)}
                    </td>
                    <td style={{ padding: '12px', whiteSpace: 'nowrap' }}>
                      {areaText(record.survey_acres, record.survey_guntas)}
                    </td>
                    <td style={{ padding: '12px', whiteSpace: 'nowrap' }}>
                      {areaText(
                        record.crop_sown_acres ?? record.CropSown_Acres,
                        record.crop_sown_guntas ?? record.CropSown_Guntas
                      )}
                    </td>
                    <td style={{ padding: '12px', whiteSpace: 'nowrap' }}>
                      {displayValue(record.season, record.Season, record.FinYear)}
                    </td>
                    <td style={{ padding: '12px' }}>
                      {displayValue(
                        record.record_status,
                        record.crop_record_status,
                        record.allocation_status
                      )}
                    </td>
                  </tr>
                ))}
                {filteredSubdivisions.length === 0 && (
                  <tr>
                    <td colSpan="8" style={{ padding: '22px', textAlign: 'center' }}>
                      No subdivision records match this search.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          <p style={{
            marginTop: '14px', fontSize: '12px',
            color: 'var(--muted, #94a3b8)', lineHeight: 1.6
          }}>
            Source: government workbook records. The displayed map geometry represents the parent cadastral feature;
            individual subdivision GIS boundaries are not independently available. Recorded crop information is
            source evidence and is not independently verified crop truth.
          </p>
        </>
      ) : (
        <p className="muted" style={{ marginTop: '18px' }}>
          No parent survey with linked subdivision records is available yet.
        </p>
      )}
    </section>
  );
}

function App() {
  const [overview, setOverview] = useState(null)
  const [crops, setCrops] = useState(null)
  const [verification, setVerification] = useState(null)
  const [geojson, setGeojson] = useState(null)
  const [selectedParent, setSelectedParent] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [activePage, setActivePage] = useState('State Intelligence')
  const [activeRole, setActiveRole] = useState('State Intelligence')
  const [mobileMenu, setMobileMenu] = useState(false)

  async function loadDashboard() {
    setLoading(true)
    setError('')

    try {
      const [overviewRes, cropsRes, verificationRes, mapRes] =
        await Promise.all([
          fetch(`${API}/overview`),
          fetch(`${API}/crops`),
          fetch(`${API}/verification`),
          fetch(`${API}/parcels`),
        ])

      for (const response of [
        overviewRes, cropsRes, verificationRes, mapRes
      ]) {
        if (!response.ok) {
          throw new Error(`API request failed: ${response.status}`)
        }
      }

      const [o, c, v, m] = await Promise.all([
        overviewRes.json(),
        cropsRes.json(),
        verificationRes.json(),
        mapRes.json(),
      ])

      setOverview(o)
      setCrops(c)
      setVerification(v)
      setGeojson(m)
    } catch (err) {
      setError(err.message || 'Unable to connect to Cropmentis API')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadDashboard()
  }, [])

  useEffect(() => {
    if (!geojson?.features?.length) return
    const firstWithSubdivisions = geojson.features.find(
      (feature) => (feature?.properties?.subdivision_records || []).length > 0
    )
    if (firstWithSubdivisions) {
      setSelectedParent((current) => current || firstWithSubdivisions.properties)
    }
  }, [geojson])

 const ground = overview
const gis = overview
const satellite = overview
const boundary = overview

  const cropList = crops?.crops || []
  const maxCrop = Math.max(
    1,
    ...cropList.map(item => item.workbook_rows)
  )

  const currentPage = activePage === 'Overview'
    ? 'Agricultural Intelligence Overview'
    : activePage

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileMenu ? 'sidebar-open' : ''}`}>
        <div className="brand">
          <div className="brand-mark"><Sprout size={25} /></div>
          <div>
            <div className="brand-name">CROPMENTIS</div>
            <div className="brand-caption">INTELLIGENCE PLATFORM</div>
          </div>
        </div>

        <div className="sidebar-section">WORKSPACE</div>

        <nav className="navigation">
          {navigation.map(item => {
            const Icon = item.icon
            return (
              <button
                key={item.name}
                className={`nav-item ${activePage === item.name ? 'active' : ''}`}
                onClick={() => {
                  setActivePage(item.name)
                  setMobileMenu(false)
                }}
              >
                <Icon size={19} />
                <span>{item.name}</span>
                {activePage === item.name && <i />}
              </button>
            )
          })}
        </nav>

        <div className="sidebar-section role-section">DASHBOARD ACCESS</div>
        <div className="role-list">
          {roles.map(role => (
            <button
              key={role}
              className={`role-item ${activeRole === role ? 'role-active' : ''}`}
              onClick={() => {
                setActiveRole(role)
                if (role === 'Farmer View') setActivePage('Farmer View')
                else if (role === 'Village / Mandal') setActivePage('Village / Mandal')
                else if (role === 'District Administration') setActivePage('District Administration')
                else if (role === 'State Intelligence') setActivePage('State Intelligence')
                else setActivePage('Overview')
              }}
            >
              <span className="role-dot" />
              {role}
            </button>
          ))}
        </div>

        <div className="sidebar-bottom">
          <div className="system-status">
            <span className="status-light" />
            <div>
              <b>DATA SYSTEM</b>
              <small>{error ? 'Connection issue' : loading ? 'Connecting...' : 'Connected'}</small>
            </div>
          </div>
          <div className="sidebar-version">CROPMENTIS · PROTOTYPE 1.0</div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <button className="mobile-menu" onClick={() => setMobileMenu(!mobileMenu)}>
            <Menu size={21} />
          </button>

          <div className="breadcrumb">
            <span>Cropmentis</span>
            <span>/</span>
            <b>{activePage}</b>
          </div>

          <div className="top-actions">
            <div className="environment-tag">
              <span /> PROTOTYPE ENVIRONMENT
            </div>
            <button className="icon-button" onClick={loadDashboard} title="Refresh data">
              <RefreshCw size={18} />
            </button>
            <button className="icon-button" title="Notifications">
              <Bell size={18} />
            </button>
            <div className="user-profile">
              <div className="avatar">C</div>
              <div className="user-text">
                <b>Cropmentis</b>
                <small>{activeRole}</small>
              </div>
              <ChevronDown size={15} />
            </div>
          </div>
        </header>

        <div className={`dashboard-content ${activePage === 'GIS Intelligence' ? 'gis-workspace-mode' : ''}`}>
          {activePage === 'Verification Centre'
            ? <ExceptionCentre />
            : activePage === 'District Administration'
              ? <DistrictAdmin />
              : activePage === 'Village / Mandal'
                ? <VillageMandal />
                : activePage === 'State Intelligence'
                  ? <StateIntelligence />
                  : <>
          <section className="welcome-row">
            <div>
              <div className="eyebrow"><Globe2 size={14} /> TELANGANA AGRICULTURAL INTELLIGENCE</div>
              <h1>{currentPage}</h1>
              <p>Connecting ground records, cadastral intelligence and satellite observations.</p>
            </div>
            <button className="refresh-button" onClick={loadDashboard}>
              <RefreshCw size={15} /> Refresh intelligence
            </button>
          </section>

          <section className="prototype-banner">
            <div className="banner-icon"><MapPinned size={20} /></div>
            <div>
              <b>Live prototype · Kaukuntla, Mahabubnagar</b>
              <p>Demonstration dataset for the proposed Telangana-wide Cropmentis platform. These figures do not represent statewide coverage.</p>
            </div>
            <span className="banner-label">PILOT DATA</span>
          </section>

          {error && (
            <div className="error-banner">
              <AlertTriangle size={18} />
              <div>
                <b>API connection issue</b>
                <p>{error}. Check that the FastAPI server is running on port 8000.</p>
              </div>
              <button onClick={loadDashboard}>Retry</button>
            </div>
          )}

          {loading && !overview && (
            <div className="loading-banner">
              <RefreshCw className="spin" size={19} />
              Connecting to Cropmentis intelligence services...
            </div>
          )}

          <section className="section-heading">
            <div>
              <h2>Intelligence at a glance</h2>
              <p>Live figures from the Kaukuntla prototype dataset</p>
            </div>
            <span className="data-source"><Database size={14} /> LIVE API DATA</span>
          </section>

          <section className="stats-grid">
            <StatCard
              icon={Database}
              label="Government records"
              value={ground?.workbook_records?.toLocaleString('en-IN')}
              detail="Workbook records"
              color="green"
            />
            <StatCard
              icon={Map}
              label="GIS parcel features"
              value={gis?.gis_features?.toLocaleString('en-IN')}
              detail="Cadastral source features"
              color="blue"
            />
            <StatCard
              icon={Sprout}
              label="Crop identity missing"
              value={ground?.crop_missing_rows?.toLocaleString('en-IN')}
              detail="Requires record verification"
              color="orange"
            />
            <StatCard
              icon={Satellite}
              label="Satellite assessment pending"
              value={satellite?.satellite_pending_rows?.toLocaleString('en-IN')}
              detail="Parent-level assessment"
              color="purple"
            />
          </section>

          <section className="intelligence-grid">
            <div className="intelligence-card ground-card">
              <div className="card-heading">
                <div className="card-heading-icon green"><Sprout size={20} /></div>
                <span>01 / GROUND INTELLIGENCE</span>
              </div>
              <h3>Government crop records</h3>
              <p>Recorded crop information from the Kaukuntla government workbook.</p>
              <div className="progress-info">
                <span>Crop identity recorded</span>
                <b>{ground ? (ground.crop_recorded_rows || 0).toLocaleString('en-IN') : '—'}</b>
              </div>
              <div className="progress-track">
                <div
                  className="progress-fill green-fill"
                  style={{
                    width: `${ground?.workbook_records
                      ? (ground.crop_recorded_rows / ground.workbook_records) * 100
                      : 0}%`
                  }}
                />
              </div>
              <div className="card-foot">
                <span>Missing crop identity</span>
                <b>{ground?.crop_missing_rows?.toLocaleString('en-IN') ?? '—'}</b>
              </div>
            </div>

            <div className="intelligence-card gis-card">
              <div className="card-heading">
                <div className="card-heading-icon blue"><Layers3 size={20} /></div>
                <span>02 / GIS INTELLIGENCE</span>
              </div>
              <h3>Land and parcel intelligence</h3>
              <p>Cadastral feature layer and parent-survey reconciliation.</p>
              <div className="gis-metrics">
                <div><b>{gis?.gis_features ?? '—'}</b><small>GIS features</small></div>
                <div><b>{gis?.unmatched_rows ?? '—'}</b><small>Unmatched rows</small></div>
                <div><b>{gis?.duplicate_review_rows ?? '—'}</b><small>Duplicate review rows</small></div>
              </div>
              <div className="card-foot">
                <span>Geometry reference</span>
                <b>TGRAC Bhunaksha</b>
              </div>
            </div>

            <div className="intelligence-card satellite-card">
              <div className="card-heading">
                <div className="card-heading-icon purple"><Satellite size={20} /></div>
                <span>03 / SATELLITE INTELLIGENCE</span>
              </div>
              <h3>Vegetation monitoring</h3>
              <p>Sentinel-2 NDVI observations for vegetation signal assessment.</p>
              <div className="satellite-reading">
                <div>
                  <small>Pending assessments</small>
                  <b>{satellite?.satellite_pending_rows?.toLocaleString('en-IN') ?? '—'}</b>
                </div>
                <div className="ndvi-symbol"><Activity size={26} /></div>
              </div>
              <div className="card-foot">
                <span>Evidence interpretation</span>
                <b>NDVI ≠ crop identity</b>
              </div>
            </div>
          </section>

          <section className="lower-grid">
            <MapPanel geojson={geojson} loading={loading} onSelectParent={setSelectedParent} />

            <div className="verification-panel">
              <div className="section-title">Verification intelligence</div>
              <div className="section-subtitle">Independent issue tracking</div>

              <div className="verification-list">
                {(verification?.issues || []).map((issue, index) => (
                  <div className="verification-item" key={issue.issue}>
                    <div className={`verification-number number-${index}`}>
                      {String(index + 1).padStart(2, '0')}
                    </div>
                    <div className="verification-description">
                      <b>{issue.issue}</b>
                      <small>{issue.affected_parents.toLocaleString('en-IN')} affected parents</small>
                    </div>
                    <div className="verification-count">
                      {issue.affected_rows.toLocaleString('en-IN')}
                    </div>
                  </div>
                ))}
                {!verification && !loading && <p className="muted">Verification data unavailable.</p>}
              </div>

              <div className="boundary-note">
                <ShieldCheck size={17} />
                <span>
                  <b>{boundary?.pending_rows?.toLocaleString('en-IN') ?? '—'} boundary checks pending</b>
                  <small>Pending verification is not proof of incorrect boundaries.</small>
                </span>
              </div>
            </div>
          </section>

          <SubdivisionPanel
            features={geojson?.features || []}
            selectedParent={selectedParent}
            onSelectParent={setSelectedParent}
          />

          <section className="lower-grid charts-grid">
            <div className="chart-panel">
              <div className="section-title">Recorded crop distribution</div>
              <div className="section-subtitle">Government workbook · recorded crop rows</div>
              {cropList.length > 0 ? cropList.slice(0, 7).map(item => (
                <div className="crop-bar-row" key={item.crop}>
                  <div className="crop-bar-label">
                    <span>{item.crop}</span>
                    <b>{item.workbook_rows.toLocaleString('en-IN')}</b>
                  </div>
                  <div className="progress-track">
                    <div
                      className="progress-fill crop-fill"
                      style={{ width: `${item.workbook_rows / maxCrop * 100}%` }}
                    />
                  </div>
                </div>
              )) : (
                <p className="muted">{loading ? 'Loading crop data...' : 'No crop distribution available.'}</p>
              )}
            </div>

            <div className="chart-panel data-quality-panel">
              <div className="section-title">Data integrity principles</div>
              <div className="section-subtitle">Evidence handling standards</div>
              <div className="principle-item">
                <CheckCircle2 size={18} />
                <span><b>Government records</b><small>Preserved as source evidence</small></span>
              </div>
              <div className="principle-item">
                <CheckCircle2 size={18} />
                <span><b>Cadastral geometry</b><small>Reference layer, not inferred boundaries</small></span>
              </div>
              <div className="principle-item">
                <CheckCircle2 size={18} />
                <span><b>Satellite observations</b><small>Separate evidence with limitations</small></span>
              </div>
              <div className="principle-item">
                <CheckCircle2 size={18} />
                <span><b>Missing records</b><small>Unknown does not mean fallow</small></span>
              </div>
            </div>
          </section>

          <footer className="dashboard-footer">
            <div><Leaf size={16} /> CROPMENTIS INTELLIGENCE</div>
            <span>Telangana platform vision · Kaukuntla prototype · Data-led agriculture</span>
            <span>{error ? 'API CONNECTION ISSUE' : loading ? 'CONNECTING' : 'LIVE DATA CONNECTED'}</span>
          </footer>
          </>}
        </div>
      </main>
    </div>
  )
}

export default App
