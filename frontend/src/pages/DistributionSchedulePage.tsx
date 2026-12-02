import React, { useCallback, useEffect, useState } from 'react';
import { CalendarClock, Plus, Trash2 } from 'lucide-react';
import { StateBanner } from '../components/StateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';

export const DistributionSchedulePage: React.FC = () => {
  const [schedules, setSchedules] = useState<any[]>([]);
  const [calendar, setCalendar] = useState<any[]>([]);
  const [zones, setZones] = useState<any[]>([]);
  const [tanks, setTanks] = useState<any[]>([]);
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const [name, setName] = useState('');
  const [zoneId, setZoneId] = useState<number>(0);
  const [tankId, setTankId] = useState<number>(0);
  const [recurrence, setRecurrence] = useState('odd_date');
  const [startTime, setStartTime] = useState('06:00');
  const [endTime, setEndTime] = useState('08:00');
  const [targetPressure, setTargetPressure] = useState(2.5);

  const load = useCallback(async () => {
    try {
      const [s, cal, z, t] = await Promise.all([
        api.get<any[]>('/schedules'),
        api.get<any[]>('/schedules/calendar?days=7'),
        api.get<any[]>('/geography/zones'),
        api.get<any[]>('/tanks'),
      ]);
      setSchedules(s);
      setCalendar(cal);
      setZones(z);
      setTanks(t);
      if (z.length && !zoneId) setZoneId(z[0].id);
      if (t.length && !tankId) setTankId(t[0].id);
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const createSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await api.post('/schedules', {
        schedule_code: `SCH-${Date.now().toString().slice(-5)}`,
        name: name.trim(),
        zone_id: zoneId,
        source_tank_id: tankId,
        recurrence_type: recurrence,
        supply_start_time: `${startTime}:00`,
        supply_end_time: `${endTime}:00`,
        target_pressure_bar: targetPressure,
        max_flow_lpm: 350,
      });
      setName('');
      setMsg({ type: 'ok', text: 'Distribution schedule created and validated against conflicts.' });
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  const removeSchedule = async (id: number) => {
    try {
      await api.del(`/schedules/${id}`);
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold text-[#0F2942]">Automatic Distribution Scheduling</h1>
        <p className="text-xs text-[#5B6F84]">
          Asia/Kolkata (IST) zone supply rules with odd/even/alternate-day parity and conflict detection.
        </p>
      </div>

      {msg && (
        <StateBanner variant={msg.type === 'ok' ? 'empty' : 'error'} title="Schedule Update" description={msg.text} />
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <form onSubmit={createSchedule} className="neer-card p-4 lg:col-span-4 space-y-3">
          <h2 className="text-sm font-bold text-[#0F2942] flex items-center gap-2">
            <Plus className="w-4 h-4 text-[#1E4D7B]" /> Create Distribution Rule
          </h2>
          <div>
            <label className="block text-xs font-medium mb-1">Schedule Name</label>
            <input type="text" required value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Shanthi Nagar North Morning" className="neer-input" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Distribution Zone</label>
            <select value={zoneId} onChange={(e) => setZoneId(Number(e.target.value))} className="neer-input">
              {zones.map((z) => <option key={z.id} value={z.id}>{z.name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Source Tank</label>
            <select value={tankId} onChange={(e) => setTankId(Number(e.target.value))} className="neer-input">
              {tanks.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium mb-1">Recurrence</label>
              <select value={recurrence} onChange={(e) => setRecurrence(e.target.value)} className="neer-input">
                <option value="daily">Daily</option>
                <option value="odd_date">Odd Calendar Dates</option>
                <option value="even_date">Even Calendar Dates</option>
                <option value="alternate_day">Alternate Day</option>
                <option value="weekdays">Specific Weekdays</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Target Pressure (bar)</label>
              <input type="number" step="0.1" value={targetPressure} onChange={(e) => setTargetPressure(Number(e.target.value))} className="neer-input" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium mb-1">Start (IST)</label>
              <input type="time" value={startTime} onChange={(e) => setStartTime(e.target.value)} className="neer-input" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">End (IST)</label>
              <input type="time" value={endTime} onChange={(e) => setEndTime(e.target.value)} className="neer-input" />
            </div>
          </div>
          <button type="submit" disabled={zones.length === 0 || tanks.length === 0} className="neer-btn-primary w-full">
            Save Schedule
          </button>
        </form>

        <div className="neer-card p-4 lg:col-span-8 space-y-4">
          <h2 className="text-sm font-bold text-[#0F2942] flex items-center gap-2">
            <CalendarClock className="w-4 h-4 text-[#0F8A9C]" /> Upcoming 7-Day Supply Calendar (IST)
          </h2>
          {calendar.length === 0 ? (
            <p className="text-xs text-[#5B6F84] py-6">No upcoming supply windows scheduled.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead className="border-b border-[#DCE4EE] text-[#5B6F84]">
                  <tr>
                    <th className="text-left py-2">Date</th>
                    <th className="text-left py-2">Parity</th>
                    <th className="text-left py-2">Zone</th>
                    <th className="text-left py-2">Time (IST)</th>
                    <th className="text-left py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EDF2F7]">
                  {calendar.map((ev, i) => (
                    <tr key={i}>
                      <td className="py-2 font-medium">{ev.day_label}</td>
                      <td className="py-2">{ev.parity}</td>
                      <td className="py-2">{ev.zone_name}</td>
                      <td className="py-2">{ev.start_time} – {ev.end_time}</td>
                      <td className="py-2"><StatusBadge status={ev.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="border-t border-[#EDF2F7] pt-3">
            <h3 className="text-xs font-bold text-[#0F2942] mb-2">Configured Rules ({schedules.length})</h3>
            <div className="space-y-1.5">
              {schedules.map((s) => (
                <div key={s.id} className="flex items-center justify-between text-xs p-2 rounded border border-[#EDF2F7] bg-[#F8FAFC]">
                  <div>
                    <span className="font-semibold">{s.name}</span> · {s.zone_name} ·{' '}
                    <span className="capitalize">{s.recurrence_type.replace(/_/g, ' ')}</span> ({s.supply_start_time}–{s.supply_end_time})
                  </div>
                  <button type="button" onClick={() => removeSchedule(s.id)} className="text-[#DC2626] hover:underline flex items-center gap-1">
                    <Trash2 className="w-3.5 h-3.5" /> Remove
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
