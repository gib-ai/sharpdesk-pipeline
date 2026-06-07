import os
import requests
import json
from datetime import datetime, timedelta
from supabase import create_client, Client
import pytz

# ── CONFIG ────────────────────────────────────────────────────────
SUPABASE_URL = "https://velngiaxlbqtyqywcyfh.supabase.co"
SUPABASE_KEY = "sb_publishable_eN0okqpxAPsDEhplg5iprw_7eCi8it3"
ODDS_API_KEY = "feedbbf89164a0053824cb51ef4cd9fb"

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# ── MLB DATA PIPELINE ─────────────────────────────────────────────
def fetch_mlb_games():
    """Pull today's MLB games + pitcher stats from MLB Stats API"""
    try:
        # Get today's games
        today = datetime.now(pytz.timezone('America/Chicago')).strftime('%Y-%m-%d')
        url = f"https://statsapi.mlb.com/api/v1/schedule?sportId=1&date={today}"
        resp = requests.get(url, timeout=10)
        games = resp.json().get('dates', [{}])[0].get('games', [])
        
        for game in games:
            game_id = str(game['gamePk'])
            away_team = game['awayTeam']['name']
            home_team = game['homeTeam']['name']
            
            # Get pitcher info
            away_pitcher = game.get('awayPitcher', {}).get('person', {}).get('fullName', '')
            home_pitcher = game.get('homePitcher', {}).get('person', {}).get('fullName', '')
            away_pitcher_id = game.get('awayPitcher', {}).get('person', {}).get('id')
            home_pitcher_id = game.get('homePitcher', {}).get('person', {}).get('id')
            
            away_era, away_whip = get_pitcher_stats(away_pitcher_id)
            home_era, home_whip = get_pitcher_stats(home_pitcher_id)
            
            # Upsert to Supabase
            supabase.table('mlb_games').upsert({
                'game_id': game_id,
                'date': today,
                'away_team': away_team,
                'home_team': home_team,
                'away_pitcher': away_pitcher,
                'home_pitcher': home_pitcher,
                'away_pitcher_era': away_era,
                'home_pitcher_era': home_era,
                'away_pitcher_whip': away_whip,
                'home_pitcher_whip': home_whip,
            }).execute()
            
        print(f"✓ MLB: {len(games)} games loaded")
    except Exception as e:
        print(f"✗ MLB error: {e}")

def get_pitcher_stats(pitcher_id):
    """Fetch pitcher ERA and WHIP from MLB Stats API"""
    if not pitcher_id:
        return None, None
    try:
        url = f"https://statsapi.mlb.com/api/v1/people/{pitcher_id}?hydrate=stats(type=season,sportId=1)"
        resp = requests.get(url, timeout=5)
        stats = resp.json().get('people', [{}])[0].get('stats', [])
        for stat in stats:
            if stat.get('type', {}).get('displayName') == 'season':
                stats_data = stat.get('stats', {})
                return stats_data.get('era'), stats_data.get('whip')
        return None, None
    except:
        return None, None

# ── NBA DATA PIPELINE ─────────────────────────────────────────────
def fetch_nba_games():
    """Pull today's NBA games + rest days"""
    try:
        today = datetime.now(pytz.timezone('America/Chicago')).strftime('%Y-%m-%d')
        url = f"https://stats.nba.com/stats/scoreboard?GameDate={today.replace('-', '')}&LeagueID=00"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        resp = requests.get(url, headers=headers, timeout=10)
        games = resp.json().get('resultSets', [{}])[0].get('rowSet', [])
        
        for game in games:
            game_id = f"NBA_{game[2]}"  # GAME_ID
            away_team = game[3]  # VISITOR_TEAM_NAME
            home_team = game[4]  # HOME_TEAM_NAME
            
            supabase.table('nba_games').upsert({
                'game_id': game_id,
                'date': today,
                'away_team': away_team,
                'home_team': home_team,
                'away_rest_days': None,
                'home_rest_days': None,
            }).execute()
            
        print(f"✓ NBA: {len(games)} games loaded")
    except Exception as e:
        print(f"✗ NBA error: {e}")

# ── NHL DATA PIPELINE ─────────────────────────────────────────────
def fetch_nhl_games():
    """Pull today's NHL games + your historical 1P rates"""
    try:
        today = datetime.now(pytz.timezone('America/Chicago')).strftime('%Y-%m-%d')
        url = f"https://api-web.nhle.com/v1/schedule/{today.replace('-', '')}"
        resp = requests.get(url, timeout=10)
        games = resp.json().get('games', [])
        
        # TODO: Pull your 1P historical rates from your sheet and add here
        for game in games:
            game_id = str(game['id'])
            away_team = game['awayTeam']['name']['default']
            home_team = game['homeTeam']['name']['default']
            
            supabase.table('nhl_games').upsert({
                'game_id': game_id,
                'date': today,
                'away_team': away_team,
                'home_team': home_team,
                'away_1p_wr': None,
                'home_1p_wr': None,
            }).execute()
            
        print(f"✓ NHL: {len(games)} games loaded")
    except Exception as e:
        print(f"✗ NHL error: {e}")

# ── NFL DATA PIPELINE ─────────────────────────────────────────────
def fetch_nfl_games():
    """Pull upcoming NFL games"""
    try:
        # NFL season is fall — skip if not in season
        today = datetime.now()
        if today.month < 9 or today.month > 2:
            print("○ NFL: Off-season")
            return
            
        url = "https://api.nfl.com/official/nfl/games"
        resp = requests.get(url, timeout=10)
        games = resp.json().get('games', [])
        
        for game in games:
            game_id = game['id']
            away_team = game['away']['name']
            home_team = game['home']['name']
            date_str = game['startTime'][:10]
            
            supabase.table('nfl_games').upsert({
                'game_id': game_id,
                'date': date_str,
                'away_team': away_team,
                'home_team': home_team,
            }).execute()
            
        print(f"✓ NFL: {len(games)} games loaded")
    except Exception as e:
        print(f"✗ NFL error: {e}")

# ── LIVE ODDS PIPELINE ────────────────────────────────────────────
def fetch_live_odds():
    """Pull Bovada odds for all sports"""
    sports = {
        'baseball_mlb': 'MLB',
        'basketball_nba': 'NBA',
        'icehockey_nhl': 'NHL',
        'americanfootball_nfl': 'NFL',
    }
    
    for sport_key, sport_name in sports.items():
        try:
            url = f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds/"
            params = {
                'apiKey': ODDS_API_KEY,
                'regions': 'us',
                'markets': 'h2h,spreads,totals',
                'bookmakers': 'bovada',
                'oddsFormat': 'american'
            }
            resp = requests.get(url, params=params, timeout=10)
            games = resp.json()
            
            for game in games:
                game_id = game['id']
                bookmaker = game['bookmakers'][0]['key'] if game['bookmakers'] else 'bovada'
                
                for market in game['bookmakers'][0]['markets']:
                    for outcome in market['outcomes']:
                        supabase.table('live_odds').upsert({
                            'game_id': game_id,
                            'sport': sport_name,
                            'bookmaker': bookmaker,
                            'market_type': market['key'],
                            'team': outcome['name'],
                            'odds': outcome['price'],
                            'line': outcome.get('point'),
                        }).execute()
            
            print(f"✓ {sport_name} Odds: updated")
        except Exception as e:
            print(f"✗ {sport_name} Odds error: {e}")

# ── MAIN ──────────────────────────────────────────────────────────
def main():
    print("=" * 50)
    print(f"SharpDesk Data Pipeline — {datetime.now().isoformat()}")
    print("=" * 50)
    
    fetch_mlb_games()
    fetch_nba_games()
    fetch_nhl_games()
    fetch_nfl_games()
    fetch_live_odds()
    
    print("=" * 50)
    print("Pipeline complete")
    print("=" * 50)

if __name__ == '__main__':
    main()
