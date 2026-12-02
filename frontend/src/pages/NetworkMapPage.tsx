import React, { useCallback, useEffect, useState } from 'react';
import { AssetControlPanel } from '../components/AssetControlPanel';
import { NetworkMapCanvas, SelectedMapAsset } from '../components/NetworkMapCanvas';
import { StateBanner } from '../components/StateBanner';
import { api } from '../services/api';
import { OverviewResponse } from '../types';

export const NetworkMapPage: React.FC = () => {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [selected, setSelected] = useState<SelectedMapAsset | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setError(null);
      const res = await api.get<OverviewResponse>('/overview');
      setData(res);
    } catch (err: any) {
      setError(err.message || 'Failed to load network map.');
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <StateBanner variant="error" title="Map Error" description={error} />;
  if (!data) return <div className="neer-card p-6 text-sm text-[#5B6F84]">Loading geographical network map...</div>;

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-[#0F2942]">Live Network Map</h1>
          <p className="text-xs text-[#5B6F84]">{data.locality?.breadcrumb}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-8 xl:col-span-9">
          <NetworkMapCanvas
            centerLat={data.locality?.center_lat}
            centerLng={data.locality?.center_lng}
            zoom={data.locality?.default_zoom}
            mapData={data.map_data}
            selectedAsset={selected}
            onSelectAsset={setSelected}
            heightClass="h-[520px] lg:h-[620px]"
          />
        </div>
        <div className="lg:col-span-4 xl:col-span-3">
          <AssetControlPanel selected={selected} onActionCompleted={load} />
        </div>
      </div>
    </div>
  );
};
