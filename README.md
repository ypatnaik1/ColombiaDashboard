# Colombia Urban Mobility Pages site

This is a minimal static website built from the saved Python notebook outputs. The notebook and PyDeck create the maps and figures; `build_site.py` uses Python’s standard library to arrange those saved outputs into a scrollable page. No Docker, Panel server, or custom JavaScript is needed.

## Publish on GitHub Pages

1. Unzip this package.
2. Copy the `docs` folder into the root of your GitHub repository.
3. Open repository **Settings → Pages**.
4. Under **Build and deployment**, select **Deploy from a branch**.
5. Choose your main branch and the `/docs` folder, then save.
6. Open the site URL shown in **Settings → Pages** after the build completes.

The map is a static PyDeck export set to Bogotá and five minutes; the gallery figures are saved notebook outputs. To rebuild the page from your notebook and project archive, run `python build_site.py path/to/colombiadashboard2.ipynb "path/to/Colombia Python.zip" --output docs`. To change the map state, update the Python notebook and rerun its map export cell first.
