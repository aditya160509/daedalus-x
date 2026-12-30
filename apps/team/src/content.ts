import raw from "../content/site.json";

export interface Person { role: string; name: string; photo: string; job: string; line: string }
export interface Failure { title: string; photo: string; lesson: string }
export interface Site {
  team: Person[];
  failed: Failure[];
  handVideo: string;
  sponsors: { name: string; logo: string; url: string }[];
  contact: string;
  raceDay: { date: string; time_s: number | null };
}
export const site = raw as Site;
