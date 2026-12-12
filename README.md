# SMB lead scoring

![Python](https://img.shields.io/badge/Python-3.9+-3776AB?style=flat&logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/dependencies-none-2ea44f?style=flat)
[![tests](https://github.com/kalaesis-dev/smb-lead-scoring/actions/workflows/tests.yml/badge.svg)](https://github.com/kalaesis-dev/smb-lead-scoring/actions/workflows/tests.yml)

> Find the small businesses that need a website most, and call them first.

The pipeline I use to sell websites and simple automation to small businesses in Chile. It takes a list of local businesses, audits each one's web presence, estimates how much a new customer is worth to them, and produces a **ranked call list**.

Cold outreach is a volume game. The fastest way to raise the hit rate is to call the right businesses first.

## How it works

```mermaid
flowchart LR
    A[businesses.csv<br/>name · category · phone<br/>website · reviews] --> B[audit.py<br/>fetch each site<br/>score what is broken]
    B --> C[leads.csv<br/>ranked 0-100]
    C --> D[manual check<br/>person or AI agent]
    D --> E[verify.py]
    E --> F[call_list.csv<br/>with a one-line pitch]
```

## Example output

Running `python3 audit.py data/sample_businesses.csv --offline` on the made-up sample data:

| lead_score | business | web status | web need |
|---:|---|---|---:|
| **100** | Clínica Dental Los Aromos | no website | 100 |
| **72** | Estudio Jurídico Pérez y Asociados | social profile only | 90 |
| **70** | Peluquería Rizos | no website | 100 |
| **56** | Panadería La Espiga | no website | 100 |
| **27** | Veterinaria San Roque | social profile only | 90 |

The dental clinic beats the hair salon with the same web need because one new patient is worth more than one new haircut.

## How a lead is scored

```
lead_score = web_need × ticket × active_business × reachable      (0 to 100)
```

| Factor | What it measures | Values |
|---|---|---|
| **web_need** | How badly the business needs a site | No website 100 · social profile only 90 · site down 85 · empty or parked 80 · otherwise points per problem found |
| **ticket** | What one new customer is worth | Dental, medical aesthetics, legal, real estate, industrial 1.0 · salons, gyms, retail 0.7 · rest 0.4 |
| **active_business** | Is the business alive? | 20+ reviews 1.0 · 5 to 19: 0.8 · under 5: 0.5 (B2B and schools exempt) · 800+ means a chain: 0.2 |
| **reachable** | Can I actually contact them? | Phone 1.0 · email only 0.8 · nothing 0.3 |

Problems detected on a working site: no HTTPS, not mobile-friendly, copyright older than 2020, 2000s-era HTML, table layouts, old jQuery, generic site builder, slow load, no WhatsApp button, no online booking, no meta description, outdated WordPress.

Public services, malls and large chains score 0: they are not customers.

## Verification before calling

Directories get things wrong: a business has its own site but doesn't link it, it is part of a chain, it closed, or the phone is wrong. Before a call, someone (a person, or an AI agent with a browser) checks the lead and writes a verdict and a one-line pitch in `data/verification.json`. `verify.py` turns that into the call list.

## Run it

```bash
python3 audit.py data/sample_businesses.csv            # writes data/leads.csv
python3 audit.py data/sample_businesses.csv --offline  # score without fetching any site
python3 verify.py pending 15                           # next 15 leads to check
python3 verify.py apply                                # writes data/call_list.csv
python3 -m unittest discover tests                     # offline tests of the scoring logic
```

Standard library only (curl is used to fetch sites). All businesses and phone numbers in `data/` are made up.

---
Andrés Kalaesis · [LinkedIn](https://www.linkedin.com/in/akalaesis/) · [More of my work](https://github.com/kalaesis-dev)
