export type FantasyIqUser = {
  id: string;
  email: string;
  display_name: string;
  avatar_url: string | null;
  favorite_nfl_team: string | null;
};

export type SupabaseAuthUser = {
  id: string;
  email?: string;
};

export type SupabaseAuthSession = {
  access_token: string;
  refresh_token: string;
  expires_in: number;
  expires_at?: number;
  token_type: string;
  user: SupabaseAuthUser;
};

export type AuthConfig = {
  supabase_url: string;
  supabase_anon_key: string;
};
