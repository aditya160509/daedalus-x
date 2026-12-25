/** Real F1 circuits, built from open survey and GPS data by racing/circuits.py. */
import type { TrackControlPoint, TrackDefinition, TrackTheme } from '../core/types';
import data from './real-circuits.json';

interface RealCircuit {
  id: string;
  name: string;
  city: string;
  country: string;
  theme: string;
  hour: number;
  /** x east, height, z south, road width, barrier left, barrier right, in a corner */
  points: number[][];
  pit: number[];
  sectors: number[];
  drs: number[][];
  corners: [number, string][];
  record: { year: number; session_key: number; driver: number; lap_s: number; circuit: string };
  source: { length_m: number; climb_m: number; width: string };
}

const COUNTRY: Record<string, string> = {
  Australia: 'AU', China: 'CN', Japan: 'JP', Bahrain: 'BH', 'Saudi Arabia': 'SA', 'United States': 'US', Italy: 'IT', Monaco: 'MC',
  Spain: 'ES', Canada: 'CA', Austria: 'AT', 'United Kingdom': 'GB', Belgium: 'BE', Hungary: 'HU', Netherlands: 'NL', Azerbaijan: 'AZ',
  Singapore: 'SG', Mexico: 'MX', Brazil: 'BR', Qatar: 'QA', UAE: 'AE',
};

const VIBE: Record<string, string> = {
  street: 'city streets', desert: 'desert', forest: 'forest hills', coastal: 'parkland by the water', permanent: 'countryside',
};

const minutes = (s: number): string => `${Math.floor(s / 60)}:${(s % 60).toFixed(3).padStart(6, '0')}`;

/** Where each circuit's real lap comes from, by circuit id: the app compares your laps with it. */
export const REAL_LAPS: Record<string, RealCircuit['record']> = Object.fromEntries((data as unknown as RealCircuit[]).map((c) => [c.id, c.record]));

export const REAL_CIRCUITS: TrackDefinition[] = (data as unknown as RealCircuit[]).map((c) => {
  const controlPoints: TrackControlPoint[] = c.points.map(([x, y, z, width, barrierL, barrierR, bent]) => ({
    x, y, z, width, barrierL, barrierR, kerbL: !!bent, kerbR: !!bent,
  }));
  const km = (c.source.length_m / 1000).toFixed(3);
  return {
    id: c.id,
    name: c.name,
    grandPrixName: `${c.city} Grand Prix`,
    country: COUNTRY[c.country] ?? 'GB',
    location: c.city,
    controlPoints,
    defaultWidth: 13,
    sectorEndCps: [c.sectors[0], c.sectors[1]],
    pitLane: { entryCp: c.pit[0], exitCp: c.pit[1], side: c.pit[2] === 1 ? 1 : -1 },
    drsZones: c.drs.map(([detectionCp, startCp, endCp]) => ({ detectionCp, startCp, endCp })),
    corners: c.corners.map(([cp, name]) => ({ cp, name })),
    poleSide: c.pit[2] === 1 ? -1 : 1,
    defaultLaps: 5,
    referenceLapTime: c.record.lap_s,
    environment: { theme: c.theme as TrackTheme, timeOfDay: c.hour, weather: 'dry', vibe: VIBE[c.theme] ?? '' },
    description: `${km} km, ${Math.round(c.source.climb_m)} m of climb. Real layout and hills. ${c.record.year} qualifying best: ${minutes(c.record.lap_s)}.`,
  };
});
