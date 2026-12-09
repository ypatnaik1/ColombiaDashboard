# Colombia Urban Mobility Dashboard

An interactive Python dashboard for exploring population density, modeled driving accessibility, and sampled journeys across Bogotá, Cali, Cartagena, Duitama, and Medellín.

The dashboard includes city and map-layer controls, 5/15/30/45-minute accessibility maps, sampled journey distances, summary metrics, and a city comparison chart. Travel times are modeled estimates, not live traffic.

The project website contains the analysis maps and additional project information:

https://ypatnaik1.github.io/ColombiaDashboard/

## Run locally

Install the packages listed in `requirements.txt`, then run:

```bash
panel serve app.py --show
