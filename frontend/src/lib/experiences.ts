export type ExperienceCode =
  | "DHOLAVIRA_AM"
  | "DHOLAVIRA_PM"
  | "WHITE_RANN_SUNSET";

export interface ExperienceMeta {
  code: ExperienceCode;
  title: string;
  subtitle: string;
  basePrice: number;
  gstPercent: number;
  reportingTime: string;
  departureTime: string;
  inclusions: string[];
  highlight: string;
}

export const BOOKING_END_DATE = "2027-02-28";

export function getTodayISO(): string {
  const now = new Date();
  const tzOffsetMs = now.getTimezoneOffset() * 60_000;
  return new Date(now.getTime() - tzOffsetMs).toISOString().slice(0, 10);
}

export const EXPERIENCES: ExperienceMeta[] = [
  {
    code: "DHOLAVIRA_AM",
    title: "Dholavira Morning",
    subtitle: "Harappan Heritage & Salt Desert Horizon",
    basePrice: 2000,
    gstPercent: 5,
    reportingTime: "09:30 AM",
    departureTime: "10:00 AM",
    inclusions: [
      "Panoramic Vista Dome coach transfer",
      "Curated Lunch at Evoke Dholavira",
      "Guided desert route commentary",
    ],
    highlight: "Most Popular",
  },
  {
    code: "DHOLAVIRA_PM",
    title: "Dholavira Afternoon",
    subtitle: "Golden-Hour Expedition Across the Rann",
    basePrice: 1500,
    gstPercent: 5,
    reportingTime: "01:30 PM",
    departureTime: "02:00 PM",
    inclusions: [
      "Panoramic Vista Dome coach transfer",
      "Signature High Tea at Evoke Dholavira",
      "Scenic sunset return via Road to Heaven",
    ],
    highlight: "Golden Hour",
  },
  {
    code: "WHITE_RANN_SUNSET",
    title: "White Rann Sunset",
    subtitle: "Twilight Over the Endless Salt Flats",
    basePrice: 450,
    gstPercent: 5,
    reportingTime: "Evening",
    departureTime: "Evening",
    inclusions: [
      "Panoramic Vista Dome coach transfer",
      "Direct White Rann sunset viewpoint access",
    ],
    highlight: "Evening Special",
  },
];
