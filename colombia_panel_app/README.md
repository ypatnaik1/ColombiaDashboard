---
title: Colombian Cities | Population, Access & Travel
emoji: 🗺️
colorFrom: teal
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# Colombian Cities | Population, Access & Travel

A Python Panel dashboard with a 5/15/30/45-minute modeled accessibility map and the earlier analysis maps and charts. The processed GeoJSON and figure assets are included so the hosted app does not need to rerun the full analysis or request traffic data. `colombiadashboard2.ipynb` contains the analysis and `app.py` assembles its saved outputs into the scrollable website.


Keep `colombia_panel_app` inside the project folder, near the existing `data` and `output` folders. The notebook looks for `data` in the current folder first, then one level above. It writes outputs beside that project folder and saves gallery images in the app assets folder.

## Run locally

```bash
python -m pip install -r requirements.txt
panel serve app.py --show --static-dirs images=assets/images
```

## Publish as a live Python website

Create a new Hugging Face Space using the **Docker** SDK, then upload `app.py`, `Dockerfile`, `requirements.txt`, `README.md`, and the `assets/` folder. The Space builds and serves the Python Panel app. Submit the public Space URL.
