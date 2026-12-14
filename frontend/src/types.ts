export interface RatingBucket {
  rating: number;
  count: number;
}

export interface CountItem {
  label: string;
  count: number;
  avg_rating?: number | null;
  tmdb_id?: number | null;
  poster_url?: string | null;
}

export interface FilmCard {
  slug: string;
  title: string;
  year?: number | null;
  rating?: number | null;
  liked: boolean;
  poster_url?: string | null;
}

export interface DiaryLog {
  date: string;
  slug?: string | null;
  title: string;
  year?: number | null;
  rating?: number | null;
  liked: boolean;
  rewatch: boolean;
  poster_url?: string | null;
}

export interface FunStat {
  label: string;
  value: string;
  detail?: string | null;
  poster_url?: string | null;
}

export interface DayCount {
  date: string;
  count: number;
}

export interface StatsResult {
  films_watched: number;
  films_analyzed: number;
  rated_count: number;
  liked_count: number;
  watchlist_count: number;
  avg_rating: number | null;
  most_common_rating: number | null;
  total_hours: number | null;
  enrichment_used: boolean;
  rating_distribution: RatingBucket[];
  watches_by_year: CountItem[];
  watches_by_month: CountItem[];
  by_decade: CountItem[];
  top_genres: CountItem[];
  top_genres_by_rating: CountItem[];
  top_directors: CountItem[];
  top_actors: CountItem[];
  top_languages: CountItem[];
  top_countries: CountItem[];
  top_keywords: CountItem[];
  rewatch_count: number;
  longest_streak: number;
  busiest_day: CountItem | null;
  watching_since: string | null;
  watch_days: DayCount[];
  fun_stats: FunStat[];
}

export interface Recommendation {
  tmdb_id: number;
  title: string;
  year?: number | null;
  poster_url?: string | null;
  overview?: string | null;
  tmdb_rating?: number | null;
  match_score: number;
  reason: string;
  source: "similar" | "discover" | "watchlist" | "blindspot";
}

export interface ProfileSummary {
  username: string;
  display_name?: string | null;
  avatar_url?: string | null;
  profile_url: string;
  bio?: string | null;
  member_since?: string | null;
  films?: number | null;
  this_year?: number | null;
  followers?: number | null;
  following?: number | null;
}

export interface AnalyzeResult {
  profile: ProfileSummary;
  stats: StatsResult;
  favorite_films: FilmCard[];
  diary: DiaryLog[];
  five_star: FilmCard[];
  comfort: FilmCard[];
  recommendations: Recommendation[];
  blind_spots: Recommendation[];
  recommendations_available: boolean;
  recommendations_note?: string | null;
  favorites_source?: "profile" | "inferred";
  warnings: string[];
}

export type JobState = "queued" | "running" | "done" | "error";

export interface JobStatus {
  job_id: string;
  status: JobState;
  stage?: string | null;
  stage_label?: string | null;
  progress: number;
  error?: string | null;
  result?: AnalyzeResult | null;
  warnings: string[];
}
