# SMB lead scoring

The pipeline I use to sell websites and simple automation to small businesses in Chile. It takes a list of local businesses, audits each one's web presence, estimates how much a new customer is worth to them, and produces a ranked call list.

I built it because cold outreach is a volume game, and the fastest way to raise the hit rate is to call the right businesses first.

## How it works

```
businesses.csv ──► audit.py ──► leads.csv (ranked) ──► verify.py ──► call_list.csv
 name, category,     fetches each site,                 applies manual checks
 city, phone,        scores what is broken              made before each call
 website, reviews
```

## How a lead is scored

`lead_score = web_need × ticket × active_business × reachable` (0 to 100)

- **web_need:** no website = 100; only Instagram, Facebook or a link-in-bio page = 90; site that doesn't load = 85; empty, parked or "under construction" = 80. If the site works, points add up for each problem: no HTTPS, not mobile-friendly, copyright older than 2020, 2000s-era HTML, table layouts, old jQuery, generic site builder, slow load, no WhatsApp button, no online booking, no meta description, outdated WordPress.
- **ticket:** how much one new customer is worth by category. Dental, medical aesthetics, legal, real estate and industrial businesses weigh 1.0; hair salons, gyms and retail 0.7; everything else 0.4.
- **active_business:** 20 or more reviews counts as active (1.0); 5 to 19 is 0.8; fewer than 5 is 0.5, except in categories whose customers rarely review, such as B2B and schools. More than 800 reviews usually means a chain that already has an agency.
- **reachable:** a phone number is 1.0, email only 0.8, nothing 0.3.

Public services, malls and large chains score 0: they are not customers.

## Verification before calling

Directories get things wrong: a business has its own site but doesn't link it, it is part of a chain, it closed, or the phone is wrong. Before a call, someone (a person, or an AI agent with a browser) checks the lead and writes a verdict and a one-line pitch in `data/verification.json`. `verify.py` turns that into the call list.

## Run it

```bash
python3 audit.py data/sample_businesses.csv      # writes data/leads.csv
python3 audit.py data/sample_businesses.csv --offline   # score without fetching any site
python3 verify.py pending 15                     # next 15 leads to check
python3 verify.py apply                          # writes data/call_list.csv
python3 -m unittest discover tests               # offline tests of the scoring logic
```

Standard library only (curl is used to fetch sites). All businesses and phone numbers in `data/` are made up.

---
Andrés Kalaesis · [LinkedIn](https://www.linkedin.com/in/akalaesis/)
