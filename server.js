const express = require('express');
const fetch = require('node-fetch');
const app = express();

const SUPABASE_URL = 'https://velngiaxlbqtyqywcyfh.supabase.co';
const SUPABASE_KEY = 'sb_publishable_eN0okqpxAPsDEhplg5iprw_7eCi8it3';
const ODDS_API_KEY = 'feedbbf89164a0053824cb51ef4cd9fb';

const SPORT_TABLES = {
  nhl: 'nhl_games',
  mlb: 'mlb_games',
  nba: 'nba_games',
  nfl: 'nfl_games'
};

const ODDS_KEYS = {
  nhl: 'icehockey_nhl',
  mlb: 'baseball_mlb',
  nba: 'basketball_nba',
  nfl: 'americanfootball_nfl'
};

app.use(express.static('public'));

app.get('/api/games/:sport', async (req, res) => {
  const sport = req.params.sport.toLowerCase();
  const table = SPORT_TABLES[sport];
  
  if (!table) return res.status(400).json({ error: 'Invalid sport' });
  
  try {
    const response = await fetch(`${SUPABASE_URL}/rest/v1/${table}?select=*`, {
      headers: {
        'apikey': SUPABASE_KEY,
        'Authorization': `Bearer ${SUPABASE_KEY}`,
      }
    });
    const games = await response.json();
    res.json(games);
  } catch (e) {
    console.error(e);
    res.status(500).json({ error: 'Failed to fetch games' });
  }
});

app.get('/api/odds/:sport', async (req, res) => {
  const sport = req.params.sport.toLowerCase();
  const key = ODDS_KEYS[sport];
  
  if (!key) return res.status(400).json({ error: 'Invalid sport' });
  
  try {
    const response = await fetch(`https://api.the-odds-api.com/v4/sports/${key}/odds/?apiKey=${ODDS_API_KEY}&regions=us&markets=h2h,spreads,totals&bookmakers=bovada&oddsFormat=american`);
    const odds = await response.json();
    res.json(odds);
  } catch (e) {
    console.error(e);
    res.status(500).json({ error: 'Failed to fetch odds' });
  }
});

const PORT = process.env.PORT || 3000;
app.listen(PORT, () => console.log(`SharpDesk running on port ${PORT}`));
