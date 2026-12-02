import React, { useCallback, useEffect, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { StateBanner } from '../components/StateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';

export const DeviceManagementPage: React.FC = () => {
  const [devices, setDevices] = useState<any[]>([]);
  const [gateway, setGateway] = useState<any | null>(null);
  const [uid, setUid] = useState('');
  const [name, setName] = useState('');
  const [category, setCategory] = useState('pressure_sensor');
  const [protocol, setProtocol] = useState('mqtt');
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const load = useCallback(async () => {
    const [d, g] = await Promise.all([api.get<any[]>('/devices'), api.get<any>('/devices/gateway/status')]);
    setDevices(d);
    setGateway(g);
  }, []);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  const registerDevice = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await api.post('/devices', { device_uid: uid, name, category, protocol, connection_config: {} });
      setUid('');
      setName('');
      setMsg({ type: 'ok', text: 'Device registered successfully.' });
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  const removeDevice = async (id: number) => {
    await api.del(`/devices/${id}`);
    load();
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold text-[#0F2942]">Device &amp; IoT Management</h1>
        <p className="text-xs text-[#5B6F84]">MQTT telemetry broker, configurable Modbus TCP/RTU controllers, PLC gateways, and field device health.</p>
      </div>

      {gateway && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <div className="neer-card p-3.5 flex items-center justify-between">
            <div><div className="text-[#5B6F84]">Field PLC Gateway</div><div className="font-bold mt-0.5">{devices.filter((d) => d.health_status === 'online').length} online device(s)</div></div>
            <StatusBadge status={devices.some((d) => d.health_status === 'online') ? 'online' : 'disconnected'} />
          </div>
          <div className="neer-card p-3.5 flex items-center justify-between">
            <div><div className="text-[#5B6F84]">MQTT Telemetry Channel</div><div className="font-bold mt-0.5">{gateway.mqtt.enabled ? `${gateway.mqtt.broker_host}:${gateway.mqtt.broker_port}` : 'Standby / Optional'}</div></div>
            <StatusBadge status={gateway.mqtt.connected ? 'online' : 'disconnected'} />
          </div>
          <div className="neer-card p-3.5 flex items-center justify-between">
            <div><div className="text-[#5B6F84]">Modbus TCP / RTU Adapter</div><div className="font-bold mt-0.5">{gateway.modbus.enabled ? 'Enabled' : 'Standby / Optional'}</div></div>
            <StatusBadge status={gateway.modbus.enabled ? 'online' : 'disconnected'} />
          </div>
        </div>
      )}

      {msg && <StateBanner variant={msg.type === 'ok' ? 'empty' : 'error'} title="Device Registry" description={msg.text} />}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <form onSubmit={registerDevice} className="neer-card p-4 lg:col-span-4 space-y-3">
          <h2 className="text-sm font-bold text-[#0F2942] flex items-center gap-2"><Plus className="w-4 h-4 text-[#1E4D7B]" /> Register Hardware Device</h2>
          <div>
            <label className="block text-xs font-medium mb-1">Device UID</label>
            <input type="text" required value={uid} onChange={(e) => setUid(e.target.value)} placeholder="e.g. GW-SN-02" className="neer-input" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Device Name</label>
            <input type="text" required value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Main Road Pressure Node" className="neer-input" />
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium mb-1">Category</label>
              <select value={category} onChange={(e) => setCategory(e.target.value)} className="neer-input">
                <option value="flow_sensor">Flow Sensor</option>
                <option value="pressure_sensor">Pressure Sensor</option>
                <option value="tank_level_sensor">Tank Level Sensor</option>
                <option value="household_meter">Household Meter</option>
                <option value="pump_controller">Pump Controller</option>
                <option value="motorised_valve">Motorised Valve</option>
                <option value="gateway">Gateway</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Protocol</label>
              <select value={protocol} onChange={(e) => setProtocol(e.target.value)} className="neer-input">
                <option value="mqtt">MQTT</option>
                <option value="modbus_tcp">Modbus TCP</option>
                <option value="modbus_rtu">Modbus RTU</option>
                <option value="http">HTTP Webhook</option>
              </select>
            </div>
          </div>
          <button type="submit" className="neer-btn-primary w-full">Register Device</button>
        </form>

        <div className="neer-card p-4 lg:col-span-8 overflow-x-auto">
          <h2 className="text-sm font-bold text-[#0F2942] mb-3">Registered Field Devices ({devices.length})</h2>
          {devices.length === 0 ? (
            <p className="text-xs text-[#5B6F84] py-6 text-center">No IoT devices registered yet.</p>
          ) : (
            <table className="w-full text-xs">
              <thead className="border-b border-[#DCE4EE] text-[#5B6F84]">
                <tr>
                  <th className="text-left py-2">UID</th>
                  <th className="text-left py-2">Name</th>
                  <th className="text-left py-2">Category</th>
                  <th className="text-left py-2">Protocol</th>
                  <th className="text-left py-2">Health</th>
                  <th className="text-left py-2">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EDF2F7]">
                {devices.map((d) => (
                  <tr key={d.id}>
                    <td className="py-2 font-mono font-semibold">{d.device_uid}</td>
                    <td className="py-2">{d.name}</td>
                    <td className="py-2 capitalize">{d.category.replace(/_/g, ' ')}</td>
                    <td className="py-2 uppercase">{d.protocol.replace(/_/g, ' ')}</td>
                    <td className="py-2"><StatusBadge status={d.health_status} /></td>
                    <td className="py-2">
                      <button type="button" onClick={() => removeDevice(d.id)} className="text-[#DC2626] hover:underline flex items-center gap-1">
                        <Trash2 className="w-3.5 h-3.5" /> Remove
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
};
