import '@testing-library/jest-dom';
import { vi } from 'vitest';

// Mock Leaflet and Plotly cleanly in jsdom unit tests
vi.mock('plotly.js-dist-min', () => ({
  default: {
    newPlot: vi.fn(),
    purge: vi.fn(),
  },
}));

vi.mock('leaflet', () => {
  const layerMock = () => ({
    addTo: vi.fn().mockReturnThis(),
    clearLayers: vi.fn(),
    bindTooltip: vi.fn().mockReturnThis(),
    on: vi.fn().mockReturnThis(),
  });
  return {
    default: {
      map: vi.fn(() => ({
        remove: vi.fn(),
        removeLayer: vi.fn(),
        zoomIn: vi.fn(),
        zoomOut: vi.fn(),
        setView: vi.fn(),
        fitBounds: vi.fn(),
      })),
      latLngBounds: vi.fn(() => ({})),
      tileLayer: vi.fn(layerMock),
      layerGroup: vi.fn(layerMock),
      geoJSON: vi.fn(layerMock),
      polyline: vi.fn(layerMock),
      marker: vi.fn(layerMock),
      circleMarker: vi.fn(layerMock),
      divIcon: vi.fn(() => ({})),
    },
  };
});
