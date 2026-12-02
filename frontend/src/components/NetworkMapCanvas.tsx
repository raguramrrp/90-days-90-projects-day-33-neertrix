import React, { useEffect, useMemo, useRef, useState } from 'react';
import L from 'leaflet';
import { Layers, LocateFixed, Map as MapIcon, Minus, Plus, Satellite, Search } from 'lucide-react';

export interface SelectedMapAsset {
  kind: 'valve' | 'tank' | 'pump' | 'pipeline' | 'sensor' | 'zone';
  asset: any;
}

interface NetworkMapCanvasProps {
  centerLat?: number;
  centerLng?: number;
  zoom?: number;
  mapData: {
    zones: any[];
    tanks: any[];
    pumps: any[];
    pipelines: any[];
    junctions?: any[];
    valves: any[];
    sensors: any[];
    fault_markers: any[];
  };
  selectedAsset?: SelectedMapAsset | null;
  onSelectAsset?: (item: SelectedMapAsset) => void;
  heightClass?: string;
}

type BasemapMode = 'network' | 'satellite';

function tankSvgHtml(t: any, isSelected: boolean): string {
  const lvl = t.current_level_pct !== null && t.current_level_pct !== undefined ? `${t.current_level_pct}%` : 'N/A';
  return `
    <div style="display:flex;flex-direction:column;align-items:center;transform:translate(-50%,-90%);">
      <div style="background:#FFFFFF;border:2px solid ${isSelected ? '#0F8A9C' : '#1E4D7B'};border-radius:5px;padding:1px 5px;box-shadow:0 1px 4px rgba(15,41,66,0.22);white-space:nowrap;font-family:Inter,sans-serif;">
        <span style="font-size:10px;font-weight:700;color:#1E4D7B;">${t.code || 'OHT'} · ${lvl}</span>
      </div>
      <svg width="24" height="24" viewBox="0 0 26 28" style="margin-top:1px;filter:drop-shadow(0 2px 3px rgba(0,0,0,0.25));">
        <rect x="4" y="2" width="18" height="11" rx="2" fill="#1E4D7B" stroke="#FFFFFF" stroke-width="1.5"/>
        <rect x="6" y="4" width="14" height="5" rx="1" fill="#38BDF8"/>
        <path d="M7 13 L5 26 M19 13 L21 26 M7 19 L19 19" stroke="#1E4D7B" stroke-width="2" stroke-linecap="round"/>
      </svg>
    </div>
  `;
}

function pumpSvgHtml(p: any): string {
  const color = p.fault_state !== 'none' ? '#DC2626' : p.confirmed_state === 'running' ? '#1E4D7B' : '#475569';
  return `
    <div style="display:flex;flex-direction:column;align-items:center;transform:translate(-50%,-50%);">
      <svg width="24" height="22" viewBox="0 0 28 26" style="filter:drop-shadow(0 2px 3px rgba(0,0,0,0.25));">
        <path d="M3 11 L14 3 L25 11 V23 H3 Z" fill="${color}" stroke="#FFFFFF" stroke-width="1.5"/>
        <circle cx="14" cy="15" r="4" fill="#FFFFFF"/>
        <circle cx="14" cy="15" r="2" fill="${color}"/>
      </svg>
      <div style="margin-top:1px;background:#FFFFFF;border:1px solid #CBD5E1;border-radius:4px;padding:0px 4px;font-size:9px;font-weight:700;color:#0F2942;white-space:nowrap;">
        ${p.code || 'PMP'}
      </div>
    </div>
  `;
}

function valveSvgHtml(v: any, isSelected: boolean): string {
  const fill =
    v.fault_state !== 'none' || v.confirmed_state === 'closed'
      ? '#DC2626'
      : v.confirmed_state === 'partial'
      ? '#D97706'
      : v.confirmed_state === 'open'
      ? '#15803D'
      : '#64748B';
  return `
    <div style="display:flex;flex-direction:column;align-items:center;transform:translate(-50%,-50%);">
      <svg width="26" height="22" viewBox="0 0 26 22" style="filter:drop-shadow(0 2px 3px rgba(0,0,0,0.28));">
        <polygon points="2,4 13,12 2,20" fill="${fill}" stroke="#FFFFFF" stroke-width="1.5"/>
        <polygon points="24,4 13,12 24,20" fill="${fill}" stroke="#FFFFFF" stroke-width="1.5"/>
        <line x1="13" y1="2" x2="13" y2="12" stroke="${isSelected ? '#0F8A9C' : '#0F2942'}" stroke-width="2.5"/>
        <line x1="8" y1="2" x2="18" y2="2" stroke="${isSelected ? '#0F8A9C' : '#0F2942'}" stroke-width="2.5" stroke-linecap="round"/>
      </svg>
    </div>
  `;
}

export const NetworkMapCanvas: React.FC<NetworkMapCanvasProps> = ({
  centerLat = 8.7205,
  centerLng = 77.744,
  zoom = 15,
  mapData,
  selectedAsset,
  onSelectAsset,
  heightClass = 'h-[440px] lg:h-[510px]',
}) => {
  const mapElRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const tileLayerRef = useRef<L.TileLayer | null>(null);
  const vectorGroupRef = useRef<L.LayerGroup | null>(null);

  const hasFittedRef = useRef(false);
  const [basemap, setBasemap] = useState<BasemapMode>('network');
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] = useState<'all' | 'normal' | 'attention' | 'fault'>('all');
  const [showLayerMenu, setShowLayerMenu] = useState(false);
  const [layers, setLayers] = useState({
    zones: true,
    pipelines: true,
    tanks: true,
    pumps: true,
    valves: true,
    sensors: true,
  });

  const totalAssets = useMemo(
    () =>
      mapData.zones.length +
      mapData.tanks.length +
      mapData.pumps.length +
      mapData.pipelines.length +
      mapData.valves.length +
      mapData.sensors.length,
    [mapData]
  );

  useEffect(() => {
    const container = mapElRef.current;
    if (!container || mapRef.current) return;

    const map = L.map(container, {
      center: [centerLat, centerLng],
      zoom,
      zoomControl: false,
      attributionControl: true,
    });

    const osm = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap contributors',
    }).addTo(map);

    const vectors = L.layerGroup().addTo(map);
    mapRef.current = map;
    tileLayerRef.current = osm;
    vectorGroupRef.current = vectors;

    return () => {
      map.remove();
      mapRef.current = null;
      tileLayerRef.current = null;
      vectorGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (tileLayerRef.current) {
      map.removeLayer(tileLayerRef.current);
      tileLayerRef.current = null;
    }

    if (basemap === 'network') {
      tileLayerRef.current = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; OpenStreetMap contributors',
      }).addTo(map);
    } else {
      tileLayerRef.current = L.tileLayer(
        'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        { maxZoom: 19, attribution: 'Tiles &copy; Esri' }
      ).addTo(map);
    }
  }, [basemap]);

  useEffect(() => {
    const map = mapRef.current;
    const group = vectorGroupRef.current;
    if (!map || !group) return;

    group.clearLayers();

    const matchesSearch = (label: string, code = '') => {
      if (!searchTerm.trim()) return true;
      const q = searchTerm.trim().toLowerCase();
      return label.toLowerCase().includes(q) || code.toLowerCase().includes(q);
    };

    const passesFilter = (st: string) => {
      if (statusFilter === 'all') return true;
      const s = (st || '').toLowerCase();
      if (statusFilter === 'fault') return ['fault', 'closed', 'critical'].includes(s);
      if (statusFilter === 'attention') return ['attention', 'warning', 'partial'].includes(s);
      return ['normal', 'open', 'active', 'online', 'running'].includes(s);
    };

    // Zones + clean label
    if (layers.zones) {
      mapData.zones.forEach((z) => {
        if (!matchesSearch(z.name, z.code) || !z.boundary_geojson) return;
        const color = z.operational_status === 'active' ? '#0F8A9C' : '#64748B';
        const geo = L.geoJSON(z.boundary_geojson, {
          style: {
            color,
            weight: 1.8,
            fillColor: color,
            fillOpacity: 0.12,
          },
        });
        geo.bindTooltip(`${z.name} (${z.code})`, { sticky: true });
        geo.on('click', () => onSelectAsset?.({ kind: 'zone', asset: z }));
        geo.addTo(group);

        if (z.center_lat && z.center_lng) {
          L.marker([z.center_lat, z.center_lng], {
            interactive: false,
            icon: L.divIcon({
              className: 'neer-zone-lbl',
              html: `<div style="transform:translate(-50%,-50%);background:rgba(255,255,255,0.78);border:1px solid #CBD5E1;border-radius:4px;padding:1px 5px;font-size:9px;font-weight:700;color:#0F2942;white-space:nowrap;pointer-events:none;">${z.name}</div>`,
            }),
          }).addTo(group);
        }
      });
    }

    // Pipelines: Main trunks (#1E4D7B) & Street branches (#0F8A9C) + junction nodes
    if (layers.pipelines) {
      mapData.pipelines.forEach((p) => {
        if (!matchesSearch(p.name, p.code) || !passesFilter(p.operational_status)) return;
        const coords = (p.coordinates_geojson || []).map((pt: number[]) => [pt[1], pt[0]] as [number, number]);
        if (coords.length < 2) return;
        const color =
          p.operational_status === 'fault'
            ? '#DC2626'
            : p.operational_status === 'attention'
            ? '#D97706'
            : p.pipeline_role === 'main'
            ? '#1E4D7B'
            : '#0F8A9C';
        const line = L.polyline(coords, {
          color,
          weight: p.pipeline_role === 'main' ? 5.5 : 3.5,
          opacity: 0.94,
          dashArray: p.pipeline_role === 'branch' ? '6 3' : undefined,
        });
        line.bindTooltip(`${p.name} (${p.code}) — ${p.pipeline_role.toUpperCase()}`, { sticky: true });
        line.on('click', () => onSelectAsset?.({ kind: 'pipeline', asset: p }));
        line.addTo(group);

        if (p.operational_status === 'fault' || p.operational_status === 'attention') {
          const mid = coords[Math.floor(coords.length / 2)];
          L.marker(mid, {
            icon: L.divIcon({
              className: 'neer-fault-badge',
              html: `<div style="transform:translate(-50%,-50%);width:20px;height:20px;border-radius:50%;background:${p.operational_status === 'fault' ? '#DC2626' : '#D97706'};color:white;border:2px solid #fff;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:11px;box-shadow:0 2px 4px rgba(0,0,0,0.3);">!</div>`,
            }),
          }).addTo(group);
        }
      });

      // Junction & Street Feed Nodes linking main trunk to street lines
      (mapData.junctions || []).forEach((j) => {
        if (!matchesSearch(j.name, j.code)) return;
        const isStreetNode = j.code.includes('-ST');
        const jc = L.circleMarker([j.latitude, j.longitude], {
          radius: isStreetNode ? 4.5 : 4,
          color: '#FFFFFF',
          weight: 1.5,
          fillColor: isStreetNode ? '#0F8A9C' : '#1E4D7B',
          fillOpacity: 1,
        });
        jc.bindTooltip(`${j.name} (${j.code})`);
        jc.addTo(group);
      });
    }

    // Tanks
    if (layers.tanks) {
      mapData.tanks.forEach((t) => {
        if (!matchesSearch(t.name, t.code) || !passesFilter(t.sensor_status)) return;
        const isSel = selectedAsset?.kind === 'tank' && selectedAsset.asset?.id === t.id;
        const m = L.marker([t.latitude, t.longitude], {
          icon: L.divIcon({ className: 'neer-map-icon', html: tankSvgHtml(t, isSel) }),
        });
        m.bindTooltip(`${t.name} (${t.code})`, { direction: 'top' });
        m.on('click', () => onSelectAsset?.({ kind: 'tank', asset: t }));
        m.addTo(group);
      });
    }

    // Pumps
    if (layers.pumps) {
      mapData.pumps.forEach((p) => {
        if (!matchesSearch(p.name, p.code) || !passesFilter(p.confirmed_state)) return;
        const m = L.marker([p.latitude, p.longitude], {
          icon: L.divIcon({ className: 'neer-map-icon', html: pumpSvgHtml(p) }),
        });
        m.bindTooltip(`${p.name} (${p.confirmed_state})`);
        m.on('click', () => onSelectAsset?.({ kind: 'pump', asset: p }));
        m.addTo(group);
      });
    }

    // Valves
    if (layers.valves) {
      mapData.valves.forEach((v) => {
        if (!matchesSearch(v.name, v.code || '') || !passesFilter(v.confirmed_state)) return;
        const isSel = selectedAsset?.kind === 'valve' && selectedAsset.asset?.id === v.id;
        const marker = L.marker([v.latitude, v.longitude], {
          icon: L.divIcon({ className: 'neer-valve-icon', html: valveSvgHtml(v, isSel) }),
        });
        marker.bindTooltip(`${v.name} (${v.code}) — ${v.confirmed_state.toUpperCase()}`);
        marker.on('click', () => onSelectAsset?.({ kind: 'valve', asset: v }));
        marker.addTo(group);
      });
    }

    // Sensors (compact teal dots; tooltip & click show exact pressure/flow value without hiding pipelines)
    if (layers.sensors) {
      mapData.sensors.forEach((s) => {
        if (!matchesSearch(s.name, s.code) || !passesFilter(s.health_status)) return;
        const valText =
          s.latest_value !== null && s.latest_value !== undefined ? `${s.latest_value} ${s.unit}` : 'Unavailable';
        const marker = L.circleMarker([s.latitude, s.longitude], {
          radius: 5.5,
          color: '#FFFFFF',
          weight: 2,
          fillColor: s.health_status === 'online' ? '#0F8A9C' : '#94A3B8',
          fillOpacity: 1,
        });
        marker.bindTooltip(`${s.name} (${s.code}): ${valText}`);
        marker.on('click', () => onSelectAsset?.({ kind: 'sensor', asset: s }));
        marker.addTo(group);
      });
    }

    // Fit map bounds once to showcase the full connected pipe network clearly
    if (!hasFittedRef.current && (mapData.pipelines.length > 0 || mapData.tanks.length > 0)) {
      const pts: [number, number][] = [];
      mapData.pipelines.forEach((p) => {
        (p.coordinates_geojson || []).forEach((pt: number[]) => pts.push([pt[1], pt[0]]));
      });
      mapData.tanks.forEach((t) => pts.push([t.latitude, t.longitude]));
      mapData.pumps.forEach((p) => pts.push([p.latitude, p.longitude]));
      if (pts.length >= 2) {
        map.fitBounds(L.latLngBounds(pts), { padding: [36, 36], maxZoom: 16 });
        hasFittedRef.current = true;
      }
    }
  }, [mapData, layers, searchTerm, statusFilter, selectedAsset]);

  return (
    <div className="neer-card overflow-hidden flex flex-col">
      {/* Docked Map Toolbar */}
      <div className="bg-white border-b border-[#DCE4EE] px-3 py-2 flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex bg-[#F3F6FA] border border-[#DCE4EE] rounded-md p-0.5">
          <button
            type="button"
            onClick={() => setBasemap('network')}
            className={`px-2.5 py-1 text-xs font-medium rounded flex items-center gap-1.5 ${
              basemap === 'network' ? 'bg-[#1E4D7B] text-white shadow-sm' : 'text-[#0F2942] hover:bg-white'
            }`}
          >
            <MapIcon className="w-3.5 h-3.5" /> Network View
          </button>
          <button
            type="button"
            onClick={() => setBasemap('satellite')}
            className={`px-2.5 py-1 text-xs font-medium rounded flex items-center gap-1.5 ${
              basemap === 'satellite' ? 'bg-[#1E4D7B] text-white shadow-sm' : 'text-[#0F2942] hover:bg-white'
            }`}
          >
            <Satellite className="w-3.5 h-3.5" /> Satellite View
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-[#5B6F84] absolute left-2 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search asset or street..."
              className="pl-7 pr-2.5 py-1 text-xs bg-white border border-[#DCE4EE] rounded-md w-40 sm:w-44 focus:outline-none focus:border-[#1E4D7B]"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as any)}
            aria-label="Filter map assets by status"
            className="px-2 py-1 text-xs bg-white border border-[#DCE4EE] rounded-md text-[#0F2942]"
          >
            <option value="all">All States</option>
            <option value="normal">Normal</option>
            <option value="attention">Attention</option>
            <option value="fault">Fault / Closed</option>
          </select>
          <div className="relative">
            <button
              type="button"
              onClick={() => setShowLayerMenu((v) => !v)}
              className="px-2.5 py-1 text-xs bg-white border border-[#DCE4EE] rounded-md text-[#0F2942] flex items-center gap-1 hover:bg-[#F3F6FA]"
            >
              <Layers className="w-3.5 h-3.5" /> Layers
            </button>
            {showLayerMenu && (
              <div className="absolute right-0 mt-1 w-40 bg-white border border-[#DCE4EE] rounded-md shadow-lg p-2 space-y-1 z-[600]">
                {Object.entries(layers).map(([k, val]) => (
                  <label key={k} className="flex items-center gap-2 text-xs text-[#0F2942] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={val}
                      onChange={() => setLayers((prev) => ({ ...prev, [k]: !prev[k as keyof typeof layers] }))}
                    />
                    <span className="capitalize">{k}</span>
                  </label>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Isolated Map Stacking Context (`isolate` traps Leaflet z-400 below modals/header!) */}
      <div className={`isolate relative w-full ${heightClass} bg-[#E8EEF5]`}>
        <div ref={mapElRef} className="w-full h-full" />

        <div className="absolute top-3 left-3 z-[400] flex flex-col bg-white border border-[#DCE4EE] rounded-md shadow-sm overflow-hidden">
          <button
            type="button"
            onClick={() => mapRef.current?.zoomIn()}
            aria-label="Zoom in"
            className="p-1.5 hover:bg-[#F3F6FA] border-b border-[#DCE4EE] text-[#0F2942]"
          >
            <Plus className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => mapRef.current?.zoomOut()}
            aria-label="Zoom out"
            className="p-1.5 hover:bg-[#F3F6FA] border-b border-[#DCE4EE] text-[#0F2942]"
          >
            <Minus className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => mapRef.current?.setView([centerLat, centerLng], zoom)}
            aria-label="Center on Shanthi Nagar"
            className="p-1.5 hover:bg-[#F3F6FA] text-[#0F2942]"
          >
            <LocateFixed className="w-4 h-4" />
          </button>
        </div>

        <div className="absolute top-3 right-3 z-[400] bg-white/95 border border-[#DCE4EE] rounded-md shadow-sm px-3 py-2 space-y-1 text-[11px] text-[#0F2942]">
          <div className="flex items-center gap-2">
            <span className="w-3 h-1 bg-[#1E4D7B] rounded" /> Main Trunk Pipe
          </div>
          <div className="flex items-center gap-2">
            <span className="w-3 h-1 bg-[#0F8A9C] rounded" /> Street Branch Line
          </div>
          <div className="pt-1 border-t border-[#EDF2F7] flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-[#15803D]" /> Normal / Open
          </div>
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-[#D97706]" /> Attention
          </div>
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-[#DC2626]" /> Fault / Closed
          </div>
        </div>
      </div>

      {totalAssets === 0 && (
        <div className="bg-[#F8FAFC] border-t border-[#DCE4EE] px-4 py-2.5 text-xs text-[#5B6F84]">
          <strong className="text-[#0F2942]">Basemap centered on Shanthi Nagar, Palayamkottai — No verified assets registered yet.</strong>
        </div>
      )}
    </div>
  );
};
