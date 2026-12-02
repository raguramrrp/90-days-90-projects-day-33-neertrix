import React, { useEffect, useRef } from 'react';
import Plotly from 'plotly.js-dist-min';

interface PlotlyChartProps {
  data: any[];
  layout?: Record<string, any>;
  height?: number;
}

export const PlotlyChart: React.FC<PlotlyChartProps> = ({ data, layout = {}, height = 260 }) => {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    Plotly.newPlot(
      el,
      data,
      {
        margin: { t: 24, r: 24, b: 64, l: 52 },
        paper_bgcolor: '#FFFFFF',
        plot_bgcolor: '#FFFFFF',
        font: { family: 'Inter, sans-serif', size: 11, color: '#0F2942' },
        height,
        xaxis: { gridcolor: '#EDF2F7', automargin: true },
        yaxis: { gridcolor: '#EDF2F7', automargin: true },
        ...layout,
      },
      { responsive: true, displayModeBar: false }
    );
    return () => {
      try {
        Plotly.purge(el);
      } catch {
        // ignore cleanup in test env
      }
    };
  }, [data, layout, height]);

  return <div ref={containerRef} className="w-full" />;
};
