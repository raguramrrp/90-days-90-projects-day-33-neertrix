import React, { useCallback, useEffect, useState } from 'react';
import { Upload } from 'lucide-react';
import { StateBanner } from '../components/StateBanner';
import { api } from '../services/api';

export const AdminNetworkConfigPage: React.FC = () => {
  const [localities, setLocalities] = useState<any[]>([]);
  const [zones, setZones] = useState<any[]>([]);
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const [zoneCode, setZoneCode] = useState('');
  const [zoneName, setZoneName] = useState('');
  const [tankCode, setTankCode] = useState('');
  const [tankName, setTankName] = useState('');
  const [tankLat, setTankLat] = useState('8.7224');
  const [tankLng, setTankLng] = useState('77.7412');
  const [tankCap, setTankCap] = useState('100000');

  const [valveCode, setValveCode] = useState('');
  const [valveName, setValveName] = useState('');
  const [valveLat, setValveLat] = useState('8.7205');
  const [valveLng, setValveLng] = useState('77.7440');
  const [valveType, setValveType] = useState('motorised');

  const load = useCallback(async () => {
    const [locs, zs] = await Promise.all([
      api.get<any[]>('/geography/localities'),
      api.get<any[]>('/geography/zones'),
    ]);
    setLocalities(locs);
    setZones(zs);
  }, []);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  const localityId = localities[0]?.id || 1;

  const createZone = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await api.post('/geography/zones', { locality_id: localityId, code: zoneCode, name: zoneName });
      setZoneCode('');
      setZoneName('');
      setMsg({ type: 'ok', text: 'Verified distribution zone added.' });
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  const createTank = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await api.post('/tanks', {
        tank_code: tankCode,
        name: tankName,
        zone_id: zones[0]?.id || null,
        latitude: Number(tankLat),
        longitude: Number(tankLng),
        capacity_liters: Number(tankCap),
      });
      setTankCode('');
      setTankName('');
      setMsg({ type: 'ok', text: 'Verified overhead tank registered.' });
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  const createValve = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await api.post('/valves', {
        valve_code: valveCode,
        name: valveName,
        zone_id: zones[0]?.id || null,
        latitude: Number(valveLat),
        longitude: Number(valveLng),
        valve_type: valveType,
        supports_position_control: valveType !== 'manual',
      });
      setValveCode('');
      setValveName('');
      setMsg({ type: 'ok', text: 'Verified valve registered.' });
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  const uploadImport = async (kind: 'geojson' | 'csv', file: File | null) => {
    if (!file) return;
    setMsg(null);
    try {
      const form = new FormData();
      form.append('file', file);
      const res = await api.post<any>(`/geography/import/${kind}?locality_id=${localityId}`, form);
      setMsg({ type: 'ok', text: `Imported verified ${kind.toUpperCase()}: ${JSON.stringify(res.imported)}` });
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold text-[#0F2942]">Network &amp; Geographical Asset Configuration</h1>
        <p className="text-xs text-[#5B6F84]">
          Operational Focus: {localities[0]?.breadcrumb || 'Tirunelveli / Palayamkottai / Shanthi Nagar'}. Only verified entered or imported assets appear on the operational map.
        </p>
      </div>

      {msg && <StateBanner variant={msg.type === 'ok' ? 'empty' : 'error'} title="Network Configuration" description={msg.text} />}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <form onSubmit={createZone} className="neer-card p-4 space-y-2.5 text-xs">
          <h2 className="text-sm font-bold text-[#0F2942]">1. Add Service Zone</h2>
          <input type="text" required placeholder="Zone Code (e.g. SN-Z1)" value={zoneCode} onChange={(e) => setZoneCode(e.target.value)} className="neer-input" />
          <input type="text" required placeholder="Zone Name (e.g. Shanthi Nagar North)" value={zoneName} onChange={(e) => setZoneName(e.target.value)} className="neer-input" />
          <button type="submit" className="neer-btn-primary w-full">Register Zone</button>
        </form>

        <form onSubmit={createTank} className="neer-card p-4 space-y-2.5 text-xs">
          <h2 className="text-sm font-bold text-[#0F2942]">2. Register Tank / OHT</h2>
          <input type="text" required placeholder="Tank Code (e.g. OHT-01)" value={tankCode} onChange={(e) => setTankCode(e.target.value)} className="neer-input" />
          <input type="text" required placeholder="Tank Name" value={tankName} onChange={(e) => setTankName(e.target.value)} className="neer-input" />
          <div className="grid grid-cols-2 gap-1.5">
            <input type="number" step="0.0001" required value={tankLat} onChange={(e) => setTankLat(e.target.value)} placeholder="Lat" className="neer-input" />
            <input type="number" step="0.0001" required value={tankLng} onChange={(e) => setTankLng(e.target.value)} placeholder="Lng" className="neer-input" />
          </div>
          <input type="number" required value={tankCap} onChange={(e) => setTankCap(e.target.value)} placeholder="Capacity (L)" className="neer-input" />
          <button type="submit" className="neer-btn-primary w-full">Register Tank</button>
        </form>

        <form onSubmit={createValve} className="neer-card p-4 space-y-2.5 text-xs">
          <h2 className="text-sm font-bold text-[#0F2942]">3. Register Valve</h2>
          <input type="text" required placeholder="Valve Code (e.g. V-01)" value={valveCode} onChange={(e) => setValveCode(e.target.value)} className="neer-input" />
          <input type="text" required placeholder="Valve Name" value={valveName} onChange={(e) => setValveName(e.target.value)} className="neer-input" />
          <div className="grid grid-cols-2 gap-1.5">
            <input type="number" step="0.0001" required value={valveLat} onChange={(e) => setValveLat(e.target.value)} placeholder="Lat" className="neer-input" />
            <input type="number" step="0.0001" required value={valveLng} onChange={(e) => setValveLng(e.target.value)} placeholder="Lng" className="neer-input" />
          </div>
          <select value={valveType} onChange={(e) => setValveType(e.target.value)} className="neer-input">
            <option value="motorised">Motorised</option>
            <option value="prv">Pressure Reducing (PRV)</option>
            <option value="manual">Manual</option>
          </select>
          <button type="submit" className="neer-btn-primary w-full">Register Valve</button>
        </form>

        <div className="neer-card p-4 space-y-3 text-xs">
          <h2 className="text-sm font-bold text-[#0F2942]">4. Verified GeoJSON / CSV Import</h2>
          <p className="text-[#5B6F84]">Import surveyed municipal GIS files containing zones, pipelines, tanks, and valves.</p>
          <label className="neer-btn-secondary w-full cursor-pointer">
            <Upload className="w-3.5 h-3.5" /> Import GeoJSON
            <input type="file" accept=".geojson,.json" className="hidden" onChange={(e) => uploadImport('geojson', e.target.files?.[0] || null)} />
          </label>
          <label className="neer-btn-secondary w-full cursor-pointer">
            <Upload className="w-3.5 h-3.5" /> Import CSV
            <input type="file" accept=".csv" className="hidden" onChange={(e) => uploadImport('csv', e.target.files?.[0] || null)} />
          </label>
        </div>
      </div>

      <div className="neer-card p-4">
        <h2 className="text-sm font-bold text-[#0F2942] mb-2">Registered Zones ({zones.length})</h2>
        {zones.length === 0 ? (
          <p className="text-xs text-[#5B6F84]">No service zones registered yet.</p>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 text-xs">
            {zones.map((z) => (
              <div key={z.id} className="p-2.5 rounded border border-[#EDF2F7] bg-[#F8FAFC]">
                <div className="font-semibold">{z.name} ({z.code})</div>
                <div className="text-[#5B6F84]">Status: {z.operational_status} · {z.verification_status}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
